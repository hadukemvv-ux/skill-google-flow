import asyncio
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch, AsyncMock, MagicMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"mcp_server"))
import consent
import server
import studio
import flow_driver as d


class Tests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.enterContext(patch.dict(d.pastas._current, name="exemplo"))
        folder=self.enterContext(tempfile.TemporaryDirectory())
        home=Path(folder)
        self.enterContext(patch.object(consent,"DB",home/"caps.db"))
        self.enterContext(patch.multiple(d,HOME=home,STATE=home/"state.json"))

    def test_locks(self):
        key="Flow créditos até 2099-01-01"
        consent.reserve(consent.month(),{key:(10,20)})
        with self.assertRaises(ValueError):
            consent.reserve(consent.month(),{"geral":(1,2),key:(11,20)})
        self.assertNotIn("geral",consent.status()["reservas"])
        with self.assertRaises(ValueError):
            consent.reserve(consent.month(),{key:(1,99)})
        with patch.object(consent,"month",return_value="2098-12"):
            with self.assertRaises(ValueError):
                consent.reserve(consent.month(),{key:(11,20)})

    def test_parallel(self):
        consent.status()
        def attempt(i):
            try:
                consent.reserve(consent.month(),{"geral":(1,1)})
                return True
            except ValueError:
                return False
        with ThreadPoolExecutor(5) as t:
            self.assertEqual(sum(t.map(attempt,range(5))),1)

    def test_cancel(self):
        with patch("consent.subprocess.run",side_effect=TimeoutError):
            with self.assertRaises(ValueError):
                consent.authorize("X",{})
        self.assertFalse(consent.status()["reservas"])

    async def test_no_automatic_generation(self):
        with patch("server._run",side_effect=AssertionError),patch("consent.ask",side_effect=AssertionError):
            await server.criar_midia("video",fallback=True,dry_run=False)
            await server.google_generate_video("x",dry_run=False)
            await server.flow_generate_image()
            await server.flow_generate_images(["A","B"])
            await server.gemini_generate_image()
            await server.video_watch("x")
            await server.gemini_tts("teste")

    async def test_no_implicit_budget(self):
        with patch("consent.ask",side_effect=AssertionError):
            self.assertIn("error",await server._run(d.Flow,"frames_video",dry_run=False))
            self.assertIn("error",await server._run(d.Flow,"generate_image",count=2))
            self.assertTrue((await server._run(d.Flow,"fix_segment",dry_run=True))["dry_run"])

    async def test_exact_prompt(self):
        f=d.Flow()
        f.page=AsyncMock()
        f.budget={"id":"a","limit":12}
        f.credits=200
        f.resets_at=4102444800
        box=AsyncMock()
        with patch("consent.ask",new_callable=AsyncMock) as ask:
            box.evaluate.return_value="trecho"
            with self.assertRaises(d.FlowError):
                await f._prepare_paid_prompt(box,"trecho\nfinal",10)
            ask.assert_not_awaited()
            box.evaluate.return_value="trecho final"
            await f._prepare_paid_prompt(box,"trecho\nfinal",10)
            box.fill.assert_awaited_with("trecho final")
            ask.assert_awaited_once()
            self.assertEqual(d.budget_info(f.budget)["remaining"],2)
            with self.assertRaises(d.FlowError):
                await f._prepare_paid_prompt(box,"trecho final",1)

    async def test_studio(self):
        t=studio.usage("Token Usage: 11 / 131.072 Total cost: $0,000017 "+studio.FREE)
        self.assertEqual(t["contexto"],131072)
        self.assertEqual(t["estimativa_api"],"$0,000017")
        p=MagicMock()
        for key,limit in [(False,50),(True,10)]:
            with self.assertRaises(ValueError):
                await studio.execute(p,"gemini-x","teste",dict(t,sem_chave_confirmado=key),limit)
        p.get_by_role.assert_not_called()
        with patch("studio.snapshot",AsyncMock(return_value={})),patch("consent.ask",AsyncMock()),patch("studio.no_key",AsyncMock(return_value=False)):
            with self.assertRaises(ValueError):
                await studio.execute(p,"gemini-x","teste",dict(t,sem_chave_confirmado=True),11)
        p.get_by_role.assert_not_called()
