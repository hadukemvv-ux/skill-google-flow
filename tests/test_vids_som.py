"""Narração, música e imagem do Vids e download do Flow Music, em páginas locais. Nada de Google, nada de cota.
Os nomes da narração foram lidos na tela real. Os de música, imagem e Flow Music vêm da ajuda oficial: passar aqui não prova a tela real."""
import base64, io, math, shutil, struct, subprocess, sys, tempfile, unittest, wave
from contextlib import asynccontextmanager
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
import celular, erros, flow_driver as d, labs_driver as labs, labs_quota, menu, pastas, server, vids_driver, vids_som as vs
from flow_driver import FlowError
from playwright.async_api import async_playwright

T = 1_798_400_000  # 27/12/2026


def tom(segundos=1.0):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000)
        w.writeframes(b"".join(struct.pack("<h", int(12000 * math.sin(i / 3))) for i in range(int(8000 * segundos))))
    return b.getvalue()


SOM = "data:audio/wav;base64," + base64.b64encode(tom()).decode()
NARRACAO = """<div id=timeline-container><button>Cena 1 de 1</button></div><div role=complementary><button id=v>Alterar voz</button><span id=qual>Kore</span>
<div role=form aria-label=Scripts contenteditable style="min-height:30px">Introduza o guião</div><button id=g disabled>Inserir narração</button><p id=aviso></p></div>
<div id=menu hidden><div role=menuitemradio aria-label="Mata: brasileira"><span>Mata</span></div><button id=s>Selecionar</button></div><script>{
window.envios=0;const $=q=>document.querySelector(q);let nova='';$('#v').onclick=()=>$('#menu').hidden=false;
$('[role=menuitemradio]').onclick=()=>nova='Mata';$('#s').onclick=()=>{$('#qual').textContent=nova;$('#menu').hidden=true};
$('[role=form]').oninput=()=>$('#g').disabled=false;$('#g').onclick=()=>{envios++;setTimeout(()=>{__R__},300)}}</script>"""
NARRADA = "fetch('https://som.test/a').then(r=>r.blob());$('#timeline-container').innerHTML+='<button>Faixa de narração</button>';$('#g').textContent='Atualizar narração'"
PAINEL = """<div role=complementary><div role=textbox contenteditable style="min-height:20px"></div><button id=o>__ATUAL__</button><button id=g disabled>Gerar</button>
<p>__SALDO__</p><div id=saida></div></div><div role=menu id=m hidden>__OPCOES__</div><script>{window.envios=0;window.preso=0;const $=q=>document.querySelector(q);
$('#o').onclick=()=>$('#m').hidden=false;document.querySelectorAll('[role=menuitemradio]').forEach(e=>e.onclick=()=>{$('#o').textContent=e.textContent;$('#m').hidden=true});
$('[role=textbox]').oninput=()=>$('#g').disabled=false;$('#g').onclick=()=>{envios++;setTimeout(()=>{__R__},300)}}</script>"""
OPCOES = {"musica": "<div role=menuitemradio>Completa</div><div role=menuitemradio>30 s</div>", "imagem": "<div role=menuitemradio>Quadrado</div><div role=menuitemradio>Horizontal</div>"}


