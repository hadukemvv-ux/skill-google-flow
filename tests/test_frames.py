"""Local checks for frames.py with tiny synthetic videos made by ffmpeg (no browser, no quota).

    python tests/test_frames.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="frames_test_"))
os.environ["GOOGLE_FLOW_MCP_OUT"] = str(TMP / "out")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mcp_server"))
import frames  # noqa: E402


def _ff(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def _clip(name, src, dur=2):
    out = TMP / name
    _ff("-f", "lavfi", "-i", f"{src}=s=180x320:d={dur}:r=24", "-pix_fmt", "yuv420p", str(out))
    return out


A = _clip("a.mp4", "testsrc2")
B = _clip("b.mp4", "smptebars")
CUT = TMP / "cut.mp4"
_ff("-i", str(A), "-i", str(B), "-filter_complex", "[0][1]concat=n=2:v=1", str(CUT))


def test_last_and_first_frame():
    last = frames.frame(str(A))
    assert Path(last["files"][0]).is_file() and last["at"] == "fim" and last["width"] == 180
    first = frames.frame(str(A), "inicio")
    assert Path(first["files"][0]).is_file()
    try:
        frames.frame(str(A), 99)
        raise AssertionError("past the end")
    except frames.FramesError:
        pass


def test_seam_same_and_jump():
    last = frames.frame(str(A))["files"][0]
    same = frames.seam(str(A), last)          # clip -> its own last frame: no jump
    assert same["ssim"] >= frames.SSIM_OK and same["veredito"].startswith("sem salto"), same
    assert Path(same["folha"]).is_file()
    jump = frames.seam(str(A), str(B))       # different picture
    assert jump["ssim"] < frames.SSIM_OK, jump
    assert jump["cortes_em_b"] == []


def test_cut_inside_video():
    found = frames.cuts(str(CUT))
    assert len(found) == 1 and abs(found[0]["t"] - 2.0) < 0.1, found


def test_missing_file():
    try:
        frames.seam(str(TMP / "nope.mp4"), str(A))
        raise AssertionError("missing")
    except frames.FramesError:
        pass


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
