"""No account, no live navigation, no paid operations."""

import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
import labs_driver as labs


class LabSafety(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.p = MagicMock(url=labs.URLS["flow_music"])
        self.p.wait_for_timeout = AsyncMock()
        self.p.locator.return_value.inner_text = AsyncMock(return_value="Studio")
        self.field = AsyncMock()
        self.field.count.return_value = 1
        self.field.is_editable.return_value = True
        self.field.evaluate.side_effect = ["", "", "Teste"]
        self.btn = AsyncMock()
        self.btn.count.return_value = 1
        self.btn.is_enabled.return_value = True
        self.confirm = self.enterContext(
            patch("labs_driver.consent.ask", new_callable=AsyncMock)
        )

    async def send(self):
        plan = labs.brief("flow_music", "Teste", "studio")
        return await labs.single_send(
            "flow_music", self.p, self.p, self.field, self.btn, plan
        )

    def test_no_navigation_from_untrusted_links(self):
        for url in [
            "https://www.flowmusic.app.invalid/",
            "http://www.flowmusic.app/",
            "https://www.flowmusic.app@example.org/",
            "file:///local",
            "javascript:alert(1)",
        ]:
            self.assertFalse(labs.trusted("flow_music", url))
        self.assertFalse(labs.trusted("pomelli", "https://labs.google.com/other"))
        self.assertTrue(labs.trusted("notebooklm", "https://notebook.google.com/"))

    def test_block_terms(self):
        self.assertEqual(
            labs.gate("pomelli", labs.URLS["pomelli"], "Termos\nConcordar e continuar"),
            "termos",
        )
        self.assertEqual(
            labs.gate("flow_music", labs.URLS["flow_music"], "Entrar\nCadastre-se"),
            "login",
        )
        self.assertEqual(
            labs.gate("notebooklm", "https://accounts.google.com/", ""), "login"
        )

    def test_multiline(self):
        for text in ["", "  ", "a\nb", "a\rb", "b\x00c"]:
            with self.assertRaises(ValueError):
                labs.brief("stitch", text, "home")

    async def test_cancel(self):
        self.confirm.side_effect = ValueError("cancelado")
        with self.assertRaises(ValueError):
            await self.send()
        self.field.fill.assert_not_awaited()
        self.btn.click.assert_not_awaited()

    async def test_draft(self):
        self.field.evaluate.side_effect = ["preservar"]
        with self.assertRaises(ValueError):
            await self.send()
        self.confirm.assert_not_awaited()
        self.field.fill.assert_not_awaited()

    async def test_truncated(self):
        self.field.evaluate.side_effect = ["", "", "Tes"]
        with self.assertRaises(ValueError):
            await self.send()
        self.btn.click.assert_not_awaited()

    async def test_one_click(self):
        result = await self.send()
        self.confirm.assert_awaited_once()
        self.btn.click.assert_awaited_once()
        self.assertEqual(result["envios"], 1)

    async def test_uncertain(self):
        self.btn.click.side_effect = labs.BrowserError("timeout")
        result = await self.send()
        self.assertIsNone(result["envios"])
        self.btn.click.assert_awaited_once()

    async def test_local_only(self):
        with patch("labs_driver.Flow", side_effect=AssertionError):
            for result in [
                await labs.stitch_design("Teste"),
                await labs.pomelli_perfil("https://example.org"),
                await labs.notebooklm_perguntar(
                    labs.URLS["notebooklm"] + "notebook/" + "a" * 36, "Teste"
                ),
                await labs.flow_music_criar(
                    labs.URLS["flow_music"] + "session/abcdef", "Teste"
                ),
            ]:
                self.assertEqual(result["envios"], 0)
                self.assertTrue(result["simulacao"])

    async def test_invalid_destination(self):
        for url in [
            "http://example.org",
            "https://example.org/?key=123",
            "https://localhost",
            "https://127.0.0.1",
        ]:
            with self.assertRaises(ValueError):
                await labs.pomelli_perfil(url)
        with self.assertRaises(ValueError):
            await labs.flow_music_criar(
                labs.URLS["flow_music"] + "song/abcdef", "Teste"
            )
        self.assertEqual(
            labs.canonical(
                "stitch", labs.URLS["stitch"] + "projects/abcdef?key=private"
            ),
            labs.URLS["stitch"] + "projects/abcdef",
        )

    async def test_missing_send_button(self):
        self.btn.count.return_value = 0
        with self.assertRaises(ValueError):
            await self.send()
        self.btn.click.assert_not_awaited()
