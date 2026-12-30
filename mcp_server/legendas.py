"""Legendas com o tempo de cada palavra, pela transcrição do Google (gemini-transcribe-1), com a chave que o gemini_tts já usa.

Na faixa gratuita da API o Google usa o conteúdo enviado para melhorar os produtos dele. Isso aparece no plano, antes do envio.
Formato conferido só na documentação (30/12/2026), ainda não numa resposta de verdade:
https://aistudio.google.com/docs/models/gemini-transcribe-1 e https://ai.google.dev/gemini-api/docs/generate-content/transcribe
"""
from __future__ import annotations

import asyncio
import base64
import json
import re
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

import pastas

MODELO = "gemini-transcribe-1"
BASE = "https://generativelanguage.googleapis.com/v1beta/"
MAX_MIN = 60  # the audio goes inside the request
PRIVACIDADE = ("Na faixa gratuita da API, o Google usa o áudio enviado para melhorar os produtos dele. Não mande conversa particular nem dado de cliente. "
               "Na faixa paga ele não usa, e há cobrança.")


class LegendaErro(Exception):
    pass


def _som(arquivo: Path) -> bytes:
    """Only the sound leaves the computer, small and in one channel."""
    with tempfile.TemporaryDirectory() as d:
        mp3 = Path(d) / "som.mp3"
        r = subprocess.run(["ffmpeg", "-v", "error", "-threads", "4", "-y", "-i", str(arquivo), "-vn", "-ac", "1", "-ar", "16000", "-b:a", "48k", str(mp3)],
                           capture_output=True)
        if r.returncode or not mp3.exists() or mp3.stat().st_size < 200:
            raise LegendaErro("Não achei som neste arquivo. Nada enviado.")
        return mp3.read_bytes()


def _segundos(v) -> float | None:
    """"0.100s", 0.1 or {"seconds": 1, "nanos": 500000000}."""
    if isinstance(v, dict):
        return float(v.get("seconds") or 0) + float(v.get("nanos") or 0) / 1e9
    try:
        return float(str(v).rstrip("s"))
    except ValueError:
        return None


def palavras(no, texto: str = "") -> list[list]:
    """[start, end, word] from either shape the documentation shows. An index counts UTF-8 bytes, not letters."""
    out = []
    if isinstance(no, list):
        for x in no:
            out += palavras(x, texto)
    elif isinstance(no, dict):
        ini, fim = no.get("startOffset", no.get("start_offset")), no.get("endOffset", no.get("end_offset"))
        if ini is not None and fim is not None:
            dita = no.get("word") or no.get("text")
            a, b = no.get("startIndex", no.get("start_index", 0)), no.get("endIndex", no.get("end_index"))
            if not dita and b is not None:
                dita = texto.encode()[a or 0:b].decode(errors="ignore")
            i, f = _segundos(ini), _segundos(fim)
            return [[round(i, 2), round(max(i, f), 2), dita.strip()]] if dita and dita.strip() and i is not None and f is not None else []
        dentro = no["text"] if isinstance(no.get("text"), str) else texto
        for v in no.values():
            if isinstance(v, (dict, list)):
                out += palavras(v, dentro)
    return out


def _pedidos(som: bytes, idioma: str) -> list[tuple[str, dict]]:
    """The two documented ways to ask for the same thing. The second only runs when the first is refused as malformed."""
    dado = base64.b64encode(som).decode()
    codigos = [idioma] if idioma else []
    return [
        (f"models/{MODELO}:generateContent", {
            "contents": [{"role": "user", "parts": [{"inlineData": {"mimeType": "audio/mp3", "data": dado}}]}],
            "generationConfig": {"audioTranscriptionConfig": {"mode": "VERBATIM", "wordTimestamp": True, "languageCodes": codigos}}}),
        ("interactions", {
            "model": MODELO, "input": [{"type": "audio", "data": dado, "mime_type": "audio/mp3"}],
            "generation_config": {"transcription_config": {"language_codes": codigos,
                                                           "mode": {"type": "verbatim", "timestamp_granularities": ["word"]}}}})]


def _forma(no, fundo: int = 0):
    """Only the names of the fields: an answer we cannot read must not put the person's words in an error."""
    if isinstance(no, dict) and fundo < 7:
        return {k: _forma(v, fundo + 1) for k, v in list(no.items())[:12]}
    if isinstance(no, list) and fundo < 7:
        return [_forma(no[0], fundo + 1)] if no else []
    return type(no).__name__


def transcrever(arquivo: Path, idioma: str = "pt-BR") -> list[list]:
    """One request to Google. Raises LegendaErro with the reason."""
    import tts
    try:
        chave = tts._key()
    except tts.TTSError as e:
        raise LegendaErro(str(e)) from None
    som, ultimo = _som(arquivo), ""
    for caminho, corpo in _pedidos(som, idioma):
        req = urllib.request.Request(BASE + caminho, data=json.dumps(corpo).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "x-goog-api-key": chave})
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                dados = json.loads(r.read())
        except urllib.error.HTTPError as e:
            ultimo = f"HTTP {e.code} " + re.sub(r"\s+", " ", e.read().decode(errors="ignore"))[:300]
            if e.code == 400:
                continue
            break
        except (OSError, ValueError) as e:
            raise LegendaErro(f"A transcrição do Google não respondeu ({e.__class__.__name__}).") from None
        ditas = sorted(palavras(dados))
        if ditas:
            return ditas
        raise LegendaErro("O Google respondeu sem o tempo das palavras. Campos: " + json.dumps(_forma(dados))[:500])
    raise LegendaErro("O Google recusou a transcrição: " + ultimo)


