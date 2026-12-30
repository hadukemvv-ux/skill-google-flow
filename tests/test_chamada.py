"""Two conversations on the same server must not swap projects. Nothing is opened or sent."""
import asyncio, json, os, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
import chamada, mapa, pastas, server, tts


def nome(resposta):
    """Text of a tool answer, in either version of the library."""
    r = resposta[0] if isinstance(resposta, tuple) else getattr(resposta, "content", resposta)
    return r[0].text


class Conversas(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        casa = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.multiple(pastas, BASE=casa, SPLIT=False, _current={"name": None}, _escolhas={}))
        self.enterContext(patch.multiple(mapa, _peca={}, _pecas={})); self.enterContext(patch.object(mapa, "nomear_projeto"))
        self.enterContext(patch.dict(os.environ, {"GOOGLE_FLOW_MCP_PROJECT": ""})); self.modo = self.enterContext(patch.object(mapa, "modo", return_value="simular"))

    async def usar(self, ferramenta, **k):
        return nome(await server.mcp.call_tool(ferramenta, k))

    async def test_each_conversation_saves_in_its_own_project(self):
        """30/12/2026: files of one conversation landed in the folder of another conversation."""
        def fala(texto, *a, **k): return {"files": [str(pastas.out_dir("audio") / "a.wav")], "texto": texto}
        with patch.object(server.consent, "ask", AsyncMock()), patch.object(tts, "speak", fala), patch.object(server.creations, "capture"):
            await self.usar("pasta_projeto", nome="Loja Um")
            self.assertIn("loja-um", await self.usar("gemini_tts", text="oi", executar=True))  # one project only: nothing to ask
            await self.usar("pasta_projeto", nome="Loja Dois")
            r = json.loads(await self.usar("gemini_tts", text="oi", executar=True))
            self.assertIn("Mais de um projeto", r["error"]); self.assertEqual(r["enviado"], "não")
            for p in ("Loja Um", "Loja Dois"):
                self.assertIn(pastas.slug(p), await self.usar("gemini_tts", text="oi", executar=True, projeto=p))
            self.assertEqual(pastas.project(), "loja-dois")  # the call's project does not become everyone's
            self.assertIn("Mais de um projeto", await self.usar("gemini_generate_image", prompt="x"))  # the tools that answer a list too

    async def test_a_choice_made_meanwhile_does_not_move_a_call_in_progress(self):
        async def demora(*a, **k): await asyncio.sleep(0.2)
        with patch.object(server.consent, "ask", demora), patch.object(tts, "speak", lambda *a, **k: {"files": [str(pastas.out_dir("audio"))]}), patch.object(server.creations, "capture"):
            await self.usar("pasta_projeto", nome="Loja Um")
            t = asyncio.create_task(self.usar("gemini_tts", text="oi", executar=True)); await asyncio.sleep(0.05)
            await self.usar("pasta_projeto", nome="Loja Dois")
            self.assertIn("loja-um", await t)

    async def test_pieces_are_asked_only_when_they_decide_the_place(self):
        await self.usar("pasta_projeto", nome="Loja", peca="forno"); await self.usar("pasta_projeto", nome="Loja", peca="balcão")
        self.assertNotIn("Mais de uma peça", await self.usar("gemini_generate_image", prompt="x"))
        self.modo.return_value = "ligado"
        self.assertIn("Mais de uma peça", await self.usar("gemini_generate_image", prompt="x"))
        self.assertNotIn("Mais de uma peça", await self.usar("gemini_generate_image", prompt="x", peca="forno"))
        self.assertEqual(mapa.peca(), "balcão")

    async def test_every_listed_tool_exists_and_takes_the_project(self):
        campos = {t.name: set((getattr(t, "inputSchema", None) or getattr(t, "input_schema", {})).get("properties", {})) for t in await server.mcp.list_tools()}
        for n in chamada.GRAVAM | chamada.LEEM:
            self.assertLessEqual({"projeto", "peca"}, campos[n], n)
        self.assertNotIn("projeto", campos["google_quota"])


if __name__ == "__main__":
    unittest.main()
