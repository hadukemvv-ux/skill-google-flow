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
import pastas
API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
MODELS = ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts")  # the second only runs when the first refuses
VOICES = ("Achernar Achird Algenib Algieba Alnilam Aoede Autonoe Callirrhoe Charon Despina "
          "Enceladus Erinome Fenrir Gacrux Iapetus Kore Laomedeia Leda Orus Puck Pulcherrima "
          "Rasalgethi Sadachbia Sadaltager Schedar Sulafat Umbriel Vindemiatrix Zephyr Zubenelgenubi").split()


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


def _extra_words(wav: Path, text: str, timing: list | None = None, so_local: bool = False, motivo: list | None = None) -> list[str] | None:
    """Words heard in the audio that are not in the text (a tag or direction read aloud).
    Fills `timing` with [start_s, word] for timing captions and scenes.
    Google's transcription hears it, and the local faster-whisper is the reserve; None when neither can."""
    import legendas
    ditas, quem = (legendas.local(wav), "sem faster-whisper neste computador") if so_local else legendas.ouvir(wav)  # so_local: the sound was not made by this API, so it stays here
    if ditas is None:
        if motivo is not None:
            motivo.append(quem)
        return None
    if timing is not None:
        timing += [[a, w] for a, _, w in ditas]
    norm = lambda t: re.findall(r"[a-zà-ú]{4,}", t.lower())  # noqa: E731
    want = set(norm(re.sub(r"\[[^\]]*\]|<[^>]*>", " ", text)))
    return [w for w in norm(" ".join(x[2] for x in ditas)) if w not in want]


# Gemini 3.8 TTS reads `text` verbatim: only these stay inline, in angle brackets. Any other [tag]
# is a delivery style and goes in the speech_metadata of the words that follow it.
# https://aistudio.google.com/docs/models/gemini-3.8-flash-tts (migration guide, 27/12/2026)
VOCAL = {"laughs": "laugh", "sighs": "sigh", "gasps": "gasp", "coughs": "cough", "chuckles": "chuckle",
         "short pause": "short pause", "long pause": "long pause", "pause": "short pause",
         "laugh": "laugh", "sigh": "sigh", "breath": "breath", "gasp": "gasp", "cough": "cough",
         "chuckle": "chuckle", "yawns": "yawn", "yawn": "yawn", "sobs": "sob", "sob": "sob"}


def _parts(text: str, style: str = "", speakers: dict | None = None) -> list[dict]:
    """One part per stretch with the same style: "[tag] words" -> {"text", "speech_metadata"}."""
    turns = [(None, text)]
    if speakers:
        names = "|".join(re.escape(n) for n in speakers)
        bits = re.split(rf"(?m)^\s*({names})\s*:\s*", text)
        turns = ([(None, bits[0])] if bits[0].strip() else []) + list(zip(bits[1::2], bits[2::2]))
    parts = []
    for who, said in turns:
        said = re.sub(r"\[([^\]]*)\]", lambda m: f"<{VOCAL[m[1].strip().lower()]}>"
                      if m[1].strip().lower() in VOCAL else m[0], said)
        tags = []
        for bit in re.split(r"(\[[^\]]*\])", said):
            if re.fullmatch(r"\[[^\]]*\]", bit):
                tags.append(bit[1:-1].strip())
                continue
            if not bit.strip():
                continue
            meta = {"style": ", ".join([t for t in tags if t] + ([style] if style else []))}
            if who:
                meta["speaker"] = who
            meta = {k: v for k, v in meta.items() if v}
            parts.append({"text": bit.strip() + "\n", **({"speech_metadata": meta} if meta else {})})
            tags = []
    return parts


def _dados_wav(wav: bytes) -> float | None:
    """Seconds of sound, from the file's own chunks. The declared size may be wrong when the file was streamed."""
    pos, por_segundo = 12, 0
    while pos + 8 <= len(wav):
        nome, tamanho = wav[pos:pos + 4], int.from_bytes(wav[pos + 4:pos + 8], "little")
        if nome == b"fmt ":
            por_segundo = int.from_bytes(wav[pos + 16:pos + 20], "little")
        elif nome == b"data":
            return round(min(tamanho, len(wav) - pos - 8) / por_segundo, 2) if por_segundo else None
        pos += 8 + tamanho + tamanho % 2
    return None


CHUNKS = {b"C2PA", b"c2pa", b"LIST", b"ID3 ", b"id3 ", b"XMP ", b"_PMX", b"bext", b"iXML", b"JUNK", b"junk", b"fact", b"cue "}


