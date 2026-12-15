"""Frames and seams between clips, with ffmpeg (free, local, no browser).

- frame(): save one frame of a video (the last one by default) as PNG, to start the next clip.
- seam(): compare the end of A with the start of B (image or video on each side) with SSIM, and
  look for hard cuts inside B. Saves a side-by-side sheet (A | B | difference) to look at.

The SSIM thresholds were set on the Muse continuity test of 2026-12-11 and are a first guide,
not a guarantee: always look at the sheet too.
"""
from __future__ import annotations

import re
import statistics
import subprocess
import time
from pathlib import Path

import pastas

VIDEO_EXT = {".mp4", ".mov", ".webm", ".mkv", ".m4v"}
# SSIM on small (48 px wide), slightly blurred grey frames, so grain and compression do not count:
# calibrated on Muse clip 20261210-235626 (fixed camera): a hard cut gave 0.06; the same shot with a
# hand moving 0.35-0.74; the same frame re-encoded 1.0.
SSIM_OK = 0.75
SSIM_NEAR = 0.35
SSIM_W = 48
# A hard cut: one frame-to-frame change this many times the clip's median change, and big.
CUT_FACTOR = 4.0
CUT_MIN = 18.0
CMP_W = 360


class FramesError(Exception):
    pass


def _ff(args: list[str]) -> subprocess.CompletedProcess:
    p = subprocess.run(["ffmpeg", "-hide_banner", "-y", *args], capture_output=True)
    if p.returncode:
        raise FramesError("ffmpeg: " + p.stderr.decode(errors="ignore").strip()[-600:])
    return p


def _probe(f: Path) -> dict:
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height:format=duration", "-of", "default=nw=1", str(f)],
                       capture_output=True, text=True)
    if p.returncode:
        raise FramesError(f"Não consegui ler {f.name}: {p.stderr.strip()[-300:]}")
    vals = dict(line.split("=", 1) for line in p.stdout.split() if "=" in line)
    out = {"width": int(vals.get("width", 0)), "height": int(vals.get("height", 0))}
    try:
        out["duration"] = float(vals.get("duration", 0))
    except ValueError:
        out["duration"] = 0.0
    return out


def _src(file: str) -> Path:
    f = Path(file)
    if not f.is_file():
        raise FramesError(f"Arquivo não encontrado: {f}")
    return f


def is_video(file: str | Path) -> bool:
    return Path(file).suffix.lower() in VIDEO_EXT


def frame(video: str, at: str | float = "fim", out: str | None = None) -> dict:
    """Save one frame of `video` as PNG. at: "fim" (last frame), "inicio" (first) or seconds."""
    src = _src(video)
    info = _probe(src)
    dest = Path(out) if out else pastas.out_dir("quadro") / f"{src.stem}_{'fim' if at == 'fim' else 'inicio' if at == 'inicio' else str(at).replace('.', '_') + 's'}.png"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if at == "fim":
        # read the last second and keep overwriting: the file ends with the last decoded frame
        _ff(["-sseof", "-1", "-i", str(src), "-update", "1", "-q:v", "1", str(dest)])
        t = info["duration"]
    else:
        t = 0.0 if at == "inicio" else float(at)
        if info["duration"] and t > info["duration"]:
            raise FramesError(f"{t}s passa do fim do vídeo ({info['duration']:.2f}s).")
        _ff(["-ss", f"{t:.3f}", "-i", str(src), "-frames:v", "1", str(dest)])
    if not dest.is_file():
        raise FramesError("O ffmpeg não gerou o quadro.")
    return {"files": [str(dest)], "video": str(src), "at": at, "t": round(t, 3),
            "width": info["width"], "height": info["height"]}


def _still(file: Path, side: str, work: Path) -> Path:
    """A video becomes its last frame (side a) or first frame (side b); an image stays."""
    if not is_video(file):
        return file
    return Path(frame(str(file), "fim" if side == "a" else "inicio", str(work / f"{side}.png"))["files"][0])


def _ssim(a: Path, b: Path, w: int, h: int) -> float:
    p = _ff(["-i", str(a), "-i", str(b), "-lavfi",
             f"[0]scale={w}:{h},format=gray,gblur=sigma=1[x];[1]scale={w}:{h},format=gray,gblur=sigma=1[y];"
             "[x][y]ssim",
             "-f", "null", "-"])
    m = re.search(r"All:(-?[0-9.]+)", p.stderr.decode(errors="ignore"))
    if not m:
        raise FramesError("O ffmpeg não devolveu o SSIM.")
    return round(float(m.group(1)), 3)


