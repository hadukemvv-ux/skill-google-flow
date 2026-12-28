"""Página local que imita o painel de vídeo do Vids, no Edge de verdade. Nada de Google, nada de cota.
Os nomes dos botões vêm da ajuda oficial. Passar aqui não prova que a tela real é igual."""
import sys, unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
import vids_driver, vids_video as vv
from flow_driver import FlowError
from playwright.async_api import async_playwright

# Copied from the real panel read on 27/12/2026 (roles, names and the two sliders that are not the duration).
PAGINA = """<div role=slider aria-valuemin=5 aria-valuemax=800 aria-valuenow=100 tabindex=0>zoom</div><div role=complementary>
<div role=slider tabindex=0 aria-label="Resize prompt box" aria-valuemin=308 aria-valuemax=368 aria-valuenow=308>.</div>
<button role=tab>Criar</button><div role=textbox contenteditable style="min-height:20px"></div><button>Adicionar avatar ou ingredientes</button>
<button id=cfg aria-label="Definições de geração: Omni, 720p, Horizontal, 2 variações, 10 segundos">x</button>__GERAR__<p id=aviso></p><div id=saida></div></div>
<div role=dialog id=m aria-label="Definições de geração" hidden><button>Omni</button><button id=res>720p</button>
<div role=radiogroup><button role=radio aria-checked=true>Horizontal</button><button role=radio aria-checked=false>Vertical</button></div>
<div role=radiogroup><button role=radio aria-checked=false aria-label="1 variação">×1</button><button role=radio aria-checked=true aria-label="2 variações">×2</button></div>
<input type=range min=3 max=15 value=10 aria-label="Duração do vídeo"><span id=uso></span><span>Tem __RESTAM__ seg. restantes</span><button aria-label="Tem __RESTAM__ segundos restantes"> </button></div>
<div role=menu id=lista hidden><div role=menuitem>720p</div><div role=menuitem>1080p</div></div>
<script>{window.envios=0;const $=q=>document.querySelector(q),$$=q=>[...document.querySelectorAll(q)];
const nome=()=>{const r=$$('#m [aria-checked=true]').map(e=>e.getAttribute('aria-label')||e.innerText),s=$('input').value;
$('#uso').textContent=`${s} s A geração vai usar ${s} seg.`;$('#cfg').setAttribute('aria-label',`Definições de geração: Omni, ${$('#res').textContent}, ${r[0]}, ${r[1]}, ${s} segundos`)};
$('#cfg').onclick=()=>{$('#m').hidden=false;nome()};$('input').oninput=nome;$('#res').onclick=()=>$('#lista').hidden=false;
$$('[role=menuitem]').forEach(i=>i.onclick=()=>{$('#res').textContent=i.innerText;$('#lista').hidden=true;nome()});
$$('[role=radio]').forEach(r=>r.onclick=()=>{r.parentNode.querySelectorAll('[role=radio]').forEach(o=>o.setAttribute('aria-checked',o==r));nome()});
document.onkeydown=e=>{if(e.key=='Escape')$('#m').hidden=true};
const g=$('#gerar');$('[role=textbox]').oninput=()=>{if(g)g.disabled=false};
if(g)g.onclick=()=>{envios++;setTimeout(()=>{__RESPOSTA__},300)}}</script>"""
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

    async def abre(self, gerar="<button id=gerar disabled>Gerar</button>", resposta=VIDEO, restam="482"):
        await self.page.set_content(PAGINA.replace("__GERAR__", gerar).replace("__RESPOSTA__", resposta).replace("__RESTAM__", restam))
        return vv.VidsVideo(self.page)

    async def test_whole_path_sends_once(self):
        v = await self.abre()
        r = await v.preparar("um comando", "9:16", 5, "1080p", None)
        self.assertEqual((r["segundos_restantes"], r["vai_usar"]), (482, 5)); self.assertIn("1080p, Vertical, 1 variação, 5 segundos", r["definicoes_na_tela"])
        self.assertEqual(await self.page.evaluate("envios"), 0); self.assertFalse(v.enviado)
        src = await v.gerar("um comando", 20)
        self.assertEqual((await v.baixar(src))[4:8], b"ftyp"); self.assertTrue(await v.inserir())
        self.assertEqual(await self.page.evaluate("[envios, window.preso]"), [1, 1])

    async def test_a_dropped_key_is_pressed_again(self):
        v = await self.abre()
        await self.page.evaluate("document.querySelector('input').addEventListener('keydown', e => e.preventDefault(), {once: true})")
        r = await v.preparar("um comando", "9:16", 3, "720p", None)
        self.assertEqual(r["vai_usar"], 3); self.assertEqual(await self.page.evaluate("envios"), 0)

    async def test_a_slow_screen_is_filled_once_more_without_sending(self):
        from playwright.async_api import TimeoutError as Demorou
        v = await self.abre(); args = ("um comando", "9:16", 3, "720p")
        with patch.object(v, "preparar", AsyncMock(side_effect=[Demorou("lento"), {"vai_usar": 3}])) as m:
            self.assertEqual(await v.preparar_de_novo(*args, None), {"vai_usar": 3}); self.assertEqual(m.await_count, 2)
        for refs, enviado in ((["foto.jpg"], False), (None, True)):
            v.enviado = enviado
            with patch.object(v, "preparar", AsyncMock(side_effect=Demorou("lento"))) as m:
                with self.assertRaises(Demorou): await v.preparar_de_novo(*args, refs)
                self.assertEqual(m.await_count, 1)
        self.assertEqual(await self.page.evaluate("envios"), 0)

    async def test_missing_or_paid_button_never_sends(self):
        v = await self.abre(gerar="")
        with self.assertRaisesRegex(FlowError, "botão Gerar. Nada enviado"): await v.preparar("um comando", "9:16", 5, "720p", None)
        v = await self.abre(gerar="<button id=gerar>Gerar</button><div role=dialog>Comprar créditos de IA</div>")
        await v.preparar("um comando", "9:16", 5, "720p", None)
        with self.assertRaisesRegex(FlowError, "abortei para não gastar"): await v.gerar("um comando", 5)
        self.assertEqual(await self.page.evaluate("envios"), 0); self.assertFalse(v.enviado)

    async def test_no_balance_no_send(self):
        for restam, erro in (("2", "restam 2 segundos"), ("", "não mostrou os segundos restantes")):
            v = await self.abre(restam=restam)
            with self.assertRaisesRegex(FlowError, erro): await v.preparar("um comando", "9:16", 3, "720p", None)
            self.assertEqual(await self.page.evaluate("envios"), 0)

    async def test_refusal_is_reported(self):
        v = await self.abre(resposta="$('#aviso').textContent='Atingiu o limite de vídeos deste mês'")
        await v.preparar("um comando", "16:9", 3, "720p", None)
        with self.assertRaisesRegex(FlowError, "não gerou o vídeo: Atingiu"): await v.gerar("um comando", 20)
        self.assertTrue(v.enviado)


if __name__ == "__main__":
    unittest.main()
