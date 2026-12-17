import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
import creations as lib


class Catalog(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        self.root = folder / "library"
        self.enterContext(patch.multiple(lib.pastas, BASE=self.root, SPLIT=False))
        self.enterContext(patch.object(lib, "DB", folder / "test.db"))

    def asset(self, name):
        p = self.root / "cliente" / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"example")
        return p

    def test_provenance(self):
        for item in [
            "gemini_video_1.mp4",
            "muse_1.png",
            "flow_music_one.mp3",
            "ai-studio-cover.jpg",
            "unnamed.webp",
            "20261010-123123_food_test_1.jpg",
        ]:
            self.asset(item)
        data = lib.google_criacoes()
        self.assertEqual(data["total"], 6)
        self.assertEqual(
            {x["origem"] for x in data["itens"]},
            {"Gemini", "Muse", "Flow Music", "Google AI Studio", "Flow", lib.UNKNOWN},
        )

    def test_favorite(self):
        f = self.asset("demo.png")
        row = lib.google_criacoes()["itens"][0]
        lib.update(row["id"], "Google AI Studio", True)
        self.assertEqual(
            lib.google_criacoes(origem="Google AI Studio", favoritos=True)["total"], 1
        )
        self.assertEqual(lib.google_criacao(row["id"])["evidencia"], "manual")
        f.unlink()
        self.assertEqual(lib.google_criacoes()["total"], 0)

    def test_capture(self):
        p = self.asset("test.mp4")
        lib.capture(
            "Flow",
            "frames_video",
            {"prompt": "Teste muito curto"},
            {"files": [str(p)], "credits_cost": 0, "model": "teste"},
            "https://labs.google/fx/project/abc?token=secret",
        )
        row = lib.google_criacoes(busca="curto", tipo="video", projeto="cliente")[
            "itens"
        ][0]
        self.assertNotIn("prompt", row)
        self.assertEqual(row["creditos"], 0)
        self.assertEqual(row["original"], "https://labs.google/fx/project/abc")
        self.assertEqual(lib.google_criacao(row["id"])["prompt"], "Teste muito curto")

    def test_scope(self):
        self.asset("quadros/frame.png")
        self.asset("passwords.txt")
        self.assertEqual(lib.google_criacoes()["total"], 0)
        self.assertEqual(lib.google_criacoes(incluir_apoio=True)["total"], 1)
        self.assertIsNone(lib.original("https://labs.google.example.org/a"))
        self.assertIsNone(lib.original("file:///C:/example"))
        with self.assertRaises(ValueError):
            lib.google_criacao("../../example")
