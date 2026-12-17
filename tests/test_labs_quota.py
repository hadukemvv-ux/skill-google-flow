import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
import labs_quota as q
from quota_readers import google_barras


class QuotaTests(unittest.IsolatedAsyncioTestCase):
    def test_stitch(self):
        self.assertEqual(q.stitch("11", "100")["restantes_calculados"], 89)
        for pair in [(0, 0), (101, 100), (None, 100)]:
            self.assertEqual(q.stitch(*pair)["estado"], "desconhecido")

    def test_notebook(self):
        rows = q.notebook(
            "Utilização atual da IA\n0% usado\nÉ reposto às 15:00\nLimite semanal\n21% usado"
        )["janelas"]
        self.assertEqual(rows["atual"]["usado_pct"], 0)
        self.assertEqual(rows["semanal"]["usado_pct"], 21)
        self.assertEqual(
            q.notebook("Limite semanal\n101% usado")["estado"], "desconhecido"
        )

    def test_credit_history_is_not_balance(self):
        self.assertEqual(q.music("Gifted 12 credits")["estado"], "desconhecido")
        self.assertEqual(q.music("0 credits")["creditos_disponiveis"], 0)
        self.assertEqual(q.pomelli("Free\n50%")["estado"], "desconhecido")

    async def test_sources(self):
        with patch.object(q, "read", new_callable=AsyncMock, return_value={}) as reader:
            for key in ["labs", *q.URLS]:
                self.assertEqual((await google_barras(key))["envios"], 0)
                reader.assert_awaited_with(key)
            with self.assertRaises(ValueError):
                await google_barras("private")
