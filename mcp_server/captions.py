"""Animated on-screen text for video_compose, rendered by libass (ASS subtitles).

Each caption item can pick its own font, animation, position, size and colour, and mark words
to highlight with *asterisks*. Text should enter on the action it names (use video_beats to find
the moments): "Queijo" when the cheese lands, not before.
"""
from __future__ import annotations

import re
from pathlib import Path

# Fonts that ship with Windows (libass finds them through fontconfig). name -> (family, bold, italic)
FONTS = {
    "impacto": ("Impact", 0, 0),             # tall condensed, punchy: one strong word
    "pesada": ("Arial Black", -1, 0),        # wide and heavy: food, offers
    "moderna": ("Segoe UI Black", -1, 0),    # modern heavy sans: default
    "limpa": ("Bahnschrift", -1, 0),         # clean condensed sans: info, prices
    "elegante": ("Georgia", -1, -1),         # serif italic: premium, "since 1998"
    "classica": ("Georgia", -1, 0),          # bold serif upright: titles, brand moments
    "manuscrita": ("Ink Free", -1, 0),       # handwritten marker: casual, home-made
    "assinatura": ("Segoe Script", -1, 0),   # script: signature, "feito com carinho"
}
DEFAULT_FONT = "moderna"

# What each animation is for, so the agent picks by meaning, not at random.
ANIMS = {
    "fade": "entra e sai suave; frases calmas",
    "pop": "cresce com um quique; palavra de impacto num corte ou batida",
    "rise": "sobe de baixo e aparece; legenda padrão de rede social",
    "drop": "cai de cima e assenta; combina com algo que cai ou pousa",
    "stamp": "carimbo: grande e inclinado, bate no lugar; preço, oferta, 'novo'",
    "type": "máquina de escrever, letra por letra; informação, endereço",
    "words": "palavra por palavra no ritmo; frases de 3-6 palavras",
    "blur": "sai do desfoque para o foco; momento premium, revelação",
    "spread": "letras se juntam (espaçamento fecha); título, nome da marca",
}
SIZES = {"s": 0.75, "m": 1.0, "l": 1.3, "xl": 1.7}
POSITIONS = {"bottom": 2, "center": 5, "top": 8, "lower_third": 1}
LEGACY = {"pop": "pop", "bold": "fade", "box": "fade", "title": "spread", "karaoke": "words"}


def _ass_color(hex_color: str, default: str) -> str:
    h = (hex_color or default).lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", h):
        raise ValueError(f"Cor inválida '{hex_color}': use #RRGGBB.")
    return f"&H00{h[4:6]}{h[2:4]}{h[0:2]}&".upper()


def _time(t: float) -> str:
    t = max(0.0, t)
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def _tokens(text: str) -> list[tuple[str, bool]]:
    """Split into (word, highlighted) pairs; *word* or *two words* are highlighted."""
    out: list[tuple[str, bool]] = []
    for i, part in enumerate(re.split(r"\*", text)):
        for w in part.replace("\n", " \\N ").split():
            out.append((w, i % 2 == 1))
    return out


def _paint(words: list[tuple[str, bool]], prim: str, accent: str) -> str:
    return " ".join((f"{{\\c{accent}}}{w}{{\\c{prim}}}" if hl else w) for w, hl in words)


def _anchor(pos: str, W: int, H: int) -> tuple[int, int, int]:
    """(\\an alignment, x, y) for a position on a W x H frame."""
    vertical = H > W
    if pos == "top":
        return 8, W // 2, int(H * (0.05 if vertical else 0.06))
    if pos == "center":
        return 5, W // 2, H // 2
    if pos == "lower_third":
        return 1, int(W * 0.07), int(H * (0.72 if vertical else 0.8))
    return 2, W // 2, int(H * (0.87 if vertical else 0.9))


