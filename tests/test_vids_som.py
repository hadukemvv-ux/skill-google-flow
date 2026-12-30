"""Narração, música e imagem do Vids e download do Flow Music, em páginas locais. Nada de Google, nada de cota.
Os nomes da narração foram lidos na tela real. Os de música, imagem e Flow Music vêm da ajuda oficial: passar aqui não prova a tela real."""
import base64, io, math, shutil, struct, subprocess, sys, tempfile, unittest, wave
from contextlib import asynccontextmanager
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
import celular, endpoints as ep, erros, flow_driver as d, labs_driver as labs, labs_quota, menu, pastas, server, vids_driver, vids_som as vs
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
NARRACAO = """<div id=timeline-container><button>Cena 1 de 1</button><p id=vazia>Esta cena não tem objetos.</p></div><div role=complementary><h2>Narração de IA</h2>
<div role=form aria-label=Scripts contenteditable style="min-height:30px"></div><button id=v aria-label="Alterar voz">Alterar</button><div id=qual>Mata</div><div>Português (Brasil) · Tom médio</div>
<button id=g disabled>Inserir narração</button><p id=aviso></p></div>
<div role=dialog id=menu hidden><h2>Selecione uma voz</h2><input placeholder="Pesquise por nome, idioma ou região"><div id=vozes></div><button id=s>Selecionar</button></div><script>{
window.envios=0;const $=q=>document.querySelector(q);let nova='';$('#v').onclick=()=>$('#menu').hidden=false;
$('input').oninput=e=>{vozes.innerHTML=['Mata','Matar','Lix'].filter(x=>x.toLowerCase().includes(e.target.value.toLowerCase())).map(x=>`<div class=c><button aria-label="Ouvir ${x}">▷</button><div>${x}</div><div>Português (Brasil)</div></div>`).join('');
document.querySelectorAll('.c').forEach(c=>c.onclick=()=>nova=c.children[1].textContent)};
$('#s').onclick=()=>{if(nova)$('#qual').textContent=nova;$('#menu').hidden=true};document.onkeydown=e=>{if(e.key=='Escape')$('#menu').hidden=true};
$('[role=form]').oninput=()=>$('#g').disabled=false;$('#g').onclick=()=>{envios++;setTimeout(()=>{__R__},300)}}</script>"""
NARRADA = "fetch('https://som.test/a').then(r=>r.blob());$('#vazia').textContent='';$('#timeline-container').insertAdjacentHTML('beforeend','<button>Faixa de narração</button>');$('#g').textContent='Atualizar narração'"
# Music: the box of options covers the button and closes only on the button that opened it.
MUSICA = """<div role=complementary style="position:relative;width:300px;height:500px"><h2>Gere uma música</h2><div role=textbox contenteditable style="min-height:20px"></div>
<button id=o>Completa • Definições vocais</button><button id=g disabled style="position:absolute;top:200px;left:10px;width:200px;height:40px">Gerar</button><p>__SALDO__</p><div id=saida style="position:absolute;top:400px"></div>
<div id=m hidden style="position:absolute;top:150px;left:0;width:280px;height:200px;background:#eee;z-index:9"><div role=radiogroup><button role=radio aria-checked=false>30 seg</button><button role=radio aria-checked=true>Completa</button></div>
Instrumental <button role=switch aria-label=Instrumental aria-checked=false>.</button></div></div><script>{window.envios=0;window.preso=0;const $=q=>document.querySelector(q);
$('#o').onclick=()=>$('#m').hidden=!$('#m').hidden;const rs=document.querySelectorAll('[role=radio]');rs.forEach(e=>e.onclick=()=>{rs.forEach(x=>x.setAttribute('aria-checked',x==e));$('#o').textContent=e.textContent+' • Definições vocais'});
$('[role=switch]').onclick=e=>e.target.setAttribute('aria-checked',e.target.getAttribute('aria-checked')!='true');
$('[role=textbox]').oninput=()=>$('#g').disabled=false;$('#g').onclick=()=>{envios++;setTimeout(()=>{__R__},300)}}</script>"""
# Image: the button wakes up with real keys only, and the panel keeps loading its own example pictures.
IMAGEM = """<div role=complementary><h2>Gerar imagem</h2><div id=ex></div><textarea aria-label="Descreva a sua ideia"></textarea><button id=o aria-label=Formato>__ATUAL__</button><button>Adicionar estilo</button>
<button id=g aria-label=Criar disabled>↑</button><div id=saida></div></div><div role=menu id=m hidden><div role=menuitemradio>1:1</div><div role=menuitemradio>16:9</div></div><script>{window.envios=0;window.preso=0;const $=q=>document.querySelector(q);
$('#o').onclick=()=>$('#m').hidden=!$('#m').hidden;document.querySelectorAll('[role=menuitemradio]').forEach(e=>e.onclick=()=>{$('#o').textContent=e.textContent;$('#m').hidden=true});
$('textarea').onkeyup=()=>$('#g').disabled=!$('textarea').value;$('#g').onclick=()=>{envios++;ex.innerHTML=`<img alt=exemplo src="https://exemplo.test/a.svg">`;setTimeout(()=>{__R__},3000)}}</script>"""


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
        async def exemplo(r): await r.fulfill(body="<svg xmlns='http://www.w3.org/2000/svg' width='300' height='300'/>", content_type="image/svg+xml")
        await self.ctx.route("https://exemplo.test/**", exemplo)
        async def painel(p, _): return p.get_by_role("complementary")
        self.enterContext(patch.object(vids_driver, "panel", painel)); self.enterContext(patch.object(vids_driver, "saved", AsyncMock()))


