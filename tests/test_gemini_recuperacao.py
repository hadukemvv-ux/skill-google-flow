"""Local pages only: no Google, no quota, no personal or MCP profile."""
import io, json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
import consent, flow_driver as d, gemini_driver as g, pastas, server
from PIL import Image
from playwright.async_api import async_playwright

CHAT = "https://gemini.google.com/app/abc123def456"
def png(w=900, h=600):
    b = io.BytesIO(); Image.new("RGB", (w, h), "red").save(b, "PNG"); return b.getvalue()

def page_html(button, answer=True):
    return """<rich-textarea><div contenteditable=true style="min-height:30px">x</div></rich-textarea><div id=o></div><script>
let sent=0; const box=document.querySelector('[contenteditable]'); box.textContent='';
const show=()=>{o.innerHTML='<model-response>A sua imagem está pronta. Editar'+(%s?'<img src="https://lh3.googleusercontent.com/gg/tok=s512">':'')+%s+'</model-response>'};
if(location.pathname.length>5)show();
box.addEventListener('keydown',e=>{if(e.key=='Enter'){e.preventDefault();window.sent=++sent;history.pushState(0,'','/app/abc123def456');setTimeout(show,300)}});
</script>""" % (json.dumps(answer), json.dumps(button))

class Browser(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.multiple(d, HOME=home, STATE=home / "state.json"))
        self.enterContext(patch.object(pastas, "SPLIT", False))
        self.enterContext(patch.object(pastas, "BASE", home / "out"))
        self.pw = await async_playwright().start(); self.addAsyncCleanup(self.pw.stop)
        b = await self.pw.chromium.launch(channel="msedge", headless=True); self.addAsyncCleanup(b.close)
        self.ctx = await b.new_context(accept_downloads=True)
        self.html, self.status = page_html(""), 200
        async def route(r):
            u = r.request.url
            if "googleusercontent" in u:
                await r.fulfill(status=self.status, body=png(1800, 1200) if u.endswith("=s0") else png(), content_type="image/png")
            else:
                await r.fulfill(body=self.html, content_type="text/html; charset=utf-8")
        await self.ctx.route("**/*", route)
        self.o = g.Gemini(); self.o.ctx = self.ctx; self.o.page = await self.ctx.new_page()
        # context.request bypasses routes: answer it here, so nothing reaches the network
        async def get(url, **k):
            r = AsyncMock(); r.ok = self.status == 200
            r.body.return_value = png(1800, 1200) if url.endswith("=s0") else png(); return r
        self.enterContext(patch.object(self.ctx.request, "get", get))
        self.o.quota = AsyncMock(return_value={"gemini": {"weekly": {"used_pct": 1}, "current_5h": {"used_pct": 1}, "paid_overage": "desativado"}})

    async def test_today_failure_image_without_download_button(self):
        r = await self.o.generate_image("pizza", timeout_s=20)
        self.assertEqual(r["dimensoes"], "1800x1200")
        self.assertTrue(Path(r["files"][0]).is_file())
        self.assertEqual(await self.o.page.evaluate("window.sent"), 1)
        self.assertEqual(g.pending(), [])

    async def test_renamed_button(self):
        self.html = page_html('<a id=a download="x.png" href="data:image/png;base64,%s"></a><button onclick="a.click()">Baixar</button>'
                              % __import__("base64").b64encode(png(1000, 700)).decode())
        r = await self.o.generate_image("pizza", timeout_s=20)
        self.assertEqual((r["dimensoes"], r["baixado_por"]), ("1000x700", "botão do Gemini"))

    async def test_failure_keeps_chat_then_recovers_without_sending(self):
        self.status = 500
        with patch.object(g, "JS_FETCH", "async()=>{throw 1}"), self.assertRaises(d.FlowError) as e:
            # the picture itself renders, only its download fails
            async def ok(r): await r.fulfill(body=png(), content_type="image/png")
            await self.ctx.route("**/*googleusercontent*/**", ok)
            await self.o.generate_image("pizza", timeout_s=20)
        self.assertIn(CHAT, str(e.exception)); self.assertIn("Não gere de novo", str(e.exception))
        self.assertEqual(g.pending()[0]["chat_url"], CHAT)
        self.status = 200
        r = await self.o.recover_media(CHAT)
        self.assertTrue(r["recuperado"]); self.assertEqual(g.pending(), [])
        self.assertIsNone(await self.o.page.evaluate("window.sent ?? null"))

    async def test_slow_video_is_a_wait_and_is_found_later_without_sending(self):
        self.html = page_html("", answer=False) + "<button>Vertical</button>"
        async def modo(_): await self.o._open_chat()
        with patch.object(self.o, "_video_mode", modo):
            r = await self.o.generate_video("smoke", timeout_s=6)
        self.assertEqual((r["status"], r["enviado"], r["chat_url"], r["files"]), ("pending", "sim", CHAT, []))
        self.assertIn("Não gere de novo", r["proximo"]); self.assertEqual(await self.o.page.evaluate("window.sent"), 1)
        self.assertEqual(g.pending()[0]["tipo"], "video")
        r = await self.o.recover_media(CHAT, wait_s=2)
        self.assertEqual((r["status"], r["envios"]), ("pending", 0)); self.assertIsNone(await self.o.page.evaluate("window.sent ?? null"))
        velho = {**g.pending()[0], "at": g.time.time() - 7200}
        g._set_pending(CHAT, velho)
        with self.assertRaisesRegex(d.FlowError, "pode ter se perdido"): await self.o.recover_media(CHAT, wait_s=2)

    async def test_video_failure_leaves_what_was_chosen_and_the_error_number(self):
        """The next failure has to tell more than Gemini's sentence: the buttons before the send, the call's status, the error number and a picture."""
        corpo = ")]}'\\n\\n" + json.dumps(json.dumps([["wrb.fr", None, None, None, None, [13, None, [["type.googleapis.com/assistant.boq.bard.application.BardErrorInfo", [1099]]]]]]))[1:-1]
        self.html = ("<input-area-v2>" + page_html("", answer=False).replace("A sua imagem está pronta. Editar", "I encountered an error doing what you asked. Could you try again?")
                     .replace("o.innerHTML='", "o.innerHTML+='").replace("window.sent=++sent;", "window.sent=++sent;fetch('/_/StreamGenerate?x=1',{method:'POST',body:'segredo'});")
                     + "<button aria-label='Vídeo' aria-pressed=true>v</button><button>Vertical</button><button>Rápido</button></input-area-v2>")
        async def rota(r): await r.fulfill(body=json.loads('"' + corpo + '"'), content_type="application/json")
        await self.ctx.route("**/StreamGenerate*", rota)
        async def modo(_): await self.o._open_chat()
        with patch.object(self.o, "_video_mode", modo), self.assertRaisesRegex(d.FlowError, "antes de chamar o gerador"):
            await self.o.generate_video("smoke", timeout_s=6, segundos=5)
        self.assertEqual((g.falha_recente(), self.o.diagnostico["gerador_chamado"]), (0, False))
        self.o.enviado = False
        with self.assertRaisesRegex(d.FlowError, "falhou no Google há 0 min. Nada enviado"): await self.o.generate_video("smoke", timeout_s=3)
        self.assertFalse(self.o.enviado); self.assertEqual(await self.o.page.evaluate("window.sent"), 2)  # the request and one "try again"
        v = self.o.diagnostico
        self.assertEqual((v["envio"], v["codigos_de_erro"], v["segundos_no_texto"]), (["StreamGenerate 200"] * 2, [1099], 5))
        self.assertIn("pressed=true", v["na_caixa_antes_do_envio"][0]); self.assertIn("Rápido", " ".join(v["na_caixa_antes_do_envio"]))
        self.assertTrue(Path(v["foto_no_pc"]).is_relative_to(d.HOME) and Path(v["foto_no_pc"]).stat().st_size)
        self.assertNotIn("segredo", json.dumps(v)); self.assertEqual(server._item(self.o)["diagnostico"], v)

    async def test_asks_again_once_only_for_a_failure_without_a_reason(self):
        """What the person found on 30/12/2026: "tente novamente" in the same chat makes Gemini start the video."""
        ERRO, NAO = "I encountered an error doing what you asked. Could you try again?", "Can't generate your video. Try another prompt."
        PRONTO, ANDANDO = '<video src="data:video/mp4;base64,AAAA"></video>', "Estou a gerar o seu vídeo. Isto pode demorar alguns minutos"
        REGRA = ("You've reached your video limit. Try again tomorrow, can't generate your video.", "Can't generate your video because it violates our policies. Try another prompt.")
        casos = [([PRONTO], ["pronto", 1]), ([ERRO, PRONTO], ["pronto", 2]), ([NAO, PRONTO], ["pronto", 2]), ([ERRO, ERRO, PRONTO], ["Falha passageira.*Já pedi uma vez", 2]),
                 ([NAO, NAO, PRONTO], ["não gerou.*Já pedi uma vez", 2]), ([ERRO, ANDANDO], ["pending", 2]), ([ANDANDO], ["pending", 1])] + [([r, PRONTO], ["não gerou", 1]) for r in REGRA]
        async def modo(_): await self.o._open_chat()
        self.o._save_media = AsyncMock(return_value={"files": ["v.mp4"]})
        for respostas, (espera, envios) in casos:
            self.html = """<rich-textarea><div contenteditable=true style="min-height:30px"></div></rich-textarea><button>Vertical</button><div id=o></div><script>
              const r=%s; window.textos=[]; document.querySelector('[contenteditable]').addEventListener('keydown',e=>{if(e.key!='Enter')return;e.preventDefault();
              const i=textos.push(e.target.innerText)-1;e.target.textContent='';history.pushState(0,'','/app/abc123def456');
              setTimeout(()=>o.insertAdjacentHTML('beforeend','<model-response>'+r[i]+'</model-response>'),200)})</script>""" % json.dumps(respostas)
            g._marcar_falha(0); g._set_pending(CHAT, None); self.o._tracked = None
            with self.subTest(respostas), patch.object(self.o, "_video_mode", modo), patch("vids_som.duracao", return_value=5.0):
                try:
                    r = await self.o.generate_video("smoke", timeout_s=5)
                    fim = r.get("status") or "pronto"; self.assertEqual(r["insistiu"], envios - 1)
                except d.FlowError as e:
                    fim = str(e)
                self.assertRegex(fim, espera)
                textos = await self.o.page.evaluate("textos")
                self.assertEqual((len(textos), textos[1:]), (envios, ["tente novamente"] * (envios - 1)))
                if fim == "pending": self.assertEqual(g.pending()[0]["antes"], envios - 1)  # the old error is not taken for the new answer

    async def test_video_mode_that_switched_off_sends_nothing(self):
        self.html = page_html("", answer=False)
        async def modo(_): await self.o._open_chat()
        with patch.object(self.o, "_video_mode", modo), self.assertRaisesRegex(d.FlowError, "na hora do envio.*Nada enviado"):
            await self.o.generate_video("smoke", timeout_s=3)
        self.assertEqual((await self.o.page.evaluate("window.sent ?? 0"), self.o.enviado), (0, False))

    async def test_reads_the_modes_without_choosing(self):
        import gemini_diagnostico as gd
        self.html = """<button aria-label="Abrir seletor de modos, atualmente, Helium" onclick="m.hidden=0">Helium</button><div id=m hidden>
          <button role=menuitemradio onclick="window.trocou=1">Helium Rápido</button><button role=menuitemradio onclick="window.trocou=1">Pro Raciocínio</button></div>"""
        await self.o.page.goto("https://gemini.google.com/app")
        self.assertEqual(await gd.modos(self.o.page), {"atual": "Helium", "ofertas": ["Helium Rápido", "Pro Raciocínio"]})
        self.assertIsNone(await self.o.page.evaluate("window.trocou ?? null"))

    async def test_reads_a_conversation_without_private_text(self):
        import gemini_diagnostico as gd
        dentro = json.dumps(["c_abc123def456", ["fbb127bbb056c959", 7, "video_mode", "x" * 80, "a@b.com", "https://a.b/c", "Receita da vovó", "image/jpeg", "gemini-helium"]])
        corpo = ")]}'\n\n12\n" + json.dumps([["wrb.fr", "hNvQHb", dentro]])
        r = gd.conversa([("hNvQHb", corpo), ("MaZiqc", corpo.replace("video_mode", "titulo_alheio"))], "abc123def456")
        self.assertEqual((r["modelo"], r["anexos"], r["gerador_chamado"]), (["gemini-helium"], 1, False)); txt = " ".join(r["dados"])
        self.assertNotIn("Receita", txt); self.assertNotIn("titulo_alheio", txt)
        self.assertTrue(gd.gerador_chamado([("StreamGenerate", '["video_generation"]')])); self.assertIsNone(gd.gerador_chamado([("MaZiqc", "video_generation")]))
        self.assertIn("não gerou", g._frase_da_falha("Can't generate your video. Try another prompt.", False))
        self.assertIn("não gerou", g._frase_da_falha("I encountered an error doing what you asked", True))
        self.assertIn("=7", txt); self.assertIn("=video_mode", txt)
        for proibido in ("x" * 30, "a@b", "https", "fbb127"): self.assertNotIn(proibido, txt)
        lido = await self.o.ler_conversa(CHAT)
        self.assertEqual((lido["envios"], lido["tem_video"], await self.o.page.evaluate("window.sent ?? 0")), (0, False, 0))

    async def test_late_refusal_is_told_and_leaves_the_queue(self):
        for frase in ("Can't generate your video. Try another prompt", "Can’t generate your video. Try another prompt", "Não foi possível gerar o seu vídeo. Tente outro comando.",
                      "O Gemini disse I seem to be encountering an error. Can I try something else for you?"):
            self.html = page_html("", answer=False).replace("A sua imagem está pronta. Editar", frase.replace("'", "\\'"))
            g._set_pending(CHAT, {"chat_url": CHAT, "tipo": "video", "pedido": "x", "projeto": "p", "at": int(g.time.time())})
            with self.subTest(frase), self.assertRaisesRegex(d.FlowError, "Falha passageira" if "encountering" in frase else "não gerou o vídeo"): await self.o.recover_media(CHAT, wait_s=1)
            self.assertEqual(g.pending(), [])
        r = server.erros.explicar("O Gemini não gerou o vídeo: x", recuperando="sim")
        self.assertEqual(r["enviado"], "sim"); self.assertNotIn("repita só o download", r["o_que_fazer"])
        for frase in ("Creating your video. You can't close this yet, it takes a while", "Vídeos Helium Vertical Formato"):
            self.assertFalse(g._video_refused(frase))

    async def test_three_images_in_one_request(self):
        imgs = "".join(f'<img src="https://lh3.googleusercontent.com/gg/tok{i}=s512">' for i in range(3))
        self.html = page_html(imgs, answer=False)
        r = await self.o.generate_image("pizza", timeout_s=20, quantidade=3, transparente=True)
        self.assertEqual(len(set(r["files"])), 3)
        self.assertFalse(r["transparencia_real"])
        self.assertEqual(await self.o.page.evaluate("window.sent"), 1)

    async def test_december_layout_blob_and_menu(self):
        """Layout seen live on 23/12/2026: unreadable blob:, and Transferir inside each picture's own menu."""
        one = "<single-image><img id=i%d><button aria-label='Mais opções' onclick='openMenu(%d)'>x</button></single-image>"
        self.html = page_html("".join(one % (i, i) for i in range(2)) + "<button aria-label='Mostrar mais opções'>y</button>", answer=False).replace(
            "</script>", """
            const urls=[]; const old=show; show=()=>{}; const pics=%s;
            const draw=()=>{old(); pics.forEach((b,i)=>{const bin=Uint8Array.from(atob(b),c=>c.charCodeAt(0));
              const u=URL.createObjectURL(new Blob([bin],{type:'image/png'})); document.getElementById('i'+i).onload=()=>URL.revokeObjectURL(u);
              document.getElementById('i'+i).src=u;})};
            window.openMenu=i=>{const m=document.createElement('div');m.id='m';m.innerHTML="<a id=dl download='x.png'></a><button role=menuitem>Transferir</button>";
              document.body.append(m);dl.href='data:image/png;base64,'+pics[i];m.lastChild.onclick=()=>{dl.click();m.remove()}};
            box.addEventListener('keydown',e=>{if(e.key=='Enter')setTimeout(draw,400)});</script>""" % json.dumps(
                [__import__("base64").b64encode(png(900 + i, 600)).decode() for i in range(2)])).replace("const show=", "let show=")
        with patch.object(self.o, "_picture", side_effect=AssertionError("the two came together")):
            r = await self.o.generate_image("pizza", timeout_s=30, quantidade=2)
        self.assertEqual(r["baixado_por"], "menu Mais opções")
        self.assertEqual(sorted(Image.open(f).width for f in r["files"]), [900, 901])
        self.assertEqual(await self.o.page.evaluate("window.sent"), 1)

    async def test_text_only_answer(self):
        self.html = page_html("", answer=False)
        with self.assertRaises(d.FlowError) as e:
            await self.o.generate_image("pizza", timeout_s=4)
        self.assertIn("gemini_recuperar", str(e.exception))

    async def test_edit_goes_to_the_same_chat_and_waits_for_the_new_answer(self):
        """The conversation already shows an old picture: only what comes after the send counts."""
        old = "<model-response><img src='https://lh3.googleusercontent.com/gg/velha=s512'></model-response>"
        self.html = page_html("", answer=False).replace("if(location.pathname.length>5)show();", "o.innerHTML=%s;" % json.dumps(old)).replace(
            "o.innerHTML='<model", "o.innerHTML+='<model").replace("(false?", "(true?").replace("gg/tok=", "gg/nova=")
        r = await self.o.generate_image("Edit the last image: blue plate.", timeout_s=20, chat_url=CHAT)
        self.assertEqual((r["chat_url"], len(r["files"])), (CHAT, 1))
        self.assertEqual(await self.o.page.evaluate("[window.sent, document.querySelectorAll('model-response').length].join()"), "1,2")
        self.assertEqual(self.o._antes, 1)

    async def test_edit_without_answer_does_not_return_the_old_file(self):
        old = "<model-response><img src='https://lh3.googleusercontent.com/gg/velha=s512'></model-response>"
        self.html = page_html("", answer=False).replace("if(location.pathname.length>5)show();", "o.innerHTML=%s;" % json.dumps(old)).replace("setTimeout(show,300)", "")
        r = await self.o.generate_video("Extend the last video.", timeout_s=3, chat_url=CHAT)
        self.assertEqual((r["status"], r["files"], g.pending()[0]["antes"]), ("pending", [], 1))
        self.o._tracked = None
        r = await self.o.recover_media(CHAT, wait_s=2)
        self.assertEqual((r["status"], r["envios"]), ("pending", 0))

    async def test_empty_chat_is_not_written_to(self):
        self.html = page_html("", answer=False).replace("if(location.pathname.length>5)show();", "")
        with patch.object(d.asyncio, "sleep", AsyncMock()), self.assertRaisesRegex(d.FlowError, "respostas anteriores"):
            await self.o.generate_image("x", chat_url=CHAT)
        self.assertFalse(self.o.enviado)

    async def test_piece_goes_on_in_its_own_chat(self):
        """Organization on: a new request is written in the piece's conversation. A busy or lost conversation means a new one."""
        import mapa
        abertos = []
        async def abrir(url=""):
            abertos.append(url)
            if url and self.perdida: raise d.FlowError("A conversa do Gemini não abriu com as respostas anteriores. Nada enviado.")
        self.perdida = False
        with patch.object(self.o, "_open_chat", abrir), patch.object(mapa, "continuar", return_value=CHAT):
            self.assertEqual(await self.o._abrir_da_peca(), CHAT)
            self.perdida = True
            self.assertEqual(await self.o._abrir_da_peca(), "")
            g._set_pending(CHAT, {"chat_url": CHAT, "at": int(g.time.time())})
            self.assertEqual(await self.o._abrir_da_peca(), "")
        self.assertEqual(abertos, [CHAT, CHAT, "", ""])

    async def test_video_button_missing_in_the_old_chat_goes_to_a_new_one(self):
        """30/12/2026: organization on, the piece's conversation had no such button and the click waited 30 s. Nothing had been sent."""
        import mapa
        velha = "<model-response>Criar vídeo</model-response>"  # an old answer with the same words, and no menu
        caixa = "<rich-textarea><div contenteditable=true style='min-height:30px'></div></rich-textarea>"
        menu = ("<button onclick='m.hidden=0'>Carregamento e ferramentas</button><div id=m role=menu hidden><div onclick='f.hidden=0;m.hidden=1;window.ligou=1'>Criar vídeo</div></div>"
                "<button id=f hidden onclick='v.hidden=0'>Horizontal</button><div id=v hidden onclick=\"f.innerText='Vertical';v.hidden=1\">Vertical (9:16)</div>")
        ligado = "<button>Vertical</button>"
        def tela(conversa, nova):
            return caixa + "<div id=t></div><script>const a=%s,b=%s;t.innerHTML=location.pathname.length>5?a:b</script>" % (json.dumps(conversa), json.dumps(nova))
        for nome, conversa, nova, onde in (("sem botão", velha, menu, "nova"), ("com menu", velha + menu, "", "velha"), ("já ligado", velha + ligado, "", "velha")):
            self.html = tela(conversa, nova)
            with self.subTest(nome), patch.object(g, "CLIQUE_MS", 700), patch.object(mapa, "continuar", return_value=CHAT):
                await self.o._video_mode("9:16")
                self.assertTrue(await self.o._formato_ligado("9:16")); self.assertEqual(self.o.page.url == CHAT, onde == "velha")
        self.html = tela(velha, velha)
        with patch.object(g, "CLIQUE_MS", 500), patch.object(mapa, "continuar", return_value=CHAT), self.assertRaisesRegex(d.FlowError, "botão de ferramentas. Nada enviado"):
            await self.o.generate_video("smoke", timeout_s=3)
        self.assertFalse(self.o.enviado)

    async def test_notebook_is_picked_or_made_never_guessed(self):
        import organizar_tela as t
        base = """<div><a href="/app/abc123def456">x</a><button aria-label="Mais opções" onclick="m.hidden=0">.</button></div>
          <div id=m hidden><button role=menuitem onclick="m.hidden=1;c.hidden=0">Adicionar ao notebook</button><button role=menuitem onclick="window.ruim=1">Eliminar</button></div>
          <div id=c hidden role=dialog>%s<button onclick="novo.hidden=0;this.hidden=1">Novo notebook</button><span id=novo hidden><input><button onclick="window.fez=novo.querySelector('input').value;c.remove()">Criar</button></span></div>"""
        for opcoes, esperado in (("", "Loja"), ("<button onclick=\"window.fez='achou';c.remove()\">Loja</button>", "achou"), ("<b>Loja</b><b>Loja</b>", None)):
            self.html = base % opcoes
            await self.o.page.goto("https://gemini.google.com/app")
            with self.subTest(opcoes):
                self.assertEqual(not await t.caderno(self.o.page, CHAT, "Loja"), esperado is not None)
                self.assertEqual(await self.o.page.evaluate("[window.fez??null, window.ruim??null]"), [esperado, None])

    async def test_notebook_is_made_from_the_side_list_when_the_window_only_lists(self):
        """Seen on 30/12/2026: the window "Mova o chat" has no button to create."""
        import organizar_tela as t
        tela = """<div><a href="/app/abc123def456">x</a><button aria-label="Mais opções" onclick="m.hidden=0">.</button></div>%s
          <div id=m hidden><button role=menuitem onclick="m.hidden=1;c.hidden=0;c.innerHTML=(localStorage.n?'<b onclick=\\'localStorage.pos=1;c.remove()\\'>'+localStorage.n+'</b>':'nada')">Adicionar ao notebook</button></div>
          <div id=c hidden role=dialog></div><div id=d hidden role=dialog><input><button onclick="localStorage.n=d.querySelector('input').value;d.remove()">Criar</button></div>"""
        for botao, fez in (("<button onclick='d.hidden=0'>Novo notebook</button>", ["Loja", "1"]), ("", [None, None])):
            self.html = tela % botao
            await self.o.page.goto(CHAT); await self.o.page.evaluate("localStorage.clear()")
            with self.subTest(botao):
                r = await t.caderno(self.o.page, CHAT, "Loja")
                self.assertEqual(await self.o.page.evaluate("[localStorage.n??null, localStorage.pos??null]"), fez)
                self.assertEqual(r, "") if fez[0] else self.assertIn("Crie um com esse nome", r)

    async def test_ten_seconds_unless_the_person_chose(self):
        """Asked by the person: the most the plan gives costs the same. A chosen length is asked for, and a different one is told."""
        self.html = """<rich-textarea><div contenteditable=true style="min-height:30px"></div></rich-textarea><button>Vertical</button><div id=o></div><script>
          document.querySelector('[contenteditable]').addEventListener('keydown',e=>{if(e.key!='Enter')return;e.preventDefault();window.texto=e.target.innerText;history.pushState(0,'','/app/abc123def456');
          setTimeout(()=>o.innerHTML='<model-response>ok<video src="data:video/mp4;base64,AAAA"></video></model-response>',200)})</script>"""
        async def modo(_): await self.o._open_chat()
        self.o._save_media = AsyncMock(side_effect=lambda *_: {"files": ["v.mp4"]})
        for pedida, no_texto, avisa in ((None, "10-second", False), (5, "5-second", True), (10, "10-second", False)):
            g._set_pending(CHAT, None); self.o._tracked = None
            with self.subTest(pedida), patch.object(self.o, "_video_mode", modo), patch("vids_som.duracao", return_value=10.0):
                r = await self.o.generate_video("smoke", timeout_s=5, segundos=pedida)
                self.assertIn(no_texto, await self.o.page.evaluate("texto")); self.assertEqual("aviso_duracao" in r, avisa)

    async def test_upload_waits_for_every_call(self):
        """A file goes up in a start call and a data call: the first one ending is not the end."""
        html = """<button aria-label="Enviar e ferramentas">+</button><button onclick="f.click()">Enviar ficheiros</button><input id=f type=file hidden><script>
          f.onchange=async()=>{await fetch('/upload/a',{method:'POST',body:'1'});await new Promise(r=>setTimeout(r,600));await fetch('/upload/b',{method:'POST',body:'2'});window.fim=1}</script>"""
        self.html = html
        await self.o.page.goto("https://gemini.google.com/app")
        foto = Path(self.enterContext(tempfile.TemporaryDirectory())) / "a.png"; foto.write_bytes(png())
        rx = __import__("re").compile("ferramentas")
        with patch.object(g, "RX_TOOLS", rx), patch.object(g, "RX_UPLOAD_FILES", __import__("re").compile("Enviar ficheiros")):
            await self.o._upload([str(foto)])
        self.assertEqual(await self.o.page.evaluate("window.fim"), 1)

    async def test_foreign_link_refused(self):
        for u in ("https://evil.com/app/abc123def", "https://gemini.google.com/usage", ""):
            with self.assertRaises(d.FlowError): await self.o.recover_media(u)