class Edge(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.pw = await async_playwright().start(); self.addAsyncCleanup(self.pw.stop)
        try:
            b = await self.pw.chromium.launch(channel="msedge", headless=True)
        except Exception as e:
            if "not found" in str(e): self.skipTest("Edge não instalado")
            raise
        self.addAsyncCleanup(b.close); self.ctx = await b.new_context(accept_downloads=True); self.page = await self.ctx.new_page()
        async def som(r): await r.fulfill(body=tom(), content_type="audio/wav", headers={"Access-Control-Allow-Origin": "*"})
        await self.ctx.route("https://som.test/**", som)
        async def painel(p, _): return p.get_by_role("complementary")
        self.enterContext(patch.object(vids_driver, "panel", painel)); self.enterContext(patch.object(vids_driver, "saved", AsyncMock()))


class Paineis(Edge):
    async def abre(self, tipo, resposta, atual="Completa", saldo=""):
        html = NARRACAO if tipo == "narracao" else PAINEL.replace("__OPCOES__", OPCOES[tipo]).replace("__ATUAL__", atual).replace("__SALDO__", saldo)
        await self.page.set_content(html.replace("__R__", resposta))
        return vs.Som(self.page, tipo)

    async def test_narration_from_text_to_sound(self):
        s = await self.abre("narracao", NARRADA)
        await s.preparar("Hoje tem picanha.", "Mata")
        self.assertEqual((await self.page.evaluate("envios"), s.enviado), (0, False))
        await s.gerar("Hoje tem picanha.", 20)
        self.assertEqual(vs.tipo_de_audio(await s.audio()), "wav"); self.assertEqual(await self.page.evaluate("envios"), 1)

    async def test_unknown_voice_sends_nothing(self):
        s = await self.abre("narracao", NARRADA)
        self.page.set_default_timeout(800)
        with self.assertRaisesRegex(FlowError, "voz Fulana .*Nada enviado"): await s.preparar("Oi.", "Fulana")
        self.assertEqual(await self.page.evaluate("envios"), 0)

    async def test_music_picks_the_clip_reads_the_balance_and_downloads(self):
        s = await self.abre("musica", f"$('#saida').innerHTML='<audio src=\"{SOM}\"></audio><button onclick=\"preso++\">Inserir</button>'", saldo="47 músicas restantes")
        r = await s.preparar("samba leve com violão", "30s")
        self.assertEqual((r["restam_no_mes"], await self.page.locator("#o").inner_text()), (47, "30 s"))
        await s.gerar("samba leve com violão", 20)
        self.assertEqual(await s.audio(), tom()); self.assertTrue(await s.guardar_no_documento())
        self.assertEqual(await self.page.evaluate("[envios, preso]"), [1, 1])

    async def test_no_balance_on_the_screen_is_said_and_zero_stops(self):
        s = await self.abre("musica", "")
        self.assertIn("não sei", (await s.preparar("samba", "completa"))["restam_no_mes"])
        s = await self.abre("musica", "", saldo="0 músicas restantes")
        with self.assertRaisesRegex(FlowError, "Sem margem.*Nada enviado"): await s.preparar("samba", "completa")

    async def test_paid_screen_stops_before_the_click(self):
        s = await self.abre("musica", "")
        await s.preparar("samba", "completa")
        await self.page.evaluate("document.body.insertAdjacentHTML('beforeend','<div role=dialog>Comprar créditos de IA</div>')")
        with self.assertRaisesRegex(FlowError, "Nada enviado"): await s.gerar("samba", 5)
        self.assertEqual((s.enviado, await self.page.evaluate("envios")), (False, 0))

    async def test_refusal_after_the_click(self):
        s = await self.abre("musica", "$('#saida').textContent='Não foi possível gerar a música.'")
        await s.preparar("samba", "completa")
        with self.assertRaisesRegex(FlowError, "não gerou"): await s.gerar("samba", 20)
        self.assertTrue(s.enviado)

    async def test_image_goes_into_the_document(self):
        foto = "<svg xmlns=%22http://www.w3.org/2000/svg%22 width=%22300%22 height=%22300%22/>"
        s = await self.abre("imagem", f"$('#saida').innerHTML=`<img src='data:image/svg+xml,{foto}'><button onclick='preso++'>Inserir</button>`", atual="Quadrado")
        await s.preparar("uma praia", "16:9"); await s.gerar("uma praia", 20)
        self.assertTrue(await s.guardar_no_documento()); self.assertEqual(await self.page.evaluate("[envios, preso]"), [1, 1])


BIB = """<div id=l></div><div role=menu id=m hidden><div role=menuitem id=b>Download</div></div><div role=menu id=f hidden><div role=menuitem>MP3</div><div role=menuitem>WAV</div></div><script>{
const faixas=__F__;let qual='';l.innerHTML=faixas.map(t=>`<div role=button tabindex=0><button aria-label="Select song">x</button><p>${t}</p><button aria-label="More" data-t="${t}">…</button></div>`).join('');
document.querySelectorAll('[data-t]').forEach(e=>e.onclick=()=>{qual=e.dataset.t;m.hidden=false});b.onclick=()=>f.hidden=false;
f.querySelectorAll('div').forEach(e=>e.onclick=()=>{m.hidden=f.hidden=true;window.pedido=[qual,e.textContent];const a=document.createElement('a');a.href='__SOM__';a.download='x.wav';a.click()})}</script>"""


class FlowMusic(Edge):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        casa = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.multiple(d, HOME=casa, STATE=casa / "state.json"))
        self.enterContext(patch.object(pastas, "SPLIT", False)); self.enterContext(patch.object(pastas, "BASE", casa / "out"))
        self.enterContext(patch.dict(pastas._current, name="teste"))
        self.faixas = ["Samba 2:10", "Forró 0:31"]
        async def rota(r): await r.fulfill(body=BIB.replace("__F__", __import__("json").dumps(self.faixas)).replace("__SOM__", SOM), content_type="text/html; charset=utf-8")
        await self.ctx.route("https://www.flowmusic.app/**", rota)
        await self.page.goto(labs.BIBLIOTECA)
        @asynccontextmanager
        async def sessao(*_): yield self.page, self.page
        self.enterContext(patch.object(labs, "session", sessao))

    async def test_downloads_the_chosen_song_without_sending(self):
        r = await labs.flow_music_baixar("forró")
        self.assertEqual((r["envios"], await self.page.evaluate("pedido")), (0, ["Forró 0:31", "MP3"]))
        self.assertEqual(Path(r["files"][0]).read_bytes(), tom()); self.assertEqual(Path(r["files"][0]).suffix, ".wav")  # by content

    async def test_names_what_the_screen_offers(self):
        with self.assertRaisesRegex(ValueError, "formato m4a. Opções na tela: .*MP3"): await labs.flow_music_baixar("samba", "m4a")
        with self.assertRaisesRegex(ValueError, "0 na lista"): await labs.flow_music_baixar("rock")

    async def test_only_new_and_finished_songs_are_downloaded(self):
        antes = [labs._chave(t) for t in await (await labs._faixas(self.page, self.page)).all_inner_texts()]
        self.faixas = ["Baião A 2:00", "Baião B 2:05", "Baião C", "Samba 2:10", "Forró 0:31"]
        prontas, falhas = await labs._baixar_novas(self.page, self.page, antes, "mp3", 60)
        self.assertEqual((len(prontas), falhas), (2, [])); self.assertTrue(all("Baião" in x["titulo"] for x in prontas))