class Paineis(Edge):
    async def abre(self, tipo, resposta, atual="Completa", saldo=""):
        html = {"narracao": NARRACAO, "musica": MUSICA, "imagem": IMAGEM}[tipo].replace("__ATUAL__", atual).replace("__SALDO__", saldo)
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
        self.assertEqual((r["restam_no_mes"], await self.page.locator("#o").inner_text()), (47, "30 seg • Definições vocais"))
        self.assertTrue(await self.page.locator("#m").is_hidden()); self.assertEqual(r["instrumental"], "desligado")
        await s.gerar("samba leve com violão", 20)
        self.assertEqual(await s.audio(), tom()); self.assertTrue(await s.guardar_no_documento())
        self.assertEqual(await self.page.evaluate("[envios, preso]"), [1, 1])

    async def test_sound_accepted_by_the_document_counts_even_when_the_scene_says_nothing(self):
        for codigo, preso in ((200, True), (500, False)):
            async def rota(r): await r.fulfill(status=codigo, body="ok", headers={"access-control-allow-origin": "*"})
            await self.ctx.route("https://docs.google.com/**", rota)
            s = await self.abre("musica", f"$('#saida').innerHTML='<audio src=\"{SOM}\"></audio><button onclick=\"fetch(`https://docs.google.com/videos/u/0/d/x1/insertmedia`,{{method:`POST`}})\">Inserir</button>'")
            await self.page.evaluate("document.body.insertAdjacentHTML('afterbegin','<div id=timeline-container><button>Cena 1 de 1</button><p>Esta cena não tem objetos.</p></div>')")
            await s.preparar("samba leve", "completa"); await s.gerar("samba leve", 20)
            with patch.object(self.page, "wait_for_timeout", AsyncMock(side_effect=lambda ms: __import__("asyncio").sleep(ms / 5000))):
                self.assertEqual(await s.guardar_no_documento(), preso)
            await self.ctx.unroute("https://docs.google.com/**")

    async def test_no_voice_turns_the_switch_on(self):
        s = await self.abre("musica", "")
        self.assertEqual((await s.preparar("samba leve, sem voz", "completa"))["instrumental"], "ligado")
        self.assertEqual(await self.page.locator("[role=switch]").get_attribute("aria-checked"), "true")

    async def test_a_covered_button_is_never_counted_as_sent(self):
        s = await self.abre("musica", "")
        await s.preparar("samba", "completa")
        await self.page.evaluate("document.body.insertAdjacentHTML('beforeend','<div style=\"position:fixed;inset:0;z-index:99\">x</div>')")
        with self.assertRaisesRegex(FlowError, "Nada enviado"): await s.gerar("samba", 5)
        self.assertEqual((s.enviado, await self.page.evaluate("envios")), (False, 0)); self.assertIn("Gerar", await s.retrato())

    async def test_another_voice_is_searched_and_confirmed(self):
        s = await self.abre("narracao", NARRADA)
        await s.preparar("Oi.", "Lix")
        self.assertEqual(await self.page.locator("#qual").inner_text(), "Lix")

    async def test_lists_the_voices_with_accent_and_pitch(self):
        s = await self.abre("narracao", "")
        await self.page.evaluate("""() => { const v = document.querySelector('#vozes'); v.style = 'height:120px;overflow:auto'; const i = document.querySelector('input'); i.oninput = () => {
          v.innerHTML = [['Beni','Português (europeu) · Tom grave'],['Lix','Português (Brasil) · Tom agudo'],['Riko','Português (Brasil) · Tom grave'],['Belan','Alemão · Tom médio']]
            .filter(x => x[1].includes(i.value)).map(x => `<div style="height:80px"><button>▷</button><div>${x[0]}</div><div>${x[1]}</div></div>`).join('') } }""")
        self.assertEqual(await s.vozes("Português (Brasil)"), [{"voz": "Lix", "idioma": "Português (Brasil)", "tom": "Tom agudo"}, {"voz": "Riko", "idioma": "Português (Brasil)", "tom": "Tom grave"}])
        self.assertEqual((await self.page.evaluate("envios"), await self.page.locator("#qual").inner_text()), (0, "Mata"))

    async def test_the_list_of_tags_does_not_stay_over_the_button(self):
        s = await self.abre("narracao", NARRADA)
        await self.page.evaluate("""() => { document.body.insertAdjacentHTML('beforeend','<div role=listbox id=tags hidden style="position:fixed;inset:0;background:#fff">animado</div>');
          const c = document.querySelector('[role=form]'); c.addEventListener('input', () => { if (c.innerText.includes('[')) tags.hidden = false }); document.addEventListener('keydown', e => { if (e.key == 'Escape') tags.hidden = true }) }""")
        await s.preparar("[animado] Hoje tem picanha.", "Mata")
        self.assertTrue(await self.page.locator("#tags").is_hidden())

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
        s = await self.abre("imagem", f"$('#saida').innerHTML=`<img src='data:image/svg+xml,{foto}'><button onclick='preso++'>Inserir</button>`", atual="1:1")
        await s.preparar("uma praia", "16:9"); await s.gerar("uma praia", 20)
        self.assertTrue(await s.guardar_no_documento()); self.assertEqual(await self.page.evaluate("[envios, preso]"), [1, 1])


