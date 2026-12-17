"""Watch a whole video WITH its sound (Gemini API video understanding, the user's own key).

Frame sheets show still pictures every 0.5 s; this sends the MP4 itself, so the model sees the
motion between frames (a layer that rises again, a ghost bun in a dissolve, a jump cut) and
hears the audio (voice delivery, words, timing against what is on screen, music level).

Uses the same key as tts.py (GEMINI_API_KEY or ~/.google-flow-mcp/gemini_api_key). The video is
uploaded to the Gemini Files API, analysed, then deleted. The key is never printed.

    python watch.py video.mp4 ["question"]
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from tts import _key

BASE = "https://generativelanguage.googleapis.com"
# newest first; a model this key cannot use (404/400/429) falls through to the next one
MODELS = ("gemini-3.5-flash", "gemini-3-flash-preview", "gemini-2.5-flash")

DEFAULT_TASK = """You are the final quality checker of a short social-media video ad, watching it
like a demanding creative director. Watch the WHOLE video and LISTEN to its audio.
Report, with timestamps in seconds (one decimal):
1. timeline: what happens on screen, beat by beat (every cut, landing, caption, logo).
2. speech: every spoken phrase with start time, exactly as heard, and how it sounds
   (natural, odd pause, mispronounced, robotic, extra words, cut off).
3. problems: anything a viewer would notice as wrong: objects appearing from nowhere or
   duplicating, something falling twice, ghost/double images in transitions, jump cuts, captions
   or arrows pointing at the wrong thing or at the background, text cut off or hard to read,
   voice out of sync with what it names, music too loud over the voice, abrupt audio cuts,
   dead/boring stretches, an ending that stops abruptly.
   Give each a severity (high/medium/low) and a concrete fix.
4. verdict: is it ready to publish? One sentence, honest."""

AUDIO_TASK = """You are checking a voice-over take for a short ad, as a demanding audio director.
LISTEN to the whole file. In `speech` give every phrase with its start time (seconds, one
decimal), exactly as heard, and how it sounds. In `problems` list extra or missing words
(including sighs or laughs that became words like "Ai" or "Ha ha"), mispronunciations, odd
pauses, robotic or flat delivery, clipping, with severity and a fix. `timeline` may repeat the
phrases. `verdict`: is this take usable? One sentence."""

MIMES = {".mp4": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm",
         ".wav": "audio/wav", ".mp3": "audio/mpeg", ".m4a": "audio/mp4"}

SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "timeline": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "t": {"type": "NUMBER"}, "what": {"type": "STRING"}}, "required": ["t", "what"]}},
        "speech": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "t": {"type": "NUMBER"}, "words": {"type": "STRING"}, "delivery": {"type": "STRING"}},
            "required": ["t", "words"]}},
        "problems": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "t": {"type": "NUMBER"}, "issue": {"type": "STRING"}, "severity": {"type": "STRING"},
            "fix": {"type": "STRING"}}, "required": ["t", "issue", "severity"]}},
        "answer": {"type": "STRING"},
        "verdict": {"type": "STRING"},
    },
    "required": ["timeline", "problems", "verdict"],
}


class WatchError(Exception):
    pass


def _req(url: str, data: bytes | None = None, headers: dict | None = None, method: str = "GET",
         timeout: int = 300):
    h = {"x-goog-api-key": _key(), **(headers or {})}
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read(), r.headers
    except urllib.error.HTTPError as e:
        msg = re.sub(r"\s+", " ", e.read().decode(errors="ignore"))[:300]
        raise WatchError(f"HTTP {e.code} {msg}") from None


def _upload(path: Path, mime: str) -> dict:
    size = path.stat().st_size
    _, h = _req(f"{BASE}/upload/v1beta/files", method="POST",
                data=json.dumps({"file": {"display_name": path.name}}).encode(),
                headers={"X-Goog-Upload-Protocol": "resumable", "X-Goog-Upload-Command": "start",
                         "X-Goog-Upload-Header-Content-Length": str(size),
                         "X-Goog-Upload-Header-Content-Type": mime,
                         "Content-Type": "application/json"})
    url = h.get("X-Goog-Upload-URL") or h.get("x-goog-upload-url")
    if not url:
        raise WatchError("O Gemini não devolveu o endereço de upload.")
    body, _ = _req(url, data=path.read_bytes(), method="POST",
                   headers={"X-Goog-Upload-Offset": "0", "X-Goog-Upload-Command": "upload, finalize",
                            "Content-Length": str(size)})
    f = json.loads(body)["file"]
    for _ in range(60):  # the video is processed before it can be used
        if f.get("state") == "ACTIVE":
            return f
        if f.get("state") == "FAILED":
            raise WatchError("O Gemini não conseguiu processar o vídeo.")
        time.sleep(2)
        f = json.loads(_req(f"{BASE}/v1beta/{f['name']}")[0])
    raise WatchError("O Gemini demorou demais para processar o vídeo.")


def watch(file: str, question: str = "", fps: float = 4, model: str | None = None) -> dict:
    """Upload a video (or a voice WAV), have Gemini watch and listen, return a timestamped report."""
    path = Path(file)
    if not path.exists():
        raise WatchError(f"Arquivo não encontrado: {file}")
    mime = MIMES.get(path.suffix.lower())
    if not mime:
        raise WatchError("Mande um vídeo (.mp4, .mov, .webm) ou áudio (.wav, .mp3, .m4a).")
    audio = mime.startswith("audio/")
    task = (AUDIO_TASK if audio else DEFAULT_TASK) + (
        f"\n\nAlso answer this specific question in `answer`:\n{question}" if question.strip() else "")
    f = _upload(path, mime)
    try:
        media = {"file_data": {"mime_type": f.get("mimeType", mime), "file_uri": f["uri"]}}
        if not audio:
            media["video_metadata"] = {"fps": max(0.5, min(float(fps), 24))}
        body = {"contents": [{"parts": [media, {"text": task}]}],
                "generationConfig": {"responseMimeType": "application/json",
                                     "responseSchema": SCHEMA, "temperature": 0.2}}
        last = ""
        for m in ([model] if model else MODELS[:1]):
            try:
                raw, _ = _req(f"{BASE}/v1beta/models/{m}:generateContent", method="POST",
                              data=json.dumps(body).encode(),
                              headers={"Content-Type": "application/json"}, timeout=600)
                break
            except WatchError as e:
                last = f"{m}: {e}"
                if model or not re.match(r"HTTP (400|404|429)", str(e)):
                    raise WatchError("A API do Gemini recusou: " + last) from None
        else:
            raise WatchError("Nenhum modelo de vídeo respondeu. " + last)
        data = json.loads(raw)
        try:
            text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
            report = json.loads(text)
        except (KeyError, IndexError, json.JSONDecodeError):
            raise WatchError("Resposta inesperada: " + json.dumps(data)[:300]) from None
        report["model"] = m
        report["fps_watched"] = fps
        return report
    finally:
        try:
            _req(f"{BASE}/v1beta/{f['name']}", method="DELETE")
        except WatchError:
            pass


if __name__ == "__main__":
    a = sys.argv[1:]
    try:
        print(json.dumps(watch(a[0], a[1] if len(a) > 1 else ""), ensure_ascii=False, indent=1))
    except WatchError as e:
        print("erro:", e)
