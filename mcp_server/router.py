"""One door for every bot: read the request and pick the tool.

- UGC for affiliates (a person with the product, "smartphone video", review, unboxing) -> Muse
- Motion for an ad (cinematic, brand animation, product reveal, logo)                 -> Google Flow
- Any image (brand image, thumbnail, photo edit)                                       -> Google Flow
  (0 credits, but with a daily allowance; Gemini when the request names it, asks for a transparent
  background or for several variations. google_quota compares what is left in both)
If the request names a tool ("no Flow", "pelo Muse", "com o Gemini"), that tool wins.
"""
from __future__ import annotations

import re

NAMED = (
    ("muse", re.compile(r"\bmuse\b|meta ai", re.I)),
    ("flow", re.compile(r"\b(google )?flow\b|\bveo\b|\bomni\b", re.I)),
    ("gemini", re.compile(r"\bgemini\b", re.I)),
)
RX_UGC = re.compile(
    r"\bugc\b|afiliad|shopee|tiktok shop|mercado livre|\bml\b|review|resenha|unboxing|depoimento|"
    r"testemunho|pessoa (falando|mostrando|usando|segurando)|gravad[oa] (no|de|com) celular|"
    r"v[ií]deo de celular|selfie|pov\b|influenc|recebidos|achadinho|comprinha|antes e depois", re.I)
RX_MOTION = re.compile(
    r"motion|cinematogr|cinematic|comercial|propaganda|an[uú]ncio|animar|anima[cç][aã]o|"
    r"logo anim|reveal|revela[cç][aã]o|c[aâ]mera lenta|slow ?motion|camadas|frames?\b|vinheta|"
    r"lan[cç]amento|teaser", re.I)
RX_IMAGE = re.compile(
    r"\bimagem\b|\bimage\b|\bfoto\b|thumbnail|thumb\b|capa\b|banner|arte\b|post (do|de|para) (x|instagram)|"
    r"editar (a )?(foto|imagem)|logo\b|fluxion|mascote|meme", re.I)
RX_GEMINI_ONLY = re.compile(r"fundo transparente|sem fundo|transparent background|figurinha|sticker", re.I)
RX_STILL = re.compile(r"\b(imagem|image|foto|thumbnail|thumb|capa|banner|arte|still)\b", re.I)
RX_VIDEO = re.compile(r"v[ií]deo|video|clipe|reels?|shorts?|tiktok", re.I)


def route(request: str, tool: str = "auto") -> dict:
    """Return {"tool": "muse"|"flow"|"gemini", "kind": "video"|"image", "why": ...}."""
    text = request or ""
    if RX_STILL.search(text):
        kind = "image"
    elif RX_VIDEO.search(text) or RX_MOTION.search(text) or RX_UGC.search(text):
        kind = "video"
    else:
        kind = "image" if RX_IMAGE.search(text) else "video"
    if tool != "auto":
        if tool not in ("muse", "flow", "gemini"):
            raise ValueError("ferramenta deve ser auto, muse, flow ou gemini.")
        return {"tool": tool, "kind": kind, "why": "escolhida no pedido"}
    for name, rx in NAMED:
        if rx.search(text):
            return {"tool": name, "kind": kind, "why": f"o pedido nomeia {name}"}
    if kind == "image" and RX_GEMINI_ONLY.search(text):
        return {"tool": "gemini", "kind": "image", "why": "fundo transparente: Gemini (PNG com transparência)"}
    if kind == "image":
        return {"tool": "flow", "kind": "image",
                "why": "imagem: Google Flow (0 créditos, com franquia diária; confira google_quota)"}
    if RX_UGC.search(text):
        return {"tool": "muse", "kind": "video", "why": "UGC de afiliado: Muse (cota grátis da Meta)"}
    if RX_MOTION.search(text):
        return {"tool": "flow", "kind": "video", "why": "motion de propaganda: Google Flow (controle de câmera e quadros)"}
    return {"tool": "muse", "kind": "video", "why": "vídeo sem pista de motion: Muse primeiro (não gasta créditos do Flow)"}
