import asyncio
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
import celular, consent, control_batch, erros, gastos, pastas, server

RENOVA = "2099-01-14 20:39"


class Chat(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(pastas._current, name="exemplo"))
        home = Path(self.enterContext(TemporaryDirectory(ignore_cleanup_errors=True)))
        self.enterContext(patch.object(consent, "DB", home / "limites.sqlite3"))
        self.enterContext(pastas.downloading("demo"))
        self.janela = self.enterContext(patch("consent.subprocess.run", side_effect=AssertionError("abriu janela")))

    def pede(self, pool="Flow vídeo", creditos=24, **detalhes):
        return consent.authorize(pool, {"comando": "x", **detalhes}, creditos, RENOVA if creditos else None)

    def codigo(self, *a, **k):
        with self.assertRaisesRegex(ValueError, "Falta o ok da pessoa") as e:
            self.pede(*a, **k)
        r = erros.explicar(str(e.exception)); self.assertEqual((r["tipo"], r["enviado"]), ("Falta o ok no chat", "não"))
        return str(e.exception).split("Código ")[1][:4]

    def test_window_is_the_default(self):
        self.assertFalse(celular.ligado())
        with self.assertRaises(ValueError): self.pede("Gemini generate_image", 0)
        self.assertEqual(self.janela.call_count, 1)

    def test_included_goes_without_window_inside_the_ceilings(self):
        celular.ligar()
        consent.update(consent.listing({("dia", "Gemini"): 0}), [2], consent.day())
        self.pede("Gemini generate_image", 0); self.pede("Gemini generate_image", 0, quantidade=3)
        with self.assertRaisesRegex(ValueError, "Teto insuficiente em Gemini"): self.pede("Gemini generate_image", 0)
        self.assertEqual(self.janela.call_count, 0)
        s = celular.situacao(); self.assertEqual([x["gasto"] for x in s["ultimos_envios"]], ["incluso"] * 2)
        self.assertNotIn("comando", json.dumps(s))

    def test_paid_needs_one_ok_for_that_exact_send(self):
        celular.ligar()
        code = self.codigo(saldo=454)
        self.assertEqual(self.codigo(saldo=430), code)  # the balance may move while the person answers
        self.assertTrue(celular.liberar(code, "pode mandar")["liberado"])
        self.codigo(comando="outro")
        with self.assertRaises(ValueError): self.pede(creditos=48)
        self.pede()
        self.assertNotEqual(self.codigo(), code)
        with self.assertRaisesRegex(ValueError, "já usado"): celular.liberar(code, "pode")

    def test_refusals_and_expiry(self):
        celular.ligar(); code = self.codigo()
        for r in ("", "não", "espera aí", "pare"):
            with self.assertRaises(ValueError): celular.liberar(code, r)
        with patch("celular.time.time", return_value=celular.time.time() + celular.VALIDADE_S + 5):
            with self.assertRaisesRegex(ValueError, "vencido"): celular.liberar(code, "pode")

    def test_unknown_price_counts_as_paid(self):
        celular.ligar(sem_preco_dia=1)
        for pool in ("Labs stitch", "Vids video", "API gemini_tts", "Flow divisão de cena"):
            self.codigo(pool, 0)
        code = self.codigo("API gemini_tts", 0); celular.liberar(code, "ok"); self.pede("API gemini_tts", 0)
        with self.assertRaisesRegex(ValueError, "sem preço informado por dia"): self.pede("Labs stitch", 0)

    def test_credit_ceiling_per_day(self):
        celular.ligar(creditos_dia=30)
        celular.liberar(self.codigo(), "sim"); self.pede()
        with self.assertRaisesRegex(ValueError, "24 de 30"): self.pede(comando="y")

    def test_stop_everything(self):
        celular.ligar(); code = self.codigo(); celular.liberar(code, "sim"); celular.parar()
        for pool, c in (("Flow vídeo", 24), ("Gemini generate_image", 0)):
            with self.assertRaisesRegex(ValueError, "parados"): self.pede(pool, c)
        control_batch._active.set(None)
        with self.assertRaises(consent.Recusa): asyncio.run(consent.ask("Labs stitch", {}))
        celular.voltar(); self.codigo()  # the old ok is gone
        celular.desligar(); self.assertFalse(celular.ligado())

    def test_no_tool_turns_it_on(self):
        tools = {}
        class M:
            def tool(self): return lambda f: tools.setdefault(f.__name__, f)
        celular.register(M())
        for acao in ("ligar", "chat", "celular"): self.assertIn("error", tools["google_aprovacao"](acao))
        self.assertIn("error", tools["google_ok"]("1234", "sim")); self.assertFalse(celular.ligado())
        self.assertEqual(tools["google_aprovacao"]()["aprovacao"], "janela no computador")

    def test_picked_in_the_window(self):
        self.janela.side_effect = None
        self.janela.return_value = Mock(stdout=json.dumps(dict(mode="chat", caps=[9] * 5)))
        self.pede("Gemini generate_image", 0); self.assertTrue(celular.ligado())
        self.pede("Gemini generate_video", 0); self.assertEqual(self.janela.call_count, 1)

    def test_batch_asks_once_for_the_list(self):
        celular.ligar()
        def lote(): consent.authorize("Labs stitch", {"pedidos": ["a", "b"]}, quantity=2, batch="lote-01")
        with self.assertRaisesRegex(ValueError, "2 envios") as e: lote()
        celular.liberar(str(e.exception).split("Código ")[1][:4], "pode"); lote()
        with self.assertRaises(ValueError): lote()


class Gastos(unittest.TestCase):
    def test_exact_estimated_unknown(self):
        self.assertTrue(gastos.previsao("Flow frames_video", 24).startswith("Exato: 24 créditos"))
        self.assertIn("0 créditos", gastos.previsao("Flow generate_image", 0))
        for pool in ("Gemini generate_image", "Gemini generate_video", "Muse generate_video"):
            self.assertTrue(gastos.previsao(pool).startswith("Estimado"), pool)
        for pool in ("Labs stitch", "Vids video", "API gemini_tts", "Muse generate_image", "Flow frames_video"):
            self.assertTrue(gastos.previsao(pool).startswith("Desconhecido"), pool)

    def test_broken_state_does_not_hide_the_result(self):
        self.assertIn("0 créditos", gastos.previsao("Flow generate_image", 0, estado=Mock(side_effect=OSError)))

    def test_every_plan_says_it(self):
        with patch.dict(pastas._current, name="exemplo"):
            for escolhas in ({}, {"quantidade": 4}, {"item_id": "a"}):
                self.assertIn("gasto_previsto", json.loads(server._plano("Gemini", "x", **escolhas)[0]))


if __name__ == "__main__":
    unittest.main()
