"""Post-production with ffmpeg: turn Flow/Gemini clips and images into a finished video.

One JSON "timeline" describes everything:

{
  "aspect": "9:16",                       # 9:16 | 16:9 | 1:1 | 4:5
  "name": "burger_reel",
  "scenes": [
    {"file": "clip.mp4", "start": 0, "duration": 4, "speed": 1, "keep_audio": true,
     "volume": 1, "motion": "zoom_in", "grade": "warm", "fit": "cover",
     "transition": "fade", "transition_s": 0.5},
  ],
  "captions": {"anim": "pop", "position": "bottom",
               "items": [{"text": "Lá de casa", "start": 0.2, "end": 2.0}]},
  "voice": {"file": "voz.wav", "start": 0.4},
  "music": {"file": "song.mp3", "volume": 0.5, "duck": true, "fade_in": 1, "fade_out": 2},
  "look": {"vignette": true, "grain": true, "letterbox": false, "fade_in": 0.4, "fade_out": 0.8},
  "whoosh": true,                          # soft sound effect on each transition
  "logo": {"file": "logo.png", "position": "bottom", "width": 0.34, "start": 9, "anim": "pop"}
}
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import captions

OUT = Path.home() / "Downloads" / "google-flow"
SIZES = {"9:16": (1080, 1920), "16:9": (1920, 1080), "1:1": (1080, 1080), "4:5": (1080, 1350)}
FPS = 30
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}

TRANSITIONS = ("cut", "fade", "fadeblack", "fadewhite", "dissolve", "wipeleft", "wiperight", "wipeup",
               "wipedown", "slideleft", "slideright", "slideup", "slidedown", "smoothleft", "smoothright",
               "smoothup", "smoothdown", "circleopen", "circleclose", "zoomin", "radial", "pixelize",
               "hblur", "distance")
MOTIONS = ("none", "zoom_in", "zoom_out", "pan_left", "pan_right", "pan_up", "pan_down", "path")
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


def _path_expr(keys: list[dict], field: str, default: float) -> str:
    """Piecewise expression over zoompan's frame index `on`, smoothstep-eased between keyframes
    (equal neighbouring values = the camera holds still there)."""
    pts = [(round(float(k["t"]) * FPS), float(k.get(field, default))) for k in keys]
    expr = f"{pts[-1][1]:.4f}"
    for (n0, v0), (n1, v1) in reversed(list(zip(pts, pts[1:]))):
        if n1 <= n0:
            continue
        e = f"(({'on'}-{n0})/{n1 - n0})"
        seg = f"{v0:.4f}+({v1 - v0:.4f})*{e}*{e}*(3-2*{e})" if v1 != v0 else f"{v0:.4f}"
        expr = f"if(lt(on,{n1}),{seg},{expr})"
    return f"if(lt(on,{pts[0][0]}),{pts[0][1]:.4f},{expr})"


def _zoompan(motion: str, N: int, W: int, H: int, path: list[dict] | None = None) -> str:
    c_x, c_y = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    z, x, y = "1", c_x, c_y
    if motion == "path":
        # camera keyframes on a still photo: {"t": s, "x": 0-1, "y": 0-1 (view centre), "zoom": >=1}
        z = _path_expr(path, "zoom", 1.0)
        x = f"clip(({_path_expr(path, 'x', 0.5)})*iw-iw/zoom/2,0,iw-iw/zoom)"
        y = f"clip(({_path_expr(path, 'y', 0.5)})*ih-ih/zoom/2,0,ih-ih/zoom)"
    elif motion == "zoom_in":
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

    if _is_image(src):
        args += ["-i", str(src)]
        chains.append(_fit("0:v", W * 2, H * 2, fit, "f"))
        keys = sc.get("path") or []
        if motion == "path":
            if len(keys) < 2 or any("t" not in k for k in keys):
                raise PostError(f"Cena {i + 1}: motion path precisa de 'path' com 2+ pontos "
                                "{t, x, y, zoom} (x/y = centro da vista, 0-1).")
            if any(float(k.get("zoom", 1)) < 1 for k in keys):
                raise PostError(f"Cena {i + 1}: zoom do path precisa ser >= 1 (menos que 1 mostraria fora da foto).")
        chains.append(f"[f]{_zoompan(motion, N, W, H, keys)}{gr},format=yuv420p,setsar=1[v]")
    else:
        info = probe(src)
        # read a little past the end: interpolation drops the last frames, trim restores the exact length
        args += ["-ss", f"{float(sc.get('start', 0)):.3f}", "-t", f"{D * speed + 0.5:.3f}", "-i", str(src)]
        chains.append(_fit("0:v", W, H, fit, "f"))
        mv = ""
        if motion in ("zoom_in", "zoom_out"):
            a = "0.06*n" if motion == "zoom_in" else f"0.06*({N}-n)"
            mv = f",scale=w='trunc({W}*(1+{a}/{N})/2)*2':h=-2:eval=frame,crop={W}:{H}"
        elif motion != "none":
            raise PostError(f"Cena {i + 1}: em vídeo use motion none, zoom_in ou zoom_out.")
        # interpolate: motion-compensated in-between frames, so slow motion stays smooth and sharp
        rate = (f"minterpolate=fps={FPS}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1"
                if sc.get("interpolate") else f"fps={FPS}")
        chains.append(f"[f]setpts=(PTS-STARTPTS)/{speed}{mv},{rate}{gr},tpad=stop_mode=clone:stop_duration=1,trim=duration={D:.3f},setpts=PTS-STARTPTS,"
                      f"format=yuv420p,setsar=1[v]")
        if info["audio"] and sc.get("keep_audio", True):
            chains.append(f"[0:a]asetpts=PTS-STARTPTS,{_atempo(speed)},volume={float(sc.get('volume', 1))},"
                          f"aresample=48000,aformat=channel_layouts=stereo,apad,atrim=0:{D:.3f}[a]")
            audio_label = "[a]"
    if not audio_label:
        n_in = 1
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


def _trim_alpha(png: Path, work: Path) -> Path:
    """PNG logos often carry a transparent margin, which makes "width" look smaller than asked."""
    try:
        from PIL import Image as _Img
        im = _Img.open(png)
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            box = im.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
            if box and box != (0, 0, *im.size):
                out = work / "logo_trim.png"
                im.crop(box).save(out)
                return out
    except Exception:  # no Pillow or an odd file: use it as it is
        pass
    return png


def _pop_frames(png: Path, lw: int, work: Path) -> str:
    """The logo "pop" as PNG frames on a FIXED canvas (ffmpeg keeps the first frame's size, so a
    growing scale stayed at 55%): grows 55% -> 106% -> 100% with a fade-in, over ~0.6 s."""
    import math
    from PIL import Image as _Img
    im = _Img.open(png).convert("RGBA")
    lh = max(2, round(lw * im.height / im.width))
    cw, ch = int(lw * 1.06) // 2 * 2 + 2, int(lh * 1.06) // 2 * 2 + 2
    d = work / "logo_pop"
    d.mkdir(exist_ok=True)
    n = round(0.6 * FPS)
    for i in range(n + 1):
        t = i / FPS
        s = min(1.0, 0.55 + 0.45 * min(1.0, t / 0.3)) + 0.06 * math.sin(min(1.0, max(0.0, t - 0.3) / 0.25) * math.pi)
        w, h = max(2, round(lw * s)), max(2, round(lh * s))
        fr = im.resize((w, h), _Img.LANCZOS)
        if t < 0.3:
            fr.putalpha(fr.getchannel("A").point(lambda a, k=t / 0.3: int(a * k)))
        canvas = _Img.new("RGBA", (cw, ch), (0, 0, 0, 0))
        canvas.alpha_composite(fr, ((cw - w) // 2, (ch - h) // 2))
        canvas.save(d / f"{i:03d}.png")
    return str(d / "%03d.png")


def _pop_frames(png: Path, lw: int, work: Path) -> str:
    """The logo "pop" as PNG frames on a FIXED canvas (ffmpeg keeps the first frame's size, so a
    growing scale stayed at 55%): grows 55% -> 106% -> 100% with a fade-in, over ~0.6 s."""
    import math
    from PIL import Image as _Img
    im = _Img.open(png).convert("RGBA")
    lh = max(2, round(lw * im.height / im.width))
    cw, ch = int(lw * 1.06) // 2 * 2 + 2, int(lh * 1.06) // 2 * 2 + 2
    d = work / "logo_pop"
    d.mkdir(exist_ok=True)
    n = round(0.6 * FPS)
    for i in range(n + 1):
        t = i / FPS
        s = min(1.0, 0.55 + 0.45 * min(1.0, t / 0.3)) + 0.06 * math.sin(min(1.0, max(0.0, t - 0.3) / 0.25) * math.pi)
        w, h = max(2, round(lw * s)), max(2, round(lh * s))
        fr = im.resize((w, h), _Img.LANCZOS)
        if t < 0.3:
            fr.putalpha(fr.getchannel("A").point(lambda a, k=t / 0.3: int(a * k)))
        canvas = _Img.new("RGBA", (cw, ch), (0, 0, 0, 0))
        canvas.alpha_composite(fr, ((cw - w) // 2, (ch - h) // 2))
        canvas.save(d / f"{i:03d}.png")
    return str(d / "%03d.png")


def _pop_frames(png: Path, lw: int, work: Path) -> str:
    """The logo "pop" as PNG frames on a FIXED canvas (ffmpeg keeps the first frame's size, so a
    growing scale stayed at 55%): grows 55% -> 106% -> 100% with a fade-in, over ~0.6 s."""
    import math
    from PIL import Image as _Img
    im = _Img.open(png).convert("RGBA")
    lh = max(2, round(lw * im.height / im.width))
    cw, ch = int(lw * 1.06) // 2 * 2 + 2, int(lh * 1.06) // 2 * 2 + 2
    d = work / "logo_pop"
    d.mkdir(exist_ok=True)
    n = round(0.6 * FPS)
    for i in range(n + 1):
        t = i / FPS
        s = min(1.0, 0.55 + 0.45 * min(1.0, t / 0.3)) + 0.06 * math.sin(min(1.0, max(0.0, t - 0.3) / 0.25) * math.pi)
        w, h = max(2, round(lw * s)), max(2, round(lh * s))
        fr = im.resize((w, h), _Img.LANCZOS)
        if t < 0.3:
            fr.putalpha(fr.getchannel("A").point(lambda a, k=t / 0.3: int(a * k)))
        canvas = _Img.new("RGBA", (cw, ch), (0, 0, 0, 0))
        canvas.alpha_composite(fr, ((cw - w) // 2, (ch - h) // 2))
        canvas.save(d / f"{i:03d}.png")
    return str(d / "%03d.png")


def _pop_frames(png: Path, lw: int, work: Path) -> str:
    """The logo "pop" as PNG frames on a FIXED canvas (ffmpeg keeps the first frame's size, so a
    growing scale stayed at 55%): grows 55% -> 106% -> 100% with a fade-in, over ~0.6 s."""
    import math
    from PIL import Image as _Img
    im = _Img.open(png).convert("RGBA")
    lh = max(2, round(lw * im.height / im.width))
    cw, ch = int(lw * 1.06) // 2 * 2 + 2, int(lh * 1.06) // 2 * 2 + 2
    d = work / "logo_pop"
    d.mkdir(exist_ok=True)
    n = round(0.6 * FPS)
    for i in range(n + 1):
        t = i / FPS
        s = min(1.0, 0.55 + 0.45 * min(1.0, t / 0.3)) + 0.06 * math.sin(min(1.0, max(0.0, t - 0.3) / 0.25) * math.pi)
        w, h = max(2, round(lw * s)), max(2, round(lh * s))
        fr = im.resize((w, h), _Img.LANCZOS)
        if t < 0.3:
            fr.putalpha(fr.getchannel("A").point(lambda a, k=t / 0.3: int(a * k)))
        canvas = _Img.new("RGBA", (cw, ch), (0, 0, 0, 0))
        canvas.alpha_composite(fr, ((cw - w) // 2, (ch - h) // 2))
        canvas.save(d / f"{i:03d}.png")
    return str(d / "%03d.png")


def _pop_frames(png: Path, lw: int, work: Path) -> str:
    """The logo "pop" as PNG frames on a FIXED canvas (ffmpeg keeps the first frame's size, so a
    growing scale stayed at 55%): grows 55% -> 106% -> 100% with a fade-in, over ~0.6 s."""
    import math
    from PIL import Image as _Img
    im = _Img.open(png).convert("RGBA")
    lh = max(2, round(lw * im.height / im.width))
    cw, ch = int(lw * 1.06) // 2 * 2 + 2, int(lh * 1.06) // 2 * 2 + 2
    d = work / "logo_pop"
    d.mkdir(exist_ok=True)
    n = round(0.6 * FPS)
    for i in range(n + 1):
        t = i / FPS
        s = min(1.0, 0.55 + 0.45 * min(1.0, t / 0.3)) + 0.06 * math.sin(min(1.0, max(0.0, t - 0.3) / 0.25) * math.pi)
        w, h = max(2, round(lw * s)), max(2, round(lh * s))
        fr = im.resize((w, h), _Img.LANCZOS)
        if t < 0.3:
            fr.putalpha(fr.getchannel("A").point(lambda a, k=t / 0.3: int(a * k)))
        canvas = _Img.new("RGBA", (cw, ch), (0, 0, 0, 0))
        canvas.alpha_composite(fr, ((cw - w) // 2, (ch - h) // 2))
        canvas.save(d / f"{i:03d}.png")
    return str(d / "%03d.png")


def plan(spec: dict) -> dict:
    """Scene start/end times in the final video (after transitions) — use it to time captions."""
    _set_fps(spec)
    scenes = spec.get("scenes") or []
    if not scenes:
        raise PostError("O roteiro precisa de pelo menos uma cena (scenes).")
    durs = [_scene_duration(s) for s in scenes]
    tl, t = [], 0.0
    for i, (sc, d) in enumerate(zip(scenes, durs)):
        row = {"scene": i + 1, "file": Path(sc["file"]).name, "start": round(t, 2), "end": round(t + d, 2)}
        if not _is_image(sc["file"]):  # duration is OUTPUT time: the source used is duration x speed
            s0, sp = float(sc.get("start", 0)), float(sc.get("speed", 1) or 1)
            row["source"] = [round(s0, 2), round(s0 + d * sp, 2)]
        tl.append(row)
        if i < len(scenes) - 1:
            t += d - _transition_s(sc, d, durs[i + 1]) - 1.0 / FPS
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
        off = acc - d - 1.0 / FPS  # xfade drops the next clip if it ends exactly on the last frame
        cuts.append(off + d / 2)
        vg.append(f"{pv}[{i}:v]xfade=transition={kind}:duration={d:.3f}:offset={off:.3f}[v{i}]")
        ag.append(f"{pa}[{i}:a]acrossfade=d={d:.3f}:c1=tri:c2=tri[a{i}]")
        pv, pa = f"[v{i}]", f"[a{i}]"
        acc += durs[i] - d - 1.0 / FPS
    n = len(files) - 1
    args += ["-filter_complex", ";".join(vg + ag), "-map", f"[v{n}]", "-map", f"[a{n}]",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-c:a", "aac", "-b:a", "192k", str(out)]
    _ff(args)
    return out, cuts


# ---------------------------------------------------------------- analysis
def beats(file: str, start: float = 0.0, end: float | None = None) -> dict:
    """Where things HAPPEN in a clip, to time captions and cuts: motion energy every 0.1 s,
    impact moments (peaks: something lands, a cut, a splash) and still stretches (dead time to
    trim or slow down). Plus a contact sheet with timestamps."""
    src = Path(file)
    if not src.exists():
        raise PostError(f"Arquivo não encontrado: {src}")
    info = probe(src)
    end = min(end or info["duration"], info["duration"])
    w, h = 64, 112
    p = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", f"{start:.3f}", "-t",
                        f"{end - start:.3f}", "-i", str(src), "-vf", f"fps=20,scale={w}:{h},format=gray",
                        "-f", "rawvideo", "-"], capture_output=True)
    if p.returncode:
        raise PostError("ffmpeg: " + p.stderr.decode(errors="ignore")[-500:])
    raw, n = p.stdout, w * h
    frames = [raw[i:i + n] for i in range(0, len(raw) - n + 1, n)]
    diff = [0.0] + [sum(abs(a - b) for a, b in zip(frames[i], frames[i - 1])) / n for i in range(1, len(frames))]
    # 0.1 s buckets
    energy = [round(max(diff[i:i + 2]), 2) for i in range(0, len(diff), 2)]
    top = max(energy) or 1.0
    norm = [e / top for e in energy]
    peaks = []
    for i in range(1, len(norm) - 1):
        if norm[i] >= 0.45 and norm[i] >= norm[i - 1] and norm[i] > norm[i + 1]:
            if not peaks or i - peaks[-1] >= 4:
                peaks.append(i)
    stills, run = [], None
    for i, v in enumerate(norm + [1.0]):
        if v < 0.15 and run is None:
            run = i
        elif v >= 0.15 and run is not None:
            if i - run >= 6:
                stills.append([round(start + run / 10, 1), round(start + i / 10, 1)])
            run = None
    return {"file": str(src), "duration": round(end - start, 2),
            "impacts_s": [round(start + i / 10, 1) for i in peaks],
            "still_ranges_s": stills,
            "energy_0.1s": [round(v, 2) for v in norm],
            "how_to_use": "captions enter ON an impact (the thing they name); trim or slow still ranges"}


def contact_sheet(file: str, start: float = 0.0, end: float | None = None, every: float = 0.5) -> Path:
    """One image with frames every `every` seconds and their timestamps."""
    src = Path(file)
    info = probe(src)
    end = min(end or info["duration"], info["duration"])
    n = max(1, int((end - start) / every))
    cols = min(n, 8)
    rows = (n + cols - 1) // cols
    work = Path(tempfile.mkdtemp(prefix="flowsheet_"))
    font = Path("C:/Windows/Fonts/arialbd.ttf")
    if font.exists():
        shutil.copy(font, work / "f.ttf")
    label = (",drawtext=fontfile=f.ttf:text='%{pts\\:flt\\:" + f"{start:.2f}" + "}':x=6:y=6:fontsize=22:"
             "fontcolor=yellow:box=1:boxcolor=black@0.7") if font.exists() else ""
    out = work / "sheet.jpg"
    _ff(["-ss", f"{start:.3f}", "-t", f"{end - start:.3f}", "-i", str(src.resolve()), "-vf",
         f"fps=1/{every},scale=220:-1{label},tile={cols}x{rows}", "-frames:v", "1", str(out)], cwd=work)
    return out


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
            try:
                captions.write_ass(spec["captions"], W, H, work / "captions.ass")
            except ValueError as e:
                raise PostError(str(e))
            fdir = getattr(captions, "FONTS_DIR", None)
            if fdir and Path(fdir).exists():  # web fonts (fonts.py) without installing them in Windows
                shutil.copytree(fdir, work / "fonts", dirs_exist_ok=True)
                vf.append("ass=captions.ass:fontsdir=fonts")
            else:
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
            # "start"/"end" make it a timed end card (pop or fade in) instead of a fixed watermark
            st = logo.get("start")
            lw = int(W * float(logo.get("width", 0.18))) // 2 * 2
            lpng = _trim_alpha(Path(logo["file"]), work)
            pop = st is not None and logo.get("anim", "pop") == "pop"
            if pop:
                args += ["-framerate", str(FPS), "-i", str(_pop_frames(lpng, lw, work))]
            else:
                args += (["-loop", "1", "-framerate", str(FPS), "-t", f"{L:.3f}"] if st is not None else []) \
                    + ["-i", str(lpng)]
            m = int(W * 0.05)
            pos = logo.get("position", "top_right")
            xy = {"top_right": f"W-w-{m}:{m}", "top_left": f"{m}:{m}", "bottom_right": f"W-w-{m}:H-h-{m}",
                  "bottom_left": f"{m}:H-h-{m}", "center": "(W-w)/2:(H-h)/2", "top": f"(W-w)/2:{m}",
                  "bottom": f"(W-w)/2:H-h-{int(H * 0.08)}"}.get(pos)
            if xy is None:
                raise PostError(f"logo.position inválida '{pos}'.")
            op = float(logo.get("opacity", 0.95))
            if st is None:
                graph.append(f"[{idx}:v]scale={lw}:-1,format=rgba,colorchannelmixer=aa={op}[lg]")
                graph.append(f"[vb][lg]overlay={xy}[vl]")
            else:
                st, en = float(st), float(logo.get("end", L))
                fo = float(look.get("fade_out", 0.6))
                fade_out = (f"fade=t=out:st={max(st + 0.3, min(en, L) - max(fo, 0.2)):.3f}"
                            f":d={max(fo, 0.2):.3f}:alpha=1")
                if pop:  # pre-drawn frames (constant size), held on the last one, shifted to start
                    graph.append(f"[{idx}:v]format=rgba,tpad=stop_mode=clone:stop_duration={L:.3f},"
                                 f"setpts=PTS+{st:.3f}/TB,colorchannelmixer=aa={op},{fade_out}[lg]")
                else:
                    graph.append(f"[{idx}:v]format=rgba,scale={lw}:-2,colorchannelmixer=aa={op},"
                                 f"fade=t=in:st={st:.3f}:d=0.3:alpha=1,{fade_out}[lg]")
                graph.append(f"[vb][lg]overlay={xy}:enable='between(t,{st:.3f},{en:.3f})':shortest=1[vl]")
            vlabel, idx = "[vl]", idx + 1

        # audio: clip sound + music (ducked under it) + whooshes
        mixes = [f"[0:a]volume={float(spec.get('clip_volume', 1))}[ca]"]
        parts = ["[ca]"]
        voice = spec.get("voice")  # voice-over (e.g. gemini_tts): music ducks under it
        if voice and voice.get("file"):
            vf = Path(voice["file"])
            if not vf.exists():
                raise PostError(f"Voz não encontrada: {vf}")
            ms = int(float(voice.get("start", 0)) * 1000)
            args += ["-i", str(vf.resolve())]
            mixes.append(f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
                         f"volume={float(voice.get('volume', 1.6))},adelay={ms}|{ms},apad,atrim=0:{L:.3f},asplit[vo][vsc]")
            parts.append("[vo]")
            idx += 1
        music = spec.get("music")
        if music and music.get("file"):
            args += ["-stream_loop", "-1", "-i", str(Path(music["file"]).resolve())]
            mfi, mfo = float(music.get("fade_in", 1)), float(music.get("fade_out", 2))
            mixes.append(f"[{idx}:a]atrim=start={float(music.get('start', 0))},asetpts=PTS-STARTPTS,"
                         f"atrim=0:{L:.3f},aresample=48000,aformat=channel_layouts=stereo,"
                         f"volume={float(music.get('volume', 0.5))},afade=t=in:d={mfi},"
                         f"afade=t=out:st={max(0, L - mfo):.3f}:d={mfo}[m0]")
            if music.get("duck", True):
                if voice and voice.get("file"):
                    mixes.append("[m0][vsc]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[m1]")
                else:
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
        if voice and voice.get("file") and not (music and music.get("file") and music.get("duck", True)):
            mixes.append("[vsc]anullsink")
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
