"""Expressive voice-over with Gemini TTS (Gemini API, free tier available).

Needs a Gemini API key that the USER creates at https://aistudio.google.com/apikey and puts in
the GEMINI_API_KEY environment variable or in ~/.google-flow-mcp/gemini_api_key (one line).
The key is only sent to generativelanguage.googleapis.com and never printed.

Delivery is steered with audio tags inside the text, e.g.
    "[whispers] Feito na hora... [excited] e com muito queijo!"
and/or a style note ("Say it warm and slow, like a late-night radio host").

    python tts.py "texto" [voz] [estilo]
"""
from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

KEY_FILE = Path.home() / ".google-flow-mcp" / "gemini_api_key"
OUT = Path.home() / "Downloads" / "google-flow"
API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
MODELS = ("gemini-3.8-flash-tts", "gemini-3.1-flash-tts-preview")  # newest first; falls back
VOICES = ("Achernar Achird Algenib Algieba Alnilam Aoede Autonoe Callirrhoe Charon Despina "
          "Enceladus Erinome Fenrir Gacrux Iapetus Kore Laomedeia Leda Orus Puck Pulcherrima "
          "Rasalgethi Sadachbia Sadaltager Schedar Sulafat Umbriel Vindemiatrix Zephyr Zubenelgenubi").split()
TAGS_HINT = ("[whispers] [shouting] [excited] [scared] [angry] [sad] [laughs] [sighs] [surprised] "
             "[slow] [fast] [softly] [loud] - put them before the words they change")


class TTSError(Exception):
    pass


def _key() -> str:
    k = os.environ.get("GEMINI_API_KEY", "").strip()
    if not k and KEY_FILE.exists():
        k = KEY_FILE.read_text(encoding="utf-8").strip()
    if not k:
        raise TTSError("Falta a chave da API do Gemini. Crie em https://aistudio.google.com/apikey "
                       f"(gratuita) e salve numa linha em {KEY_FILE} ou na variável GEMINI_API_KEY.")
    return k


def _voice(name: str) -> str:
    v = name.strip().capitalize()
    if v not in VOICES:
        raise TTSError(f"Voz '{name}' não existe. Opções: {', '.join(VOICES)}.")
    return v


def speak(text: str, voice: str = "Kore", style: str = "", speakers: dict | None = None,
          model: str | None = None, name: str = "voz") -> dict:
    """text: what is said, with audio tags. style: how to say it (free text).
    speakers: {"Ana": "Kore", "Beto": "Puck"} for a dialogue written as 'Ana: ...\\nBeto: ...'."""
    if not text.strip():
        raise TTSError("Texto vazio.")
    prompt = f"{style.strip()}:\n{text}" if style.strip() else text
    if speakers:
        speech = {"multiSpeakerVoiceConfig": {"speakerVoiceConfigs": [
            {"speaker": who, "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": _voice(v)}}}
            for who, v in speakers.items()]}}
    else:
        speech = {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": _voice(voice)}}}
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}],
                       "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": speech}}).encode()
    key, last = _key(), ""
    for m in ([model] if model else MODELS):
        req = urllib.request.Request(API.format(model=m), data=body, method="POST",
                                     headers={"Content-Type": "application/json", "x-goog-api-key": key})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                data = json.loads(r.read())
            break
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="ignore")
            last = f"{m}: HTTP {e.code} {re.sub(r'\\s+', ' ', msg)[:300]}"
            if e.code in (404, 400) and not model:
                continue  # model not available on this key: try the next one
            raise TTSError("A API do Gemini recusou: " + last)
    else:
        raise TTSError("Nenhum modelo de voz respondeu. " + last)
    try:
        part = data["candidates"][0]["content"]["parts"][0]["inlineData"]
    except (KeyError, IndexError):
        raise TTSError("A resposta não trouxe áudio: " + json.dumps(data)[:300])
    pcm = base64.b64decode(part["data"])
    rate = int((re.search(r"rate=(\d+)", part.get("mimeType", "")) or [0, 24000])[1])
    OUT.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "_", re.sub(r"\[[^\]]*\]", "", text.lower()))[:30].strip("_") or name
    wav = OUT / f"{time.strftime('%Y%m%d-%H%M%S')}_tts_{slug}.wav"
    p = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(rate), "-ac", "1",
                        "-i", "-", str(wav)], input=pcm, capture_output=True)
    if p.returncode:
        raise TTSError("ffmpeg: " + p.stderr.decode(errors="ignore")[-300:])
    return {"files": [str(wav)], "model": m, "seconds": round(len(pcm) / 2 / rate, 2),
            "voice": None if speakers else _voice(voice)}


if __name__ == "__main__":
    a = sys.argv[1:]
    try:
        print(json.dumps(speak(a[0], a[1] if len(a) > 1 else "Kore", a[2] if len(a) > 2 else ""),
                         ensure_ascii=False))
    except TTSError as e:
        print("erro:", e)
