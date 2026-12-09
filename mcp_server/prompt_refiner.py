"""Prompt refiner: turns what the user asked for into a precise generation prompt, and refuses
vague prompts. The MCP cannot write the model's text, but it can refuse to run until the text
is specific — that is what makes the refinement mandatory.

Two ways in:
- spec (preferred): structured fields; the server assembles the final English prompt.
- prompt: free text; it must pass check() or the tool returns what is missing.
"""
from __future__ import annotations

import re

# Field order is the order they appear in the final prompt.
IMAGE_FIELDS = {
    "style": "medium and genre, e.g. 'professional food photography', '3D clay render', 'flat vector illustration'",
    "subject": "the main subject with its concrete details (materials, colours, count, size)",
    "action": "what the subject is doing / its pose or state",
    "setting": "where it is: background, surface, environment, time of day",
    "composition": "framing and viewpoint, e.g. 'centred, eye-level, subject fills 60% of the frame, 9:16'",
    "camera": "lens and depth of field, e.g. '85mm, f/2.0, shallow depth of field'",
    "lighting": "light source, direction, quality and colour, e.g. 'warm key light from the left, soft rim light'",
    "mood": "palette and atmosphere",
    "keep": "what must stay exactly as in the reference(s): logos, brand items, shapes, colours",
    "text": "exact text to render (in quotes), or 'no text'",
    "avoid": "what must NOT appear (extra fingers, watermarks, sesame seeds...)",
}
IMAGE_REQUIRED = ("style", "subject", "setting", "composition", "lighting")

VIDEO_FIELDS = {
    "start": "what is on screen at the first frame (usually the source image)",
    "motion": "what moves and how, in order (beat by beat if there are several)",
    "physics": "how EACH material behaves, so nothing moves like a rigid cut-out: cheese stretches, "
               "sags and drips; shredded meat strands separate, flutter and settle loosely; lettuce "
               "edges flutter and fold on impact; tomato slices wobble, release juice droplets; "
               "buns squash slightly and bounce; crumbs and sauce splash outwards; steam curls",
    "camera_move": "camera movement: static, slow push-in, orbit left, crane up, handheld...",
    "pace": "speed and timing over the ~8 s clip (slow-motion, quick, holds at the end)",
    "end": "what the last frame shows",
    "sound": "audio: music style, ambience, effects, or 'no music'",
    "keep": "what must not change: logos, product shape, colours, faces",
    "avoid": "what must not happen (morphing, text glitches, extra objects)",
    "voiceover": "what the attached voice SAYS, word for word in quotes, plus language and tone "
                 "(e.g. in Brazilian Portuguese, warm and confident: \"...\"); fits in ~8 s (max ~20 words)",
}
VIDEO_REQUIRED = ("motion", "physics", "camera_move", "sound")

EDIT_FIELDS = {
    "change": "the exact change, with concrete details",
    "where": "where in the image (object or region)",
    "keep": "what must stay untouched",
    "avoid": "what must not appear",
}
EDIT_REQUIRED = ("change",)

# Words that show a free-text prompt covers a dimension (English + Portuguese).
SIGNALS = {
    "lighting": r"light|lit\b|lighting|sun|glow|shadow|backlit|golden hour|neon|soft box|softbox|luz|ilumina|sombra",
    "composition": r"close-up|closeup|wide|shot|angle|view|framing|frame|centred|centered|top-down|overhead|eye-level|"
                   r"portrait|landscape|\d+:\d+|enquadr|plano|vista|ângulo|angulo",
    "style": r"photo|photograph|render|illustration|painting|cinematic|realistic|editorial|3d|vector|anime|watercolor|"
             r"foto|ilustra|pintura|realista",
    "setting": r"background|on a|in a|at a|inside|outside|table|street|studio|forest|room|board|surface|fundo|mesa|"
               r"cenário|cenario|estúdio|estudio",
    "camera_move": r"camera|push|pull|dolly|orbit|pan|tilt|crane|static|handheld|zoom|tracking|câmera|camera fixa",
    "motion": r"move|moving|spin|rotate|fall|drop|rise|walk|turn|fly|flow|slide|assemble|stack|explode|"
              r"gira|cai|sobe|anda|monta|move",
    "physics": r"stretch|drip|droop|sag|ooze|melt|bounce|wobble|jiggle|flutter|squash|squish|splash|"
               r"droplet|crumb|strand|fiber|fibre|steam|deform|bend|fold|ripple|flex|"
               r"estica|escorr|derret|balan|quica|treme|respinga|migalh|fiapo|vapor|amass|dobra",
    "sound": r"music|sound|audio|ambience|ambient|sfx|silent|no music|jazz|beat|música|musica|som|trilha",
}
MIN_WORDS = {"image": 35, "video": 25, "edit": 6}


def fields(kind: str) -> dict[str, str]:
    return {"image": IMAGE_FIELDS, "video": VIDEO_FIELDS, "edit": EDIT_FIELDS}[kind]


def required(kind: str) -> tuple[str, ...]:
    return {"image": IMAGE_REQUIRED, "video": VIDEO_REQUIRED, "edit": EDIT_REQUIRED}[kind]