class SemNavegador(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.casa = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.multiple(d, HOME=self.casa, STATE=self.casa / "state.json"))
        self.enterContext(patch.object(pastas, "SPLIT", False)); self.enterContext(patch.object(pastas, "BASE", self.casa / "out"))
        self.enterContext(patch.dict(pastas._current, name="teste"))
        self.tools = {}
        vs.register(type("R", (), {"tool": lambda s: lambda f: self.tools.setdefault(f.__name__, f)})())

    def mundo(self, **som):
        """The whole call with the page replaced: only the decisions after the screen are real."""
        flow = MagicMock(); flow.return_value.__aenter__ = AsyncMock(return_value=MagicMock(page=MagicMock(url="U"))); flow.return_value.__aexit__ = AsyncMock(return_value=False)
        padrao = dict(preparar=AsyncMock(return_value={}), audio=AsyncMock(return_value=None), guardar_no_documento=AsyncMock(return_value=True))
        async def gerar(s, *_): s.enviado = True
        self.enterContext(patch.object(vs, "Flow", flow)); self.enterContext(patch.multiple(vs.Som, **{**padrao, "gerar": gerar, **som}))
        clicavel = MagicMock(); clicavel.click = AsyncMock(); flow.return_value.__aenter__.return_value.page.get_by_text.return_value = clicavel
        for nome, novo in dict(open_doc=AsyncMock(), step=AsyncMock(), role=lambda *a: clicavel, target=lambda u: "LINK").items():
            self.enterContext(patch.object(vids_driver, nome, novo))
        self.ask = self.enterContext(patch("consent.ask", new_callable=AsyncMock))

    async def test_plan_opens_nothing(self):
        with patch.object(vs, "Flow") as f:
            r = await self.tools["vids_gerar_narracao"]("Oi, tudo bem?")
            self.assertEqual((r["dry_run"], r["voz"], r["envios"]), (True, "Mata", 0)); f.assert_not_called()

    async def test_bad_input(self):
        for nome, args in (("vids_gerar_narracao", ("",)), ("vids_gerar_narracao", ("a" * 2501,)), ("vids_gerar_narracao", ("oi 🔥",)),
                           ("vids_gerar_musica", ("samba", "45s")), ("vids_gerar_imagem", ("praia", "4:3"))):
            r = await self.tools[nome](*args, executar=True)
            self.assertEqual(r["enviado"], erros.NAO, r)

    async def test_saves_the_sound(self):
        self.mundo(audio=AsyncMock(return_value=tom()))
        r = await self.tools["vids_gerar_narracao"]("Oi, tudo bem?", executar=True)
        self.assertEqual(Path(r["files"][0]).read_bytes(), tom()); self.assertEqual(Path(r["files"][0]).parent.name, "audio")
        self.assertEqual(self.ask.await_args[0][0], "Vids generate_narracao"); self.assertIn("Vids generate_narracao", celular.INCLUSOS)

    @unittest.skipUnless(shutil.which("ffmpeg"), "sem ffmpeg")
    async def test_new_document_falls_back_to_the_export(self):
        video = self.casa / "v.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=64x64:d=2", "-f", "lavfi", "-i", "sine=d=2", "-c:v", "mpeg4", "-c:a", "aac", str(video)], check=True)
        self.mundo()
        with patch.object(vids_driver, "exportar", AsyncMock(return_value=video)):
            r = await self.tools["vids_gerar_musica"]("samba", executar=True)
        self.assertEqual(Path(r["files"][0]).suffix, ".m4a"); self.assertEqual(vs.tipo_de_audio(Path(r["files"][0]).read_bytes()), "m4a")
        self.assertIn("cortado", r["aviso"]); self.assertFalse(video.exists())

    async def test_existing_document_is_never_exported_as_if_it_were_the_sound(self):
        self.mundo()
        with patch.object(vids_driver, "exportar", AsyncMock()) as exp:
            r = await self.tools["vids_gerar_narracao"]("Oi.", documento="x", executar=True)
            exp.assert_not_awaited()
        self.assertEqual((r["enviado"], r["documento"]), (erros.SIM, "LINK")); self.assertIn("Não gere de novo", r["o_que_fazer"])

    async def test_image_has_no_file_and_says_why(self):
        self.mundo()
        r = await self.tools["vids_gerar_imagem"]("uma praia", executar=True)
        self.assertEqual(r["files"], []); self.assertIn("só permite", r["aviso"])

    async def test_menu(self):
        m = menu.montar_som("narracao", {}, {}, agora=T)
        self.assertEqual(m["sugestao"], "Google Vids"); self.assertIn("esta narração", menu.texto(m))
        m = menu.montar_som("musica", {}, {}, agora=T)
        self.assertEqual(m["sugestao"], "Google Vids"); self.assertEqual(menu.texto(m).count("não sei o saldo"), 2); self.assertIn("não consegui ver", m["motivo"])
        estado = {}
        menu.anotar_som(estado, "musica_30s", 12, True, T)
        t = menu.texto(menu.montar_som("musica", {"flow_music": {"creditos_disponiveis": 9500}}, estado, agora=T), "10:00")
        self.assertIn("11 de 50 clipes de 30 s no mês", t); self.assertIn("9500 créditos", t); self.assertIn("às 10:00", t)
        self.assertIn("20 músicas completas", menu.texto(menu.montar_som("musica", {}, estado, segundos=120, agora=T)))
        with patch.object(labs_quota, "read", AsyncMock(return_value={"flow_music": {"creditos_disponiveis": 100}})):
            self.assertIn("100 créditos", (await server.google_onde_criar("musica"))["texto"])
        self.assertEqual((await server.google_onde_criar("narracao"))["envios"], 0)

    def test_sound_by_content(self):
        self.assertEqual([vs.tipo_de_audio(x) for x in (tom(), b"ID3xxxx", b"\xff\xfb\x90\x00", b"OggSxx", b"<html>erro", b"\xff\xd8\xff\xe0")], ["wav", "mp3", "mp3", "ogg", None, None])


if __name__ == "__main__":
    unittest.main()
