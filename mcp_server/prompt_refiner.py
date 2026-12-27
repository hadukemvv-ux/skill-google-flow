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
    "purpose": "what the image is FOR and what the viewer must feel or understand, e.g. 'hero photo "
               "for a delivery menu: the burger must look juicy and read clearly at thumbnail size'",
    "style": "medium and genre, e.g. 'professional food photography', '3D clay render', 'flat vector illustration'",
    "subject": "the main subject with its concrete details (materials, colours, count, size)",
    "action": "what the subject is doing / its pose or state",
    "setting": "where it is: background, surface, environment, time of day",
    "composition": "framing and viewpoint, e.g. 'centred, eye-level, subject fills 60% of the frame, 9:16'",
    "camera": "lens, distance and depth of field, e.g. '85mm at 40 cm, f/2.0, shallow depth of field, "
              "focus on the melted cheese'",
    "lighting": "light source, direction, quality, colour temperature and shadows, e.g. 'warm 3200K key "
                "light from the left window, soft rim light from behind, gentle shadows to the right'",
    "mood": "palette and atmosphere",
    "keep": "what must stay exactly as in the reference(s): logos, brand items, shapes, colours",
    "text": "exact text to render (in quotes), or 'no text'",
    "avoid": "what must NOT appear (extra fingers, watermarks, sesame seeds...)",
}
IMAGE_REQUIRED = ("purpose", "style", "subject", "setting", "composition", "camera", "lighting")

VIDEO_FIELDS = {
    "purpose": "what the clip is FOR and the feeling it must leave, e.g. 'ad opening for Reels: make "
               "the viewer stop scrolling and crave the pizza in the first 2 s'",
    "start": "what is on screen at the first frame (usually the source image)",
    "motion": "what moves and how, in order (beat by beat if there are several)",
    "physics": "how EACH material behaves, so nothing moves like a rigid cut-out: cheese stretches, "
               "sags and drips; shredded meat strands separate, flutter and settle loosely; lettuce "
               "edges flutter and fold on impact; tomato slices wobble, release juice droplets; "
               "buns squash slightly and bounce; crumbs and sauce splash outwards; steam curls",
    "camera_move": "camera movement: static, slow zoom in, zoom out back to the original framing. With a "
                   "reference photo NEVER orbit/pan/tilt/crane or reveal new background (it gets invented)",
    "pace": "timing beat by beat over the WHOLE clip and no longer (3-15 s on Vids, ~8 s on Flow, ~10 s on Gemini), e.g. for 8 s '0-2 s still, 2-6 s slow fall, "
            "6-8 s hold on the final frame'",
    "end": "what the last frame shows",
    "sound": "audio in layers: music (genre, tempo, instruments, or 'no music'), ambience, and the "
             "sound effects synced to each moment (sizzle when the cheese drips, thud when the bun lands)",
    "setting": "WITHOUT a reference image only: where it happens, background, surface, time of day",
    "lighting": "light source, direction, colour temperature, and how it behaves during the clip "
                "(steady, flicker of a candle, steam catching the backlight)",
    "keep": "what must not change: logos, product shape, colours, faces",
    "avoid": "what must not happen (morphing, text glitches, extra objects)",
    "voiceover": "what the attached voice SAYS, word for word in quotes, plus language and tone "
                 "(e.g. in Brazilian Portuguese, warm and confident: \"...\"); fits in ~8 s (max ~20 words)",
}
VIDEO_REQUIRED = ("purpose", "motion", "physics", "camera_move", "pace", "sound")
# without a reference image the text is all the model has: it must also set the scene and light
VIDEO_REQUIRED_UNANCHORED = ("setting", "lighting")

EDIT_FIELDS = {
    "change": "the exact change, with concrete details (colour, material, size, light). Name only "
              "what must appear: an object named here gets drawn ('as if lit by a lamp' added a lamp)",
    "where": "where in the image (object or region)",
    "keep": "what must stay untouched: product, logos, framing, the other objects",
    "avoid": "what must not appear",
}
EDIT_REQUIRED = ("change", "keep")

