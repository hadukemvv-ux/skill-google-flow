"""Página local que imita o painel de vídeo do Vids, no Edge de verdade. Nada de Google, nada de cota.
Os nomes dos botões vêm da ajuda oficial. Passar aqui não prova que a tela real é igual."""
import sys, unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
import vids_driver, vids_video as vv
from flow_driver import FlowError
from playwright.async_api import async_playwright

PAGINA = """<div role=complementary>
<button role=tab>Criar</button><div role=textbox contenteditable style="min-height:20px"></div>
<button id=cfg aria-label="Definições de geração">Omni</button>__GERAR__<p id=aviso></p><div id=saida></div></div>
<div role=menu id=m hidden><div role=radio aria-checked=false>Horizontal (16:9)</div><div role=radio aria-checked=false>Vertical (9:16)</div>
<div role=radio aria-checked=false>720p</div><div role=radio aria-checked=false>1080p</div>
<input type=range min=3 max=15 value=8 aria-label="Duração"></div>
<script>{window.envios=0;const $=q=>document.querySelector(q);$('#cfg').onclick=()=>$('#m').hidden=false;
document.onkeydown=e=>{if(e.key=='Escape')$('#m').hidden=true};
document.querySelectorAll('[role=radio]').forEach(r=>r.onclick=()=>r.setAttribute('aria-checked','true'));
const g=$('#gerar');if(g)g.onclick=()=>{envios++;setTimeout(()=>{__RESPOSTA__},300)}}</script>"""
VIDEO = "$('#saida').innerHTML='<video src=\"data:video/mp4;base64,AAAAGGZ0eXBtcDQy\"></video><button onclick=\"window.preso=1\">Inserir</button>'"


class Painel(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.pw = await async_playwright().start(); self.addAsyncCleanup(self.pw.stop)
        try:
            b = await self.pw.chromium.launch(channel="msedge", headless=True)
        except Exception as e:
            if "not found" in str(e): self.skipTest("Edge não instalado")
            raise
        self.addAsyncCleanup(b.close); self.page = await b.new_page()
        async def painel(p, _): return p.get_by_role("complementary")
        self.enterContext(patch.object(vids_driver, "panel", painel)); self.enterContext(patch.object(vids_driver, "saved", AsyncMock()))

    async def abre(self, gerar="<button id=gerar>Gerar</button>", resposta=VIDEO):
        await self.page.set_content(PAGINA.replace("__GERAR__", gerar).replace("__RESPOSTA__", resposta))
        return vv.VidsVideo(self.page)

    async def test_whole_path_sends_once(self):
        v = await self.abre()
        await v.preparar("um comando", "9:16", 5, "1080p", None)
        self.assertEqual(await self.page.evaluate("envios"), 0); self.assertFalse(v.enviado)
        self.assertEqual(await self.page.locator("[aria-checked=true]").all_inner_texts(), ["Vertical (9:16)", "1080p"])
        self.assertEqual(await self.page.locator("input").input_value(), "5")
        src = await v.gerar("um comando", 20)
        self.assertEqual((await v.baixar(src))[4:8], b"ftyp"); self.assertTrue(await v.inserir())
        self.assertEqual(await self.page.evaluate("[envios, window.preso]"), [1, 1])

    async def test_missing_or_paid_button_never_sends(self):
        v = await self.abre(gerar="")
        with self.assertRaisesRegex(FlowError, "botão Gerar. Nada enviado"): await v.preparar("um comando", "9:16", 5, "720p", None)
        v = await self.abre(gerar="<button id=gerar>Gerar</button><div role=dialog>Comprar créditos de IA</div>")
        await v.preparar("um comando", "9:16", 5, "720p", None)
        with self.assertRaisesRegex(FlowError, "abortei para não gastar"): await v.gerar("um comando", 5)
        self.assertEqual(await self.page.evaluate("envios"), 0); self.assertFalse(v.enviado)

    async def test_refusal_is_reported(self):
        v = await self.abre(resposta="$('#aviso').textContent='Atingiu o limite de vídeos deste mês'")
        await v.preparar("um comando", "16:9", 3, "720p", None)
        with self.assertRaisesRegex(FlowError, "não gerou o vídeo: Atingiu"): await v.gerar("um comando", 20)
        self.assertTrue(v.enviado)


if __name__ == "__main__":
    unittest.main()