class Pedido(unittest.IsolatedAsyncioTestCase):
    def test_video_request(self):
        import prompt_refiner
        spec = dict(purpose="p", setting="s", start="a", motion="smoke rises", physics="x", camera_move="static camera", lighting="l", pace="p", end="e", sound="s")
        t = g.video_request(prompt_refiner.build(spec, "video"), "9:16", 5)
        self.assertTrue(t.startswith("Create a 5-second vertical 9:16 video. ")); self.assertNotIn("stickers", t); self.assertIn("morphing, flicker", t)
    def test_references(self):
        g.conferir_referencias(["a.mp4"] + ["b.png"] * 5)
        for bad in (["a.mp4", "b.mov"], ["b.png"] * 6):
            with self.assertRaises(d.FlowError): g.conferir_referencias(bad)
    async def test_continuar(self):
        with patch.object(server, "_run", side_effect=AssertionError):
            for k in ({"acao": "x"}, {"pedido": "azul"}, {"segundos": 11}):
                self.assertIn("error", json.loads((await server.gemini_continuar(**{"chat_url": CHAT, "pedido": "add a red hat", "executar": True, **k}))[0]))
            r = json.loads((await server.gemini_continuar(CHAT, "the dog walks away", "prolongar_video", 4))[0])
        self.assertIn("by 4 more seconds", r["comando_final"]); self.assertEqual(r["envios"], 0)

