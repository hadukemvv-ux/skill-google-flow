"""Review loop: show results inside Claude, and let the user circle and comment on them.

- previews(): small JPEG previews of images and videos (a strip of frames) to return as MCP
  image content, so the result shows up in the chat.
- open_review(): serves review.html on 127.0.0.1 with a random token and opens it in an Edge
  app window. The user clicks/circles and writes what to change; "Enviar" posts the marks.
- get_review(): the submitted marks plus an annotated preview, ready to pass to an edit tool.
"""
from __future__ import annotations

import io
import json
import os
import secrets
import shutil
import subprocess
import tempfile
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from PIL import Image, ImageDraw, ImageFont

from flow_driver import EDGE_PATHS, HOME

PAGE = Path(__file__).with_name("review.html")
REVIEWS = HOME / "reviews"
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
VIDEO_EXT = {".mp4", ".webm", ".mov"}
ACCENT = (255, 204, 51)

_reviews: dict[str, dict] = {}
_server: ThreadingHTTPServer | None = None


# ---------- previews ----------
def _jpeg(img: Image.Image, max_side: int = 768) -> bytes:
    img = img.convert("RGB")
    img.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=82)
    return buf.getvalue()


def _video_frames(path: Path, times: list[float]) -> list[Image.Image]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return []
    frames = []
    with tempfile.TemporaryDirectory() as tmp:
        for i, t in enumerate(times):
            out = Path(tmp) / f"f{i}.jpg"
            subprocess.run([ffmpeg, "-v", "error", "-threads", "4", "-ss", f"{t:.2f}", "-i", str(path), "-frames:v", "1",
                            "-vf", "scale=480:-2", str(out)], check=False, timeout=60)
            if out.exists():
                frames.append(Image.open(out).copy())
    return frames