# Words that show a free-text prompt covers a dimension (English + Portuguese).
SIGNALS = {
    "lighting": r"light|lit\b|lighting|sun|glow|shadow|backlit|golden hour|neon|soft box|softbox|luz|ilumina|sombra",
    "composition": r"close-up|closeup|wide|shot|angle|view|framing|frame|centred|centered|top-down|overhead|eye-level|"
                   r"portrait|landscape|\d+:\d+|enquadr|plano|vista|ângulo|angulo",
    "style": r"photo|photograph|render|illustration|painting|cinematic|realistic|editorial|3d|vector|anime|watercolor|"
             r"foto|ilustra|pintura|realista",
    "setting": r"background|on a|in a|at a|inside|outside|table|street|studio|forest|room|board|surface|fundo|mesa|"
               r"\bsetting\b|on the|beach|outdoors|indoors|landscape|praia|ao ar livre|cenário|cenario|estúdio|estudio",
    "camera_move": r"camera|push|pull|dolly|orbit|pan|tilt|crane|static|handheld|zoom|tracking|câmera|camera fixa",
    "motion": r"move|moving|spin|rotate|fall|drop|rise|walk|turn|fly|flow|slide|assemble|stack|explode|"
              r"gira|cai|sobe|anda|monta|move",
    "physics": r"stretch|drip|droop|sag|ooze|melt|bounce|wobble|jiggle|flutter|squash|squish|splash|"
               r"droplet|crumb|strand|fiber|fibre|steam|deform|bend|fold|ripple|flex|"
               r"estica|escorr|derret|balan|quica|treme|respinga|migalh|fiapo|vapor|amass|dobra",
    "camera": r"\d+ ?mm|lens|f/\d|aperture|depth of field|bokeh|macro|focus|lente|foco|profundidade",
    "pace": r"\d+(\.\d+)?\s*-\s*\d+(\.\d+)?\s*s\b|\bseconds?\b|slow[- ]?motion|beat|hold|segundo|câmera lenta|ritmo",
    "purpose": r"\bpurpose\b|\bgoal\b|\baim\b|should feel|must feel|the viewer|to make (people|the viewer)|"
               r"\bfor (a|an|the|my) [\w -]{0,40}(menu|post|ad|advert|banner|thumbnail|wallpaper|reels?|site|"
               r"story|cover|campaign|poster|feed|landing)|objetivo|finalidade|quem v[eê]|deve sentir|"
               r"\bpara (o|a|um|uma|meu|minha) [\w -]{0,40}(card[aá]pio|post|an[uú]ncio|banner|capa|site|reels?|"
               r"story|feed|campanha|papel de parede|thumbnail)",
    "keep": r"keep|unchanged|same|untouched|identical|mant|igual|intact",
    "sound": r"music|sound|audio|ambience|ambient|sfx|silent|no music|jazz|beat|música|musica|som|trilha",
}
MIN_WORDS = {"image": 35, "video": 25, "edit": 6}


def fields(kind: str) -> dict[str, str]:
    return {"image": IMAGE_FIELDS, "video": VIDEO_FIELDS, "edit": EDIT_FIELDS}[kind]


def required(kind: str) -> tuple[str, ...]:
    return {"image": IMAGE_REQUIRED, "video": VIDEO_REQUIRED, "edit": EDIT_REQUIRED}[kind]


ANCHOR = ("Animate the provided frame(s) exactly as they are: keep every object, shape, colour, "
          "texture, logo and lettering identical; do not redesign, recolour, replace or add objects, "
          "and do not cut to a new composition. The background is only what the photo shows: the camera "
          "never reveals anything outside the original frame (no orbit, pan, tilt, crane or pulling back "
          "past the original framing), so no new walls, objects or room details are invented.")

# With a photo, a moving camera makes the model INVENT the unseen room (an air conditioner that
# was never there). Allowed: static camera, zoom in, zoom back out to the original framing;
# the product itself may float, turn or move.
_CAM_BAD = re.compile(
    r"\b(orbit\w*|arc(s|ing)?|pan(s|ning|ned)?|tilt\w*|crane\w*|truck\w*|tracking|track(s|ing)? "
    r"(left|right|around)|circl\w* around|around the (burger|product|subject|table)|360|"
    r"(lower|higher|low|high|different|side|top|new) angle|from (the )?(side|above|below|behind)|"
    r"reveal\w*|handheld|whip|fly(ing)? (through|over|around)|moves? (left|right|around)|"
    r"panorâmica|gira(ndo)? em volta|ao redor)\b", re.I)
_CAM_OUT = re.compile(r"\b(zoom\w* out|pull\w*[ -]?back|dolly\w* out|widen\w*|wider shot|abre o plano)\b", re.I)
_CAM_OUT_OK = re.compile(r"original fram|starting fram|first frame|initial fram|enquadramento original", re.I)


_NEG = re.compile(r"\b(no|not|never|without|avoid|don'?t|não|nao|sem|nunca|nada de|evite)\b[^.;,]*$", re.I)
_CAM_WORD = re.compile(r"\b(camera|câmera|camara|shot|lens|lente|framing|enquadramento|plano)\b", re.I)