class NoProject(unittest.IsolatedAsyncioTestCase):
    async def test_blocked_before_window_and_browser(self):
        boom = AssertionError("nothing may open")
        with patch.dict(pastas._current, name=None), patch.dict(os.environ, {"GOOGLE_FLOW_MCP_PROJECT": ""}), \
                patch.object(consent.subprocess, "run", side_effect=boom), patch.object(d.Flow, "__aenter__", side_effect=boom):
            for cls, method in ((server.Gemini, "generate_image"), (server.Flow, "frames_video"), (server.Muse, "generate_video")):
                r = await server._run(cls, method, "x", budget={"id": "t", "limit": 1} if cls is server.Flow else None)
                self.assertIn("Projeto não definido", r["error"])
            for pool in ("API gemini_tts", "Labs stitch", "Vids video", "Studio x"):
                with self.assertRaisesRegex(ValueError, "Projeto não definido"): await consent.ask(pool, {})
            self.assertTrue((await server._run(server.Gemini, "generate_image", "x", dry_run=True))["dry_run"])

class Local(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(consent, "DB", Path(self.enterContext(tempfile.TemporaryDirectory())) / "c.db"))
    def ask(self, **k):
        with patch.object(consent.subprocess, "run", **k), self.assertRaises(ValueError) as e:
            consent.authorize("Gemini generate_image", {"pedido": "x"}, project="t")
        return str(e.exception)
    def test_reasons(self):
        done = lambda out, rc=0: subprocess.CompletedProcess([], rc, out, "")
        self.assertIn("prazo de 10 minutos", self.ask(return_value=done('{"status": "expirou"}')))
        self.assertIn("prazo de 10 minutos", self.ask(side_effect=subprocess.TimeoutExpired("x", 1)))
        self.assertIn("fechada sem aprovar", self.ask(return_value=done("")))
        self.assertIn("falhou ao abrir", self.ask(side_effect=subprocess.CalledProcessError(1, "x")))
        self.assertIn("Sem confirmação", self.ask(return_value=done("lixo")))
    def test_window(self):
        import control_ui as ui
        from PySide6.QtCore import Qt
        app = ui.QApplication.instance() or ui.QApplication([])
        rows = consent.listing(consent.scopes("Gemini generate_image", "t", 1, 0, None))
        w = ui.Console(dict(date=consent.day(), rows=rows, details={"pedido": "x"}, project="t", pool="Gemini generate_image", quantity=1, batch=None))
        self.assertTrue(w.windowFlags() & Qt.WindowStaysOnTopHint)
        w.show(); w.deadline = ui.time.monotonic() + 100
        with patch.object(w, "call_attention") as c:
            w.tick(); w.tick(); self.assertEqual(c.call_count, 1)
            w.deadline = ui.time.monotonic() + 20; w.tick(); self.assertEqual(c.call_count, 2)
        w.deadline = 0
        with patch("sys.stdout", new_callable=io.StringIO) as out: w.tick()
        self.assertEqual(json.loads(out.getvalue())["status"], "expirou"); self.assertFalse(w.isVisible())

if __name__ == "__main__": unittest.main()
