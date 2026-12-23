import asyncio
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch, Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
import consent as c
import control_batch as b
import pastas


class Control(unittest.IsolatedAsyncioTestCase):
    def test_active_count_private(self):
        with patch(
            "consent.subprocess.run",
            return_value=Mock(stdout=json.dumps(dict(mode="all", caps=[20] * 5))),
        ):
            c.authorize("API gemini_tts", {"modelo": "x", "texto": "conteúdo privado"})
        status = c.status()
        self.assertEqual(status["aprovacoes_continuas_ativas"], 1)
        self.assertNotIn("conteúdo privado", json.dumps(status, ensure_ascii=False))
        c.revoke()
        self.assertEqual(c.active_count(), 0)

    def test_next_ten_projects(self):
        self.save([30] * 5, keys=c.scopes("Labs stitch", "other", 1))
        with patch(
            "consent.subprocess.run",
            return_value=Mock(stdout=json.dumps(dict(mode="ten", caps=[30] * 5))),
        ) as ui:
            c.authorize("Labs stitch", {})
            ui.side_effect = TimeoutError
            for _ in range(10):
                c.authorize("Labs stitch", {}, project="other")
            self.assertEqual(ui.call_count, 1)
            self.assertEqual(c.active_count(), 0)
            with self.assertRaises(ValueError):
                c.authorize("Labs stitch", {})
            self.assertEqual(c.listing(self.keys)[0]["used"], 11)

    def test_scope_expiry_revoke(self):
        with patch(
            "consent.subprocess.run",
            return_value=Mock(stdout=json.dumps(dict(mode="all", caps=[20] * 5))),
        ) as ui:
            c.authorize("API gemini_tts", {"modelo": "x"})
            ui.side_effect = TimeoutError
            c.authorize("API gemini_tts", {"modelo": "x"})
            for pool, model, project in [
                ("Labs stitch", "x", "demo"),
                ("API gemini_tts", "y", "demo"),
                ("API gemini_tts", "x", "new"),
            ]:
                with self.assertRaises(ValueError):
                    c.authorize(pool, {"modelo": model}, project=project)
            with (
                patch.object(c, "day", return_value="2099-01-01"),
                self.assertRaises(ValueError),
            ):
                c.authorize("API gemini_tts", {"modelo": "x"})
            c.revoke()
            with self.assertRaises(ValueError):
                c.authorize("API gemini_tts", {"modelo": "x"})

    def test_ceiling_and_batch(self):
        with patch(
            "consent.subprocess.run",
            return_value=Mock(stdout=json.dumps(dict(mode="all", caps=[2] * 5))),
        ) as ui:
            c.authorize("Labs stitch", {})
            with self.assertRaises(ValueError):
                c.authorize("Labs stitch", {}, batch="b")
            c.authorize("Labs stitch", {})
            ui.side_effect = TimeoutError
            with self.assertRaises(ValueError):
                c.authorize("Labs stitch", {})
            self.assertEqual(c.listing(self.keys)[0]["used"], 2)

    def setUp(self):
        self.enterContext(patch.dict(pastas._current, name="exemplo"))
        self.home = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(c, "DB", self.home / "limits.sqlite3"))
        self.enterContext(pastas.downloading("demo"))
        self.keys = c.scopes("Labs stitch", "demo", 1)

    def save(self, values, charge=False, keys=None, batch=None):
        c.update(
            c.listing(keys or self.keys),
            values,
            c.day(),
            reserve_now=charge,
            batch=batch,
        )

    def test_migration(self):
        c.reserve(c.month(), {"Labs stitch": (1, 500), c.TOTAL: (2, 500)})
        rows = c.listing(self.keys)
        self.assertEqual([r["used"] for r in rows], [0, 2, 0, 1, 0])
        self.save([10, 500, 5, 500, 3])
        self.assertEqual([r["used"] for r in c.listing(self.keys)], [0, 2, 0, 1, 0])

    def test_project_across_services(self):
        self.save([5, 10, 5, 10, 1], True)
        with self.assertRaises(ValueError):
            self.save([5, 10, 5, 10, 1], True, c.scopes("Labs notebooklm", "demo", 1))
        self.assertEqual(c.listing(self.keys)[0]["used"], 1)

    def test_recurrence(self):
        self.save([5, 10, 5, 10, 2], True)
        with patch("consent.day", return_value="2099-03-02"):
            self.assertEqual([r["used"] for r in c.listing(self.keys)], [0, 1, 0, 1, 1])
            with patch("consent.month", return_value="2099-03"):
                self.assertEqual(
                    [r["cap"] for r in c.listing(self.keys)], [5, 10, 5, 10, 2]
                )
                self.assertEqual(sum(r["used"] for r in c.listing(self.keys)), 0)

    def test_stale_and_zero(self):
        rows = c.listing(self.keys)
        self.save([5, 10, 0, 10, 2])
        with self.assertRaises(ValueError):
            c.update(rows, [5] * 5, c.day(), reserve_now=True)
        with self.assertRaises(ValueError):
            self.save([5, 10, 0, 10, 2], True)
        self.assertEqual(sum(r["used"] for r in c.listing(self.keys)), 0)

    def test_credit_rollback(self):
        keys = c.scopes("Flow vídeo", "demo", 1, 10, "2099-01-01")
        with self.assertRaises(ValueError):
            self.save([5, 10, 5, 10, 2, 9, 50], True, keys)
        self.assertEqual(c.status()["reservas"], {})

    def test_replay(self):
        self.save([10] * 5, True, batch="once")
        with self.assertRaises(ValueError):
            self.save([10] * 5, True, batch="once")
        self.assertEqual(c.listing(self.keys)[0]["used"], 1)

    async def test_batch(self):
        args = ("stitch", "demo", "teste-1", ["A", "B"])
        self.assertEqual((await b.google_lote(*args))["envios"], 0)

        async def fake(text, executar=False):
            plan = b.labs.brief("stitch", text, "Novo design")
            if not executar:
                return plan
            pedido = {k: plan[k] for k in ("comando", "servico", "destino")}
            await c.ask("Labs stitch", {"pedido": pedido})
            with self.assertRaises(ValueError):
                await c.ask("Labs stitch", {"pedido": pedido})
            return dict(envios=1)

        with (
            patch.object(b.labs, "stitch_design", fake),
            patch(
                "consent.subprocess.run", return_value=Mock(stdout=json.dumps([2] * 5))
            ) as ui,
        ):
            report = await b.google_lote(*args, executar=True)
            self.assertEqual(report["cliques_confirmados"], 2)
            ui.assert_called_once()
            self.assertEqual(c.listing(self.keys)[0]["used"], 2)

    async def test_batch_wrong_item(self):
        async def fake(text, executar=False):
            if not executar:
                return b.labs.brief("stitch", text, "Novo design")
            await c.ask("Labs stitch", {"pedido": {"comando": "other"}})

        with (
            patch.object(b.labs, "stitch_design", fake),
            patch(
                "consent.subprocess.run", return_value=Mock(stdout=json.dumps([2] * 5))
            ),
        ):
            report = await b.google_lote(
                "stitch", "demo", "test", ["A", "B"], executar=True
            )
            self.assertEqual(report["nao_iniciados"], 1)
            self.assertEqual(report["cliques_confirmados"], 0)
