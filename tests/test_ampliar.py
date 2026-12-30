"""Flow in 360p, the free upscale and the clip length, on local pages. No account, no credits."""
import asyncio
import base64
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
from playwright.async_api import async_playwright

import celular
import flow_driver as d
import pastas
import server

ITEM = "00000002-0000-0000-0000-000000000000"
TELA = """<video></video><button id=b>download Transferir</button><div role=menu id=m hidden>__OPCOES__</div><script>{
const v=document.querySelector('video');for(const [k,x] of Object.entries({videoWidth:__W__,videoHeight:__H__,duration:__S__,currentSrc:'https://flow-content.google/video/a'}))Object.defineProperty(v,k,{value:x});
window.envios=0;b.onclick=()=>m.hidden=false;document.querySelectorAll('[role=menuitem]').forEach(e=>e.onclick=()=>{envios++;m.hidden=true;setTimeout(()=>{const a=document.createElement('a');a.href='__MP4__';a.download='x.mp4';a.click()},300)});
document.onkeydown=e=>{if(e.key=='Escape')m.hidden=true}}</script>"""
PAINEL = """<button id=t>8 s</button><div id=c hidden><input type=range min=3 max=15 value=8></div><script>t.onclick=()=>c.hidden=false</script>"""


@unittest.skipUnless(shutil.which("ffmpeg"), "sem ffmpeg")
class Ampliar(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.pw = await async_playwright().start(); self.addAsyncCleanup(self.pw.stop)
        try:
            b = await self.pw.chromium.launch(channel="msedge", headless=True)
        except Exception as e:
            if "not found" in str(e): self.skipTest("Edge não instalado")
            raise
        self.addAsyncCleanup(b.close); self.page = await (await b.new_context(accept_downloads=True)).new_page()
        casa = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.multiple(d, HOME=casa, STATE=casa / "state.json"))
        self.enterContext(patch.object(pastas, "SPLIT", False)); self.enterContext(patch.object(pastas, "BASE", casa / "out"))
        self.enterContext(patch.dict(pastas._current, name="teste"))
        self.casa, self.f = casa, d.Flow()
        self.f.page, self.f.credits = self.page, 500
        self.f._open_video_item = AsyncMock(); self.f.quota = AsyncMock(return_value={"credits": 500})

    async def tela(self, opcoes="<div role=menuitem>720p Ampliado</div><div role=menuitem>1080p Ampliado</div>", w=360, h=640, s=3, saida="1080x1920"):
        mp4 = self.casa / "v.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=s={saida}:d=0.2", "-c:v", "mpeg4", str(mp4)], check=True)
        html = TELA.replace("__OPCOES__", opcoes).replace("__W__", str(w)).replace("__H__", str(h)).replace("__S__", str(s))
        await self.page.set_content(html.replace("__MP4__", "data:video/mp4;base64," + base64.b64encode(mp4.read_bytes()).decode()))

    async def test_upscales_once_and_checks_the_file(self):
        await self.tela()
        r = await self.f.upscale_video(ITEM)
        self.assertEqual((r["resolucao_do_arquivo"], r["credits_cost"], await self.page.evaluate("envios")), ("1080p", 0, 1))
        self.assertTrue(Path(r["files"][0]).is_file()); self.assertNotIn("aviso", r)

    async def test_reading_the_screen_clicks_nothing(self):
        await self.tela()
        r = await self.f.upscale_video(ITEM, dry_run=True)
        self.assertEqual((r["envios"], r["creditos_na_tela"], await self.page.evaluate("envios")), (0, "a tela não mostrou", 0))

    async def test_stops_before_anything_that_could_cost(self):
        for kw, motivo in ((dict(opcoes="<div role=menuitem>1080p 4 créditos</div>"), "crédito"), (dict(opcoes="<div role=menuitem>1080p Faça upgrade</div>"), "outro plano"),
                           (dict(s=14), "até 10 s"), (dict(w=720, h=1280), "360p"), (dict(opcoes="<div role=menuitem>Original</div>"), "Original")):
            await self.tela(**kw)
            with self.assertRaisesRegex(d.FlowError, f"(?s){motivo}.*Nada enviado"): await self.f.upscale_video(ITEM)
            self.assertEqual((await self.page.evaluate("envios"), self.f.enviado), (0, False))

    async def test_says_when_the_file_is_not_upscaled_or_the_balance_fell(self):
        await self.tela(saida="360x640")
        self.assertIn("360p", (await self.f.upscale_video(ITEM))["aviso"])
        await self.tela(); self.f.credits = 503
        r = await self.f.upscale_video(ITEM)
        self.assertEqual(r["credits_cost"], 3); self.assertIn("caiu 3", r["aviso"])

    async def test_new_project_button_by_name_or_says_what_it_saw(self):
        for html in ("<button>Novo projeto</button>", "<button aria-label='Criar projeto'>+</button>", "<a href='#'>New project</a>"):
            await self.page.set_content(f"<main>{html}</main>")
            self.assertTrue(await (await self.f._botao_novo_projeto()).is_visible())
        await self.page.set_content("<main><button>Aceitar novidades</button><button>Projeto antigo</button></main>")
        with patch.object(self.page, "wait_for_timeout", AsyncMock()), self.assertRaisesRegex(d.FlowError, "Nada criado.*Aceitar novidades"):
            await self.f._botao_novo_projeto()

    async def test_new_project_button_behind_the_projects_tab(self):
        """Seen on 30/12/2026: the home page opened on the quick flows, with a tour over it."""
        await self.page.set_content("""<main><button>Next</button><button onclick="volta.remove()">Skip</button><div id=volta style="position:fixed;inset:0;pointer-events:all"></div>
          <button role=tab>spark Fluxos rápidos</button><button role=tab onclick="p.hidden=0">grid_view Projetos</button><div id=p hidden><button onclick="window.fez=1">Novo projeto</button></div></main>
          <style>main button{position:relative;z-index:0} main button:nth-child(2){z-index:9}</style>""")
        with patch.object(self.page, "wait_for_timeout", AsyncMock()):
            await (await self.f._botao_novo_projeto()).click()
        self.assertEqual(await self.page.evaluate("[window.fez, !!document.getElementById('volta')]"), [1, False])

    async def test_names_only_this_project_and_never_the_box_that_generates(self):
        """The button read on 30/12/2026 is "Editar título do projeto". The empty box on the same page would generate."""
        import organizar_tela as t
        P = "11111111-1111-4111-8111-111111111111"
        cartao = """<main><div role=textbox contenteditable onkeydown="window.gerou=1"></div><textarea id=q onkeydown="if(event.key=='Enter')window.gerou=1"></textarea>
          <section><div><span><a href="/project/%s">30 de dez</a></span></div>%s</section><section><a href="/project/22222222-2222-4222-8222-222222222222">do cliente</a></section></main>"""
        editar = """<button aria-label="Editar título do projeto" onclick="this.insertAdjacentHTML('afterend','<input id=n value=&quot;30 de dez&quot; onkeydown=&quot;if(event.key==\\'Enter\\'){const v=this.value;this.remove();document.querySelector(\\'a\\').textContent=v}&quot;>')">e</button>"""
        vazio = """<button aria-label="Editar título do projeto" onclick="this.insertAdjacentHTML('afterend','<input id=n onkeydown=window.gerou=1>')">e</button>"""
        for html, esperado in ((cartao % (P, editar), True), (cartao % (P, vazio), False), (cartao % (P, ""), False)):
            async def rota(r): await r.fulfill(body=html, content_type="text/html; charset=utf-8")
            await self.page.unroute_all(); await self.page.route("**/*", rota)
            with self.subTest(esperado): self.assertEqual(await t.flow(self.page, "https://flow.google.com/", P, "Loja - avulsos"), esperado)
            self.assertIsNone(await self.page.evaluate("window.gerou ?? null"))
            self.assertIn("do cliente", await self.page.inner_text("main"))

    async def test_waits_for_the_player_that_comes_late(self):
        """A video that is ready may show no player at first: the page is opened again before giving up, and the error carries the id."""
        self.f.open_project = AsyncMock(return_value="https://flow.google.com/project/p")
        self.f._download = AsyncMock(return_value=["v.mp4"])
        pagina = AsyncMock(); pagina.evaluate.side_effect = [None] * 16 + ["https://flow-content.google/video/x"]
        passos = AsyncMock(); passos.count = AsyncMock(return_value=0); pagina.locator = lambda *a: passos
        with patch.object(self.f, "page", pagina):
            self.assertEqual(await self.f.download_video(ITEM, wait_s=60), ["v.mp4"])
            self.assertEqual(pagina.reload.await_count, 1)
            pagina.evaluate.side_effect = None; pagina.evaluate.return_value = None
            with self.assertRaisesRegex(d.FlowError, ITEM): await self.f.download_video(ITEM, wait_s=3)

    async def test_reads_the_prices_without_sending(self):
        await self.page.set_content("<button role=radio aria-checked=true>360p</button><input type=range aria-label=Duração min=3 max=10 value=3>"
                                    "<button aria-label='Acionador de definições'>x</button><p>A geração vai usar 6 créditos</p>")
        self.f.open_project = self.f._video_settings = AsyncMock()
        r = (await self.f.ler_precos(segundos=(3,)))["precos"][0]
        self.assertEqual((r["creditos"], r["barras"][0]["valor"], r["marcadas"]), (6, "3", ["360p"])); self.assertIn("usar 6 créditos", " ".join(r["frases"]))

    async def test_picks_the_length_and_reads_it_back(self):
        await self.page.set_content(PAINEL)
        await self.f._pick_seconds(3)
        self.assertEqual(await self.page.locator("input").input_value(), "3")
        await self.page.set_content("<button>x</button>")
        with self.assertRaisesRegex(d.FlowError, "Nada enviado"): await self.f._pick_seconds(3)

    async def test_a_bar_that_counts_positions(self):
        barra = "<input type=range min=0 max=12 value=5 oninput='v.textContent=(+this.value+SOMA)+\"s\"'><span id=v class=duration-slider-value>8s</span>"
        for seg in (3, 5, 10):
            await self.page.set_content(barra.replace("SOMA", "3"))
            await self.f._pick_seconds(seg)
            self.assertEqual(await self.page.locator("#v").inner_text(), f"{seg}s")
        await self.page.set_content(barra.replace("SOMA", "4"))
        with self.assertRaisesRegex(d.FlowError, "escolher 3 s.*mostra 4 s"): await self.f._pick_seconds(3)
        await self.page.set_content("<input type=range min=1 max=9>")
        with self.assertRaisesRegex(d.FlowError, "começa em 1"): await self.f._pick_seconds(3)

    async def test_the_price_must_be_the_one_of_that_length(self):
        await self.page.set_content("<button aria-label='Acionador de definições'>x</button><button role=radio aria-checked=true>x1</button><p>A geração vai usar 6 créditos</p>")
        with self.assertRaisesRegex(d.FlowError, "6 créditos na tela.*seriam 3"): await self.f._check_cost_x1(30, 3)
        self.assertEqual(await self.f._check_cost_x1(30, 6), 6)

    async def test_the_sites_notice_of_a_pause(self):
        await self.page.set_content("<p>unusual activity</p>"); self.assertFalse(await self.f._bloqueado())
        await self.page.set_content("<div role=alert>We noticed some unusual activity. Try later</div>"); self.assertTrue(await self.f._bloqueado())

    async def test_balance_zero_is_not_one(self):
        for corpo, saldo in (('"nzlxg","[null,1,2,2,null,null,[1797291583,79000000]]"', 0), ('"nzlxg","[684,1,2]"', 684), ('"eb1hJf","[null,227,', 227)):
            r = AsyncMock(url="x?rpcids=nzlxg"); r.text.return_value = corpo
            await self.f._watch_quota(r); self.assertEqual(self.f.credits, saldo)

    async def test_only_720p_on_offer(self):
        await self.tela(opcoes="<div role=menuitem>360p Original</div><div role=menuitem>720p Ampliado</div>", saida="720x1280")
        r = await self.f.upscale_video(ITEM)
        self.assertEqual(r["resolucao_do_arquivo"], "720p"); self.assertIn("só ofereceu 720p", r["aviso"])


class Pedido(unittest.IsolatedAsyncioTestCase):
    async def test_plan_and_limits(self):
        r = json.loads((await server.flow_ampliar_video(ITEM))[0])
        self.assertEqual(r["envios"], 0); self.assertIn("0 créditos", r["gasto_previsto"]); self.assertIn("Flow upscale_video", celular.INCLUSOS)
        self.assertIsNone(d._segundos(None, "omni")); self.assertEqual(d._segundos(3, "omni"), 3)
        for n, m in ((2, "omni"), (16, "omni"), (3, "veo_lite")):
            with self.assertRaises(d.FlowError): d._segundos(n, m)


if __name__ == "__main__":
    unittest.main()
