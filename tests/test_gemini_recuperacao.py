"""Local pages only: no Google, no quota, no personal or MCP profile."""
import io, json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
import consent, flow_driver as d, gemini_driver as g, pastas, server
from PIL import Image
from playwright.async_api import async_playwright

CHAT = "https://gemini.google.com/app/abc123def456"
def png(w=900, h=600):
    b = io.BytesIO(); Image.new("RGB", (w, h), "red").save(b, "PNG"); return b.getvalue()

def page_html(button, answer=True):
    return """<rich-textarea><div contenteditable=true style="min-height:30px">x</div></rich-textarea><div id=o></div><script>
let sent=0; const box=document.querySelector('[contenteditable]'); box.textContent='';
const show=()=>{o.innerHTML='<model-response>A sua imagem está pronta. Editar'+(%s?'<img src="https://lh3.googleusercontent.com/gg/tok=s512">':'')+%s+'</model-response>'};
if(location.pathname.length>5)show();
box.addEventListener('keydown',e=>{if(e.key=='Enter'){e.preventDefault();window.sent=++sent;history.pushState(0,'','/app/abc123def456');setTimeout(show,300)}});
</script>""" % (json.dumps(answer), json.dumps(button))

class Browser(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.multiple(d, HOME=home, STATE=home / "state.json"))
        self.enterContext(patch.object(pastas, "SPLIT", False))
        self.enterContext(patch.object(pastas, "BASE", home / "out"))
        self.pw = await async_playwright().start(); self.addAsyncCleanup(self.pw.stop)
        b = await self.pw.chromium.launch(channel="msedge", headless=True); self.addAsyncCleanup(b.close)
        self.ctx = await b.new_context(accept_downloads=True)
        self.html, self.status = page_html(""), 200
        async def route(r):
            u = r.request.url
            if "googleusercontent" in u:
                await r.fulfill(status=self.status, body=png(1800, 1200) if u.endswith("=s0") else png(), content_type="image/png")
            else:
                await r.fulfill(body=self.html, content_type="text/html; charset=utf-8")
        await self.ctx.route("**/*", route)
        self.o = g.Gemini(); self.o.ctx = self.ctx; self.o.page = await self.ctx.new_page()
        # context.request bypasses routes: answer it here, so nothing reaches the network
        async def get(url, **k):
            r = AsyncMock(); r.ok = self.status == 200
            r.body.return_value = png(1800, 1200) if url.endswith("=s0") else png(); return r
        self.enterContext(patch.object(self.ctx.request, "get", get))
        self.o.quota = AsyncMock(return_value={"gemini": {"weekly": {"used_pct": 1}, "current_5h": {"used_pct": 1}, "paid_overage": "desativado"}})

    async def test_today_failure_image_without_download_button(self):
        r = await self.o.generate_image("pizza", timeout_s=20)
        self.assertEqual(r["dimensoes"], "1800x1200")
        self.assertTrue(Path(r["files"][0]).is_file())
        self.assertEqual(await self.o.page.evaluate("window.sent"), 1)
        self.assertEqual(g.pending(), [])

    async def test_renamed_button(self):
        self.html = page_html('<a id=a download="x.png" href="data:image/png;base64,%s"></a><button onclick="a.click()">Baixar</button>'
                              % __import__("base64").b64encode(png(1000, 700)).decode())
        r = await self.o.generate_image("pizza", timeout_s=20)
        self.assertEqual((r["dimensoes"], r["baixado_por"]), ("1000x700", "botão do Gemini"))

    async def test_failure_keeps_chat_then_recovers_without_sending(self):
        self.status = 500
        with patch.object(g, "JS_FETCH", "async()=>{throw 1}"), self.assertRaises(d.FlowError) as e:
            # the picture itself renders, only its download fails
            async def ok(r): await r.fulfill(body=png(), content_type="image/png")
            await self.ctx.route("**/*googleusercontent*/**", ok)
            await self.o.generate_image("pizza", timeout_s=20)
        self.assertIn(CHAT, str(e.exception)); self.assertIn("Não gere de novo", str(e.exception))
        self.assertEqual(g.pending()[0]["chat_url"], CHAT)
        self.status = 200
        r = await self.o.recover_media(CHAT)
        self.assertTrue(r["recuperado"]); self.assertEqual(g.pending(), [])
        self.assertIsNone(await self.o.page.evaluate("window.sent ?? null"))

    async def test_slow_video_is_a_wait_and_is_found_later_without_sending(self):
        self.html = page_html("", answer=False)
        async def modo(_): await self.o._open_chat()
        with patch.object(self.o, "_video_mode", modo):
            r = await self.o.generate_video("smoke", timeout_s=6)
        self.assertEqual((r["status"], r["enviado"], r["chat_url"], r["files"]), ("pending", "sim", CHAT, []))
        self.assertIn("Não gere de novo", r["proximo"]); self.assertEqual(await self.o.page.evaluate("window.sent"), 1)
        self.assertEqual(g.pending()[0]["tipo"], "video")
        r = await self.o.recover_media(CHAT, wait_s=2)
        self.assertEqual((r["status"], r["envios"]), ("pending", 0)); self.assertIsNone(await self.o.page.evaluate("window.sent ?? null"))
        velho = {**g.pending()[0], "at": g.time.time() - 7200}
        g._set_pending(CHAT, velho)
        with self.assertRaisesRegex(d.FlowError, "pode ter se perdido"): await self.o.recover_media(CHAT, wait_s=2)

    async def test_late_refusal_is_told_and_leaves_the_queue(self):
        for frase in ("Can't generate your video. Try another prompt", "Can’t generate your video. Try another prompt", "Não foi possível gerar o seu vídeo. Tente outro comando."):
            self.html = page_html("", answer=False).replace("A sua imagem está pronta. Editar", frase.replace("'", "\\'"))
            g._set_pending(CHAT, {"chat_url": CHAT, "tipo": "video", "pedido": "x", "projeto": "p", "at": int(g.time.time())})
            with self.subTest(frase), self.assertRaisesRegex(d.FlowError, "não gerou o vídeo"): await self.o.recover_media(CHAT, wait_s=1)
            self.assertEqual(g.pending(), [])
        r = server.erros.explicar("O Gemini não gerou o vídeo: x", recuperando="sim")
        self.assertEqual(r["enviado"], "sim"); self.assertNotIn("repita só o download", r["o_que_fazer"])
        for frase in ("Creating your video. You can't close this yet, it takes a while", "Vídeos Helium Vertical Formato"):
            self.assertFalse(g._video_refused(frase))

    async def test_three_images_in_one_request(self):
        imgs = "".join(f'<img src="https://lh3.googleusercontent.com/gg/tok{i}=s512">' for i in range(3))
        self.html = page_html(imgs, answer=False)
        r = await self.o.generate_image("pizza", timeout_s=20, quantidade=3, transparente=True)
        self.assertEqual(len(set(r["files"])), 3)
        self.assertFalse(r["transparencia_real"])
        self.assertEqual(await self.o.page.evaluate("window.sent"), 1)

    async def test_december_layout_blob_and_menu(self):
        """Layout seen live on 23/12/2026: unreadable blob:, and Transferir inside each picture's own menu."""
        one = "<single-image><img id=i%d><button aria-label='Mais opções' onclick='openMenu(%d)'>x</button></single-image>"
        self.html = page_html("".join(one % (i, i) for i in range(2)) + "<button aria-label='Mostrar mais opções'>y</button>", answer=False).replace(
            "</script>", """
            const urls=[]; const old=show; show=()=>{}; const pics=%s;
            const draw=()=>{old(); pics.forEach((b,i)=>{const bin=Uint8Array.from(atob(b),c=>c.charCodeAt(0));
              const u=URL.createObjectURL(new Blob([bin],{type:'image/png'})); document.getElementById('i'+i).onload=()=>URL.revokeObjectURL(u);
              document.getElementById('i'+i).src=u;})};
            window.openMenu=i=>{const m=document.createElement('div');m.id='m';m.innerHTML="<a id=dl download='x.png'></a><button role=menuitem>Transferir</button>";
              document.body.append(m);dl.href='data:image/png;base64,'+pics[i];m.lastChild.onclick=()=>{dl.click();m.remove()}};
            box.addEventListener('keydown',e=>{if(e.key=='Enter')setTimeout(draw,400)});</script>""" % json.dumps(
                [__import__("base64").b64encode(png(900 + i, 600)).decode() for i in range(2)])).replace("const show=", "let show=")
        r = await self.o.generate_image("pizza", timeout_s=30, quantidade=2)
        self.assertEqual(r["baixado_por"], "menu Mais opções")
        self.assertEqual(sorted(Image.open(f).width for f in r["files"]), [900, 901])
        self.assertEqual(await self.o.page.evaluate("window.sent"), 1)

    async def test_text_only_answer(self):
        self.html = page_html("", answer=False)
        with self.assertRaises(d.FlowError) as e:
            await self.o.generate_image("pizza", timeout_s=4)
        self.assertIn("gemini_recuperar", str(e.exception))

    async def test_foreign_link_refused(self):
        for u in ("https://evil.com/app/abc123def", "https://gemini.google.com/usage", ""):
            with self.assertRaises(d.FlowError): await self.o.recover_media(u)

