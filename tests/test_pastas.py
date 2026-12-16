"""python -B tests/test_pastas.py"""
import os, sys, tempfile, unittest
from pathlib import Path

os.environ["GOOGLE_FLOW_MCP_OUT"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
import pastas  # noqa: E402


class T(unittest.TestCase):
    def test_slug(self):
        self.assertEqual(pastas.slug("Pizzas Lá de Casa"), "pizzas-la-de-casa")
        self.assertEqual(pastas.slug("Levi's Açaí & Gelato"), "levi-s-acai-gelato")

    def test_routes_by_kind_and_project(self):
        pastas._current["name"] = None
        self.assertEqual(pastas.out_dir("video").parent.name, "_sem-projeto")
        pastas.set_project("Trindade Food")
        self.assertEqual(pastas.out_dir("imagem"), pastas.BASE / "trindade-food" / "imagens")
        self.assertEqual(pastas.out_dir("montagem").name, "montagens")
        self.assertIn("trindade-food", pastas.projects())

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
