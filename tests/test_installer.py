"""Offline tests for the installer. Only writes to a temporary tree."""
from contextlib import ExitStack
import json
from pathlib import Path
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "installer"))
import install as app


class TestInstaller(unittest.TestCase):
    def setUp(self):
        stack = self.enterContext(ExitStack())
        home = Path(stack.enter_context(tempfile.TemporaryDirectory())) / "meu perfil ç"
        base = home / ".google-flow-mcp"
        codex = home / ".codex"
        stack.enter_context(patch.multiple(
            app, HOME=home, BASE=base, ENV=base / "env", PYTHON=base / "env/Scripts/python.exe",
            SERVER=base / "mcp_server/server.py", CODEX=codex, CONFIG=codex / "config.toml",
            CLAUDE=home / ".claude", RECEIPT=base / "npx-files.json"))

    def test_new_config_preserves_original(self):
        original = b'# settings\r\n[mcp_servers.other]\r\ncommand = "other"'
        app.CODEX.mkdir(parents=True)
        app.CONFIG.write_bytes(original)
        values, _ = app.codex_plan()
        with app.transaction({app.CONFIG: values}):
            content = app.CONFIG.read_bytes()
            self.assertTrue(content.startswith(original))
            entry = tomllib.loads(content.decode())["mcp_servers"]["google-flow"]
            self.assertEqual(entry["tool_timeout_sec"], 900)
            self.assertEqual(entry["args"], ["-B", str(app.SERVER)])
            self.assertEqual(app.codex_plan(), (None, str(app.PYTHON)))

    def test_refuse_conflicts(self):
        app.CODEX.mkdir(parents=True)
        for orig in (b'[mcp_servers.google-flow]\ncommand="unrelated"\n', b'[invalid'):
            app.CONFIG.write_bytes(orig)
            with self.assertRaises(app.Problem):
                app.codex_plan()
            self.assertEqual(app.CONFIG.read_bytes(), orig)

    def test_both_agents_and_idempotence(self):
        agents = ["codex", "claude"]
        app.BASE.mkdir(parents=True)
        marker = app.BASE / "untouched"
        marker.write_bytes(b"private")
        with app.transaction(app.plan_files(agents)):
            self.assertEqual(app.plan_files(agents), {})
            for parent in (app.CLAUDE, app.CODEX):
                skill = parent / "skills/google-flow"
                self.assertTrue((skill / "references/FINDINGS.md").is_file())
                self.assertEqual("SendUserFile" in (skill / "SKILL.md").read_text("utf-8"),
                                 parent == app.CLAUDE)
            self.assertEqual(marker.read_bytes(), b"private")
            self.assertEqual(app.SERVER.read_bytes(), (app.ROOT / "mcp_server/server.py").read_bytes())

    def test_preserve_local_edits(self):
        with app.transaction(app.plan_files(["codex"])):
            app.SERVER.write_text("# local", encoding="utf-8")
            with self.assertRaises(app.Problem):
                app.plan_files(["codex"])
            self.assertEqual(app.SERVER.read_bytes(), b"# local")

    def test_rollback_and_concurrent_change(self):
        app.CODEX.mkdir(parents=True)
        app.CONFIG.write_bytes(b"original")
        with self.assertRaises(app.Problem):
            with app.transaction({app.CONFIG: (b"original", b"new"), app.SERVER: (None, b"test")}):
                raise app.Problem("simulated failure")
        self.assertEqual(app.CONFIG.read_bytes(), b"original")
        self.assertFalse(app.SERVER.exists())
        with self.assertRaises(app.Problem):
            app.replace(app.CONFIG, b"stale", b"replacement")
        self.assertEqual(app.CONFIG.read_bytes(), b"original")

    def test_package_metadata(self):
        pkg = json.loads((app.ROOT / "package.json").read_text("utf-8"))
        self.assertTrue((app.ROOT / pkg["bin"]["google-flow-mcp"]).is_file())
        self.assertFalse({"install", "postinstall", "preinstall"} & set(pkg.get("scripts", {})))
        self.assertNotIn("tests", pkg["files"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
