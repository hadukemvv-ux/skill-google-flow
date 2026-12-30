import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
import mapa
import pastas

CHAT = "https://gemini.google.com/app/abc123def456"
DOC = "https://docs.google.com/videos/d/exemplo_de_documento_1/edit"
P1, P2 = "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"


class Mapa(unittest.TestCase):
    def setUp(self):
        d = Path(self.enterContext(TemporaryDirectory()))
        self.base = d / "out"
        self.enterContext(patch.object(mapa, "DB", d / "mapa.sqlite3"))
        self.enterContext(patch.multiple(pastas, BASE=self.base, SPLIT=False))
        self.enterContext(patch.dict(pastas._current, {"name": None}))
        self.enterContext(patch.dict(mapa._peca, {"projeto": None, "nome": None}))

    def projeto(self, nome, peca=""):
        pastas.set_project(nome)
        mapa.nomear_projeto(nome)
        if peca:
            mapa.definir_peca(peca)

    def test_nome_igual_em_todo_lugar(self):
        self.projeto("Lanches São João", "vídeo da  massa\n")
        self.assertEqual(mapa.nome(data="2026-12-30"), "Lanches São João - vídeo da massa - 2026-12-30")
        mapa.nomear_projeto("lanches-sao-joao")  # another chat uses the folder name
        self.assertEqual(mapa.nome_do_grupo(), "Lanches São João")

    def test_sem_peca_junta_o_dia(self):
        self.projeto("Marca Teste")
        self.assertRegex(mapa.nome(), r"^Marca Teste - avulsos - \d{4}-\d\d-\d\d$")

    def test_trocar_de_cliente_solta_a_peca(self):
        self.projeto("Marca Teste", "vitrine")
        self.projeto("Outra Marca")
        self.assertTrue(mapa.peca().startswith("avulsos"))

    def test_simular_anota_e_nao_continua(self):
        self.projeto("Marca Teste", "vitrine")
        mapa.anotar("Gemini", "generate_image", "um gato", ["/a/ref.png"], {"files": ["/b/gato.png"]}, CHAT + "?hl=pt")
        self.assertEqual(mapa.onde("Gemini")["endereco"], CHAT)
        self.assertEqual(mapa.continuar("Gemini"), "")
        self.assertEqual(mapa.flow_projeto(P1), P1)
        mapa.definir_modo("ligado")
        self.assertEqual(mapa.continuar("Gemini"), CHAT)

    def test_conversa_que_falhou_nao_recebe_pedido_novo(self):
        self.projeto("Marca Teste", "vitrine")
        self.assertFalse(mapa.ultimo_falhou("Gemini", CHAT))
        mapa.anotar("Gemini", "generate_video", "um gato", [], {}, CHAT)
        self.assertTrue(mapa.ultimo_falhou("Gemini", CHAT))
        mapa.anotar("Gemini", "generate_video", "um gato", [], {"files": ["/b/gato.mp4"]}, CHAT)
        self.assertFalse(mapa.ultimo_falhou("Gemini", CHAT))

    def test_cada_peca_no_seu_lugar_e_formato(self):
        mapa.definir_modo("ligado")
        self.projeto("Loja Um", "forno")
        mapa.guardar_lugar("Google Vids", DOC, "vertical")
        self.assertEqual(mapa.continuar("Google Vids", "vertical"), DOC)
        self.assertEqual(mapa.continuar("Google Vids", "horizontal"), "")
        self.assertEqual(mapa.continuar("Google Vids"), DOC)
        mapa.definir_peca("balcão")
        self.assertEqual(mapa.continuar("Google Vids", "vertical"), "")

    def test_flow_um_projeto_por_cliente(self):
        mapa.definir_modo("ligado")
        self.projeto("Marca Teste", "a")
        self.assertIsNone(mapa.flow_projeto(P1))
        self.assertEqual(mapa.flow_projeto(P1, so_leitura=True), P1)
        mapa.guardar_lugar("Flow", P2)
        mapa.definir_peca("b")
        self.assertEqual(mapa.flow_projeto(P1), P2)
        mapa.item("novo", P2)
        self.projeto("Outra Marca")
        self.assertEqual(mapa.flow_projeto(P1, "novo"), P2)
        self.assertEqual(mapa.flow_projeto(P1, "antigo"), P1)

    def test_sem_projeto_nada_muda(self):
        mapa.definir_modo("ligado")
        self.assertEqual(mapa.flow_projeto(P1), P1)
        mapa.anotar("Gemini", "x", "y", None, {}, CHAT)
        self.assertEqual(mapa.google_mapa()["projetos"], [])

    def test_outra_sessao_acha_tudo(self):
        self.projeto("Marca Teste", "vitrine")
        mapa.anotar("Flow", "generate_image", "capa", ["C:\\fotos\\logo.png"], {"files": ["C:\\x\\capa.jpg"], "item_id": "it-1"},
                    f"https://flow.google.com/project/{P1}/edit/it-1")
        mapa.anotar("Gemini", "generate_video", "gato anda", ["C:\\x\\capa.jpg"], {"status": "pending", "chat_url": CHAT})
        pastas._current["name"] = None
        d = mapa.google_mapa("Marca Teste", peca="Vitrine")
        self.assertEqual([x["servico"] for x in d["abertos"]], ["Gemini"])
        self.assertEqual({x["servico"] for x in d["lugares"]}, {"Gemini"})
        o = mapa.google_origem("capa.jpg")
        self.assertEqual(o["feito_em"][0]["link"], f"https://flow.google.com/project/{P1}/edit/it-1")
        self.assertEqual(o["feito_em"][0]["referencias"], ["C:\\fotos\\logo.png"])
        self.assertEqual(o["usado_em"][0]["pedido"], "gato anda")
        mapa.recebido(CHAT, ["C:\\x\\gato.mp4"])
        self.assertEqual(mapa.google_mapa("Marca Teste")["abertos"], [])

    def test_copia_legivel(self):
        self.projeto("Marca Teste", "vitrine")
        mapa.anotar("Gemini", "generate_image", "linha 1\n# linha 2", None, {"files": ["/b/gato.png"]}, CHAT)
        texto = (self.base / "marca-teste" / "MAPA.md").read_text(encoding="utf-8")
        self.assertIn(CHAT, texto)
        self.assertIn("linha 1 # linha 2", texto)

    def test_endereco_estranho_nao_entra(self):
        for s, u in (("Gemini", "https://evil.example/app/abc123def456"), ("Google Vids", "javascript:1"), ("Antigravity", "../x")):
            self.assertEqual(mapa.endereco_limpo(s, u), "")

    def test_erro_no_mapa_nunca_derruba_a_geracao(self):
        self.projeto("Marca Teste")
        with patch.object(mapa, "DB", Path("/dev/null/x.db")):
            mapa.anotar("Gemini", "x", "y", None, {"files": ["a"]}, CHAT)
            self.assertEqual(mapa.continuar("Gemini"), "")
            self.assertEqual(mapa.flow_projeto(P1), P1)


if __name__ == "__main__":
    unittest.main()
