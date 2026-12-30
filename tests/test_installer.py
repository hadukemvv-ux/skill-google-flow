"""Offline tests for the installer. Only writes to a temporary tree."""
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from io import StringIO
import os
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
        stack.enter_context(patch.dict(os.environ, {}, clear=True))
        stack.enter_context(patch("clients.shutil.which", return_value=None))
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
                for doc in ("VIDS.md","LIMITES.md","ESTUDIOS.md", "LABS-CLI.md","CENTRAL.md","EXEMPLOS.md","ERROS.md","MUSE.md","PRODUTO.md","FERRAMENTAS.md"):
                    self.assertTrue((skill / "references" / doc).is_file())
                self.assertIn("google_opcoes",(skill/"SKILL.md").read_text("utf-8"))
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

    def test_local_section_already_in_the_new_version_is_not_lost(self):
        title = "## Proteção contra envios involuntários"
        new = app.skill("claude"); section = new[new.index(title.encode()):]
        path = app.CLAUDE / "skills/google-flow/SKILL.md"; path.parent.mkdir(parents=True); app.BASE.mkdir(parents=True)
        base = "# skill antiga\n\n## Uso\n\ntexto antigo\n".encode()
        app.RECEIPT.write_text(json.dumps({"files": {str(path): app.digest(base)}}), encoding="utf-8")
        for eol in (b"\n", b"\r\n"):
            path.write_bytes((base + b"\n" + section).replace(b"\n", eol))
            self.assertIn(title.encode(), app.plan_files(["claude"])[path][1])
        for changed in (base + b"\n" + section + b"- regra so minha\n", base.replace(b"antigo", b"meu") + b"\n" + section):
            path.write_bytes(changed)
            with self.assertRaises(app.Problem): app.plan_files(["claude"])

    def test_untouched_old_version_updates_even_out_of_the_receipt(self):
        path = app.SERVER.parent / "creations.py"; path.parent.mkdir(parents=True)
        old = b"versao antiga\n"
        with patch.object(app, "published", side_effect=lambda p, data: data == old):
            path.write_bytes(old); self.assertIn(path, app.plan_files([]))
            path.write_bytes(old + b"minha edicao\n")
            with self.assertRaises(app.Problem): app.plan_files([])

    def test_published_list_knows_real_versions_and_not_edits(self):
        known = json.loads((app.ROOT / "installer/publicados.json").read_text("utf-8"))
        self.assertGreater(len(known["server.py"]), 5); self.assertGreater(len(known["creations.py"]), 1)
        self.assertFalse(app.published(Path("creations.py"), b"# local")); self.assertFalse(app.published(Path("outro.py"), b""))

    def test_equal_files_enter_the_receipt(self):
        path = app.SERVER.parent / "creations.py"; path.parent.mkdir(parents=True)
        path.write_bytes((app.ROOT / "mcp_server/creations.py").read_bytes())
        plan = app.plan_files([]); self.assertNotIn(path, plan)
        self.assertIn(str(path), json.loads(plan[app.RECEIPT][1])["files"])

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


    def invoke(self, *args):
        out, err = StringIO(), StringIO()
        with patch.object(sys, "argv", ["google-flow-mcp", *args]), \
                redirect_stdout(out), redirect_stderr(err), patch.object(app, "prerequisites"), \
                patch.object(app, "prepare_python"), patch.object(app, "verify"), patch.object(app.subprocess, "run") as launch:
            app.main()
        self.launch=launch
        return out.getvalue(), err.getvalue()

    def test_desktop_requires_dialog(self):
        with patch.object(app.sys, "stdin") as entrada:
            entrada.isatty.return_value = True
            self.invoke("install","--agent","generic")
            self.assertEqual(self.launch.call_args.args[0][-2:],["--shortcut","ask"])
            entrada.isatty.return_value = False  # run by an agent: no window may wait for a person
            self.invoke("install","--agent","generic")
            self.launch.assert_not_called()
            self.invoke("install","--agent","generic","--shortcut","ask")
            self.assertEqual(self.launch.call_args.args[0][-2:],["--shortcut","ask"])
        self.invoke("install","--agent","generic","--shortcut","no")
        self.launch.assert_not_called()
        self.invoke("doctor","--agent","generic")
        self.launch.assert_not_called()
        with patch.object(app.subprocess,"Popen") as panel:
            self.invoke("panel")
            self.assertTrue(panel.call_args.args[0][-1].endswith("control_center.py"))

    def test_detect_profiles_and_choose(self):
        self.assertEqual(app.choose(app.clients(), None), ["generic"])
        self.assertIn("generic", self.invoke("detect")[0])
        for name in (".cursor", ".kiro", ".codeium/windsurf", ".gemini/antigravity",
                     ".copilot", ".codex/sessions", "AppData/Roaming/Claude"):
            (app.HOME / name).mkdir(parents=True)
        for f in ("AppData/Roaming/Code/User/settings.json", ".gemini/settings.json",
                  ".config/opencode/opencode.jsonc"):
            path = app.HOME / f
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"{}")
        with patch("clients.shutil.which", side_effect=lambda x: x == "claude"):
            reg = app.clients()
            self.assertEqual(set(app.choose(reg, ["auto"])), set(reg) - {"generic"})
            self.assertEqual(app.choose(reg, ["both", "codex", "cursor"]), ["codex", "claude", "cursor"])
            with self.assertRaises(app.Problem):
                app.choose(reg, ["auto", "claude"])

    def test_vscode_copilot_shared_config(self):
        (app.HOME / ".vscode/extensions/github.copilot-chat-1.0.0").mkdir(parents=True)
        with patch("clients.shutil.which", side_effect=lambda x: x == "code"):
            self.assertEqual(app.choose(app.clients(), None), ["copilot"])

    def test_no_agent_and_stdio_export(self):
        output, _ = self.invoke("install")
        config = json.loads(self.invoke("config")[0])
        self.assertIn(json.dumps(config, ensure_ascii=False, indent=2), output)
        self.assertEqual(config["mcpServers"]["google-flow"]["command"], str(app.PYTHON))
        self.assertTrue((app.BASE / "skills/google-flow/SKILL.md").exists())
        self.assertFalse(app.CONFIG.exists())
        self.assertNotIn("SendUserFile", app.skill("generic").decode())

    def test_jsonc_roundtrip(self):
        orig = b'\xef\xbb\xbf{\r\n// untouched\r\n"url":"https://x/a,}/*b*/", "mcpServers":{' \
               b'/* keep */ "other":{"args":["a\\\"b",]},},}'
        new = app.merge(orig, "mcpServers", app.PYTHON, app.SERVER)
        self.assertTrue(new.startswith(orig.split(b"/* keep */")[0]))
        self.assertTrue(new.endswith(b"/* keep */" + orig.split(b"/* keep */")[1]))
        self.assertNotIn(b"\n", new.replace(b"\r\n", b""))
        self.assertIsNone(app.merge(new, "mcpServers", app.PYTHON, app.SERVER))

    def test_formats(self):
        for style in ("copilot", "servers", "mcpServers", "opencode", "gemini"):
            raw = app.merge(None, style, app.PYTHON, app.SERVER)
            self.assertEqual(json.loads(raw), app.snippet(style, app.PYTHON, app.SERVER))
            self.assertIsNone(app.merge(raw, style, app.PYTHON, app.SERVER))
        old = b'{"mcp":{"other":{"type":"local"}}}'
        self.assertIn("google-flow", json.loads(app.merge(old, "opencode", app.PYTHON, app.SERVER))["mcp"])
        self.assertEqual(json.loads(self.invoke("config", "--format", "servers")[0])
                         ["servers"]["google-flow"]["type"], "stdio")

    def test_bad_files(self):
        client = app.clients()["cursor"]
        client.config.parent.mkdir(parents=True)
        for original in (b'[]', b'{', b'{"mcpServers":[]}', b'{"a":0,"a":0}',
                         b'{"mcpServers":{"google-flow":{"disabled":true}}}'):
            client.config.write_bytes(original)
            with self.assertRaises(app.Problem):
                app.json_plan(client)
            self.assertEqual(client.config.read_bytes(), original)

    def test_custom_path(self):
        path = app.HOME / "meu cliente.jsonc"
        args = ["--config", str(path), "--format", "servers"]
        self.invoke("install", *args, "--dry-run")
        self.assertFalse(app.HOME.exists())
        self.invoke("install", *args)
        self.assertIn("google-flow", json.loads(path.read_bytes())["servers"])
        self.invoke("doctor", *args)
        self.assertIn("já atualizada", self.invoke("install", *args)[0])

    def test_conflicts_are_local_in_auto(self):
        reg = app.clients()
        cursor = reg["cursor"].config
        cursor.parent.mkdir(parents=True)
        cursor.write_bytes(b'{"mcpServers":{"google-flow":{"url":"https://other"}}}')
        (app.HOME / ".kiro").mkdir()
        self.assertIn("Ignorado (cursor)", self.invoke("install")[1])
        self.assertIn("https://other", cursor.read_text())
        self.assertTrue(reg["kiro"].config.exists())
        self.assertFalse((reg["cursor"].skills / "google-flow").exists())
        with self.assertRaises(app.Problem):
            self.invoke("install", "--agent", "cursor")
        with self.assertRaises(app.Problem):
            self.invoke("doctor")

    def test_phone_mode_only_on_request(self):
        def asked(): return [c.args[0][-2:] for c in self.launch.call_args_list if "celular.py" in str(c)]
        self.invoke("install", "--agent", "generic"); self.assertEqual(asked(), [])
        self.invoke("install", "--agent", "generic", "--aprovar", "chat"); self.assertEqual(asked(), [["--aprovar", "chat"]])

    def test_procedures_are_linked_distributed_and_installed(self):
        pkg = json.loads((app.ROOT / "package.json").read_text("utf-8"))
        clients = app.clients()
        for agent in ("codex", "claude", "generic"):
            dest = clients[agent].skills / "google-flow"
            files = app.payload([agent], clients)
            guide = files[dest / "SKILL.md"].decode("utf-8")
            self.assertIn("google_onde_criar", guide)
            self.assertEqual("SendUserFile" in guide, agent == "claude")
            self.assertEqual("Entrega no Codex" in guide, agent == "codex")
            for name in ("ESCOLHA.md", "ORGANIZACAO.md", "YOUTUBE.md", "PRODUCAO.md", "MANUTENCAO.md"):
                relative = "references/" + name
                source = "skills/google-flow/" + relative
                self.assertIn(source, pkg["files"])
                self.assertIn("](" + relative + ")", guide)
                self.assertEqual(files[dest / relative], (app.ROOT / source).read_bytes())

    def test_upgrade_adds_procedures_once_and_protects_local_changes(self):
        guide = app.CODEX / "skills/google-flow/SKILL.md"
        guide.parent.mkdir(parents=True)
        app.BASE.mkdir(parents=True)
        old = b"# Guia anterior\n"
        guide.write_bytes(old)
        app.RECEIPT.write_text(json.dumps({"files": {str(guide): app.digest(old)}}), encoding="utf-8")
        with app.transaction(app.plan_files(["codex"])):
            self.assertEqual(guide.read_bytes(), app.skill("codex"))
            self.assertEqual(app.plan_files(["codex"]), {})
            for path in (guide, guide.parent / "references/ESCOLHA.md"):
                original = path.read_bytes()
                local = original + b"\nMinha alteracao particular.\n"
                path.write_bytes(local)
                with self.assertRaises(app.Problem) as error:
                    app.plan_files(["codex"])
                self.assertIn(str(path), str(error.exception))
                self.assertEqual(path.read_bytes(), local)
                path.write_bytes(original)

    def test_package_metadata(self):
        pkg = json.loads((app.ROOT / "package.json").read_text("utf-8"))
        self.assertTrue((app.ROOT / pkg["bin"]["google-flow-mcp"]).is_file())
        self.assertFalse({"install", "postinstall", "preinstall"} & set(pkg.get("scripts", {})))
        self.assertIn("installer/clients.py", pkg["files"])
        self.assertNotIn("tests", pkg["files"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
