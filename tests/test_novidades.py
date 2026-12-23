"""Novidades de dezembro/2026. Sem navegador, sem rede e sem cota."""
import os, sys, tempfile, time, unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
import consent, cotas_imagem as cotas, estilos, flow_driver as d, gemini_driver as g, google_catalog, pastas, router, server
from PIL import Image


class Cotas(unittest.TestCase):
    def test_window_starts_at_first_image(self):
        s, t = {}, 1_800_000_000
        cotas.anotar(s, "nb3", "1K", agora=t)
        cotas.anotar(s, "nb3", "2K", agora=t + 80000)
        r = cotas.resumo(s, t + 80001)["nano_banana_3"]
        self.assertEqual((r["restam_1k"], r["restam_2k"]), (147, 73))
        self.assertEqual(cotas.resumo(s, t + 86400)["nano_banana_3"]["restam_1k"], 150)

    def test_separate_pool_and_plan(self):
        s = {}
        cotas.anotar(s, "nb2.1", "1K", 3); cotas.anotar(s, "nb2lite", "1K")
        self.assertEqual(cotas.resumo(s)["nano_banana_2"]["restam"], 996)
        self.assertEqual(cotas.resumo(s)["nano_banana_3"]["restam_1k"], 150)
        with patch.dict(os.environ, GOOGLE_FLOW_MCP_PLANO="gratis"):
            self.assertEqual(cotas.resumo(s)["nano_banana_3"]["restam_2k"], 0)

    def test_suggestion_never_authorizes(self):
        use = lambda a, b: {"current_5h": {"used_pct": a}, "weekly": {"used_pct": b}}
        cheio = {}
        cotas.anotar(cheio, "nb3", "2K", 75)
        for state, gem, want in (({}, use(1, 1), "Flow"), (cheio, use(1, 1), "Gemini"), (cheio, use(90, 1), "Nenhum"),
                                 (cheio, {}, "Nenhum"), ({}, {}, "Flow")):
            r = cotas.sugerir(cotas.resumo(state), gem)
            self.assertEqual(r["sugestao"], want); self.assertFalse(r["autorizado"])