def _duration(path: Path) -> float:
    probe = shutil.which("ffprobe")
    if not probe:
        return 8.0
    r = subprocess.run([probe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, timeout=60)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 8.0


def preview(path: str | Path) -> bytes | None:
    """JPEG preview: the image itself, or 4 frames of a video side by side."""
    p = Path(path)
    ext = p.suffix.lower()
    if ext in IMAGE_EXT:
        return _jpeg(Image.open(p))
    if ext in VIDEO_EXT:
        if os.environ.get("GOOGLE_FLOW_MCP_PREVIA_VIDEO", "1") == "0":
            return None  # machines where ffmpeg must wait for its own turn
        d = _duration(p)
        frames = _video_frames(p, [d * f for f in (0.05, 0.35, 0.65, 0.95)])
        if not frames:
            return None
        w, h = frames[0].size
        sheet = Image.new("RGB", (w * len(frames) + 6 * (len(frames) - 1), h), (0, 0, 0))
        for i, f in enumerate(frames):
            sheet.paste(f, (i * (w + 6), 0))
        return _jpeg(sheet, 1280)
    return None


def annotated(path: str | Path, marks: list[dict]) -> bytes | None:
    """The reviewed image (or the video frame of each mark) with numbered circles drawn on it."""
    p = Path(path)
    if p.suffix.lower() in IMAGE_EXT:
        base = Image.open(p).convert("RGB")
        groups = [(base, list(enumerate(marks, 1)))]
    else:
        times = sorted({m.get("t", 0) for m in marks}) or [0]
        frames = _video_frames(p, times)
        if not frames:
            return None
        groups = [(f, [(i, m) for i, m in enumerate(marks, 1) if m.get("t", 0) == t]) for f, t in zip(frames, times)]
    out = []
    for img, ms in groups:
        img = img.copy()
        d = ImageDraw.Draw(img)
        s = min(img.size)
        font = ImageFont.load_default(size=max(14, s // 30))
        for n, m in ms:
            x, y = m["x"] * img.width, m["y"] * img.height
            r = max(m.get("r", 0.04) * s, s * 0.02)
            d.ellipse([x - r, y - r, x + r, y + r], outline=ACCENT, width=max(3, s // 200))
            d.text((x + r * 0.7, y - r * 0.7), str(n), fill=ACCENT, font=font, anchor="mm",
                   stroke_width=3, stroke_fill=(0, 0, 0))
        out.append(img)
    if len(out) == 1:
        return _jpeg(out[0], 1024)
    w = sum(i.width for i in out)
    sheet = Image.new("RGB", (w, max(i.height for i in out)))
    x = 0
    for i in out:
        sheet.paste(i, (x, 0))
        x += i.width
    return _jpeg(sheet, 1280)


# ---------- review page ----------
class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep stdio clean for MCP
        pass

    def _review(self):
        q = parse_qs(urlparse(self.path).query)
        tok = (q.get("t") or [""])[0]
        return tok, _reviews.get(tok)

    def do_GET(self):
        path = urlparse(self.path).path
        tok, rv = self._review()
        if not rv:
            self.send_error(404)
            return
        if path == "/":
            data, ctype = PAGE.read_bytes(), "text/html; charset=utf-8"
        elif path == "/media":
            f = Path(rv["file"])
            data = f.read_bytes()
            ctype = "video/mp4" if f.suffix.lower() in VIDEO_EXT else "image/jpeg"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        tok, rv = self._review()
        if not rv or urlparse(self.path).path != "/submit":
            self.send_error(404)
            return
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        rv["result"] = {"marks": body.get("marks", []), "instruction": body.get("instruction", "")}
        rv["submitted_at"] = time.time()
        REVIEWS.mkdir(parents=True, exist_ok=True)
        (REVIEWS / f"{rv['id']}.json").write_text(json.dumps({**rv["result"], "file": rv["file"]},
                                                             ensure_ascii=False, indent=2), encoding="utf-8")
        self.send_response(204)
        self.end_headers()


def _ensure_server() -> int:
    global _server
    if _server is None:
        _server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        threading.Thread(target=_server.serve_forever, daemon=True).start()
    return _server.server_address[1]


def _open_window(url: str) -> None:
    edge = next((p for p in EDGE_PATHS if Path(p).exists()), None)
    if edge:  # the user's normal Edge, as a clean app window
        subprocess.Popen([edge, f"--app={url}"])
    else:
        webbrowser.open(url)


def open_review(file: str, item_id: str | None = None, where: str = "claude") -> dict:
    """where="claude": only start the page and return its URL, for the agent to open in the
    Claude app's own browser pane (next to the chat). where="edge": a separate Edge window."""
    f = Path(file)
    if not f.exists():
        raise FileNotFoundError(file)
    ext = f.suffix.lower()
    if ext not in IMAGE_EXT | VIDEO_EXT:
        raise ValueError("Só imagens (jpg/png/webp) e vídeos (mp4/webm/mov).")
    kind = "video" if ext in VIDEO_EXT else "image"
    tok = secrets.token_urlsafe(16)
    rid = time.strftime("%Y%m%d-%H%M%S")
    _reviews[tok] = {"id": rid, "file": str(f), "kind": kind, "item_id": item_id, "result": None}
    url = f"http://127.0.0.1:{_ensure_server()}/?kind={kind}&t={tok}"
    if where == "edge":
        _open_window(url)
    return {"review_id": tok, "kind": kind, "url": url}


def get_review(review_id: str, wait_s: int = 60) -> dict:
    rv = _reviews.get(review_id)
    if not rv:
        raise KeyError("Revisão não encontrada (o servidor MCP pode ter reiniciado).")
    deadline = time.monotonic() + max(0, wait_s)
    while rv["result"] is None and time.monotonic() < deadline:
        time.sleep(1)
    if rv["result"] is None:
        return {"status": "waiting", "file": rv["file"]}
    return {"status": "submitted", "file": rv["file"], "kind": rv["kind"], "item_id": rv["item_id"],
            **rv["result"]}