def _item_text(c: dict, anim: str, prim: str, accent: str, dur_ms: int, W: int, H: int,
               size: int, font: tuple[str, int, int], pos: str, upper: bool) -> str:
    text = str(c["text"]).replace("{", "(").replace("}", ")").replace("\\", "/")
    if upper:
        text = text.upper()
    words = _tokens(text)
    an, x, y = _anchor(pos, W, H)
    fam, bold, italic = font
    base = f"\\an{an}\\fn{fam}\\b{1 if bold else 0}\\i{1 if italic else 0}\\fs{size}\\c{prim}"
    out_ms = min(220, dur_ms // 4)
    if anim == "rise":
        d = int(size * 0.8)
        return f"{{{base}\\move({x},{y + d},{x},{y},0,320)\\fad(220,{out_ms})}}" + _paint(words, prim, accent)
    if anim == "drop":
        d = int(size * 1.6)
        return (f"{{{base}\\move({x},{y - d},{x},{y},0,260)\\fad(80,{out_ms})"
                f"\\t(260,340,\\fscy88\\fscx106)\\t(340,440,\\fscy100\\fscx100)}}") + _paint(words, prim, accent)
    if anim == "stamp":
        return (f"{{{base}\\pos({x},{y})\\frz-4\\fscx175\\fscy175\\alpha&HFF&"
                f"\\t(0,170,\\fscx100\\fscy100\\alpha&H00&)\\t(170,260,\\fscx106\\fscy106)"
                f"\\t(260,340,\\fscx100\\fscy100)\\fad(0,{out_ms})}}") + _paint(words, prim, accent)
    if anim == "blur":
        return (f"{{{base}\\pos({x},{y})\\blur22\\alpha&H70&\\t(0,420,\\blur0\\alpha&H00&)"
                f"\\fad(120,{out_ms})}}") + _paint(words, prim, accent)
    if anim == "spread":
        return (f"{{{base}\\pos({x},{y})\\fsp{int(size * 0.6)}\\alpha&HFF&"
                f"\\t(0,650,0.6,\\fsp{max(1, size // 30)}\\alpha&H00&)\\fad(0,{out_ms})}}") + _paint(words, prim, accent)
    if anim == "type":
        chars = [(ch, hl) for w, hl in words for ch in ([w] if w == "\\N" else list(w + " "))]
        step = max(25, min(70, int(dur_ms * 0.45 / max(1, len(chars)))))
        parts = [f"{{{base}\\pos({x},{y})\\fad(0,{out_ms})}}"]
        for i, (ch, hl) in enumerate(chars):
            t = i * step
            col = f"\\c{accent}" if hl else f"\\c{prim}"
            parts.append(f"{{{col}\\alpha&HFF&\\t({t},{t + 1},\\alpha&H00&)}}{ch}")
        return "".join(parts).rstrip()
    if anim == "words":
        step = max(120, min(380, int(dur_ms * 0.55 / max(1, len(words)))))
        parts = [f"{{{base}\\pos({x},{y})\\fad(0,{out_ms})}}"]
        for i, (w, hl) in enumerate(words):
            t = i * step
            col = f"\\c{accent}" if hl else f"\\c{prim}"
            parts.append(f"{{{col}\\alpha&HFF&\\fscx80\\fscy80\\t({t},{t + 140},\\alpha&H00&\\fscx100\\fscy100)}}{w} ")
        return "".join(parts).rstrip()
    if anim == "pop":
        return (f"{{{base}\\pos({x},{y})\\fad(60,{out_ms})\\fscx70\\fscy70\\t(0,160,\\fscx110\\fscy110)"
                f"\\t(160,280,\\fscx100\\fscy100)}}") + _paint(words, prim, accent)
    return f"{{{base}\\pos({x},{y})\\fad(160,{out_ms})}}" + _paint(words, prim, accent)


def write_ass(captions: dict, W: int, H: int, path: Path) -> None:
    """captions = {"font", "anim", "position", "size", "color", "accent", "box", "uppercase",
    "items": [{"text", "start", "end", + any of the same keys per item}]}"""
    legacy = captions.get("style")
    if legacy and legacy not in LEGACY:
        raise ValueError(f"Estilo de legenda inválido '{legacy}'. Opções: {', '.join(LEGACY)}.")
    vertical = H > W
    base_size = H * (0.055 if vertical else 0.06)
    box = bool(captions.get("box", legacy == "box"))
    outline = 0 if box else max(3, int(base_size / 11))
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,Segoe UI Black,{int(base_size)},&H00FFFFFF,&H000000FF,&H00000000,{'&H99000000' if box else '&H80000000'},-1,0,0,0,100,100,1,0,{3 if box else 1},{14 if box else outline},{0 if box else 3},2,{int(W * 0.07)},{int(W * 0.07)},{int(H * 0.08)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    for n, c in enumerate(captions.get("items", []), 1):
        get = lambda k, d=None: c.get(k, captions.get(k, d))  # noqa: E731
        anim = get("anim") or LEGACY.get(legacy or "", "rise")
        if anim not in ANIMS:
            raise ValueError(f"Legenda {n}: animação '{anim}' inválida. Opções: {', '.join(ANIMS)}.")
        fname = get("font", DEFAULT_FONT)
        font = FONTS.get(fname) or (fname, -1, 0)
        sz = get("size", "m")
        size = int(base_size * (SIZES.get(sz, 1.0) if isinstance(sz, str) else float(sz)))
        # keep it on one line: shrink long text instead of letting it wrap mid-animation
        longest = max((len(x) for x in str(c["text"]).replace("*", "").split("\n")), default=1)
        size = min(size, int(W * 0.86 / (max(1, longest) * 0.62)))
        pos = get("position", "bottom")
        if pos not in POSITIONS:
            raise ValueError(f"Legenda {n}: position '{pos}' inválida. Opções: {', '.join(POSITIONS)}.")
        prim = _ass_color(get("color"), "#FFFFFF")
        accent = _ass_color(get("accent"), "#FFC83D")
        st, en = float(c["start"]), float(c["end"])
        if en <= st:
            raise ValueError(f"Legenda {n}: end precisa ser maior que start.")
        upper = bool(get("uppercase", fname in ("impacto", "pesada", "moderna", "limpa")))
        text = _item_text(c, anim, prim, accent, int((en - st) * 1000), W, H, size, font, pos, upper)
        lines.append(f"Dialogue: {n},{_time(st)},{_time(en)},Main,,0,0,0,,{text}")
    path.write_text(head + "\n".join(lines) + "\n", encoding="utf-8")
