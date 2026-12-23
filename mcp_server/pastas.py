"""Local Windows output routing for Google Flow, Gemini and Muse."""
from __future__ import annotations

from contextvars import ContextVar
from contextlib import contextmanager
import os
import re
import unicodedata
from pathlib import Path

BASE = Path(os.environ.get("GOOGLE_FLOW_MCP_OUT", Path.home() / "Downloads" / "google-flow"))
NO_PROJECT = "_sem-projeto"
KINDS = {"imagem": "imagens", "video": "videos", "montagem": "montagens", "audio": "audio",
         "quadro": "quadros", "conferencia": "conferencia"}
VIDEO_EXT = {"mp4", "mov", "webm"}
AUDIO_EXT = {"wav", "mp3", "m4a", "ogg"}

_current: dict[str, str | None] = {"name": None}


def slug(name: str) -> str:
    """'Pizzas Lá de Casa' -> 'pizzas-la-de-casa'."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")[:60]


def set_project(name: str) -> str:
    s = slug(name)
    if not s:
        raise ValueError("Nome de projeto vazio.")
    _current["name"] = s
    return s


def project() -> str:
    return _override.get() or _current["name"] or slug(os.environ.get("GOOGLE_FLOW_MCP_PROJECT", "")) or NO_PROJECT


def require_project() -> str:
    """Every generation belongs to a client: refuse before anything is opened, sent or reserved."""
    name = project()
    if name == NO_PROJECT:
        raise ValueError("Projeto não definido. Chame pasta_projeto(nome=\"<projeto>\") e repita o pedido. "
                         "Na dúvida, pergunte à pessoa. Nada enviado.")
    return name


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
            "montagem": vid / "montagens", "audio": vid / "audio"}


def out_dir(kind):
    d = paths()[kind]
    d.mkdir(parents=True, exist_ok=True)
    return d


def projects():
    found = set()
    for base in ([BASE, PICTURES, VIDEOS] if SPLIT else [BASE]):
        if base.is_dir():
            found.update(p.name for p in base.iterdir() if p.is_dir() and
                         any((p / k).is_dir() for k in [*KINDS.values(), "brutos"]))
    return sorted(found)
