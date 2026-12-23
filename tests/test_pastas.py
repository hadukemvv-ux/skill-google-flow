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

    def test_store_audio(self):
        src = pastas.BASE / "Baixados"; src.mkdir()
        song = src / "Trilha do Verão.mp3"; song.write_bytes(b"a")
        with self.assertRaisesRegex(ValueError, "Projeto não definido"):
            pastas.store_audio(song)
        pastas.set_project("Exemplo")
        audio = pastas.BASE / "exemplo" / "audio"
        self.assertEqual(pastas.store_audio(song), (audio / "musicas" / song.name, "musica", True))
        self.assertFalse(pastas.store_audio(song)[2])  # same content: no second copy
        song.write_bytes(b"b")
        self.assertEqual(pastas.store_audio(song)[0].name, "Trilha do Verão-2.mp3")
        self.assertEqual((audio / "musicas" / song.name).read_bytes(), b"a")
        self.assertTrue(song.exists())
        for name, kind, folder in (("minha voz.wav", "narracao", audio), ("whoosh.wav", "efeito", audio / "efeitos")):
            (src / name).write_bytes(b"x")
            self.assertEqual(pastas.store_audio(src / name)[:2], (folder / name, kind))
        (src / "Taste of Home.wav").write_bytes(b"x")
        with self.assertRaisesRegex(ValueError, "Pergunte"):
            pastas.store_audio(src / "Taste of Home.wav")
        self.assertEqual(pastas.store_audio(src / "Taste of Home.wav", "Música")[1], "musica")
        (src / "a.txt").write_bytes(b"x")
        with self.assertRaises(ValueError):
            pastas.store_audio(src / "a.txt", "musica")

    def test_kind_for_ext(self):
        self.assertEqual(pastas.kind_for_ext("mp4"), "video")
        self.assertEqual(pastas.kind_for_ext(".png"), "imagem")
        self.assertEqual(pastas.kind_for_ext("wav"), "audio")


if __name__ == "__main__":
    unittest.main(verbosity=2)
