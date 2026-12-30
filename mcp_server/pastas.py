"""Local Windows output routing for Google Flow, Gemini and Muse."""
from __future__ import annotations

from contextvars import ContextVar
from contextlib import contextmanager
import hashlib
import os
import re
import shutil
import time
import unicodedata
from pathlib import Path

BASE = Path(os.environ.get("GOOGLE_FLOW_MCP_OUT", Path.home() / "Downloads" / "google-flow"))
NO_PROJECT = "_sem-projeto"
KINDS = {"imagem": "imagens", "video": "videos", "montagem": "montagens", "audio": "audio",
         "musica": "audio/musicas", "efeito": "audio/efeitos",
         "quadro": "quadros", "conferencia": "conferencia"}
VIDEO_EXT = {"mp4", "mov", "webm"}
AUDIO_EXT = {"wav", "mp3", "m4a", "ogg", "flac", "aac"}
AUDIO_KINDS = {"narracao": "audio", "musica": "musica", "efeito": "efeito"}
_AUDIO_WORDS = {"narracao": {"tts", "voz", "voice", "narracao", "narration", "locucao"},
                "musica": {"musica", "music", "trilha", "song", "jingle", "soundtrack", "instrumental"},
                "efeito": {"efeito", "sfx", "whoosh", "foley", "effect"}}

_current: dict[str, str | None] = {"name": None}
_escolhas: dict[str, float] = {}  # project -> when a conversation last chose it on this server
JANELA_S = 6 * 3600


def slug(name: str) -> str:
    """'Pizzas Lá de Casa' -> 'pizzas-la-de-casa'."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")[:60]


def set_project(name: str) -> str:
    s = slug(name)
    if not s:
        raise ValueError("Nome de projeto vazio.")
    _current["name"] = s
    _escolhas[s] = time.monotonic()
    return s


def escolhidos() -> list[str]:
    """Projects chosen here in the last hours. More than one may mean two conversations on the same server."""
    agora = time.monotonic()
    return sorted(n for n, quando in _escolhas.items() if agora - quando < JANELA_S)


def project() -> str:
    return _override.get() or _current["name"] or slug(os.environ.get("GOOGLE_FLOW_MCP_PROJECT", "")) or NO_PROJECT


def require_project() -> str:
    """Every generation belongs to a client: refuse before anything is opened, sent or reserved."""
    name = project()
    if name == NO_PROJECT:
        raise ValueError("Projeto não definido. Chame pasta_projeto(nome=\"<projeto>\") e repita o pedido. "
                         "Na dúvida, pergunte à pessoa. Nada enviado.")
    return name


def audio_kind(filename: str) -> str | None:
    """narracao, musica or efeito from the file name. None when unclear, so a person decides."""
    words = set(slug(Path(filename).stem).split("-"))
    found = [kind for kind, known in _AUDIO_WORDS.items() if words & known]
    return found[0] if len(found) == 1 else None


def store_audio(file: str, kind: str = "") -> tuple[Path, str, bool]:
    """Copy an audio into the current project. Never moves, deletes or overwrites the original."""
    require_project()
    src = Path(file).expanduser().resolve()
    if not src.is_file() or src.suffix.lower().lstrip(".") not in AUDIO_EXT or not src.stat().st_size:
        raise ValueError("Informe um arquivo de áudio existente: " + ", ".join(sorted(AUDIO_EXT)) + ".")
    kind = slug(kind) or audio_kind(src.name)
    if kind not in AUDIO_KINDS:
        raise ValueError("Não reconheci o tipo pelo nome. Pergunte e informe tipo: narracao, musica ou efeito.")
    folder = out_dir(AUDIO_KINDS[kind])
    if src.parent == folder.resolve():
        return src, kind, False
    digest = hashlib.sha256(src.read_bytes()).digest()
    dest, n = folder / src.name, 1
    while dest.exists():
        if hashlib.sha256(dest.read_bytes()).digest() == digest:
            return dest, kind, False
        n += 1
        dest = folder / f"{src.stem}-{n}{src.suffix}"
    shutil.copy2(src, dest)
    return dest, kind, True


def kind_for_ext(ext: str) -> str:
    ext = ext.lower().lstrip(".")
    return "video" if ext in VIDEO_EXT else "audio" if ext in AUDIO_EXT else "imagem"



_override = ContextVar("download_project", default=None)
PICTURES = Path.home() / "Pictures" / "Google Flow"
VIDEOS = Path.home() / "Videos" / "Google Flow"
SPLIT = not os.environ.get("GOOGLE_FLOW_MCP_OUT")


@contextmanager
def downloading(name):
    if not name:
        yield
        return
    chosen = NO_PROJECT if name == NO_PROJECT else slug(name)
    if not chosen:
        raise ValueError("Projeto de download inválido")
    token = _override.set(chosen)
    try:
        yield
    finally:
        _override.reset(token)


def paths():
    name = project()
    if not SPLIT:
        return {kind: BASE / name / folder for kind, folder in KINDS.items()}
    pic, vid = PICTURES / name, VIDEOS / name
    return {"imagem": pic / "imagens", "quadro": pic / "quadros",
            "conferencia": pic / "conferencia", "video": vid / "brutos",
            "montagem": vid / "montagens", "audio": vid / "audio",
            "musica": vid / "audio" / "musicas", "efeito": vid / "audio" / "efeitos"}


def out_dir(kind):
    d = paths()[kind]
    d.mkdir(parents=True, exist_ok=True)
    return d


def guardar(folder: Path, nome: str, ext: str, data: bytes) -> Path:
    """Write a new file and never touch an existing one, even when two saves happen at the same instant."""
    n = 1
    while True:
        path = folder / (f"{nome}.{ext}" if n == 1 else f"{nome}-{n}.{ext}")
        try:
            with open(path, "xb") as f:
                f.write(data)
            return path
        except FileExistsError:
            n += 1


def livre(path: Path) -> Path:
    """A free name for tools that write the file themselves (browser download, ffmpeg)."""
    n, out = 1, path
    while out.exists():
        n += 1
        out = path.with_stem(f"{path.stem}-{n}")
    return out


def projects():
    found = set()
    for base in ([BASE, PICTURES, VIDEOS] if SPLIT else [BASE]):
        if base.is_dir():
            found.update(p.name for p in base.iterdir() if p.is_dir() and
                         any((p / k).is_dir() for k in [*KINDS.values(), "brutos"]))
    return sorted(found)
