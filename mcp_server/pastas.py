"""Where each generated file is saved: one folder per client or project, one subfolder per kind.

    Downloads/google-flow/<projeto>/imagens      images (Flow, Gemini, Muse)
                                  /videos       raw generated videos
                                  /montagens    finished edits (video_compose)
                                  /audio        voices (gemini_tts)
                                  /quadros      frames saved from videos (video_frame)
                                  /conferencia  check sheets (video_seam)
    Downloads/google-flow/_sem-projeto/...      when no project was set

The project lives in this process only: each chat runs its own MCP server, so parallel chats for
different clients never write into each other's folder. Set it with set_project() (tool
`pasta_projeto`) at the start of the work, or with GOOGLE_FLOW_MCP_PROJECT.
"""
from __future__ import annotations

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
    return _current["name"] or slug(os.environ.get("GOOGLE_FLOW_MCP_PROJECT", "")) or NO_PROJECT


def kind_for_ext(ext: str) -> str:
    ext = ext.lower().lstrip(".")
    return "video" if ext in VIDEO_EXT else "audio" if ext in AUDIO_EXT else "imagem"


def out_dir(kind: str) -> Path:
    """Folder for a file of this kind in the current project (created if missing)."""
    d = BASE / project() / KINDS[kind]
    d.mkdir(parents=True, exist_ok=True)
    return d


def projects() -> list[str]:
    if not BASE.exists():
        return []
    return sorted(p.name for p in BASE.iterdir()
                  if p.is_dir() and any((p / k).is_dir() for k in KINDS.values()))