def cuts(video: str, fps: int = 24) -> list[dict]:
    """Hard cuts inside a video: frame-to-frame changes far above the clip's normal motion."""
    src = _src(video)
    w, h = 64, 112
    p = _ff(["-loglevel", "error", "-i", str(src), "-vf", f"fps={fps},scale={w}:{h},format=gray",
             "-f", "rawvideo", "-"])
    raw, n = p.stdout, w * h
    fr = [raw[i:i + n] for i in range(0, len(raw) - n + 1, n)]
    diff = [sum(abs(a - b) for a, b in zip(fr[i], fr[i - 1])) / n for i in range(1, len(fr))]
    if not diff:
        return []
    med = statistics.median(diff) or 0.5
    found = []
    for i, d in enumerate(diff):
        if d >= CUT_MIN and d >= CUT_FACTOR * med:
            if found and (i + 1) / fps - found[-1]["t"] < 0.3:
                continue
            found.append({"t": round((i + 1) / fps, 2), "mudanca": round(d, 1), "normal": round(med, 1)})
    return found


def verdict(score: float) -> str:
    if score >= SSIM_OK:
        return "sem salto: mesmo quadro"
    if score >= SSIM_NEAR:
        return "mesmo cenário, mas mudou (enquadramento, luz ou objetos): confira a folha"
    return "salto: B não continua A (outro quadro, outro lugar ou corte)"


def seam(a: str, b: str, name: str | None = None) -> dict:
    """Compare the end of A with the start of B. A video side uses its last (A) or first (B)
    frame; an image is used as it is. Also lists hard cuts inside B if B is a video."""
    fa, fb = _src(a), _src(b)
    work = pastas.out_dir("conferencia")
    work.mkdir(parents=True, exist_ok=True)
    tag = name or f"{time.strftime('%Y%m%d-%H%M%S')}_{fa.stem[:24]}__{fb.stem[:24]}"
    base, k = tag, 2
    while (work / f"{tag}.jpg").exists():
        tag, k = f"{base}_{k}", k + 1
    tmp = work / f"_{tag}"
    tmp.mkdir(exist_ok=True)
    sa, sb = _still(fa, "a", tmp), _still(fb, "b", tmp)
    ia, ib = _probe(sa), _probe(sb)
    w = CMP_W
    h = int(round(w * ia["height"] / ia["width"] / 2)) * 2 if ia["width"] else 640
    ra = ia["width"] / ia["height"] if ia["height"] else 0
    rb = ib["width"] / ib["height"] if ib["height"] else 0
    sw = SSIM_W
    sh = max(2, int(round(sw * h / w / 2)) * 2)
    score = _ssim(sa, sb, sw, sh)
    sheet = work / f"{tag}.jpg"
    _ff(["-loglevel", "error", "-i", str(sa), "-i", str(sb), "-filter_complex",
         f"[0]scale={w}:{h},format=rgb24,split[a1][a2];[1]scale={w}:{h},format=rgb24,split[b1][b2];"
         "[a2]format=gray[ag];[b2]format=gray[bg];"
         "[ag][bg]blend=all_mode=difference,eq=contrast=3,format=rgb24[d];"
         "[a1][b1][d]hstack=3",
         "-frames:v", "1", "-q:v", "2", str(sheet)])
    out = {"a": str(fa), "b": str(fb), "ssim": score, "veredito": verdict(score),
           "limites": {"sem_salto": SSIM_OK, "parecido": SSIM_NEAR},
           "folha": str(sheet), "files": [str(sheet)],
           "como_ler": "folha: A (fim) | B (início) | diferença (preto = igual, claro = mudou)"}
    if ra and rb and abs(ra - rb) > 0.02:
        out["aviso"] = f"proporções diferentes (A {ia['width']}x{ia['height']}, B {ib['width']}x{ib['height']})"
    if is_video(fb):
        out["cortes_em_b"] = cuts(str(fb))
    for f in tmp.iterdir():
        f.unlink()
    tmp.rmdir()
    return out
