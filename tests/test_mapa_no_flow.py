"""open_project e a gravação no mapa, com páginas falsas: sem navegador e sem rede."""
import asyncio
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
import antigravity_driver
import flow_driver
import mapa
import organizar_tela
import pastas

ANTIGO, NOVO = "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"


class Page:
    def __init__(self, inicio=""):
        self.url, self.inicio, self.cliques = "", inicio, 0

    async def goto(self, url, **_):
        self.url = self.inicio if url == flow_driver.FLOW and self.inicio else url

    async def wait_for_load_state(self, *_, **__):
        pass

    async def wait_for_url(self, *_, **__):
        self.url = f"{flow_driver.FLOW}/project/{NOVO}"

    async def botao(self):
        async def click():
            self.cliques += 1
        return MagicMock(click=click)

    def get_by_role(self, *_, **__):
        return MagicMock(wait_for=AsyncMock())


class NoFlow(unittest.TestCase):
    def setUp(self):
        d = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(mapa, "DB", d / "mapa.sqlite3"))
        self.enterContext(patch.multiple(flow_driver, HOME=d, STATE=d / "state.json"))
        self.enterContext(patch.multiple(pastas, BASE=d / "out", SPLIT=False))
        self.enterContext(patch.dict(pastas._current, {"name": None}))
        self.enterContext(patch.dict(mapa._peca, {"projeto": None, "nome": None}))
        self.nomear = self.enterContext(patch.object(organizar_tela, "flow", AsyncMock(return_value=True)))
        flow_driver.STATE.write_text(json.dumps({"project_id": ANTIGO}), encoding="utf-8")
        pastas.set_project("Marca Teste")

    def abrir(self, page, item=None, ler=False):
        f = flow_driver.Flow.__new__(flow_driver.Flow)
        f.page, f.so_leitura, f._botao_novo_projeto = page, ler, page.botao  # the button itself is tested in test_ampliar
        return asyncio.run(f.open_project(item))

    def test_desligado_usa_o_projeto_de_sempre(self):
        p = Page()
        self.assertIn(ANTIGO, self.abrir(p))
        self.assertEqual(p.cliques, 0)

    def test_ligado_cria_um_so_por_cliente_e_nao_mexe_no_antigo(self):
        mapa.definir_modo("ligado")
        p = Page()
        self.assertIn(NOVO, self.abrir(p))
        self.assertIn(NOVO, self.abrir(p))
        self.assertEqual(p.cliques, 1)
        self.nomear.assert_awaited_once()
        self.assertEqual(flow_driver._load_state()["project_id"], ANTIGO)
        self.assertIn(ANTIGO, self.abrir(p, "item-antigo"))

    def test_nome_que_falha_nao_cria_outro_projeto(self):
        mapa.definir_modo("ligado")
        self.nomear.side_effect = RuntimeError("tela mudou")
        p = Page()
        self.abrir(p)
        self.abrir(p)
        self.assertEqual(p.cliques, 1)
        self.assertEqual(mapa.onde("Flow")["nome_aplicado"], 0)

    def test_sem_o_botao_segue_no_projeto_de_sempre(self):
        mapa.definir_modo("ligado")
        self.enterContext(patch.dict(flow_driver._sem_botao, ate=0.0))
        p = Page()
        p.botao = AsyncMock(side_effect=flow_driver.FlowError("O Flow não mostrou o botão Novo projeto."))
        self.assertIn(ANTIGO, self.abrir(p))
        self.assertIn(ANTIGO, self.abrir(p))
        self.assertEqual(p.botao.await_count, 1)  # the second request does not lose time looking again
        self.assertIsNone(mapa.onde("Flow"))
        flow_driver.STATE.write_text("{}", encoding="utf-8")  # no shared project to fall back to
        with self.assertRaises(flow_driver.FlowError):
            self.abrir(p)

    def test_leitura_nao_cria_projeto(self):
        mapa.definir_modo("ligado")
        p = Page()
        self.assertIn(ANTIGO, self.abrir(p, ler=True))
        self.assertEqual(p.cliques, 0)

    def test_flow_abre_projeto_alheio_e_para(self):
        mapa.definir_modo("ligado")
        with self.assertRaises(flow_driver.FlowError):
            self.abrir(Page(inicio=f"{flow_driver.FLOW}/project/{ANTIGO}"))
        self.assertIsNone(mapa.onde("Flow"))

    def test_antigravity_so_muda_ligado(self):
        self.assertTrue(antigravity_driver.pedido("a cat", "1:1", []).startswith("Use your"))
        self.assertEqual(antigravity_driver.no_projeto(), [])
        mapa.definir_modo("ligado")
        mapa.google_organizacao(antigravity_projeto="proj-123")
        self.assertTrue(antigravity_driver.pedido("a cat", "1:1", []).startswith("[Marca teste - avulsos - "))
        self.assertEqual(antigravity_driver.no_projeto(), ["--project", "proj-123"])


if __name__ == "__main__":
    unittest.main()
