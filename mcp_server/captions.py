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
try:
    import fonts as _web
    for _k, (_fam, _path, _use) in _web.WEB.items():
        FONTS[_k] = ("Kalam", -1, 0) if _k == "kalam" else (_fam, 0, 0)
    FONTS_DIR = _web.DIR
except ImportError:  # pragma: no cover
    FONTS_DIR = None
DEFAULT_FONT = "moderna"
# average letter width in em, to know how big a line can be before it leaves the frame
WIDTH = {"anton": 0.42, "bebas": 0.4, "impacto": 0.45, "lobster": 0.45, "yellowtail": 0.42,
         "pacifico": 0.55, "dmserif": 0.48, "abril": 0.5, "classica": 0.55, "elegante": 0.5}

# Text effects, all drawn by libass with stacked layers (no extra software).
EFFECTS = {
    "nenhum": "só contorno fino e sombra leve (padrão)",
    "sombra": "sombra suave e desfocada embaixo; legível em qualquer fundo",
    "sombra3d": "letra extrudada, bloco sólido na diagonal; fast food, promoção",
    "relevo": "relevo/emboss: luz em cima, sombra embaixo; marca, premium",
    "neon": "brilho colorido em volta; noite, bar, letreiro",
    "contorno": "contorno grosso na cor de destaque; adesivo, divertido",
    "degrade": "degradê vertical da cor principal para a de destaque; título",
}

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
        return 8, W // 2, int(H * (0.03 if vertical else 0.06))
    if pos == "center":
        return 5, W // 2, H // 2
    if pos == "lower_third":
        return 1, int(W * 0.07), int(H * (0.72 if vertical else 0.8))
    return 2, W // 2, int(H * (0.87 if vertical else 0.9))


def _item_text(c: dict, anim: str, prim: str, accent: str, dur_ms: int, W: int, H: int,
               size: int, font: tuple[str, int, int], pos: str, upper: bool,
               dx: int = 0, dy: int = 0, extra: str = "") -> str:
    text = str(c["text"]).replace("{", "(").replace("}", ")").replace("\\", "/")
    if upper:
        text = text.upper()
    words = _tokens(text)
    an, x, y = _anchor(pos, W, H)
    if c.get("_at"):  # label beside an arrow: (alignment, x, y) computed in write_ass
        an, x, y = c["_at"]
    x, y = x + dx, y + dy
    fam, bold, italic = font
    base = f"\\an{an}\\fn{fam}\\b{1 if bold else 0}\\i{1 if italic else 0}\\fs{size}\\c{prim}{extra}"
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