BIB = """<script>fetch("/api/songs")</script><div id=l></div><div role=menu id=m hidden><div role=menuitem id=b>Download</div></div><div role=menu id=f hidden><div role=menuitem>MP3</div><div role=menuitem>WAV</div></div><script>{
const faixas=__F__;let qual='';l.innerHTML=faixas.map(t=>`<div role=button tabindex=0><button aria-label="Select song">x</button><p>${t}</p><button aria-label="More options for ${t}" data-t="${t}">…</button></div>`).join('');
document.querySelectorAll('[data-t]').forEach(e=>e.onclick=()=>{qual=e.dataset.t;m.hidden=false});b.onclick=()=>f.hidden=false;
f.querySelectorAll('div').forEach(e=>e.onclick=()=>{m.hidden=f.hidden=true;window.pedido=[qual,e.textContent];const a=document.createElement('a');a.href='__SOM__';a.download='x.wav';a.click()})}</script>"""


class FlowMusic(Edge):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        casa = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.multiple(d, HOME=casa, STATE=casa / "state.json"))
        self.enterContext(patch.object(pastas, "SPLIT", False)); self.enterContext(patch.object(pastas, "BASE", casa / "out"))
        self.enterContext(patch.dict(pastas._current, name="teste"))
        self.faixas, self.dados = ["Samba 2:10", "Forró 0:31"], []
        async def rota(r):
            if r.request.url.endswith("/api/songs"):
                await __import__("asyncio").sleep(1)  # slower than the list, as on a loaded machine
                return await r.fulfill(json=self.dados)
            if r.request.url.endswith(".wav"): return await r.fulfill(body=tom(2), content_type="audio/wav")
            await r.fulfill(body=BIB.replace("__F__", __import__("json").dumps(self.faixas)).replace("__SOM__", SOM), content_type="text/html; charset=utf-8")
        await self.ctx.route("https://www.flowmusic.app/**", rota)
        await self.page.goto(labs.BIBLIOTECA)
        @asynccontextmanager
        async def sessao(*_): yield self.page, self.page
        self.enterContext(patch.object(labs, "session", sessao))

    async def test_downloads_the_chosen_song_without_sending(self):
        r = await labs.flow_music_baixar("forró")
        self.assertEqual((r["envios"], await self.page.evaluate("pedido")), (0, ["Forró 0:31", "MP3"]))
        self.assertEqual(Path(r["files"][0]).read_bytes(), tom()); self.assertEqual(Path(r["files"][0]).suffix, ".wav")  # by content

    async def test_takes_the_file_from_its_own_address_without_any_menu(self):
        async def direto(url, **k): r = AsyncMock(); r.ok = url.endswith("b.wav"); r.body.return_value = tom(2); return r
        self.dados = {"songs": [{"title": "Samba 2:10", "audio": {"url": "https://cdn.flowmusic.app/a.wav"}}, {"title": "Samba 2:10", "audio": {"url": "https://cdn.flowmusic.app/b.wav"}},
                                {"title": "Forró 0:31", "audio": {"url": "https://malicioso.test/x.wav"}}]}
        self.faixas = ["Samba 2:10", "Samba 2:10", "Forró 0:31"]
        with patch.object(self.ctx.request, "get", direto):
            r = await labs.flow_music_baixar("samba", posicao=2)
        self.assertEqual((r["baixado_por"], r["bytes"]), ("direto do endereço da música", len(tom(2)))); self.assertIsNone(await self.page.evaluate("window.pedido ?? null"))
        self.assertEqual((await labs.flow_music_baixar("forró"))["baixado_por"], "menu Download")  # an address outside the service is not opened
        self.assertNotIn("cdn.flowmusic", str(r)); self.assertEqual((await labs.flow_music_baixar())["com_esse_titulo"], 2)  # of three in the library

    async def test_names_what_the_screen_offers(self):
        r = await labs.flow_music_baixar("samba", "m4a")
        self.assertRegex(r["error"], "formato m4a. Opções na tela: .*MP3"); self.assertEqual(r["enviado"], erros.NAO)
        self.assertIn("0 na lista", (await labs.flow_music_baixar("rock"))["error"])

    async def test_only_new_and_finished_songs_are_downloaded(self):
        antes = [labs._chave(t) for t in await (await labs._faixas(self.page, self.page)).all_inner_texts()]
        self.faixas = ["Baião A 2:00", "Baião B 2:05", "Baião C", "Samba 2:10", "Forró 0:31"]
        prontas, falhas = await labs._baixar_novas(self.page, self.page, antes, "mp3", 60)
        self.assertEqual((len(prontas), falhas), (2, [])); self.assertTrue(all("Baião" in x["titulo"] for x in prontas))


