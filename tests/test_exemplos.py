"""Every example in the docs must still be a valid call. No browser, no network, no quota."""
import asyncio, inspect, json, os, re, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp_server"))
import consent, estilos, flow_driver as d, pastas, prompt_refiner as refiner, server
from PIL import Image

REFS = ROOT / "skills/google-flow/references"
CALLS = [json.loads(b) for b in re.findall(r"```json\n(.*?)```", (REFS / "EXEMPLOS.md").read_text(encoding="utf-8"), re.S)]


class Examples(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, GOOGLE_FLOW_MCP_HOME=str(self.home)))
        self.enterContext(patch.multiple(d, HOME=self.home, STATE=self.home / "state.json"))
        self.enterContext(patch.object(pastas, "SPLIT", False))
        self.enterContext(patch.object(pastas, "BASE", self.home / "out"))
        self.enterContext(patch.dict(pastas._current, name="exemplo"))

    def local(self, value):
        """The photos of the examples, made up here."""
        if isinstance(value, dict): return {k: self.local(v) for k, v in value.items()}
        if isinstance(value, list): return [self.local(v) for v in value]
        if isinstance(value, str) and value.startswith("C:/fotos/"):
            f = self.home / value.rsplit("/", 1)[1]
            f.write_bytes(b"") if f.suffix == ".mp4" else Image.new("RGB", (90, 160), "red").save(f)
            return str(f)
        return value

    def test_there_are_examples(self):
        self.assertGreater(len(CALLS), 12)

    def test_arguments_exist(self):
        for c in CALLS:
            fn = getattr(server, c["ferramenta"], None) or server.creations.google_criacoes
            if c["ferramenta"] == "google_estilos": continue
            inspect.signature(fn).bind(**c["argumentos"])
            self.assertFalse(c["argumentos"].get("executar"), "examples stay in plan mode")
            self.assertTrue(c["argumentos"].get("dry_run", True))

    def test_image_plans_are_accepted(self):
        seen = 0
        with patch.object(server, "_run", side_effect=AssertionError), patch.object(consent, "ask", side_effect=AssertionError):
            for c in CALLS:
                args = self.local(c["argumentos"])
                if c["ferramenta"] == "google_estilos":
                    estilos.salvar(args["nome"], args.get("cores"), args.get("fontes"), args.get("regras", ""))
                elif c["ferramenta"] in ("flow_generate_image", "flow_edit_image", "flow_zoom_out", "gemini_generate_image"):
                    r = json.loads(asyncio.run(getattr(server, c["ferramenta"])(**args))[0])
                    self.assertTrue(r.get("plano"), r); seen += 1
        self.assertGreaterEqual(seen, 6)

    def test_video_specs_are_complete(self):
        for c in CALLS:
            if c["ferramenta"] in ("flow_frames_video", "gemini_generate_video"):
                refiner.resolve("", c["argumentos"]["spec"], "video", anchored=c["ferramenta"] == "flow_frames_video")

    def test_links_and_package(self):
        packed = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["files"]
        for doc in [ROOT / "skills/google-flow/SKILL.md", *REFS.glob("*.md"), ROOT / "README.md"]:
            for link in re.findall(r"\]\((?!https?:|#)([^)#]+)", doc.read_text(encoding="utf-8")):
                self.assertTrue((doc.parent / link).exists(), f"{doc.name}: {link}")
        for doc in REFS.glob("*.md"):
            self.assertIn(f"skills/google-flow/references/{doc.name}", packed)

    def test_tools_named_in_the_docs_exist(self):
        index = (ROOT / "docs/FERRAMENTAS.md").read_text(encoding="utf-8")
        tools = set(re.findall(r"^\| `(\w+)`", index, re.M))
        for doc in [ROOT / "skills/google-flow/SKILL.md", *REFS.glob("*.md")]:
            used = set(re.findall(r"\b((?:flow|gemini|google|muse|vids|labs|video|studio|notebooklm|stitch|pomelli|review)_[a-z_]+)\(", doc.read_text(encoding="utf-8")))
            self.assertEqual(used - tools, set(), doc.name)


if __name__ == "__main__":
    unittest.main()