class Home(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, GOOGLE_FLOW_MCP_HOME=str(self.home / "h")))
        self.enterContext(patch.multiple(d, HOME=self.home, STATE=self.home / "state.json"))
        self.enterContext(patch.object(pastas, "SPLIT", False))
        self.enterContext(patch.object(pastas, "BASE", self.home / "out"))
        self.enterContext(patch.dict(pastas._current, name="exemplo"))
        self.ref = self.home / "ref.png"; Image.new("RGB", (20, 20), "red").save(self.ref)

    def test_style_round_trip(self):
        estilos.salvar("@Marca Um", ["verde #00D395"], ["Inter"], "fundo escuro", [str(self.ref)])
        self.ref.unlink()  # the style keeps its own copy
        texto, refs = estilos.aplicar("A poster.", "marca-um", ["foto.jpg"])
        self.assertIn("#00D395", texto); self.assertIn("last 1 attached", texto)
        self.assertEqual(refs[0], "foto.jpg"); self.assertTrue(Path(refs[1]).is_file())
        for bad in (dict(cores=["verde"]), dict(referencias=["nada.png"]), {}):
            with self.assertRaises(ValueError): estilos.salvar("x", **bad)
        with self.assertRaises(ValueError): estilos.aplicar("A", "outro")

    def test_broken_style_file_is_not_overwritten(self):
        f = estilos._file(); f.parent.mkdir(parents=True); f.write_text("{", encoding="utf-8")
        with self.assertRaises(ValueError): estilos.salvar("x", ["#000000"])
        self.assertEqual(f.read_text(encoding="utf-8"), "{")

    def test_real_transparency(self):
        clear, solid = self.home / "a.png", self.home / "b.png"
        im = Image.new("RGBA", (20, 20), (255, 0, 0, 255)); im.save(solid)
        im.putpixel((0, 0), (0, 0, 0, 0)); im.save(clear)
        self.assertTrue(g.Gemini._check_alpha({"files": [str(clear)]})["transparencia_real"])
        r = g.Gemini._check_alpha({"files": [str(clear), str(solid)]})
        self.assertFalse(r["transparencia_real"]); self.assertIn("b.png", r["conferir"]); self.assertNotIn("a.png", r["conferir"])

    async def test_partial_batch_is_returned_not_resent(self):
        o = g.Gemini(); o.page = MagicMock(); o.page.wait_for_timeout = AsyncMock()
        o.page.evaluate = AsyncMock(return_value=["a", "b"]); o._track = MagicMock()
        answers = MagicMock(); answers.count = AsyncMock(return_value=1)
        self.assertEqual(await o._wait_images(answers, 0, 4, time.monotonic() + 60, "x"), ["a", "b"])
        self.assertEqual(o.page.wait_for_timeout.await_count, 21)
        self.assertEqual(await o._wait_images(answers, 0, 2, time.monotonic() + 60, "x"), ["a", "b"])

    async def test_lost_image_keeps_chat_pending(self):
        import io
        b = io.BytesIO(); Image.new("RGB", (9, 9)).save(b, "PNG")
        o = g.Gemini(); o.page = MagicMock(url="https://gemini.google.com/app/abc123def456"); o._tracked = o.page.url
        g._set_pending(o.page.url, {"chat_url": o.page.url, "at": time.time()})
        o._fetch = AsyncMock(side_effect=[b.getvalue(), None])
        r = await o._save_images(["1", "2"], "pizza")
        self.assertEqual(len(r["files"]), 1); self.assertIn("gemini_recuperar", r["aviso"]); self.assertTrue(g.pending())
        o._fetch = AsyncMock(return_value=b.getvalue())
        self.assertEqual(len(set((await o._save_images(["1", "2"], "pizza"))["files"])), 2); self.assertFalse(g.pending())

    async def test_bad_input_never_opens_anything(self):
        prompt = ("Commercial photo of a pizza on a wooden table in a dark kitchen, centred composition, 50 mm lens, "
                  "warm side lighting at 3200 K, realistic style, no text.")
        with patch.object(server, "_run", side_effect=AssertionError):
            for call in (server.gemini_generate_image(prompt, executar=True, quantidade=11),
                         server.gemini_generate_image(prompt, executar=True, estilo="nao-existe"),
                         server.flow_generate_image(prompt, executar=True, modelo="pro"),
                         server.flow_generate_image(prompt, executar=True, estilo="nao-existe")):
                self.assertIn("error", (await call)[0])
            self.assertIn("error", await server.google_conferir_tela("https://exemplo.com"))

    async def test_screen_check_needs_no_approval(self):
        cm = MagicMock(); cm.return_value.__aenter__ = AsyncMock(return_value=MagicMock(inspect_ui=AsyncMock(return_value={"envios": 0})))
        cm.return_value.__aexit__ = AsyncMock(return_value=None); cm.__name__ = "Gemini"
        with patch.object(server, "Gemini", cm), patch.object(consent, "ask", side_effect=AssertionError):
            self.assertEqual((await server.google_conferir_tela())["envios"], 0)


class Text(unittest.TestCase):
    def test_model_names(self):
        for text, key in (("Nano Banana 3arrow_drop_down", "nb3"), ("Nano Banana 2.1", "nb2.1"), ("🍌 Nano Banana 2 Lite", "nb2lite")):
            self.assertEqual([k for k, rx in d.IMAGE_MODELS.items() if rx.search(text)], [key])
        self.assertFalse(d.IMAGE_MODELS["nb3"].search("Nano Banana 3.1"))
        self.assertEqual(set(d.IMAGE_MODELS), set(cotas.MODELOS))

    def test_request_line(self):
        self.assertEqual(g.image_request("x", "1:1"), "Generate an image (1:1 aspect ratio): x")
        self.assertIn("4 separate images", g.image_request("x", "1:1", 4)); self.assertIn("alpha", g.image_request("x", "1:1", 1, True))

    def test_continuous_approval_does_not_grow(self):
        one, ten = ({"parametros": {"quantidade": n}} for n in (1, 10))
        self.assertNotEqual(consent.approval_key("Gemini", one, 0, None), consent.approval_key("Gemini", ten, 0, None))

    def test_router_and_catalog(self):
        self.assertEqual(router.route("logo com fundo transparente")["tool"], "gemini")
        self.assertEqual(router.route("foto de prato no Nano Banana")["tool"], "flow")
        tools = {}
        reg = MagicMock(); reg.tool.return_value = lambda f: tools.setdefault(f.__name__, f)
        google_catalog.register(reg)
        only = tools["google_recursos"]("novidades")
        self.assertIn("Nano Banana 3", only["novidades"]); self.assertNotIn("cli", only); self.assertNotIn("labs", only)


if __name__ == "__main__":
    unittest.main()