class NoProject(unittest.IsolatedAsyncioTestCase):
    async def test_blocked_before_window_and_browser(self):
        boom = AssertionError("nothing may open")
        with patch.dict(pastas._current, name=None), patch.dict(os.environ, {"GOOGLE_FLOW_MCP_PROJECT": ""}), \
                patch.object(consent.subprocess, "run", side_effect=boom), patch.object(d.Flow, "__aenter__", side_effect=boom):
            for cls, method in ((server.Gemini, "generate_image"), (server.Flow, "frames_video"), (server.Muse, "generate_video")):
                r = await server._run(cls, method, "x", budget={"id": "t", "limit": 1} if cls is server.Flow else None)
                self.assertIn("Projeto não definido", r["error"])
            for pool in ("API gemini_tts", "Labs stitch", "Vids video", "Studio x"):
                with self.assertRaisesRegex(ValueError, "Projeto não definido"): await consent.ask(pool, {})
            self.assertTrue((await server._run(server.Gemini, "generate_image", "x", dry_run=True))["dry_run"])

class Local(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(consent, "DB", Path(self.enterContext(tempfile.TemporaryDirectory())) / "c.db"))
    def ask(self, **k):
        with patch.object(consent.subprocess, "run", **k), self.assertRaises(ValueError) as e:
            consent.authorize("Gemini generate_image", {"pedido": "x"}, project="t")
        return str(e.exception)
    def test_reasons(self):
        done = lambda out, rc=0: subprocess.CompletedProcess([], rc, out, "")
        self.assertIn("prazo de 10 minutos", self.ask(return_value=done('{"status": "expirou"}')))
        self.assertIn("prazo de 10 minutos", self.ask(side_effect=subprocess.TimeoutExpired("x", 1)))
        self.assertIn("fechada sem aprovar", self.ask(return_value=done("")))
        self.assertIn("falhou ao abrir", self.ask(side_effect=subprocess.CalledProcessError(1, "x")))
        self.assertIn("Sem confirmação", self.ask(return_value=done("lixo")))
    def test_window(self):
        import control_ui as ui
        from PySide6.QtCore import Qt
        app = ui.QApplication.instance() or ui.QApplication([])
        rows = consent.listing(consent.scopes("Gemini generate_image", "t", 1, 0, None))
        w = ui.Console(dict(date=consent.day(), rows=rows, details={"pedido": "x"}, project="t", pool="Gemini generate_image", quantity=1, batch=None))
        self.assertTrue(w.windowFlags() & Qt.WindowStaysOnTopHint)
        w.show(); w.deadline = ui.time.monotonic() + 100
        with patch.object(w, "call_attention") as c:
            w.tick(); w.tick(); self.assertEqual(c.call_count, 1)
            w.deadline = ui.time.monotonic() + 20; w.tick(); self.assertEqual(c.call_count, 2)
        w.deadline = 0
        with patch("sys.stdout", new_callable=io.StringIO) as out: w.tick()
        self.assertEqual(json.loads(out.getvalue())["status"], "expirou"); self.assertFalse(w.isVisible())

if __name__ == "__main__": unittest.main()