def camera_problem(text: str, only_camera_sentences: bool = False) -> str | None:
    """Why a camera description would invent unseen background (None = fine).
    A move that is negated ("no pan", "never orbits", "sem pan") is fine. With
    only_camera_sentences, a sentence counts only if it talks about the camera, so "the slice
    tilts" in a free prompt is not a camera move."""
    for sentence in re.split(r"(?<=[.;!?\n])", text or ""):
        if only_camera_sentences and not _CAM_WORD.search(sentence):
            continue
        for rx in (_CAM_BAD, _CAM_OUT):
            for m in rx.finditer(sentence):
                if _NEG.search(sentence[:m.start()]):
                    continue
                if rx is _CAM_OUT and _CAM_OUT_OK.search(sentence):
                    continue
                return m.group(0)
    return None


CAMERA_RULE = ("Com foto de referência, a câmera não pode mostrar o que a foto não mostra (o modelo "
               "inventa o ambiente: paredes, ar-condicionado, objetos). Use câmera estática, zoom in, ou "
               "zoom out só de volta ao enquadramento original; o movimento fica no produto (flutuar, "
               "girar, montar, o queijo escorrer). Trecho recusado: ")


def build(spec: dict, kind: str, anchored: bool = False) -> str:
    """Assemble the final prompt from a spec. Raises ValueError listing missing fields."""
    spec = {k: str(v).strip() for k, v in (spec or {}).items() if v is not None and str(v).strip()}
    unknown = set(spec) - set(fields(kind))
    if unknown:
        raise ValueError(f"Campos desconhecidos para {kind}: {sorted(unknown)}. Use: {list(fields(kind))}.")
    if anchored and kind == "video":
        extra = [f for f in ("start", "end", "setting") if f in spec]
        if extra:
            raise ValueError(
                f"Com imagem de referência/quadro, não descreva a aparência ({', '.join(extra)}): a imagem "
                "manda. Descreva só o que MUDA (motion, physics, camera_move, pace, sound) e, se quiser, keep.")
    if anchored and kind == "video":
        # only the camera field: "the slice tilts" in motion describes the product, not the camera
        bad = camera_problem(spec.get("camera_move", "")) or camera_problem(spec.get("motion", ""), True)
        if bad:
            raise ValueError(CAMERA_RULE + repr(bad))
    missing = [f for f in required(kind) if f not in spec]
    if kind == "video" and not anchored:
        missing += [f for f in VIDEO_REQUIRED_UNANCHORED if f not in spec]
    if missing:
        raise ValueError(missing_message(kind, missing))
    s = spec
    if kind == "image":
        parts = [f"{s['style']} of {s['subject']}" + (f", {s['action']}" if "action" in s else "") + ".",
                 f"Purpose: {s['purpose']}; every choice below serves that."]
        for key, label in (("setting", "Setting"), ("composition", "Composition"), ("camera", "Camera"),
                           ("lighting", "Lighting"), ("mood", "Mood and palette")):
            if key in s:
                parts.append(f"{label}: {s[key]}.")
        if "keep" in s:
            parts.append(f"Keep exactly as in the reference: {s['keep']}." if anchored
                         else f"Always keep: {s['keep']}.")
        if "text" in s:
            parts.append(f"Text in image: {s['text']}.")
        elif "keep" in s and anchored:
            parts.append("Do not add any new text or watermarks; only the lettering kept from the reference.")
        else:
            parts.append("No text, letters or watermarks.")
        if "avoid" in s:
            parts.append(f"Avoid: {s['avoid']}.")
        return " ".join(parts)
    if kind == "video":
        parts = [ANCHOR] if anchored else []
        parts.append(f"Goal of this clip: {s['purpose']}.")
        if "setting" in s:
            parts.append(f"Setting: {s['setting']}.")
        if "start" in s:
            parts.append(f"Opening frame: {s['start']}.")
        parts.append(f"Action: {s['motion']}.")
        parts.append(f"Physical detail, everything soft and alive (never rigid flat layers): {s['physics']}.")
        parts.append(f"Camera: {s['camera_move']}.")
        if "lighting" in s:
            parts.append(f"Lighting: {s['lighting']}.")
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
        if "voiceover" not in s:  # the user prefers captions: no spoken words unless asked
            base_avoid += ", any speech, narration or spoken words"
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
    dims = {"image": ("purpose", "style", "setting", "composition", "camera", "lighting"),
            "video": ("purpose", "motion", "physics", "camera_move", "pace", "sound"),
            "edit": ("keep",)}[kind]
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
    if anchored and kind == "video":
        bad = camera_problem(prompt, True)
        if bad:
            raise ValueError(CAMERA_RULE + repr(bad))
    return (ANCHOR + " " + prompt.strip()) if anchored and kind == "video" else prompt.strip()
