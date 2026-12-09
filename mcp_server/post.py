"""Post-production with ffmpeg: turn Flow/Gemini clips and images into a finished video.

One JSON "timeline" describes everything:

{
  "aspect": "9:16",                       # 9:16 | 16:9 | 1:1 | 4:5
  "name": "burger_reel",
  "scenes": [
    {"file": "clip.mp4", "start": 0, "duration": 4, "speed": 1, "keep_audio": true,
     "volume": 1, "motion": "zoom_in", "grade": "warm", "fit": "cover",
     "transition": "fade", "transition_s": 0.5},
    {"file": "photo.jpg", "duration": 3, "motion": "parallax", "background": "clean_plate.jpg"}
  ],
  "captions": {"style": "pop", "position": "bottom",
               "items": [{"text": "Lá de casa", "start": 0.2, "end": 2.0}]},
  "music": {"file": "song.mp3", "volume": 0.5, "duck": true, "fade_in": 1, "fade_out": 2},
  "look": {"vignette": true, "grain": true, "letterbox": false, "fade_in": 0.4, "fade_out": 0.8},
  "whoosh": true,                          # soft sound effect on each transition
  "logo": {"file": "logo.png", "position": "top_right", "width": 0.18}
}
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

OUT = Path.home() / "Downloads" / "google-flow"
SIZES = {"9:16": (1080, 1920), "16:9": (1920, 1080), "1:1": (1080, 1080), "4:5": (1080, 1350)}
FPS = 30
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}

TRANSITIONS = ("cut", "fade", "fadeblack", "fadewhite", "dissolve", "wipeleft", "wiperight", "wipeup",
               "wipedown", "slideleft", "slideright", "slideup", "slidedown", "smoothleft", "smoothright",
               "smoothup", "smoothdown", "circleopen", "circleclose", "zoomin", "radial", "pixelize",
               "hblur", "distance")
MOTIONS = ("none", "zoom_in", "zoom_out", "pan_left", "pan_right", "pan_up", "pan_down", "parallax")
GRADES = {
    "none": "",
    "warm": "colorbalance=rs=.05:gs=.01:bs=-.05:rm=.04:bm=-.04,eq=saturation=1.08",
    "cool": "colorbalance=rs=-.04:bs=.06:bm=.04,eq=saturation=0.95",
    "teal_orange": "colorbalance=rs=-.06:bs=.08:rh=.08:gh=.02:bh=-.08,eq=contrast=1.06:saturation=1.12",
    "vivid": "eq=contrast=1.08:saturation=1.3",
    "moody": "eq=contrast=1.12:brightness=-0.03:saturation=0.85",
    "film": "curves=preset=vintage,eq=saturation=0.92",
    "bw": "hue=s=0,eq=contrast=1.15",
}
CAPTION_STYLES = ("bold", "box", "pop", "karaoke", "title")


class PostError(Exception):
    pass


# ---------------------------------------------------------------- helpers
def _ff(args: list[str], cwd: Path | None = None):
    p = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args],
                       cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode:
        raise PostError("ffmpeg: " + p.stderr.strip()[-1500:])


def probe(path: str | Path) -> dict:
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration:stream=codec_type,width,height", "-of", "json", str(path)],
                       capture_output=True, text=True)
    if p.returncode:
        raise PostError(f"Não consegui ler {path}: {p.stderr.strip()[:300]}")
    d = json.loads(p.stdout)
    streams = d.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), {})
    return {"duration": float(d.get("format", {}).get("duration") or 0),
            "w": v.get("width"), "h": v.get("height"),
            "audio": any(s.get("codec_type") == "audio" for s in streams)}


def _is_image(path: str | Path) -> bool:
    return Path(path).suffix.lower() in IMAGE_EXT


def _atempo(speed: float) -> str:
    parts, s = [], speed
    while s > 2.0:
        parts.append("atempo=2.0")
        s /= 2.0
    while s < 0.5:
        parts.append("atempo=0.5")
        s /= 0.5
    parts.append(f"atempo={s:.4f}")
    return ",".join(parts)


def _fit(src: str, W: int, H: int, mode: str, out: str) -> str:
    if mode == "blur":
        return (f"[{src}]split[fa][fb];"
                f"[fa]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},gblur=sigma=40,"
                f"eq=brightness=-0.08[fbg];"
                f"[fb]scale={W}:{H}:force_original_aspect_ratio=decrease:force_divisible_by=2[ffg];"
                f"[fbg][ffg]overlay=(W-w)/2:(H-h)/2[{out}]")
    return f"[{src}]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1[{out}]"


def _zoompan(motion: str, N: int, W: int, H: int) -> str:
    c_x, c_y = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    z, x, y = "1", c_x, c_y
    if motion == "zoom_in":
        z = f"1+0.06*on/{N}"
    elif motion == "zoom_out":
        z = f"1.06-0.06*on/{N}"
    elif motion in ("pan_left", "pan_right", "pan_up", "pan_down"):
        z = "1.08"
        p = f"on/{N}" if motion in ("pan_right", "pan_down") else f"(1-on/{N})"
        if motion in ("pan_left", "pan_right"):
            x = f"(iw-iw/zoom)*{p}"
        else:
            y = f"(ih-ih/zoom)*{p}"
    return f"zoompan=z='{z}':x='{x}':y='{y}':d={N}:s={W}x{H}:fps={FPS}"


def cutout(original: str | Path, plate: str | Path, out_png: Path, threshold: int = 34) -> Path:
    """Foreground cut-out from the difference between a photo and the same photo without the
    subject (a 'clean plate', made free with flow_edit_image: 'remove the X, keep the background')."""
    from PIL import Image, ImageChops, ImageFilter
    a = Image.open(original).convert("RGB")
    b = Image.open(plate).convert("RGB").resize(a.size)
    diff = ImageChops.difference(a.filter(ImageFilter.GaussianBlur(2)), b.filter(ImageFilter.GaussianBlur(2)))
    from PIL import ImageDraw
    m = diff.convert("L").point(lambda v: 255 if v > threshold else 0)
    m = m.filter(ImageFilter.MedianFilter(7))
    k = max(9, (min(a.size) // 60) | 1)  # close gaps between parts of the subject
    m = m.filter(ImageFilter.MaxFilter(k)).filter(ImageFilter.MinFilter(k))
    # fill holes: everything not reachable from the borders through background is subject
    inv = m.point(lambda v: 0 if v else 255)
    w, h = inv.size
    for seed in [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1), (w // 2, 0), (w // 2, h - 1), (0, h // 2), (w - 1, h // 2)]:
        if inv.getpixel(seed) == 255:
            ImageDraw.floodfill(inv, seed, 128)
    m = inv.point(lambda v: 0 if v == 128 else 255)
    m = m.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(2))
    fg = a.copy()
    fg.putalpha(m)
    fg.save(out_png)
    return out_png


# ---------------------------------------------------------------- scenes
def _scene_duration(sc: dict) -> float:
    speed = float(sc.get("speed", 1) or 1)
    if _is_image(sc["file"]):
        return float(sc.get("duration", 3))
    info = probe(sc["file"])
    avail = max(0.1, info["duration"] - float(sc.get("start", 0)))
    want = float(sc["duration"]) * speed if sc.get("duration") else avail
    return min(want, avail) / speed


def _render_scene(sc: dict, i: int, W: int, H: int, work: Path) -> Path:
    src = Path(sc["file"])
    if not src.exists():
        raise PostError(f"Cena {i + 1}: arquivo não encontrado: {src}")
    motion = sc.get("motion", "none" if not _is_image(src) else "zoom_in")
    if motion not in MOTIONS:
        raise PostError(f"Cena {i + 1}: motion inválido '{motion}'. Opções: {', '.join(MOTIONS)}.")
    grade = sc.get("grade", "none")
    if grade not in GRADES:
        raise PostError(f"Cena {i + 1}: grade inválido '{grade}'. Opções: {', '.join(GRADES)}.")
    fit = sc.get("fit", "cover")
    speed = float(sc.get("speed", 1) or 1)
    D = _scene_duration(sc)
    N = max(2, round(D * FPS))
    out = work / f"scene_{i:02d}.mp4"
    args: list[str] = []
    chains: list[str] = []
    gr = ("," + GRADES[grade]) if GRADES[grade] else ""
    audio_label = None

    if _is_image(src) and motion == "parallax":
        plate = sc.get("background")
        if not plate:
            raise PostError(f"Cena {i + 1}: parallax precisa de 'background' (a mesma foto sem o "
                            "objeto, feita com flow_edit_image). Sem isso, use zoom_in.")
        fg = cutout(src, plate, work / f"fg_{i:02d}.png")
        args += ["-loop", "1", "-framerate", str(FPS), "-t", f"{D:.3f}", "-i", str(plate),
                 "-loop", "1", "-framerate", str(FPS), "-t", f"{D:.3f}", "-i", str(fg)]
        cw, ch = int(W * 1.1) // 2 * 2, int(H * 1.1) // 2 * 2
        chains.append(f"[0:v]scale={cw}:{ch}:force_original_aspect_ratio=increase,crop={cw}:{ch},"
                      f"scale=w='trunc({cw}*(1+0.04*n/{N})/2)*2':h=-2:eval=frame,crop={W}:{H}[bg]")
        chains.append(f"[1:v]format=rgba,scale={cw}:{ch}:force_original_aspect_ratio=increase,crop={cw}:{ch},"
                      f"scale=w='trunc({cw}*(1+0.14*n/{N})/2)*2':h=-2:eval=frame,crop={W}:{H}[fg]")
        chains.append(f"[bg][fg]overlay=0:0:format=auto,fps={FPS}{gr},format=yuv420p,setsar=1[v]")
    elif _is_image(src):
        args += ["-i", str(src)]
        chains.append(_fit("0:v", W * 2, H * 2, fit, "f"))
        chains.append(f"[f]{_zoompan(motion, N, W, H)}{gr},format=yuv420p,setsar=1[v]")
    else:
        info = probe(src)
        args += ["-ss", f"{float(sc.get('start', 0)):.3f}", "-t", f"{D * speed:.3f}", "-i", str(src)]
        chains.append(_fit("0:v", W, H, fit, "f"))
        mv = ""
        if motion in ("zoom_in", "zoom_out"):
            a = "0.06*n" if motion == "zoom_in" else f"0.06*({N}-n)"
            mv = f",scale=w='trunc({W}*(1+{a}/{N})/2)*2':h=-2:eval=frame,crop={W}:{H}"
        elif motion != "none":
            raise PostError(f"Cena {i + 1}: em vídeo use motion none, zoom_in ou zoom_out.")
        chains.append(f"[f]setpts=(PTS-STARTPTS)/{speed}{mv},fps={FPS}{gr},format=yuv420p,setsar=1[v]")
        if info["audio"] and sc.get("keep_audio", True):
            chains.append(f"[0:a]asetpts=PTS-STARTPTS,{_atempo(speed)},volume={float(sc.get('volume', 1))},"
                          f"aresample=48000,aformat=channel_layouts=stereo,apad,atrim=0:{D:.3f}[a]")
            audio_label = "[a]"
    if not audio_label:
        n_in = 2 if motion == "parallax" else 1
        args += ["-f", "lavfi", "-t", f"{D:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
        audio_label = f"{n_in}:a"
    args += ["-filter_complex", ";".join(chains), "-map", "[v]", "-map", audio_label,
             "-t", f"{D:.3f}", "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
             "-c:a", "aac", "-b:a", "192k", str(out)]
    _ff(args)
    return out


# ---------------------------------------------------------------- timeline
def _set_fps(spec: dict):
    global FPS
    fps = int(spec.get("fps", 30))
    if fps not in (24, 25, 30, 50, 60):
        raise PostError("fps deve ser 24, 25, 30, 50 ou 60.")
    FPS = fps


def plan(spec: dict) -> dict:
    """Scene start/end times in the final video (after transitions) — use it to time captions."""
    _set_fps(spec)
    scenes = spec.get("scenes") or []
    if not scenes:
        raise PostError("O roteiro precisa de pelo menos uma cena (scenes).")
    durs = [_scene_duration(s) for s in scenes]
    tl, t = [], 0.0
    for i, (sc, d) in enumerate(zip(scenes, durs)):
        tl.append({"scene": i + 1, "file": Path(sc["file"]).name, "start": round(t, 2), "end": round(t + d, 2)})
        if i < len(scenes) - 1:
            t += d - _transition_s(sc, d, durs[i + 1])
    total = t + durs[-1] if len(scenes) > 1 else durs[0]
    return {"timeline": tl, "duration": round(total, 2)}


def _transition_s(sc: dict, d_a: float, d_b: float) -> float:
    kind = sc.get("transition", "fade")
    if kind not in TRANSITIONS:
        raise PostError(f"Transição inválida '{kind}'. Opções: {', '.join(TRANSITIONS)}.")
    if kind == "cut":
        return 1.0 / FPS
    return max(1.0 / FPS, min(float(sc.get("transition_s", 0.5)), d_a / 2, d_b / 2))


def _join(scenes: list[dict], files: list[Path], durs: list[float], work: Path) -> tuple[Path, list[float]]:
    out = work / "joined.mp4"
    if len(files) == 1:
        shutil.copy(files[0], out)
        return out, []
    args = []
    for f in files:
        args += ["-i", str(f)]
    vg, ag, cuts = [], [], []
    acc = durs[0]
    pv, pa = "[0:v]", "[0:a]"
    for i in range(1, len(files)):
        d = _transition_s(scenes[i - 1], durs[i - 1], durs[i])
        kind = scenes[i - 1].get("transition", "fade")
        kind = "fade" if kind == "cut" else kind
        off = acc - d
        cuts.append(off + d / 2)
        vg.append(f"{pv}[{i}:v]xfade=transition={kind}:duration={d:.3f}:offset={off:.3f}[v{i}]")
        ag.append(f"{pa}[{i}:a]acrossfade=d={d:.3f}:c1=tri:c2=tri[a{i}]")
        pv, pa = f"[v{i}]", f"[a{i}]"
        acc += durs[i] - d
    n = len(files) - 1
    args += ["-filter_complex", ";".join(vg + ag), "-map", f"[v{n}]", "-map", f"[a{n}]",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-c:a", "aac", "-b:a", "192k", str(out)]
    _ff(args)
    return out, cuts


# ---------------------------------------------------------------- captions
def _ass_time(t: float) -> str:
    t = max(0.0, t)
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def _ass(captions: dict, W: int, H: int, path: Path):
    style = captions.get("style", "pop")
    if style not in CAPTION_STYLES:
        raise PostError(f"Estilo de legenda inválido '{style}'. Opções: {', '.join(CAPTION_STYLES)}.")
    pos = captions.get("position", "bottom")
    align = {"bottom": 2, "center": 5, "top": 8}.get(pos, 2)
    vertical = H > W
    size = int(captions.get("size") or (H * (0.05 if vertical else 0.06)))
    if style == "title":
        size = int(size * 1.6)
    margin_v = int(H * (0.2 if vertical and align == 2 else 0.07))
    font = captions.get("font", "Segoe UI")
    prim = "&H00FFFFFF"
    second = "&H0033CCFF"  # karaoke highlight (BGR): warm yellow
    border_style, outline, shadow, back = (3, 14, 0, "&H90000000") if style == "box" else (1, max(4, size // 12), 2, "&H80000000")
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,{font},{size},{prim if style != 'karaoke' else second},{prim if style == 'karaoke' else second},&H00000000,{back},-1,0,0,0,100,100,1,0,{border_style},{outline},{shadow},{align},{int(W * 0.08)},{int(W * 0.08)},{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    for c in captions.get("items", []):
        text = str(c["text"]).replace("{", "(").replace("}", ")").replace("\n", "\\N")
        if captions.get("uppercase", style in ("pop", "title")):
            text = text.upper()
        st, en = float(c["start"]), float(c["end"])
        if style == "pop":
            text = r"{\fad(60,120)\fscx80\fscy80\t(0,140,\fscx108\fscy108)\t(140,240,\fscx100\fscy100)}" + text
        elif style == "title":
            text = r"{\fad(250,300)\t(0,1800,\fscx106\fscy106)}" + text
        elif style == "karaoke":
            words = text.split(" ")
            total_cs = max(1, int((en - st) * 100 * 0.9))
            chars = sum(len(w) for w in words) or 1
            text = " ".join(f"{{\\kf{max(8, int(total_cs * len(w) / chars))}}}{w}" for w in words)
        else:
            text = r"{\fad(120,120)}" + text
        lines.append(f"Dialogue: 0,{_ass_time(st)},{_ass_time(en)},Main,,0,0,0,,{text}")
    path.write_text(head + "\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- final
def compose(spec: dict) -> dict:
    t0 = time.time()
    _set_fps(spec)
    aspect = spec.get("aspect", "9:16")
    if aspect not in SIZES:
        raise PostError(f"aspect inválido '{aspect}'. Opções: {', '.join(SIZES)}.")
    W, H = SIZES[aspect]
    scenes = spec.get("scenes") or []
    pl = plan(spec)
    work = Path(tempfile.mkdtemp(prefix="flowpost_"))
    try:
        durs = [_scene_duration(s) for s in scenes]
        files = [_render_scene(s, i, W, H, work) for i, s in enumerate(scenes)]
        joined, cuts = _join(scenes, files, durs, work)
        L = probe(joined)["duration"]

        args = ["-i", joined.name]
        idx = 1
        vf: list[str] = []
        look = spec.get("look", {})
        if look.get("grade") and look["grade"] in GRADES and GRADES[look["grade"]]:
            vf.append(GRADES[look["grade"]])
        if look.get("vignette"):
            vf.append("vignette=angle=PI/5")
        if look.get("grain"):
            vf.append("noise=alls=6:allf=t+u")
        if look.get("letterbox"):
            vf.append(f"drawbox=x=0:y=0:w=iw:h=ih*0.1:color=black:t=fill,drawbox=x=0:y=ih*0.9:w=iw:h=ih*0.1:color=black:t=fill")
        if spec.get("captions", {}).get("items"):
            _ass(spec["captions"], W, H, work / "captions.ass")
            vf.append("ass=captions.ass")
        fi, fo = float(look.get("fade_in", 0.3)), float(look.get("fade_out", 0.6))
        if fi:
            vf.append(f"fade=t=in:d={fi}")
        if fo:
            vf.append(f"fade=t=out:st={max(0, L - fo):.3f}:d={fo}")
        graph = [f"[0:v]{','.join(vf) if vf else 'null'}[vb]"]
        vlabel = "[vb]"
        logo = spec.get("logo")
        if logo and logo.get("file"):
            args += ["-i", str(logo["file"])]
            lw = int(W * float(logo.get("width", 0.18))) // 2 * 2
            m = int(W * 0.05)
            xy = {"top_right": f"W-w-{m}:{m}", "top_left": f"{m}:{m}", "bottom_right": f"W-w-{m}:H-h-{m}",
                  "bottom_left": f"{m}:H-h-{m}", "center": "(W-w)/2:(H-h)/2"}.get(logo.get("position", "top_right"))
            graph.append(f"[{idx}:v]scale={lw}:-1,format=rgba,colorchannelmixer=aa={float(logo.get('opacity', 0.95))}[lg]")
            graph.append(f"[vb][lg]overlay={xy}[vl]")
            vlabel, idx = "[vl]", idx + 1

        # audio: clip sound + music (ducked under it) + whooshes
        mixes = [f"[0:a]volume={float(spec.get('clip_volume', 1))}[ca]"]
        parts = ["[ca]"]
        music = spec.get("music")
        if music and music.get("file"):
            args += ["-stream_loop", "-1", "-i", str(Path(music["file"]).resolve())]
            mfi, mfo = float(music.get("fade_in", 1)), float(music.get("fade_out", 2))
            mixes.append(f"[{idx}:a]atrim=start={float(music.get('start', 0))},asetpts=PTS-STARTPTS,"
                         f"atrim=0:{L:.3f},aresample=48000,aformat=channel_layouts=stereo,"
                         f"volume={float(music.get('volume', 0.5))},afade=t=in:d={mfi},"
                         f"afade=t=out:st={max(0, L - mfo):.3f}:d={mfo}[m0]")
            if music.get("duck", True):
                mixes[0] = f"[0:a]volume={float(spec.get('clip_volume', 1))},asplit[ca][sc]"
                mixes.append("[m0][sc]sidechaincompress=threshold=0.04:ratio=6:attack=30:release=500[m1]")
                parts.append("[m1]")
            else:
                parts.append("[m0]")
            idx += 1
        if spec.get("whoosh") and cuts:
            for k, c in enumerate(cuts):
                ms = max(0, int((c - 0.35) * 1000))
                mixes.append(f"anoisesrc=d=0.7:c=pink:a=0.35,highpass=f=400,lowpass=f=5000,"
                             f"afade=t=in:d=0.35:curve=exp,afade=t=out:st=0.35:d=0.35,"
                             f"aformat=sample_rates=48000:channel_layouts=stereo,adelay={ms}|{ms}[w{k}]")
                parts.append(f"[w{k}]")
        if len(parts) > 1:
            mixes.append(f"{''.join(parts)}amix=inputs={len(parts)}:normalize=0:duration=first,"
                         f"loudnorm=I=-14:TP=-1.5:LRA=11[aout]")
        else:
            mixes.append("[ca]loudnorm=I=-14:TP=-1.5:LRA=11[aout]")
        graph += mixes

        OUT.mkdir(parents=True, exist_ok=True)
        name = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in spec.get("name", "montagem"))[:40]
        final = OUT / f"{time.strftime('%Y%m%d-%H%M%S')}_{name}_{aspect.replace(':', 'x')}.mp4"
        args += ["-filter_complex", ";".join(graph), "-map", vlabel, "-map", "[aout]", "-t", f"{L:.3f}",
                 "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                 "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(final)]
        _ff(args, cwd=work)
        return {"files": [str(final)], "duration": round(L, 2), "size": f"{W}x{H}",
                "timeline": pl["timeline"], "render_s": round(time.time() - t0, 1)}
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    import sys
    spec = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    print(json.dumps(plan(spec) if "--plan" in sys.argv else compose(spec), ensure_ascii=False, indent=1))
