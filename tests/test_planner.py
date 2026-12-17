import sys
import unittest
from pathlib import Path
from typing import get_args
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
from planner import ROUTES, Task, google_planejar


class PlannerTests(unittest.TestCase):
    def test_never_dispatch(self):
        self.assertEqual(set(get_args(Task)), set(ROUTES))
        with patch("subprocess.run", side_effect=AssertionError), patch("socket.socket", side_effect=AssertionError):
            for task in ROUTES:
                result = google_planejar(task)
                self.assertFalse(result["autorizado"])
                self.assertEqual((result["envios"], result["reservas"]), (0, 0))
                self.assertTrue(result["opcoes"])
                for option in google_planejar(task, somente_local=True)["opcoes"]:
                    self.assertEqual(option["tipo"], "local")

    def test_projection_is_not_authorization(self):
        result = google_planejar("video", False, 100, 12, 20, 2)
        self.assertEqual(result["simulacao_flow"]["saldo_projetado"], 76)
        self.assertFalse(result["simulacao_flow"]["cabe_no_teto"])
        self.assertFalse(google_planejar("video", False, 12, 12, 12)["autorizado"])

    def test_invalid_or_unsupported(self):
        for args in (("video", True, 100, 10, 20), ("video", False, 100, -1, 20),
                     ("video", False, 100, 10), ("video", False, 100, 10, 20, 0),
                     ("musica", False, 100, 10, 20), ("qualquer",)):
            with self.assertRaises(ValueError):
                google_planejar(*args)