def local(arquivo: Path) -> list[list] | None:
    """Reserve on the person's own computer, when faster-whisper is installed. It gets more words wrong."""
    try:
        import numpy as np
        from faster_whisper import WhisperModel
    except ImportError:
        return None
    raw = subprocess.run(["ffmpeg", "-v", "error", "-threads", "4", "-i", str(arquivo), "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
                         capture_output=True).stdout
    trechos, _ = WhisperModel("small", device="cpu", compute_type="int8").transcribe(np.frombuffer(raw, dtype=np.float32), word_timestamps=True)
    return [[round(w.start, 2), round(w.end, 2), w.word.strip()] for t in trechos for w in (t.words or [])]


def ouvir(arquivo: Path, idioma: str = "pt-BR") -> tuple[list[list] | None, str]:
    """Words and who heard them: Google first, then this computer."""
    try:
        return transcrever(arquivo, idioma), "Google"
    except LegendaErro as e:
        ditas = local(arquivo)
        return ditas, "transcritor do computador, porque: " + str(e) if ditas is not None else str(e)


def blocos(ditas: list[list], maximo: int = 4) -> list[dict]:
    """Short captions for video_compose. A pause, the end of a sentence or 28 letters also close one."""
    out, atual = [], []

    def fecha():
        if atual:
            out.append({"text": " ".join(p[2] for p in atual), "start": atual[0][0], "end": atual[-1][1]})
            atual.clear()
    for p in ditas:
        if atual and (len(atual) >= maximo or p[0] - atual[-1][1] > 0.6 or len(" ".join(x[2] for x in atual) + p[2]) > 27):
            fecha()
        atual.append(p)
        if re.search(r"[.!?…]$", p[2]):
            fecha()
    fecha()
    for i, b in enumerate(out):  # stay a moment on the screen, never over the next one
        limite = out[i + 1]["start"] if i + 1 < len(out) else b["end"] + 0.4
        b["end"] = round(max(b["start"] + 0.1, min(max(b["end"] + 0.15, b["start"] + 0.5), limite)), 2)
    return out


def srt(itens: list[dict]) -> str:
    def t(s):
        ms = round(s * 1000)
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    return "\n".join(f"{n}\n{t(b['start'])} --> {t(b['end'])}\n{b['text']}\n" for n, b in enumerate(itens, 1))


async def legendas_da_voz(file: str, idioma: str = "pt-BR", palavras_por_legenda: int = 4, executar: bool = False) -> dict:
    """Escuta a fala de um vídeo ou áudio e devolve as legendas prontas, com o tempo de cada palavra e um arquivo .srt.
    Passe `itens` em captions.items do video_compose para queimar no vídeo. O .srt serve para o YouTube.
    Envia só o som para a API do Google, com a mesma chave do gemini_tts: mostre o aviso de privacidade antes.
    idioma: código como pt-BR ou en-US. Vazio deixa o Google descobrir. executar=false só mostra o plano.
    Confira nomes próprios e preços no texto antes de publicar."""
    import consent
    import creations
    from vids_som import duracao
    p = Path(file)
    if not p.is_file():
        raise ValueError(f"Arquivo não encontrado: {file}")
    if type(palavras_por_legenda) is not int or not 1 <= palavras_por_legenda <= 10:
        raise ValueError("palavras_por_legenda vai de 1 a 10.")
    if idioma and not re.fullmatch(r"[a-z]{2,3}(-[A-Za-z0-9]{2,8})?", idioma):
        raise ValueError("idioma deve ser um código como pt-BR, ou vazio.")
    dura = await asyncio.to_thread(duracao, p)
    if dura and dura > MAX_MIN * 60:
        raise ValueError(f"O arquivo passa de {MAX_MIN} minutos. Corte antes.")
    gasto = "Grátis na faixa gratuita da API. Se a chave for paga, perto de US$ 0,19 por hora de áudio."
    if not executar:
        return {"plano": True, "envios": 0, "arquivo": str(p), "duracao_s": dura, "gasto_previsto": gasto, "privacidade": PRIVACIDADE,
                "proximo": "Mostre o gasto e a privacidade. Com o ok da pessoa, repita com executar=true."}
    await consent.ask("API gemini_transcribe", dict(modelo=MODELO, pedido=dict(arquivo=str(p), idioma=idioma), alerta=PRIVACIDADE))
    ditas, quem = await asyncio.to_thread(ouvir, p, idioma)
    if ditas is None:
        return {"error": quem, "enviado": "incerto"}
    if not ditas:
        return {"error": "Não ouvi nenhuma fala neste arquivo.", "enviado": "sim"}
    itens = blocos(ditas, palavras_por_legenda)
    destino = pastas.guardar(pastas.out_dir("audio"), f"{time.strftime('%Y%m%d-%H%M%S')}_legendas_{pastas.slug(p.stem)[:30] or 'video'}", "srt",
                             ("\ufeff" + srt(itens)).encode("utf-8"))
    out = {"files": [str(destino)], "ouvido_por": quem, "texto": " ".join(x[2] for x in ditas), "itens": itens,
           "words": [[a, w] for a, _, w in ditas], "gasto_previsto": gasto,
           "conferir": "Leia o texto com a pessoa: nomes, preços e marcas podem sair errados."}
    try:
        await asyncio.to_thread(creations.capture, "Gemini API", "transcribe", {"prompt": out["texto"][:400]}, out)
    except Exception:
        pass
    return out


def register(mcp) -> None:
    mcp.tool()(legendas_da_voz)