def _mix(h1: str, h2: str, f: float) -> str:
    a = [int(h1.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    b = [int(h2.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    r, g, bl = (round(x + (y - x) * f) for x, y in zip(a, b))
    return f"&H00{bl:02X}{g:02X}{r:02X}&"


def _layers(fx: str, size: int, prim: str, accent: str, hexes: tuple[str, str], pos: str,
            W: int, H: int, nlines: int) -> list[tuple[int, int, str, str, str]]:
    """Bottom-to-top layers (dx, dy, fill colour, highlight colour, extra tags) for an effect."""
    dark = _mix(hexes[1], "#000000", 0.55)
    black, white = "&H00000000&", "&H00FFFFFF&"
    thin = f"\\bord{max(2, size // 28)}\\3c{black}\\shad0"
    if fx == "sombra":
        o = max(3, size // 16)
        return [(o, int(o * 1.4), black, black, f"\\bord{o}\\3c{black}\\shad0\\blur{max(4, size // 7)}\\alpha&H50&"),
                (0, 0, prim, accent, thin)]
    if fx == "sombra3d":
        depth = max(5, size // 12)
        out = [(k, k, dark, dark, "\\bord0\\shad0") for k in range(depth, 0, -1)]
        return out + [(0, 0, prim, accent, f"\\bord{max(2, size // 30)}\\3c{dark}\\shad0")]
    if fx == "relevo":
        o = max(2, size // 30)
        return [(-o, -o, white, white, "\\bord0\\shad0\\alpha&H70&"),
                (o * 2, o * 2, black, black, "\\bord0\\shad0\\blur1\\alpha&H40&"),
                (0, 0, prim, accent, "\\bord0\\shad0")]
    if fx == "neon":
        acc = _mix(hexes[1], "#000000", 0)
        return [(0, 0, acc, acc, f"\\bord{max(6, size // 6)}\\3c{acc}\\shad0\\blur{max(8, size // 4)}\\alpha&H30&"),
                (0, 0, white, white, f"\\bord{max(2, size // 26)}\\3c{acc}\\shad0\\blur2")]
    if fx == "contorno":
        o = max(5, size // 8)
        return [(0, 0, prim, accent, f"\\bord{o}\\3c{dark}\\shad{max(3, size // 18)}\\4c{black}")]
    if fx == "degrade":
        an, x, y = _anchor(pos, W, H)
        h = int(size * 1.15 * nlines)
        top = {2: y - h, 1: y - h, 8: y, 5: y - h // 2}[an]
        bands = 8
        out = [(0, 0, prim, prim, thin)]  # outline + base under the bands
        for i in range(bands):
            col = _mix(hexes[0], hexes[1], i / (bands - 1))
            y1, y2 = top + h * i // bands, top + h * (i + 1) // bands + 1
            out.append((0, 0, col, col, f"\\bord0\\shad0\\clip(0,{y1},{W},{y2})"))
        return out
    return [(0, 0, prim, accent, "")]


def write_ass(captions: dict, W: int, H: int, path: Path) -> None:
    """captions = {"font", "anim", "position", "size", "color", "accent", "box", "uppercase",
    "items": [{"text", "start", "end", + any of the same keys per item}]}"""
    vertical = H > W
    base_size = H * (0.065 if vertical else 0.06)
    box = bool(captions.get("box", False))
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
        anim = get("anim") or "rise"
        if anim not in ANIMS:
            raise ValueError(f"Legenda {n}: animação '{anim}' inválida. Opções: {', '.join(ANIMS)}.")
        fname = get("font", DEFAULT_FONT)
        font = FONTS.get(fname) or (fname, -1, 0)
        sz = get("size", "m")
        size = int(base_size * (SIZES.get(sz, 1.0) if isinstance(sz, str) else float(sz)))
        # long phrase: break into two balanced lines so the letters can stay big
        raw = str(c["text"])
        em = WIDTH.get(fname, 0.55)
        fit1 = int(W * 0.88 / (max(1, len(raw.replace("*", ""))) * em))
        if "\n" not in raw and " " in raw.strip() and fit1 < size * 0.95 and get("wrap", True) and not get("arrow"):
            words = raw.split(" ")
            best = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))))
            raw = " ".join(words[:best]) + "\n" + " ".join(words[best:])
            c = {**c, "text": raw}
        # never let it wrap on its own mid-animation: shrink to fit the longest line
        longest = max((len(x) for x in raw.replace("*", "").split("\n")), default=1)
        size = min(size, int(W * 0.88 / (max(1, longest) * em)))
        if get("arrow") in ("left", "right") and get("tip") is not None:
            # the label gets the room between the edge and the point, minus an arrow of 14% of the width
            t = float(get("tip"))
            room = W * ((t - 0.04) if get("arrow") == "left" else (0.96 - t)) - 14 - W * 0.14
            if room <= 0:
                raise ValueError(f"Legenda {n}: tip {t:.2f} fica colado na borda do rótulo; ponha o rótulo "
                                 "do outro lado (arrow) ou escolha um alvo mais longe da borda.")
            if "\n" not in raw and " " in raw.strip() and room / (len(raw.replace("*", "")) * em) < size * 0.8:
                words = raw.split(" ")
                best = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))))
                raw = " ".join(words[:best]) + "\n" + " ".join(words[best:])
                c = {**c, "text": raw}
                longest = max(len(x) for x in raw.replace("*", "").split("\n"))
            size = min(size, int(room / (max(1, longest) * em)))
        pos = get("position", "bottom")
        if pos not in POSITIONS:
            raise ValueError(f"Legenda {n}: position '{pos}' inválida. Opções: {', '.join(POSITIONS)}.")
        prim = _ass_color(get("color"), "#FFFFFF")
        accent = _ass_color(get("accent"), "#FFC83D")
        st, en = float(c["start"]), float(c["end"])
        if en <= st:
            raise ValueError(f"Legenda {n}: end precisa ser maior que start.")
        upper = bool(get("uppercase", fname in ("impacto", "pesada", "moderna", "limpa")))
        fx = get("effect", "nenhum")
        if fx not in EFFECTS:
            raise ValueError(f"Legenda {n}: effect '{fx}' inválido. Opções: {', '.join(EFFECTS)}.")
        dur = int((en - st) * 1000)
        hexes = (get("color") or "#FFFFFF", get("accent") or "#FFC83D")
        side = get("arrow")
        if side:
            # label hugging one edge of the frame + a blinking arrow pointing inward at the layer.
            # y = height of the layer on screen (0-1); side = which edge the label sits on;
            # tip = x (0-1) where the arrow point must touch (measure it on the frame sheet);
            # tip = x (0-1) where the arrow point must touch (measure it on the frame sheet);
            # tip = x (0-1) where the arrow point must touch (measure it on the frame sheet);
            # tip = x (0-1) where the arrow point must touch (measure it on the frame sheet)
            if side not in ("left", "right") or get("y") is None:
                raise ValueError(f"Legenda {n}: seta precisa de y (0-1, altura da camada na tela) e arrow=left|right.")
            ty = float(get("y")) * H
            tw = longest * size * em
            L, th = int(W * 0.13), max(5, int(size * 0.13))
            mid, h = th * 2.5, th * 3
            tip = get("tip")  # x of the arrow point (0-1): the arrow stretches from the label to it
            if tip is not None:
                tx = float(tip) * W
                start = W * 0.04 + tw + 14 if side == "left" else W * 0.96 - tw - 14
                L = int(tx - start if side == "left" else start - tx)
                if L < max(h * 2, W * 0.05):
                    raise ValueError(
                        f"Legenda {n}: a ponta (tip {float(tip):.2f}) cai em cima do rótulo. Encurte o texto, "
                        f"diminua o tamanho ou ponha o rótulo do outro lado (o texto vai até x≈"
                        f"{start / W:.2f}).")
            tip = get("tip")  # x of the arrow point (0-1): the arrow stretches from the label to it
            if tip is not None:
                tx = float(tip) * W
                start = W * 0.04 + tw + 14 if side == "left" else W * 0.96 - tw - 14
                L = int(tx - start if side == "left" else start - tx)
                if L < max(h * 2, W * 0.05):
                    raise ValueError(
                        f"Legenda {n}: a ponta (tip {float(tip):.2f}) cai em cima do rótulo. Encurte o texto, "
                        f"diminua o tamanho ou ponha o rótulo do outro lado (o texto vai até x≈"
                        f"{start / W:.2f}).")
            tip = get("tip")  # x of the arrow point (0-1): label + arrow are placed back from it
            if tip is not None:
                L = int(W * 0.14)
            pts = [(0, mid - th), (L - h, mid - th), (L - h, 0), (L, mid), (L - h, 2 * mid), (L - h, mid + th), (0, mid + th)]
            if tip is not None:
                tx = float(tip) * W
                if side == "left":  # label ... -> tip
                    ax = int(tx - L)
                    c = {**c, "_at": (6, ax - 14, int(ty))}
                else:  # tip <- ... label
                    ax = int(tx)
                    pts = [(L - px, py) for px, py in pts]
                    c = {**c, "_at": (4, ax + L + 14, int(ty))}
            elif side == "left":
                lx, ax = int(W * 0.04), int(W * 0.04 + tw + 14)
                c = {**c, "_at": (4, lx, int(ty))}
            else:
                lx, ax = int(W * 0.96), int(W * 0.96 - tw - 14 - L)
                pts = [(L - px, py) for px, py in pts]
                c = {**c, "_at": (6, lx, int(ty))}
            draw = "m " + " l ".join(f"{px:.0f} {py:.0f}" for px, py in pts)
            blink = "".join(f"\\t({j * 500},{j * 500 + 250},\\alpha&H90&)\\t({j * 500 + 250},{j * 500 + 500},\\alpha&H00&)"
                            for j in range(int((en - st) * 2)))
            lines.append(f"Dialogue: {n * 20 + 9},{_time(st)},{_time(en)},Main,,0,0,0,,"
                         f"{{\\an4\\pos({ax},{ty:.0f})\\bord{max(2, th // 2)}\\3c&H000000&\\shad0\\1c{accent}"
                         f"\\fad(150,150){blink}\\p1}}{draw}")
        for k, (dx, dy, pc, ac, extra) in enumerate(_layers(fx, size, prim, accent, hexes, pos, W, H,
                                                               str(c["text"]).count("\n") + 1)):
            text = _item_text(c, anim, pc, ac, dur, W, H, size, font, pos, upper, dx, dy, extra)
            lines.append(f"Dialogue: {n * 20 + k},{_time(st)},{_time(en)},Main,,0,0,0,,{text}")
    path.write_text(head + "\n".join(lines) + "\n", encoding="utf-8")