class Endpoints(unittest.TestCase):
    def test_names_carry_nothing_personal(self):
        for url in ("https://flow.google.com/_/AiSandboxAngularFrontend/data/batchexecute?rpcids=nzlxg&f.sid=-77&at=SEGREDO&bl=x",
                    "https://flow-content.google/video/3f2a9c11-1111?Expires=9&Signature=SEGREDO",
                    "https://docs.google.com/videos/u/0/d/1AbCdEfSEGREDO0123456789/save?token=SEGREDO"):
            n = ep.nome("POST", url)
            self.assertNotIn("SEGREDO", n); self.assertNotIn("3f2a", n); self.assertNotIn("f.sid", n)
        self.assertTrue(ep.nome("POST", "https://flow.google.com/a/data/batchexecute?rpcids=nzlxg").endswith("nzlxg"))
        self.assertIsNone(ep.nome("GET", "https://exemplo.com/x")); self.assertIsNone(ep.nome("GET", "https://google.com.golpe.com/x"))

    def test_the_shape_of_an_answer_has_no_text_of_the_person(self):
        r = ep.forma({"quotas": [{"feature": "MUSIC_CLIP", "remaining": "49", "id": 123456789012, "dono": "Fulano de Tal", "AbC-9": "a@b.c"}], "ok": True})
        self.assertEqual(r, {"quotas": [{"feature": "MUSIC_CLIP", "remaining": "49", "id": "número", "dono": "texto", "*": "texto"}], "ok": True})

    def test_compares_with_what_the_code_uses(self):
        r = ep.comparar("flow", {"nzlxg", "o30O0e", "Novo12"})
        self.assertEqual((r["chamadas"]["nzlxg"]["estado"], r["chamadas"]["eb1hJf"]["estado"], r["desconhecidas"]), (ep.IGUAL, ep.SEM_GERAR, ["Novo12"]))
        self.assertEqual(ep.comparar("flow", {"Novo12"})["chamadas"]["nzlxg"]["estado"], ep.SUMIU)
        self.assertEqual(ep.comparar("flow", set())["chamadas"]["nzlxg"]["estado"], ep.SEM_VER)
        fonte = (Path(ep.__file__).parent / "flow_driver.py").read_text(encoding="utf-8")
        import re
        usados = set(re.findall(r"rpcids=(\w{5,6})\b", fonte)) | {"iFxMud", "jwpduf"}
        self.assertLessEqual(usados, set(ep.REDE["flow"]))  # a new call in the driver has to enter the check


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
        for nome, args in (("vids_gerar_narracao", ("",)), ("vids_gerar_narracao", ("a" * 2501,)), ("vids_gerar_narracao", ("oi 🔥",)), ("vids_gerar_narracao", ("[animado oi",)), ("vids_gerar_narracao", ("[animado]",)),
                           ("vids_gerar_musica", ("samba", "45s")), ("vids_gerar_imagem", ("praia", "4:3"))):
            r = await self.tools[nome](*args, executar=True)
            self.assertEqual(r["enviado"], erros.NAO, r)

    async def test_saves_the_sound(self):
        self.mundo(audio=AsyncMock(return_value=tom()))
        r = await self.tools["vids_gerar_narracao"]("Oi, tudo bem?", executar=True)
        self.assertEqual(Path(r["files"][0]).read_bytes(), tom()); self.assertEqual(Path(r["files"][0]).parent.name, "audio")
        self.assertEqual(list(r["tempos_s"]), ["autorizar", "fila", "navegador", "abrir", "preparar", "google", "baixar", "guardar_no_documento", "total"])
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
