"""Local tests only. No Edge, real account, credits or user files."""
import asyncio
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

MOD = Path(__file__).resolve().parents[1] / "mcp_server"
sys.path.insert(0, str(MOD))
import flow_driver as d
import gemini_driver as g
import server

JOB, PROJECT, ITEM, OTHER = [f"{n:08d}-0000-0000-0000-000000000000" for n in range(4)]
JOB_TEXT = f'"{JOB}","{PROJECT}","{ITEM}",null,null,[['
SUBMIT = '"wrb.fr","eb1hJf","[null,227,' + JOB_TEXT
BUDGET = {"id": "test-01", "limit": 24}


def usage(cur, week):
    return {"current_5h": {"used_pct": cur}, "weekly": {"used_pct": week}}


class TestQueue(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.enterContext(patch.dict(d.pastas._current, name="exemplo"))
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.enterContext(patch.multiple(d, HOME=self.root, STATE=self.root / "example.json", OUT=self.root))
        self.f = d.Flow()
        self.f.page = page = MagicMock()
        page.wait_for_timeout = AsyncMock()
        page.locator.return_value.last.click = AsyncMock()
        self.response = MagicMock()
        self.response.text = AsyncMock(return_value=SUBMIT)
        async def enter():
            future = asyncio.get_running_loop().create_future()
            future.set_result(self.response)
            return MagicMock(value=future)
        page.expect_response.return_value.__aenter__.side_effect = enter
        self.f.download_video = AsyncMock(side_effect=d.FlowError("still rendering"))

    async def submit(self, timeout=0):
        self.f.budget=BUDGET
        self.f.credits=227
        self.f.resets_at=4102444800
        box=AsyncMock()
        box.evaluate.return_value="private example"
        with patch("consent.ask",new_callable=AsyncMock):
            return await self.f._submit_video(box,"private example",24,timeout)

    def ready(self):
        f = self.root / "video.mp4"
        f.write_bytes(b"dummy")
        self.f.download_video = AsyncMock(return_value=[str(f)])
        return f

    async def test_collect_original_project(self):
        self.enterContext(patch.dict(d.pastas._current, name="alpha"))
        self.f._queue(ITEM, "example", 0)
        d.pastas.set_project("beta")
        async def download(*args, **kwargs):
            self.assertEqual(d.pastas.project(), "alpha")
            target = self.root / "clip.mp4"
            target.write_bytes(b"video")
            return [str(target)]
        self.f.download_video = download
        await self.f.collect_video(ITEM)
        self.assertEqual(d.pastas.project(), "beta")

    async def test_defer_collect_by_budget(self):
        self.f.defer, self.f.budget = True, BUDGET
        self.f.destination = str(self.root / "copy")
        res = await self.submit()
        self.assertEqual(res["item_id"], ITEM)
        self.f.download_video.assert_not_called()
        self.f.page.wait_for_timeout.assert_awaited_once_with(250)
        self.assertEqual(d.budget_info(BUDGET)["remaining"], 0)
        self.assertEqual((await self.f.download_pending("other"))["still_pending"], [])
        with self.assertRaises(d.FlowError):
            await self.f.collect_video(ITEM, budget_id="other")
        self.assertEqual((await self.f.download_pending("test-01"))["still_pending"], [ITEM])
        saved = self.ready()
        got = await self.f.download_pending("test-01")
        self.assertEqual(Path(got["files"][0]).read_bytes(), saved.read_bytes())
        self.assertEqual(d.item_for_file(got["files"][0]), ITEM)
        self.assertFalse(d._load_state()["pending_videos"])

    async def test_timeout_recovery(self):
        with self.assertRaisesRegex(d.FlowError, ITEM):
            await self.submit()
        self.assertIn(ITEM, d._load_state()["pending_videos"])
        self.ready()
        await self.f.collect_video(ITEM)
        self.assertFalse(d._load_state()["pending_videos"])

    async def test_late_download(self):
        self.ready()
        result = await self.submit()
        self.assertEqual(result["item_id"], ITEM)
        self.assertFalse(d._load_state()["pending_videos"])

    async def test_completed_but_download_failed(self):
        async def receive(ms):
            if ms==250: return
            poll = MagicMock(url="batchexecute")
            unrelated = JOB_TEXT.replace(JOB, OTHER).replace(ITEM, OTHER)
            poll.text = AsyncMock(return_value='"iFxMud",' + unrelated + ',null,[2],1,' + JOB_TEXT + ',null,[3],1')
            await self.f.page.on.call_args.args[1](poll)
        self.f.page.wait_for_timeout = receive
        with self.assertRaisesRegex(d.FlowError, "still rendering"):
            await self.submit(1)
        self.assertEqual(list(d._load_state()["pending_videos"]), [ITEM])
        self.assertEqual(self.f.download_video.await_args.args[0], ITEM)
        self.assertGreaterEqual(self.f.download_video.await_args.kwargs["wait_s"], 60)
        self.assertEqual(self.f.item_enviado, ITEM)

    async def test_missing_or_empty_file_stays_pending(self):
        self.f._queue(ITEM, "test", 24)
        self.ready().write_bytes(b"")
        with self.assertRaises(d.FlowError):
            await self.f.collect_video(ITEM)
        self.assertIn(ITEM, d._load_state()["pending_videos"])

    async def test_unknown_submission_retains_reservation(self):
        self.f.defer, self.f.budget = True, BUDGET
        self.response.text.return_value = '"wrb.fr","eb1hJf","[null,227'
        with self.assertRaisesRegex(d.FlowError, "sem item_id"):
            await self.submit()
        self.assertEqual(d.budget_info(BUDGET)["reserved"], 24)
        with self.assertRaisesRegex(d.FlowError, "restam 0|esgotado"):
            await self.submit()
        self.f.page.locator.return_value.last.click.assert_awaited_once()

    async def test_every_reported_name_is_taken(self):
        self.ready()
        for nome in d.VIDEO_RPCS:
            d.STATE.unlink(missing_ok=True); self.f.approved_once = False; self.ready()  # each one with its own budget
            self.response.text.return_value = SUBMIT.replace("eb1hJf", nome)
            self.assertEqual((await self.submit())["credits_left"], 227)

    async def test_dry_run_and_limits(self):
        self.assertEqual(d.budget_info(BUDGET, 24)["remaining"], 24)
        self.assertFalse(d.STATE.exists())
        d.budget_info(BUDGET, 10, True)
        for spec in [dict(BUDGET, limit=40), {}, dict(BUDGET, limit=-2), dict(BUDGET, limit=True)]:
            with self.assertRaises(d.FlowError):
                d.budget_info(spec)
        with self.assertRaises(d.FlowError):
            d.budget_info(BUDGET, 15, True)
        self.assertEqual(d.budget_info(BUDGET)["remaining"], 14)

    def test_two_processes_one_reservation(self):
        code = """
from flow_driver import budget_info, FlowError
try:
    budget_info({"id":"race","limit":24}, 24, True)
except FlowError:
    raise SystemExit(4)
"""
        env = dict(os.environ, GOOGLE_FLOW_MCP_HOME=str(self.root / "isolated"))
        procs = [subprocess.Popen([sys.executable, "-B", "-c", code], cwd=MOD, env=env) for _ in range(2)]
        self.assertEqual(sorted(p.wait(timeout=20) for p in procs), [0, 4])

    async def test_gemini_projection(self):
        for cur, week, n in [(69,84,1),(70,10,0),(74,10,0),(1,85,0),(None,5,0),(0,0,5)]:
            self.assertEqual(g.videos_left(usage(cur, week)), n)
        with patch.object(server, "_run", AsyncMock(side_effect=[{"credits": 227}, {"gemini":usage(74,10)}])):
            q = await server._both_quotas()
        self.assertFalse(q["gemini_has_room"])
        self.assertTrue(q["gemini_image_has_room"])
        self.assertEqual(q["gemini_videos_left_now"], 0)
        gem = g.Gemini()
        gem.quota = AsyncMock(return_value={"gemini": usage(74,10)})
        gem._open_chat = AsyncMock()
        with self.assertRaisesRegex(d.FlowError, "Sem margem"):
            await gem.generate_video("test")
        gem._open_chat.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
