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


def _extra_words(wav: Path, text: str, timing: list | None = None) -> list[str] | None:
    """Words heard in the audio that are not in the text (a tag or direction read aloud).
    Fills `timing` with [start_s, word] for timing captions and scenes.
    Uses local faster-whisper if installed; None when it is not."""
    try:
        import numpy as np
        from faster_whisper import WhisperModel
    except ImportError:
        return None
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(wav), "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
                         capture_output=True).stdout
    segs, _ = WhisperModel("small", device="cpu", compute_type="int8").transcribe(
        np.frombuffer(raw, dtype=np.float32), word_timestamps=True)
    segs = list(segs)
    if timing is not None:
        timing += [[round(w.start, 2), w.word.strip()] for x in segs for w in (x.words or [])]
    norm = lambda t: re.findall(r"[a-zà-ú]{4,}", t.lower())  # noqa: E731
    want = set(norm(re.sub(r"\[[^\]]*\]", " ", text)))
    return [w for w in norm(" ".join(x.text for x in segs)) if w not in want]


def speak(text: str, voice: str = "Kore", style: str = "", speakers: dict | None = None,
          model: str | None = None, name: str = "voz") -> dict:
    """text: what is said, with audio tags. style: how to say it (free text).
    speakers: {"Ana": "Kore", "Beto": "Puck"} for a dialogue written as 'Ana: ...\\nBeto: ...'."""
    if not text.strip():
        raise TTSError("Texto vazio.")
    if len(style.split()) > 6:
        raise TTSError("Estilo longo demais: o modelo lê em voz alta. Use 3 a 5 palavras, "
                       "ex.: 'playful Brazilian radio announcer'.")
    # Directions in plain text or in a leading [tag] were read aloud in tests; the format from
    # Google's TTS prompting guide (director's notes, then the transcript) keeps them silent
    prompt = (f"### DIRECTOR'S NOTES\nStyle: {style.strip()}\n\n#### TRANSCRIPT\n{text}"
              if style.strip() else text)
    if speakers:
        speech = {"multiSpeakerVoiceConfig": {"speakerVoiceConfigs": [
            {"speaker": who, "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": _voice(v)}}}
            for who, v in speakers.items()]}}
    else:
        speech = {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": _voice(voice)}}}
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}],
                       "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": speech}}).encode()
    for attempt in range(3):
        out = _speak_once(body, model, text, name, speakers, voice)
        words: list = []
        extra = _extra_words(Path(out["files"][0]), text, words)
        if words:
            out["words"] = words
        out["check"] = "sem verificação (instale faster-whisper)" if extra is None else (
            "ok" if len(extra) < 2 else f"leu palavras a mais: {' '.join(extra[:6])}")
        if extra is None or len(extra) < 2:
            out["attempts"] = attempt + 1
            return out
        Path(out["files"][0]).unlink(missing_ok=True)
    out["attempts"] = 3
    out["files"] = []
    raise TTSError("Em 3 tentativas o modelo falou palavras que não estão no texto ("
                   + out["check"] + "). Simplifique o estilo ou tire etiquetas.")


def _speak_once(body: bytes, model: str | None, text: str, name: str, speakers, voice) -> dict:
    key, last = _key(), ""
    for m in ([model] if model else MODELS):
        req = urllib.request.Request(API.format(model=m), data=body, method="POST",
                                     headers={"Content-Type": "application/json", "x-goog-api-key": key})
        try:
            for wait in (0, 6, 15):  # 503 = model busy right now: wait and try again
                time.sleep(wait)
                try:
                    with urllib.request.urlopen(req, timeout=180) as r:
                        data = json.loads(r.read())
                    break
                except urllib.error.HTTPError as e:
                    if e.code != 503 or wait == 15:
                        raise
            break
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="ignore")
            last = f"{m}: HTTP {e.code} {re.sub(r'\\s+', ' ', msg)[:300]}"
            if e.code in (404, 400, 429) and not model:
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