ANCHOR = ("Animate the provided frame(s) exactly as they are: keep every object, shape, colour, "
          "texture, logo and lettering identical; do not redesign, recolour, replace or add objects, "
          "and do not cut to a new composition.")


def build(spec: dict, kind: str, anchored: bool = False) -> str:
    """Assemble the final prompt from a spec. Raises ValueError listing missing fields."""
    spec = {k: str(v).strip() for k, v in (spec or {}).items() if v is not None and str(v).strip()}
    unknown = set(spec) - set(fields(kind))
    if unknown:
        raise ValueError(f"Campos desconhecidos para {kind}: {sorted(unknown)}. Use: {list(fields(kind))}.")
    if anchored and kind == "video":
        extra = [f for f in ("start", "end") if f in spec]
        if extra:
            raise ValueError(
                f"Com imagem de referência/quadro, não descreva a aparência ({', '.join(extra)}): a imagem "
                "manda. Descreva só o que MUDA (motion, physics, camera_move, pace, sound) e, se quiser, keep.")
    missing = [f for f in required(kind) if f not in spec]
    if missing:
        raise ValueError(missing_message(kind, missing))
    s = spec
    if kind == "image":
        parts = [f"{s['style']} of {s['subject']}" + (f", {s['action']}" if "action" in s else "") + "."]
        for key, label in (("setting", "Setting"), ("composition", "Composition"), ("camera", "Camera"),
                           ("lighting", "Lighting"), ("mood", "Mood and palette")):
            if key in s:
                parts.append(f"{label}: {s[key]}.")
        if "keep" in s:
            parts.append(f"Keep exactly as in the reference: {s['keep']}.")
        if "text" in s:
            parts.append(f"Text in image: {s['text']}.")
        elif "keep" in s:
            parts.append("Do not add any new text or watermarks; only the lettering kept from the reference.")
        else:
            parts.append("No text, letters or watermarks.")
        if "avoid" in s:
            parts.append(f"Avoid: {s['avoid']}.")
        return " ".join(parts)
    if kind == "video":
        parts = [ANCHOR] if anchored else []
        if "start" in s:
            parts.append(f"Opening frame: {s['start']}.")
        parts.append(f"Action: {s['motion']}.")
        parts.append(f"Physical detail, everything soft and alive (never rigid flat layers): {s['physics']}.")
        parts.append(f"Camera: {s['camera_move']}.")
        if "pace" in s:
            parts.append(f"Pacing: {s['pace']}.")
        if "end" in s:
            parts.append(f"Final frame: {s['end']}.")
        parts.append(f"Audio: {s['sound']}.")
        if "voiceover" in s:
            parts.append(f"Voiceover, spoken clearly by the attached voice, synced to the action: {s['voiceover']}. "
                         "No on-screen subtitles.")
        if "keep" in s:
            parts.append(f"Keep consistent throughout: {s['keep']}.")
        base_avoid = ("rigid stiff objects sliding like flat cut-outs or stickers, layers moving as solid blocks, "
                      "morphing, warping, flicker, unreadable or changing logos")
        parts.append(f"Avoid: {base_avoid}" + (f", {s['avoid']}" if "avoid" in s else "") + ".")
        return " ".join(parts)
    parts = [s["change"] + (f" — on {s['where']}" if "where" in s else "") + "."]
    if "keep" in s:
        parts.append(f"Keep everything else unchanged, especially {s['keep']}.")
    if "avoid" in s:
        parts.append(f"Avoid: {s['avoid']}.")
    return " ".join(parts)


def check(prompt: str, kind: str) -> list[str]:
    """Dimensions a free-text prompt is missing (empty list = good enough)."""
    text = prompt or ""
    gaps = []
    words = len(re.findall(r"\w+", text))
    if words < MIN_WORDS[kind]:
        gaps.append(f"detalhe (tem {words} palavras; mínimo {MIN_WORDS[kind]})")
    dims = {"image": ("style", "setting", "composition", "lighting"),
            "video": ("motion", "physics", "camera_move", "sound"),
            "edit": ()}[kind]
    for d in dims:
        if not re.search(SIGNALS[d], text, re.I):
            gaps.append(d)
    return gaps


def missing_message(kind: str, missing: list[str]) -> str:
    lines = [f"Comando {kind} impreciso. Faltam: {', '.join(missing)}.",
             "Refine com o que o usuário pediu (pergunte a ele se não souber) e chame de novo,",
             "de preferência com `spec` (o MCP monta o comando final). Campos:"]
    for k, v in fields(kind).items():
        flag = " (obrigatório)" if k in required(kind) else ""
        lines.append(f"- {k}{flag}: {v}")
    return "\n".join(lines)


def resolve(prompt: str | None, spec: dict | None, kind: str, anchored: bool = False) -> str:
    """Final prompt from spec or prompt; raises ValueError with guidance when too vague.
    anchored: the generation starts from image(s) (animate, frames, references): the image rules,
    the text only describes change."""
    if spec:
        return build(spec, kind, anchored)
    gaps = check(prompt or "", kind)
    if gaps:
        raise ValueError(missing_message(kind, gaps))
    return (ANCHOR + " " + prompt.strip()) if anchored and kind == "video" else prompt.strip()
