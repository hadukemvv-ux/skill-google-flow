"""python -B tests/test_pastas.py"""
import os, sys, tempfile, unittest
from pathlib import Path

from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
import pastas  # noqa: E402


class T(unittest.TestCase):
    def setUp(self):
        root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.multiple(pastas,BASE=root,SPLIT=False,_current={"name":None}))

    def test_slug(self):
        self.assertEqual(pastas.slug("Pizzas Brisa do Mar"), "pizzas-brisa-do-mar")
        self.assertEqual(pastas.slug("Sol's Açaí & Gelato"), "sol-s-acai-gelato")

    def test_routes_by_kind_and_project(self):
        pastas._current["name"] = None
        self.assertEqual(pastas.out_dir("video").parent.name, "_sem-projeto")
        with self.assertRaisesRegex(ValueError, "Nada enviado"):
            pastas.require_project()
        pastas.set_project("Exemplo Food")
        self.assertEqual(pastas.require_project(), "exemplo-food")
        self.assertEqual(pastas.out_dir("imagem"), pastas.BASE / "exemplo-food" / "imagens")
        self.assertEqual(pastas.out_dir("montagem").name, "montagens")
        self.assertIn("exemplo-food", pastas.projects())

    def test_split(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            photos, clips = Path(tmp) / "Pictures", Path(tmp) / "Videos"
            with patch.multiple(pastas, SPLIT=True, PICTURES=photos, VIDEOS=clips):
                with pastas.downloading("Example"):
                    for kind, folder in pastas.KINDS.items():
                        root = photos if kind in ("imagem", "quadro", "conferencia") else clips
                        expected = "brutos" if kind == "video" else folder
                        self.assertEqual(pastas.out_dir(kind), root / "example" / expected)
                    self.assertIn("example", pastas.projects())

    def test_kind_for_ext(self):
        self.assertEqual(pastas.kind_for_ext("mp4"), "video")
        self.assertEqual(pastas.kind_for_ext(".png"), "imagem")
        self.assertEqual(pastas.kind_for_ext("wav"), "audio")


if __name__ == "__main__":
    unittest.main(verbosity=2)