def _so_som(pcm: bytes) -> bytes:
    """Raw sound without the content label Google puts after it (C2PA, SynthID). Written as sound, it is a burst of noise at the end.
    Only cuts what is surely not sound: blocks that close exactly at the end of the data, or the label's own marks."""
    inicio = max(0, len(pcm) - 262144)
    for m in re.finditer(b"|".join(re.escape(c) for c in CHUNKS), pcm[inicio:]):
        pos = inicio + m.start()
        fim = pos
        while fim + 8 <= len(pcm) and pcm[fim:fim + 4] in CHUNKS:
            tamanho = int.from_bytes(pcm[fim + 4:fim + 8], "little")
            fim += 8 + tamanho + tamanho % 2
        if fim - len(pcm) in (0, 1) and fim > pos:
            return pcm[:pos - pos % 2]
    caixa = pcm.find(b"jumb", inicio)  # the label without a block around it: a box with its own size, big endian
    if caixa >= 4 and b"c2pa" in pcm[caixa:]:
        return pcm[:(caixa - 4) - (caixa - 4) % 2]
    return pcm


def speak(text: str, voice: str = "Kore", style: str = "", speakers: dict | None = None,
          model: str | None = None, name: str = "voz") -> dict:
    """text: what is said, with audio tags. style: how to say it (free text).
    speakers: {"Ana": "Kore", "Beto": "Puck"} for a dialogue written as 'Ana: ...\\nBeto: ...'."""
    if not text.strip():
        raise TTSError("Texto vazio.")
    if len(style.split()) > 6:
        raise TTSError("Estilo longo demais: o modelo lê em voz alta. Use 3 a 5 palavras, "
                       "ex.: 'playful Brazilian radio announcer'.")
    if speakers and len(speakers) > 2:
        raise TTSError("O Gemini TTS aceita até 2 pessoas por áudio. Divida o diálogo.")
    parts = _parts(text, style.strip(), speakers)
    if speakers:
        speech = {"multiSpeakerVoiceConfig": {"speakerVoiceConfigs": [
            {"speaker": who, "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": _voice(v)}}}
            for who, v in speakers.items()]}}
    else:
        speech = {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": _voice(voice)}}}
    body = json.dumps({"contents": [{"parts": parts}],
                       "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": speech}}).encode()
    out = _speak_once(body, model, text, name, speakers, voice)
    words=[]
    motivo=[]
    extra=_extra_words(Path(out["files"][0]),text,words,motivo=motivo)
    if motivo:
        out["check_motivo"]=motivo[0]
    out.update(attempts=1,words=words,check="sem verificação" if extra is None else
               ("ok" if len(extra)<2 else "revisar palavras extras, sem repetir"))
    return out


def _speak_once(body: bytes, model: str | None, text: str, name: str, speakers, voice) -> dict:
    key, last = _key(), ""
    for m in ([model] if model else MODELS):
        req = urllib.request.Request(API.format(model=m), data=body, method="POST",
                                     headers={"Content-Type": "application/json", "x-goog-api-key": key})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                data=json.loads(r.read())
            break
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="ignore")
            last = f"{m}: HTTP {e.code} {re.sub(r'\\s+', ' ', msg)[:300]}"
            if e.code in (404, 400, 429) and not model:
                continue  # refused without producing anything (quota over, model not on this key): the next one
            raise TTSError("A API do Gemini recusou: " + last)
    else:
        raise TTSError("Nenhum modelo de voz respondeu. " + last)
    try:
        part = data["candidates"][0]["content"]["parts"][0]["inlineData"]
    except (KeyError, IndexError):
        raise TTSError("A resposta não trouxe áudio: " + json.dumps(data)[:300])
    pcm = base64.b64decode(part["data"])
    rate = int((re.search(r"rate=(\d+)", part.get("mimeType", "")) or [0, 24000])[1])
    slug = re.sub(r"[^a-z0-9]+", "_", re.sub(r"\[[^\]]*\]|<[^>]*>", "", text.lower()))[:30].strip("_") or name
    wav = pastas.livre(pastas.out_dir("audio") / f"{time.strftime('%Y%m%d-%H%M%S')}_tts_{slug}.wav")
    if pcm[:4] == b"RIFF":  # a finished file: read as raw sound, its header becomes a click
        wav.write_bytes(pcm)
        som = _dados_wav(pcm)
        return {"files": [str(wav)], "model": m, "seconds": som, "voice": None if speakers else _voice(voice)}
    pcm = _so_som(pcm)
    p = subprocess.run(["ffmpeg", "-v", "error", "-threads", "4", "-y", "-f", "s16le", "-ar", str(rate), "-ac", "1",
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
