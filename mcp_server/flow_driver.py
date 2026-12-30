"""Drive Google Flow (flow.google.com) through a real, logged-in Edge profile.

The Google login is done once by the user in a normal Edge window opened on the
same profile (see `open_login_window`). This module only reuses that session.
Every generation goes through the page's own reCAPTCHA, so it must run in a real
browser; nothing here tries to hide automation or get around that check.
"""
from __future__ import annotations

import asyncio
from contextlib import contextmanager
import tempfile
import shutil
import json
import os
import re
import subprocess
import time
from pathlib import Path

from playwright.async_api import BrowserContext, Page, Response, async_playwright

HOME = Path(os.environ.get("GOOGLE_FLOW_MCP_HOME", Path.home() / ".google-flow-mcp"))
PROFILE = HOME / "edge-profile"
STATE = HOME / "state.json"
import cotas_imagem
import endpoints
import pastas
import telas

OUT = pastas.BASE  # root only: files go to pastas.out_dir(kind), <projeto>/<tipo>
FLOW = "https://flow.google.com"
EDGE_PATHS = [
    Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe",
    Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Microsoft/Edge/Application/msedge.exe",
]

# UI labels are localized; accept Portuguese (PT/BR) and English.
_sem_botao = {"ate": 0.0}  # until when this session stops looking for the new project button
RX_NEW_PROJECT = re.compile(r"\b(novo|criar(?: um)?(?: novo)?|new|create(?: a)?(?: new)?) (?:proje[c]?to|project)\b", re.I)
# The prompt bar's settings button; the page header also has a plain "Definições"/"Settings" button.
RX_SETTINGS_TRIGGER = re.compile(r"acionador de defini|settings trigger|generation settings", re.I)
RX_PROMPT = re.compile(r"o que quer criar|o que voc[eê] quer criar|what do you want to create", re.I)
RX_IMAGE_TAB = re.compile(r"\b(imagem|image)\b", re.I)
RX_ASPECT_BTN = re.compile(r"^\s*(formato|format|aspect ratio)\s*:", re.I)
IMAGE_ASPECTS = ("16:9", "9:16", "1:1", "4:5", "3:4", "4:3", "3:2", "2:3", "5:4", "21:9", "4:1", "1:4", "8:1", "1:8")
VIDEO_ASPECTS = ("16:9", "9:16")
RX_EDIT_BTN = re.compile(r"^\s*(edit\s+)?(editar|edit)\s*$", re.I)
RX_SELECT_TOOL = re.compile(r"^\s*(selecionar|select)\s*$", re.I)
RX_OBJECT_BOX = re.compile(r"descreva as altera..es para|describe (the )?changes (for|to)", re.I)
RX_EDIT_PROMPT = re.compile(r"o que quer alterar|what do you want to change", re.I)
RX_APPLY = re.compile(r"aplicar \d+ altera|apply \d+ change", re.I)
RX_ADD_INGREDIENT = re.compile(r"adicionar ingredientes|add ingredients", re.I)
RX_UPLOAD = re.compile(r"carregar conte|upload media", re.I)
RX_ADD_TO_PROMPT = re.compile(r"^\s*(adicionar ao comando|add to prompt)\s*$", re.I)
RX_SAVE_FRAME =re.compile(r"^\s*(guardar|salvar|save) frame\s*$", re.I)
RX_ADD_CLIP = re.compile(r"adicionar clipe|add clip", re.I)
RX_EXTEND = re.compile(r"prolongar|extend", re.I)
RX_EDIT_VIDEO = re.compile(r"descreva como editar|describe how to edit", re.I)
RX_UPSCALE = re.compile(r"\bampliar|upscale|aumentar (a )?(resolu|qualidade)|melhorar (a )?(resolu|qualidade)", re.I)
RX_DOWNLOAD = re.compile(r"transferir|baixar|descarregar|\bdownload", re.I)
RX_CREDITS = re.compile(r"(\d+)\s*(?:cr[ée]ditos?|credits?)", re.I)
RX_LOCKED = re.compile(r"fa[cç]a upgrade|comprar|assine|assinar|upgrade (to|your)|buy|subscribe|\bultra\b", re.I)
RX_NEXT = re.compile(r"o que acontece a seguir|what happens next", re.I)
RX_ANIMATE = re.compile(r"^\s*(animar|animate)\s*$", re.I)
RX_MOTION = re.compile(r"como .*deve mover|how should this image move", re.I)
VIDEO_MODELS = {
    "omni": re.compile(r"^\s*omni\b", re.I),        # Omni 1.2 Flash: default, best quality (720p = 24 cr)
    "veo_lite": re.compile(r"^\s*veo 3\.1\s*-\s*lite", re.I),  # economy (10 cr)
}
IMAGE_MODELS = {  # the picker text can run straight into an icon name ("Nano Banana 3arrow_drop_down")
    "nb3": re.compile(r"nano\s*banana\s*3(?!\.?\d)", re.I),
}
UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
# A video answers with a different call for each kind of request. Only eb1hJf was seen on this machine; the others are reported by
# another open project (gflow-cli, docs/FLOW_WIRE_RPCS.md, read on 30/12/2026).
VIDEO_RPCS = ("eb1hJf", "YhhmEf", "nprQif", "MZZa6b", "jIps6", "fZytfe")
OMNI_CREDITOS = {"360p": 1, "720p": 3}  # per second, up to 10 s: https://support.google.com/flow/answer/16526234
RX_BLOQUEIO = re.compile(r"unusual activity|atividade (?:incomum|invulgar|suspeita)|(?:too quickly|demasiado r[aá]pid|r[aá]pido demais|muito r[aá]pid)", re.I)
RX_COST = re.compile(r"usar\s+(\d+)\s*cr[ée]ditos?|use\s+(\d+)\s*credits?", re.I)


# Control names only (no chat list, no page text), to check the labels after Google changes a page.
JS_CONTROLS = """() => { const seen = new Set();
  const root = document.querySelectorAll('main, [role=main], [role=dialog], [role=menu], .cdk-overlay-container');
  for (const r of (root.length ? root : [document.body]))
    for (const e of r.querySelectorAll('button,[role=button],[role=radio],[role=tab],[role=menuitem],[role=menuitemradio],[role=textbox]')) {
      if (!e.offsetParent) continue;
      const name = (e.getAttribute('aria-label') || e.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 80);
      if (name) seen.add((e.getAttribute('role') || 'button') + ': ' + name); }
  return [...seen].slice(0, 150); }"""


class FlowError(RuntimeError):
    """A problem the agent should report to the user as-is."""


def _load_state() -> dict:
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        raise FlowError("Estado local indisponível. Preserve o arquivo antes de retomar.") from exc


@contextmanager
def _update():
    """Serialize short read/modify/write cycles, including copies made outside profile.lock."""
    HOME.mkdir(parents=True, exist_ok=True)
    with (HOME / "state.lock").open("a+b") as lock:
        if os.name == "nt":
            import msvcrt
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
        state = _load_state()
        yield state
        _save_state(state)


def budget_info(budget: dict, cost: int = 0, reserve: bool = False) -> dict:
    """A reservation precedes the paid click. An ambiguous response never refunds it."""
    key, limit = budget.get("id"), budget.get("limit")
    if (not isinstance(key, str) or not re.fullmatch(r"[a-z0-9_-]{1,80}", key)
            or type(limit) is not int or limit < 0 or type(cost) is not int or cost < 0):
        raise FlowError('Use budget={"id":"campanha-01","limit":48} com valores inteiros não negativos.')

    def check(state):
        entry = state.get("budgets", {}).get(key, {"limit": limit, "reserved": 0})
        if entry["limit"] != limit:
            raise FlowError(f"Teto já definido para {key}: {entry['limit']}. Não alterei o valor.")
        free = limit - entry["reserved"]
        if cost > free:
            raise FlowError(f"Teto de {key}: restam {free} créditos, pedido de {cost}. Nada enviado.")
        used = entry["reserved"] + (cost if reserve else 0)
        return {"id": key, "limit": limit, "reserved": used, "remaining": limit - used}

    if not reserve:
        return check(_load_state())
    with _update() as state:
        result = check(state)
        state.setdefault("budgets", {})[key] = result
    return result


def _remember(files: list[str], item_id: str | None) -> list[str]:
    """Map downloaded files to their Flow item, so a file can be reviewed/edited later."""
    if item_id:
        with _update() as state:
            known = state.setdefault("files", {})
            for f in files:
                known[str(f)] = item_id
    return files


# splices are encoded on the NVIDIA GPU only (no libx264 on the CPU), ffmpeg capped at 4 threads
_GPU_VENC = ["-c:v", "h264_nvenc", "-preset", "p7", "-tune", "hq", "-rc", "vbr", "-cq", "18", "-b:v", "0",
             "-pix_fmt", "yuv420p"]
_FF_THREADS = ["-filter_threads", "4", "-filter_complex_threads", "4"]


def _splice(original: str, at: float, clip: str) -> str:
    """original[0:at] + clip, re-encoded to one MP4 (H.264 + AAC)."""
    import shutil
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise FlowError("ffmpeg não encontrado; o clipe novo foi salvo, mas não consegui emendar.")
    out = str(Path(clip).with_name(Path(clip).stem + "_emendado.mp4"))
    if at <= 0.05:
        return clip
    probe = shutil.which("ffprobe")
    w, h = 1280, 720
    if probe:
        dims = subprocess.run([probe, "-v", "error", "-select_streams", "v:0", "-show_entries",
                               "stream=width,height", "-of", "csv=p=0", original],
                              capture_output=True, text=True, timeout=60).stdout.strip().split(",")
        if len(dims) == 2 and all(d.isdigit() for d in dims):
            w, h = int(dims[0]), int(dims[1])
    fit = f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=24"
    graph = (f"[0:v]trim=0:{at},setpts=PTS-STARTPTS,{fit}[v0];"
             f"[0:a]atrim=0:{at},asetpts=PTS-STARTPTS,aresample=48000[a0];"
             f"[1:v]{fit}[v1];[1:a]aresample=48000[a1];"
             f"[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]")
    r = subprocess.run([ffmpeg, "-v", "error", "-y", *_FF_THREADS, "-threads", "4", "-i", original, "-threads", "4", "-i", clip, "-filter_complex", graph,
                        "-map", "[v]", "-map", "[a]", *_GPU_VENC, "-threads", "4", "-c:a", "aac", out],
                       capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        raise FlowError("ffmpeg falhou ao emendar (encode só na GPU, h264_nvenc; não caí para a CPU): "
                        + r.stderr[-300:])
    return out


def _splice3(original: str, start: float, end: float, piece: str) -> str:
    """original[0:start] + piece + original[end:], one MP4. The piece is stretched or trimmed to
    exactly end-start so the rest of the timeline (captions, music) stays in sync."""
    import shutil
    if not shutil.which("ffmpeg"):
        raise FlowError("ffmpeg não encontrado; o trecho novo foi salvo, mas não consegui emendar.")
    out = str(Path(piece).with_name(Path(piece).stem.replace("_trecho_consertado", "") + "_video_consertado.mp4"))
    probe = lambda f, what: subprocess.run(  # noqa: E731
        ["ffprobe", "-v", "error", "-show_entries", what, "-of", "csv=p=0", f],
        capture_output=True, text=True, timeout=60).stdout.strip()
    w, h = (int(x) for x in probe(original, "stream=width,height").split("\n")[0].split(",")[:2])
    total = float(probe(original, "format=duration"))
    plen = float(probe(piece, "format=duration")) or (end - start)
    fit = f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=24"
    seg = end - start
    parts, labels, n = [], [], 0
    if start > 0.04:
        parts.append(f"[0:v]trim=0:{start:.3f},setpts=PTS-STARTPTS,{fit}[v{n}];"
                     f"[0:a]atrim=0:{start:.3f},asetpts=PTS-STARTPTS,aresample=48000[a{n}]")
        labels.append(f"[v{n}][a{n}]"); n += 1
    parts.append(f"[1:v]setpts=PTS*{seg / plen:.5f},{fit},trim=0:{seg:.3f},setpts=PTS-STARTPTS[v{n}];"
                 f"[0:a]atrim={start:.3f}:{end:.3f},asetpts=PTS-STARTPTS,aresample=48000[a{n}]")
    labels.append(f"[v{n}][a{n}]"); n += 1
    if end < total - 0.04:
        parts.append(f"[0:v]trim={end:.3f},setpts=PTS-STARTPTS,{fit}[v{n}];"
                     f"[0:a]atrim={end:.3f},asetpts=PTS-STARTPTS,aresample=48000[a{n}]")
        labels.append(f"[v{n}][a{n}]"); n += 1
    graph = ";".join(parts) + ";" + "".join(labels) + f"concat=n={n}:v=1:a=1[v][a]"
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", *_FF_THREADS, "-threads", "4", "-i", original, "-threads", "4", "-i", piece, "-filter_complex", graph,
                        "-map", "[v]", "-map", "[a]", *_GPU_VENC, "-threads", "4", "-c:a", "aac", out],
                       capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        raise FlowError("ffmpeg falhou ao emendar (encode só na GPU, h264_nvenc; não caí para a CPU): "
                        + r.stderr[-300:])
    return out


def _item_from_body(body: str, exclude: tuple[str, ...] = ()) -> str | None:
    """Item id of a generated image in an ogiZ0b response ([[["<mediaId>",null,"<itemId>",...)."""
    ids = [b for _, b in re.findall(rf'\\*"({UUID})\\*",null,\\*"({UUID})\\*"', body) if b not in exclude]
    return ids[0] if ids else None


RX_JOB = re.compile(rf'\[\\*"({UUID})\\*",\\*"({UUID})\\*",\\*"({UUID})\\*",null,null,\[')


def _jobs_in(body: str) -> list[tuple[str, str]]:
    """(job_id, item_id) of each image job in a Z9cAtf / iFxMud body: [["<job>","<project>","<item>",null,null,[..."""
    return [(j, it) for j, _, it in RX_JOB.findall(body)]


def _segundos(n, model: str) -> int | None:
    if n is None:
        return None
    if type(n) is not int or not 3 <= n <= 10 or model != "omni":
        raise FlowError("segundos vai de 3 a 10 e só vale no Omni. Nada enviado.")
    return n


def _lado(path) -> int | None:
    """Shorter side of a video file, read from the file itself."""
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(path)],
                           capture_output=True, text=True, timeout=60)
        return min(int(n) for n in r.stdout.strip().split(",")[:2])
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def _set_last_item(item_id: str | None) -> None:
    if item_id:
        with _update() as state:
            state["last_item_id"] = item_id


def item_for_file(path: str) -> str | None:
    return _load_state().get("files", {}).get(str(path))


def _save_state(state: dict) -> None:
    HOME.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=HOME, mode="w", encoding="utf8", delete=False) as buf:
        json.dump(state, buf, indent=2)
    os.replace(buf.name, STATE)


def _edge() -> Path:
    for p in EDGE_PATHS:
        if p.exists():
            return p
    raise FlowError("Microsoft Edge não encontrado.")


def open_login_window(url: str = FLOW) -> str:
    """Open a plain (non-automated) Edge on the MCP profile so the user can sign in."""
    PROFILE.mkdir(parents=True, exist_ok=True)
    subprocess.Popen([str(_edge()), f"--user-data-dir={PROFILE}", "--no-first-run", url])
    if url != FLOW:
        return (f"Abri o Edge no perfil do MCP ({PROFILE}) em {url}. Faça login e "
                "depois FECHE essa janela do Edge antes de usar as outras ferramentas.")
    return (f"Abri o Edge no perfil do MCP ({PROFILE}). Faça login no Google e abra o Flow; "
            "depois FECHE essa janela do Edge antes de usar as outras ferramentas.")


def _signed_urls(text: str, kind: str) -> list[str]:
    # The URL sits inside a JSON string nested in another JSON string, so "=" and "&"
    # arrive as = / \\u003d (one or more backslashes).
    text = re.sub(r"\\+u003d", "=", text)
    text = re.sub(r"\\+u0026", "&", text)
    found = re.findall(rf"https://flow-content\.google/{kind}/[^\"\\\s]+", text)
    if kind == "image":  # since Dec 2026 images come from lh3 (".../asb/<token>")
        found += re.findall(r"https://lh3\.googleusercontent\.com/asb/[^\"\\\s]+", text)
    return list(dict.fromkeys(found))


def _hidden() -> bool:
    return os.environ.get("GOOGLE_FLOW_MCP_SHOW", "0") != "1"


def _leftover_browsers() -> list:
    """Automated Edge processes still open on the MCP profile. Never matches the login window
    (no debugging pipe) nor any Edge on another profile."""
    try:
        import psutil
    except ImportError:
        return []
    alvo = os.path.normcase(os.path.abspath(PROFILE))
    achados = []
    for p in psutil.process_iter(["name"]):
        if (p.info["name"] or "").lower() != "msedge.exe":
            continue
        try:
            cmd = p.cmdline()
            if not p.num_handles():  # already ended; Windows can keep it listed for minutes
                continue
        except (psutil.Error, OSError):
            continue
        if "--remote-debugging-pipe" not in cmd or any(a.startswith("--type=") for a in cmd):
            continue
        perfil = next((a.split("=", 1)[1] for a in cmd if a.startswith("--user-data-dir=")), "")
        if perfil and os.path.normcase(os.path.abspath(perfil.strip('"'))) == alvo:
            achados.append(p)
    return achados


def _close_leftovers(grace_s: float = 5) -> int:
    """End what a closed session left behind. Call only while holding the profile lock."""
    restos = _leftover_browsers()
    if not restos:
        return 0
    import psutil
    _, vivos = psutil.wait_procs(restos, timeout=grace_s)
    arvore = []
    for p in vivos:
        try:
            arvore += p.children(recursive=True) + [p]
        except psutil.Error:
            pass
    for p in arvore:
        try:
            p.kill()
        except psutil.Error:
            pass
    psutil.wait_procs(arvore, timeout=5)
    return len(vivos)


class Flow:
    """One browser session. Use as `async with Flow() as f: ...`."""

    enviado = False  # turns True just before the click that sends: errors after it are never "nothing sent"

    def __init__(self, headless: bool | None = None):
        # Headless by default (no window, no taskbar icon). GOOGLE_FLOW_MCP_HEADLESS=0 shows a
        # browser kept off-screen; GOOGLE_FLOW_MCP_SHOW=1 on top of that puts it on screen.
        self.headless = headless if headless is not None else os.environ.get("GOOGLE_FLOW_MCP_HEADLESS", "1") != "0"
        self.budget = None
        self.defer = False
        self.destination = None
        self._pw = None
        self.ctx: BrowserContext | None = None
        self.page: Page | None = None
        self.credits: int | None = None
        self.resets_at: int | None = None
        self.fila_s = 0.0  # time spent waiting for another session to let go of the profile

    async def _acquire_profile(self, wait_s: int = 900) -> None:
        """Cross-process lock: several Claude sessions each run their own MCP server, but only
        one browser can use the profile at a time. Later callers wait their turn."""
        HOME.mkdir(parents=True, exist_ok=True)
        self._lockf = open(HOME / "profile.lock", "a+")
        inicio = time.monotonic()
        deadline = inicio + wait_s
        while True:
            self.fila_s = time.monotonic() - inicio
            try:
                if os.name == "nt":
                    import msvcrt
                    self._lockf.seek(0)
                    msvcrt.locking(self._lockf.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(self._lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return
            except OSError:
                if time.monotonic() > deadline:
                    self._lockf.close()
                    raise FlowError("O perfil do Edge está ocupado por outra sessão há muito tempo.")
                await asyncio.sleep(2)

    def _release_profile(self) -> None:
        f = getattr(self, "_lockf", None)
        if not f:
            return
        try:
            if os.name == "nt":
                import msvcrt
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        f.close()
        self._lockf = None

    async def __aenter__(self) -> "Flow":
        if not PROFILE.exists():
            raise FlowError("Perfil não configurado: rode a ferramenta de login primeiro.")
        await self._acquire_profile()
        try:
            # Holding the lock, any automated Edge on this profile was abandoned by a dead session.
            await asyncio.to_thread(_close_leftovers, 0)
            return await self._launch()
        except BaseException:
            await self._finish()
            raise

    async def _launch(self) -> "Flow":
        self._pw = await async_playwright().start()
        args = ["--no-first-run"]
        if not self.headless and _hidden():
            args.append("--window-position=-32000,-32000")  # keep the window off-screen
        try:
            self.ctx = await self._pw.chromium.launch_persistent_context(
                str(PROFILE), channel="msedge", headless=self.headless, args=args,
                viewport={"width": 1280, "height": 800}, accept_downloads=True)
        except Exception as e:  # profile in use by the login window, usually
            raise FlowError(f"Não consegui abrir o perfil do Edge ({e.__class__.__name__}). "
                            "Feche a janela de login do Edge e tente de novo.") from e
        self.page = self.ctx.pages[0] if self.ctx.pages else await self.ctx.new_page()
        for extra in self.ctx.pages[1:]:  # tabs restored from an interrupted session
            await extra.close()
        self.page.on("response", self._watch_quota)
        return self

    async def __aexit__(self, *exc) -> None:
        await self._finish()

    async def _finish(self) -> None:
        """Close every tab and the browser, even if the call was cancelled halfway."""
        t = asyncio.ensure_future(self._shutdown())
        try:
            await asyncio.shield(t)
        except asyncio.CancelledError:
            await t
            raise

    async def _shutdown(self) -> None:
        # Closing the context closes all its tabs. Each step has a limit, so one that hangs or
        # fails does not leave the next one undone.
        try:
            for alvo, metodo, limite in ((self.ctx, "close", 20), (self._pw, "stop", 10)):
                if alvo:
                    try:
                        await asyncio.wait_for(getattr(alvo, metodo)(), limite)
                    except Exception:
                        pass
            await asyncio.to_thread(_close_leftovers)
        finally:
            self._release_profile()

    async def _watch_quota(self, r: Response) -> None:
        if "rpcids=nzlxg" in r.url or "rpcids=eb1hJf" in r.url:
            try:
                body = await r.text()
                m = re.search(r'"nzlxg","\[(null|\d+),|"eb1hJf","\[null,(\d+)', body)
                if m:  # a zero comes as null
                    self.credits = int(m.group(2) or m.group(1).replace("null", "0"))
                t = re.search(r'"nzlxg","\[[^"]*\[(\d{10}),', body)
                if t:
                    self.resets_at = int(t.group(1))
            except Exception:
                pass

    # ---------- navigation ----------
    so_leitura = False  # quota, checks and dry runs never create a project

    async def _botao_novo_projeto(self):
        """The words, or a button that only has an icon and a name for screen readers. When neither shows, say what the page has."""
        import organizar_tela
        page = self.page
        botao = page.get_by_role("button", name=RX_NEW_PROJECT).or_(page.get_by_role("link", name=RX_NEW_PROJECT)).or_(page.get_by_text(RX_NEW_PROJECT))
        for vez in range(50):
            for i in range(min(await botao.count(), 5)):
                if await botao.nth(i).is_visible():
                    return botao.nth(i)
            if vez in (3, 20):  # the home page may open on "Fluxos rápidos", with the projects behind another tab
                await organizar_tela.aba_projetos(page)
            await page.wait_for_timeout(500)
        vistos = [str(c.get("name") or c)[:40] if isinstance(c, dict) else str(c)[:40] for c in (await page.evaluate(JS_CONTROLS) or [])][:25]
        raise FlowError("O Flow não mostrou o botão Novo projeto. Nada criado nem enviado. Botões na tela: " + (", ".join(vistos) or "nenhum"))

    async def open_project(self, item_id: str | None = None) -> str:
        """The client's own project when organization is on (mapa.py), else the shared one. item_id: open the project that holds it."""
        import mapa
        page = self.page
        antigo = _load_state().get("project_id")
        pid = mapa.flow_projeto(antigo, item_id, self.so_leitura)
        proprio = pid is None and mapa.ligado()  # a new project just for this client
        await page.goto(f"{FLOW}/project/{pid}" if pid else FLOW, wait_until="domcontentloaded")
        try:  # projects with videos keep streaming, so the network may never go idle
            await page.wait_for_load_state("networkidle", timeout=8000)
        except Exception:
            pass
        if "accounts.google.com" in page.url or page.url.rstrip("/").endswith("/about"):
            raise FlowError("Não está logado no Flow neste perfil: rode a ferramenta de login.")
        if proprio and "/project/" in page.url:
            raise FlowError("O Flow não mostrou a lista de projetos, então não criei o do cliente. Nada enviado.")
        if "/project/" not in page.url:
            try:
                if proprio and antigo and time.monotonic() < _sem_botao["ate"]:
                    raise FlowError("O botão Novo projeto não apareceu há pouco.")
                novo = await self._botao_novo_projeto()
            except FlowError as e:
                if not (proprio and antigo):
                    raise
                # Nothing was created. Organizing is a comfort: without the button the request goes on in the shared project, as before.
                if time.monotonic() >= _sem_botao["ate"]:
                    _sem_botao["ate"] = time.monotonic() + 3600  # do not spend the search again on every request
                self.aviso_projeto = f"Usei o projeto de sempre do Flow, porque não consegui criar o deste trabalho. {e}"[:600]
                await page.goto(f"{FLOW}/project/{antigo}", wait_until="domcontentloaded")
                await page.get_by_role("textbox", name=RX_PROMPT).wait_for(timeout=30000)
                return page.url
            await novo.click()
            await page.wait_for_url(re.compile(r"/project/[0-9a-f-]{36}"), timeout=30000)
            pid = re.search(r"/project/([0-9a-f-]{36})", page.url).group(1)
            if proprio:
                import organizar_tela
                mapa.guardar_lugar("Flow", pid)  # before the name: a failed rename must not lead to a second project
                try:
                    if await organizar_tela.flow(page, FLOW, pid, mapa.nome_do_grupo()):
                        mapa.guardar_lugar("Flow", pid, aplicado=True)
                except Exception:
                    pass  # the name stays pending in the map
                await page.goto(f"{FLOW}/project/{pid}", wait_until="domcontentloaded")
            if not proprio or not antigo:
                with _update() as current:
                    current["project_id"] = pid
        await page.get_by_role("textbox", name=RX_PROMPT).wait_for(timeout=30000)
        return page.url

    async def _cost_shown(self) -> int:
        """Credit cost printed in the open settings panel ("A geração vai usar N créditos")."""
        txt = await self.page.evaluate("() => document.body.innerText")
        m = RX_COST.search(txt)
        return int(next(g for g in m.groups() if g)) if m else -1

    async def _pick_image_model(self, modelo: str) -> None:
        """Flow remembers the last model, so check it on every call. Without proof of the model nothing is sent."""
        page, rx = self.page, IMAGE_MODELS[modelo]
        picker = page.locator("button,[role=button]").filter(has_text="arrow_drop_down")
        picker = picker.filter(has_text=re.compile(r"nano\s*banana", re.I)).first
        try:
            await picker.wait_for(timeout=3000)
        except Exception:
            raise FlowError("O Flow não mostrou o seletor de modelo de imagem. Nada enviado.")
        if rx.search(await picker.inner_text()):
            return
        await picker.click()
        await page.wait_for_timeout(800)
        item = page.get_by_role("menuitem", name=rx).or_(page.get_by_role("menuitemradio", name=rx))
        if not await item.count():
            await page.keyboard.press("Escape")
            raise FlowError(f"O Flow não ofereceu o modelo {modelo}. Nada enviado.")
        await item.first.click()
        await page.wait_for_timeout(1000)
        if not rx.search(await picker.inner_text()):
            raise FlowError(f"Não consegui escolher o modelo {modelo}. Nada enviado.")

    def _count_images(self, modelo: str, resolution: str, n: int = 1) -> None:
        """Local tally for the daily allowance. Never lets a bookkeeping error hide a finished image."""
        try:
            with _update() as state:
                cotas_imagem.anotar(state, modelo, resolution, n)
        except Exception:
            pass

    async def inspect_ui(self) -> dict:
        """Names of the controls in the image settings panel. Reads only, sends nothing."""
        page = self.page
        await self.open_project()
        await page.get_by_role("button", name=RX_SETTINGS_TRIGGER).click()
        await page.wait_for_timeout(1500)
        tab = page.get_by_role("radio", name=RX_IMAGE_TAB).first
        if await tab.count() and await tab.get_attribute("aria-checked") != "true":
            await tab.click()
            await page.wait_for_timeout(700)
        found = await page.evaluate(JS_CONTROLS)
        picker = page.locator("button,[role=button]").filter(has_text=re.compile(r"nano\s*banana", re.I)).first
        model = await picker.inner_text() if await picker.count() else ""
        await page.keyboard.press("Escape")
        return telas.limpar("flow", found, model)

    async def ensure_image_mode(self, aspect: str = "16:9", count: int = 1, resolution: str = "2K",
                                modelo: str = "nb3") -> int:
        """Open the prompt-bar settings, switch to image, pick options, return the credit cost shown."""
        page = self.page
        image_tab = page.get_by_role("radio", name=RX_IMAGE_TAB).first
        for attempt in range(4):  # the button is there before the app hydrates; retry the click
            await page.get_by_role("button", name=RX_SETTINGS_TRIGGER).click()
            try:
                await image_tab.wait_for(timeout=3000)
                break
            except Exception:
                if attempt == 3:
                    raise FlowError("O painel de definições do Flow não abriu.")
                await page.keyboard.press("Escape")
                await page.wait_for_timeout(1000)
        if await image_tab.get_attribute("aria-checked") != "true":
            await image_tab.click()
            await page.wait_for_timeout(700)
        await self._pick_image_model(modelo)
        # Options live in radio groups; scope to them so item cards ("16:9" etc.) are not hit.
        groups = page.locator("[role=radiogroup]")
        await self._pick_image_resolution(groups, resolution.upper())
        opt = groups.get_by_role("radio", name=f"x{count}", exact=True)
        if await opt.count():
            await opt.first.click()
            await page.wait_for_timeout(250)
        if await groups.get_by_role("radio",name=f"x{count}",exact=True).first.get_attribute("aria-checked")!="true":
            raise FlowError("Quantidade de imagens não confirmada.")
        await self._pick_image_aspect(aspect)
        checked = await image_tab.get_attribute("aria-checked")
        cost = await self._cost_shown()
        await page.keyboard.press("Escape")
        if checked != "true":
            raise FlowError("Não consegui trocar o Flow para o modo Imagem.")
        return cost

    async def _pick_image_resolution(self, groups, resolution: str) -> None:
        """A 2K request the panel cannot honour stops here, before the daily allowance is used."""
        opt = groups.get_by_role("radio", name=resolution, exact=True).first
        try:  # the options are redrawn after a model change
            await opt.wait_for(timeout=3000)
        except Exception:
            pass
        self.sem_resolucao = not await opt.count()
        if not self.sem_resolucao:
            await opt.click()
            await self.page.wait_for_timeout(250)
        if resolution == "2K" and (
                self.sem_resolucao or await opt.get_attribute("aria-checked") != "true"):
            await self.page.keyboard.press("Escape")
            raise FlowError("O Flow não ofereceu 2K com o Nano Banana 3. Nada enviado. Peça resolution=\"1K\" ou confira o plano da conta.")

    async def _pick_image_aspect(self, aspect: str) -> None:
        """Image aspect is a dropdown button ("Formato: 16:9") with menuitemradio options."""
        page = self.page
        btn = page.get_by_role("button", name=RX_ASPECT_BTN).first
        if not await btn.count():
            raise FlowError("Não achei o seletor de formato da imagem.")
        if (await btn.get_attribute("aria-label") or "").strip().endswith(aspect):
            return
        await btn.click()
        await page.wait_for_timeout(600)
        opt = page.get_by_role("menuitemradio", name=re.compile(rf"^\s*{re.escape(aspect)}\b"))
        if not await opt.count():
            await page.keyboard.press("Escape")
            raise FlowError(f"O Flow não oferece o formato {aspect} para imagem.")
        await opt.first.click()
        await page.wait_for_timeout(500)
        if not (await btn.get_attribute("aria-label") or "").strip().endswith(aspect):
            raise FlowError(f"Não consegui trocar o formato para {aspect}.")

    # ---------- references ("Ingredientes") ----------
    async def _add_references(self, files: list[str], opener=None) -> list[str]:
        """Upload local images and attach them to the open prompt as ingredients (references),
        or into a frame slot when `opener` is given (a locator to click that opens the picker).
        Returns the uploaded item ids."""
        page = self.page
        ids = []
        for i, f in enumerate(files, 1):
            src = Path(f)
            if not src.exists():
                raise FlowError(f"Referência não encontrada: {f}")
            # Flow lists uploads by file name: give each one a unique, recognisable name (JPEG).
            tmp = HOME / "uploads"
            tmp.mkdir(parents=True, exist_ok=True)
            name = f"ref_{time.strftime('%H%M%S')}_{i}_{re.sub(r'[^A-Za-z0-9]+', '_', src.stem)[:30]}.jpg"
            up = tmp / name
            from PIL import Image as _PIL
            _PIL.open(src).convert("RGB").save(up, "JPEG", quality=92)
            await (opener or page.get_by_role("button", name=RX_ADD_INGREDIENT).last).click()
            await page.wait_for_timeout(1200)
            async with page.expect_response(lambda r: "rpcids=maseQ" in r.url, timeout=90000) as info:
                async with page.expect_file_chooser(timeout=15000) as fc:
                    await page.get_by_role("button", name=RX_UPLOAD).first.click()
                await (await fc.value).set_files(str(up))
            body = await (await info.value).text()
            m = re.search(rf'\\*"({UUID})\\*",\\*"({UUID})\\*",\\*"({UUID})\\*"', body)
            ids.append(m.group(3) if m else None)
            opt = page.get_by_role("option", name=re.compile(re.escape(up.stem)))
            await opt.first.wait_for(timeout=30000)
            await opt.first.click()
            await page.wait_for_timeout(800)
            await page.get_by_role("button", name=RX_ADD_TO_PROMPT).first.click()
            await page.wait_for_timeout(1200)
        return ids

    async def _submit_images(self, click, count: int = 1, timeout_s: int = 180,
                             exclude: tuple[str, ...] = (), late=None) -> list[tuple[list[str], str | None]]:
        """Run `click` and wait for `count` images. Returns [(urls, item_id), ...].

        Two protocols: the old one answers the click with ogiZ0b holding the images; the one
        since Dec 2026 answers with Z9cAtf (a job per image: [job, project, item]) and the page
        then polls iFxMud until each job carries its lh3.googleusercontent.com URL."""
        page = self.page
        jobs: dict[str, str] = {}      # job -> item
        done: dict[str, list[str]] = {}
        old: list[tuple[list[str], str | None]] = []
        tasks: list[asyncio.Task] = []

        async def read(r: Response) -> None:
            m = re.search(r"rpcids=(\w+)", r.url)
            rpc = m.group(1) if m else ""
            if rpc not in ("ogiZ0b", "Z9cAtf", "iFxMud"):
                return
            try:
                body = await r.text()
            except Exception:
                return
            if rpc == "ogiZ0b":
                urls = _signed_urls(body, "image")
                if urls:
                    old.append((urls, _item_from_body(body, exclude=exclude)))
                return
            if rpc == "Z9cAtf":
                # every job created after the click is ours; an edit is a new version of the SAME
                # item (the job carries the edited item's id), so `exclude` does not apply here
                for j, it in _jobs_in(body):
                    jobs.setdefault(j, it)
            # each job's slice of the body runs up to the next job (or the end)
            starts = [(mm.start(), mm.group(1)) for mm in RX_JOB.finditer(body)]
            for k, (pos, j) in enumerate(starts):
                part = body[pos:starts[k + 1][0] if k + 1 < len(starts) else len(body)]
                urls = _signed_urls(part, "image")
                if urls:
                    done[j] = urls

        def on(r: Response) -> None:
            tasks.append(asyncio.ensure_future(read(r)))

        page.on("response", on)
        try:
            self.enviado = True
            await click()
            deadline = time.monotonic() + timeout_s
            while time.monotonic() < deadline:
                await page.wait_for_timeout(1000)
                if tasks:
                    await asyncio.gather(*tasks, return_exceptions=True)
                if old and len(old) >= count:
                    return old[:count]
                if jobs and len([j for j in jobs if j in done]) >= min(count, len(jobs)):
                    return [(done[j], jobs[j]) for j in jobs if j in done][:count]
        finally:
            page.remove_listener("response", on)
        if jobs:
            if late:
                late(len(jobs))  # accepted: it may still finish and use the daily allowance
            raise FlowError(f"O Flow aceitou o pedido mas a imagem não ficou pronta em {timeout_s} s "
                            "(pode ter sido recusada); confira o projeto no Flow.")
        raise FlowError("O Flow não respondeu ao pedido de imagem (nenhum Z9cAtf/ogiZ0b).")

    # ---------- actions ----------
    async def generate_image(self, prompt: str, aspect: str = "16:9", count: int = 1,
                             resolution: str = "2K", timeout_s: int = 180,
                             references: list[str] | None = None, modelo: str = "nb3") -> dict:
        if aspect not in IMAGE_ASPECTS:
            raise FlowError(f"Formato de imagem inválido: {aspect}. Opções: {', '.join(IMAGE_ASPECTS)}.")
        if modelo not in IMAGE_MODELS:
            raise FlowError(f"Modelo de imagem inválido: {modelo}. Opções: {', '.join(IMAGE_MODELS)}.")
        await self.open_project()
        cost = await self.ensure_image_mode(aspect, count, resolution, modelo)
        if cost != 0:
            raise FlowError(f"O Flow diz que esta geração custaria {cost} créditos; esperado 0 para imagem. Abortei.")
        page = self.page
        box = page.get_by_role("textbox", name=RX_PROMPT)
        await box.click()
        await box.fill("")
        ref_ids: list[str] = []
        if references:
            ref_ids = [i for i in await self._add_references(references) if i]
            await box.click()
            await page.keyboard.press("End")
        await page.keyboard.insert_text(self._prompt_line(prompt))
        got = await self._submit_images(lambda: page.locator("button[type=submit]").last.click(),
                                        count, timeout_s, exclude=tuple(ref_ids),
                                        late=lambda n: self._count_images(modelo, resolution, n))
        self._count_images(modelo, resolution, len(got))
        urls = [u for us, _ in got for u in us]
        item_id = got[0][1]
        _set_last_item(item_id)
        files = _remember(await self._download(urls, prompt, "jpg"), item_id)
        result = {"files": files, "credits_cost": 0, "item_id": item_id, "modelo": modelo}
        if self.sem_resolucao:
            result["aviso"] = f"O Flow não mostrou a opção {resolution.upper()}. Confira o tamanho do arquivo."
        return result

    async def generate_images(self, prompts: list[str], aspect: str = "16:9", resolution: str = "2K",
                              timeout_s: int = 300) -> dict:
        """Fire several image prompts back to back without waiting (Flow runs them in parallel),
        then collect every result. Returns one entry per prompt, in order."""
        if aspect not in IMAGE_ASPECTS:
            raise FlowError(f"Formato de imagem inválido: {aspect}. Opções: {', '.join(IMAGE_ASPECTS)}.")
        await self.open_project()
        cost = await self.ensure_image_mode(aspect, 1, resolution)
        if cost != 0:
            raise FlowError(f"O Flow diz que esta geração custaria {cost} créditos; esperado 0. Abortei.")
        page = self.page
        bodies: dict[int, str] = {}
        pending: list[asyncio.Task] = []
        jobs: dict[str, int] = {}       # new protocol: job id -> prompt index

        def on_response(r: Response) -> None:
            if any(f"rpcids={k}" in r.url for k in ("ogiZ0b", "Z9cAtf", "iFxMud")):
                pending.append(asyncio.ensure_future(_store(r)))

        async def _store(r: Response) -> None:
            try:
                text = await r.text()
            except Exception:
                text = ""
            if "rpcids=ogiZ0b" not in r.url:  # Z9cAtf (job created) / iFxMud (job status)
                starts = [(mm.start(), mm.group(1)) for mm in RX_JOB.finditer(text)]
                for k, (pos, j) in enumerate(starts):
                    part = text[pos:starts[k + 1][0] if k + 1 < len(starts) else len(text)]
                    if j not in jobs:
                        for i, p in enumerate(prompts):
                            if i not in jobs.values() and json.dumps(p)[1:-1][:60] in part.replace('\\"', '"'):
                                jobs[j] = i
                                break
                    if j in jobs and _signed_urls(part, "image"):
                        bodies[jobs[j]] = part
                return
            for i, p in enumerate(prompts):  # the response echoes its prompt
                if i not in bodies and json.dumps(p)[1:-1][:60] in text.replace('\\"', '"'):
                    bodies[i] = text
                    return
            bodies[min(set(range(len(prompts))) - set(bodies), default=len(bodies))] = text

        page.on("response", on_response)
        box = page.get_by_role("textbox", name=RX_PROMPT)
        for p in prompts:
            await box.click()
            await box.fill("")
            await page.keyboard.insert_text(self._prompt_line(p))
            async with page.expect_request(lambda q: "rpcids=ogiZ0b" in q.url or "rpcids=Z9cAtf" in q.url,
                                           timeout=30000):
                await page.locator("button[type=submit]").last.click()
            await page.wait_for_timeout(800)
        deadline = time.monotonic() + timeout_s
        while len(bodies) < len(prompts) and time.monotonic() < deadline:
            await page.wait_for_timeout(1000)
            if pending:
                await asyncio.gather(*pending)
        page.remove_listener("response", on_response)
        results = []
        last = None
        for i, p in enumerate(prompts):
            body = bodies.get(i, "")
            urls = _signed_urls(body, "image")
            if urls:
                item = _item_from_body(body) or next((it for _, it in _jobs_in(body)), None)
                files = _remember(await self._download(urls, p, "jpg"), item)
                results.append({"prompt": p, "files": files, "item_id": item})
                last = item or last
            else:
                results.append({"prompt": p, "error": "sem resultado (recusado ou tempo esgotado)"})
        _set_last_item(last)
        return {"results": results, "credits_cost": 0}

    async def _main_image_box(self) -> dict:
        """Bounding box of the big image shown in the item editor."""
        # The editor draws the image centred ("contain") inside a wider canvas; the image's own
        # ratio comes from the preview thumbnail on the right of the editor.
        box = await self.page.evaluate("""() => {
            const rect = e => e.getBoundingClientRect();
            const canvases = [...document.querySelectorAll('canvas')].filter(c => rect(c).height > 300);
            canvases.sort((a, b) => rect(b).width * rect(b).height - rect(a).width * rect(a).height);
            if (!canvases.length) return null;
            const c = rect(canvases[0]);
            const prev = [...document.querySelectorAll('img')].filter(i => rect(i).height >= 100 && rect(i).x > c.x + c.width - 1);
            let ratio = prev.length ? prev[0].naturalWidth / prev[0].naturalHeight : c.width / c.height;
            let w = c.width, h = c.width / ratio;
            if (h > c.height) { h = c.height; w = h * ratio; }
            return {x: c.x + (c.width - w) / 2, y: c.y + (c.height - h) / 2, w, h};
        }""")
        if not box:
            raise FlowError("Não achei a imagem no editor do Flow.")
        return box

    async def edit_image(self, marks: list[dict], instruction: str = "", item_id: str | None = None,
                         timeout_s: int = 180, references: list[str] | None = None) -> dict:
        """Comment-on-the-image editing (Flow "Editar" > "Selecionar").

        marks: [{"x": 0..1, "y": 0..1, "comment": "..."}] — x/y are fractions of the image width
        and height; Flow detects the object under each point and the comment applies to it.
        instruction: optional change for the whole image. All changes go in one generation.
        """
        if not marks and not instruction and not references:
            raise FlowError("Nada para editar: envie marcações, uma instrução ou referências.")
        page = self.page
        await self.open_item(item_id)
        await page.get_by_role("button", name=RX_EDIT_BTN).first.click()
        await page.wait_for_timeout(1500)
        if marks:
            select = page.get_by_role("button", name=RX_SELECT_TOOL).first
            if await select.get_attribute("aria-pressed") != "true":
                await select.click()
                await page.wait_for_timeout(800)
        obj_box = page.get_by_role("textbox", name=RX_OBJECT_BOX).or_(page.get_by_placeholder(RX_OBJECT_BOX))
        for i, m in enumerate(marks, 1):
            x, y = float(m["x"]), float(m["y"])
            if not (0 <= x <= 1 and 0 <= y <= 1):
                raise FlowError(f"Marcação {i}: x e y devem estar entre 0 e 1.")
            r = await self._main_image_box()
            found = False
            # If nothing is recognised right at the point, nudge the click a little around it.
            for dx, dy in ((0, 0), (0.02, 0.02), (-0.02, -0.02)):
                cx = min(max(x + dx, 0.01), 0.99)
                cy = min(max(y + dy, 0.01), 0.99)
                await page.mouse.click(r["x"] + cx * r["w"], r["y"] + cy * r["h"])
                try:
                    await obj_box.last.wait_for(timeout=8000)
                    found = True
                    break
                except Exception:
                    pass
            if not found:
                await page.screenshot(path=str(HOME / "last_edit_debug.png"))
                raise FlowError(f"Marcação {i}: o Flow não reconheceu nada nesse ponto "
                                f"(imagem em {[round(v) for v in r.values()]}).")
            await obj_box.last.click()
            await page.keyboard.insert_text(self._prompt_line(str(m["comment"])))
            await page.keyboard.press("Enter")
            await page.wait_for_timeout(1200)
        if instruction:
            main = page.get_by_role("textbox", name=RX_EDIT_PROMPT).or_(page.get_by_placeholder(RX_EDIT_PROMPT)).first
            await main.click()
            await page.keyboard.insert_text(self._prompt_line(instruction))
        if references:
            await self._add_references(references)
        apply_btn = page.get_by_role("button", name=RX_APPLY)
        target = apply_btn.first if await apply_btn.count() else page.get_by_role("button", name="Iniciar geração").first
        cost = await self._cost_shown()
        if cost > 0:
            raise FlowError(f"O Flow diz que esta edição custaria {cost} créditos; esperado 0 para imagem. Abortei.")
        source = (await self.page.evaluate("() => location.pathname")).rsplit("/", 1)[-1]
        st = _load_state()
        # never hand back an image we already had (the edited one or any earlier item): the
        # response also lists the parent, which was returned as the "new" item before
        old = set(re.findall(UUID, await self.page.evaluate("() => location.href"))) | {source, item_id}
        old |= set(st.get("files", {}).values()) | {st.get("last_item_id")}
        got = await self._submit_images(target.click, 1, timeout_s, exclude=tuple(i for i in old if i),
                                        late=lambda n: self._count_images("nb3", "2K", n))
        self._count_images("nb3", "2K")
        urls, new_id = got[0]
        if new_id:
            with _update() as state:
                state["last_item_id"] = new_id
        name = "edit_" + (instruction or " ".join(str(m["comment"]) for m in marks))
        files = _remember(await self._download(urls, name, "jpg"), new_id)
        return {"files": files, "credits_cost": 0, "item_id": new_id}

    async def open_item(self, item_id: str | None = None) -> str:
        """Open an image item's page (/edit/<itemId>); default: the last generated one."""
        item_id = item_id or _load_state().get("last_item_id")
        pid_url = await self.open_project(item_id)
        if item_id:
            await self.page.goto(f"{pid_url.split('/edit/')[0]}/edit/{item_id}", wait_until="domcontentloaded")
        else:  # nothing recorded: open the newest tile in the project
            await self.page.locator("[role=group] img").first.click()
        await self.page.wait_for_url(re.compile(r"/edit/"), timeout=30000)
        # the item page is ready when its Edit or Animate button shows (Animate is missing on some
        # items, which made edits time out at 30 s)
        ready = self.page.get_by_role("button", name=RX_EDIT_BTN).or_(self.page.get_by_text(RX_ANIMATE))
        try:
            await ready.first.wait_for(timeout=45000)
        except Exception:
            await self.page.screenshot(path=str(HOME / "last_open_item_debug.png"))
            raise FlowError(f"A página do item {item_id or '(último)'} não carregou os botões Editar/Animar "
                            f"em 45 s. Captura em {HOME / 'last_open_item_debug.png'}. Confira se o item "
                            "existe neste projeto do Flow.")
        return self.page.url

    async def _video_cost_panel(self, max_credits: int, aspect: str | None = None,
                                model: str = "omni", resolution: str = "720p") -> int:
        """Open the settings in animate view; set aspect, model and resolution exactly as asked
        (never switch model on its own). Return the cost shown. Animate always makes ONE video."""
        page = self.page
        if model not in VIDEO_MODELS:
            raise FlowError(f"Modelo de vídeo inválido: {model}. Opções: {', '.join(VIDEO_MODELS)}.")
        for attempt in range(4):
            await page.get_by_role("button", name=RX_SETTINGS_TRIGGER).click()
            await page.wait_for_timeout(1200)
            cost = await self._cost_shown()
            if cost >= 0:
                break
            await page.keyboard.press("Escape")
            await page.wait_for_timeout(1000)
        else:
            raise FlowError("O painel de definições do vídeo não abriu.")

        async def pick_radio(rx, what):
            opt = page.get_by_role("radio", name=rx)
            if not await opt.count():
                await page.keyboard.press("Escape")
                raise FlowError(f"O Flow não oferece {what} para este vídeo.")
            if await opt.first.get_attribute("aria-checked") != "true":
                await opt.first.click()
                await page.wait_for_timeout(600)
            if await opt.first.get_attribute("aria-checked") != "true":
                raise FlowError(f"Não consegui escolher {what}.")

        if aspect:  # video aspect radios read "crop_16_9 16:9" / "crop_9_16 9:16"
            await pick_radio(re.compile(rf"(^|\s){re.escape(aspect)}\s*$"), f"o formato {aspect}")
        # The model picker is a button reading e.g. "Omni 1.2 Flash arrow_drop_down"; options are menuitems.
        picker = page.locator("button,[role=button]").filter(has_text="arrow_drop_down")
        picker = picker.filter(has_text=re.compile(r"omni|veo", re.I)).first
        if not await picker.count():
            raise FlowError("Não achei o seletor de modelo do vídeo.")
        if not VIDEO_MODELS[model].search(await picker.inner_text()):
            await picker.click()
            await page.wait_for_timeout(800)
            item = page.get_by_role("menuitem", name=VIDEO_MODELS[model])
            if not await item.count():
                await page.keyboard.press("Escape")
                raise FlowError(f"O modelo {model} não aparece no seletor do Flow.")
            await item.first.click()
            await page.wait_for_timeout(1000)
            if not VIDEO_MODELS[model].search(await picker.inner_text()):
                raise FlowError(f"Não consegui trocar o modelo para {model}.")
        res = page.get_by_role("radio", name=re.compile(rf"^\s*{re.escape(resolution)}\b", re.I))
        if await res.count():
            await pick_radio(re.compile(rf"^\s*{re.escape(resolution)}\b", re.I), f"a resolução {resolution}")
        elif resolution != "720p":  # going on would generate in 720p, at three times the price asked for
            await page.keyboard.press("Escape")
            raise FlowError(f"O Flow não oferece {resolution} para este vídeo. Nada enviado.")
        cost = await self._cost_shown()
        await page.keyboard.press("Escape")
        return cost

    async def animate(self, prompt: str, item_id: str | None = None, max_credits: int = 30,
                      timeout_s: int = 420, dry_run: bool = False, aspect: str | None = None,
                      model: str = "omni", resolution: str = "720p") -> dict:
        """Turn an image item into a video (Animar). Refuses if the shown cost > max_credits.
        aspect: "16:9" or "9:16"; None keeps whatever Flow has selected."""
        if aspect and aspect not in VIDEO_ASPECTS:
            raise FlowError(f"Vídeo só aceita {', '.join(VIDEO_ASPECTS)}.")
        prompt = self._video_preflight(prompt)
        page = self.page
        await self.open_item(item_id)
        await page.get_by_text(RX_ANIMATE).first.click()
        box = page.get_by_role("textbox", name=RX_MOTION)
        await box.wait_for(timeout=15000)
        cost = await self._video_cost_panel(max_credits, aspect, model, resolution)
        if cost < 0:
            raise FlowError("Não consegui ler o custo do vídeo; abortei para não gastar créditos às cegas.")
        if cost > max_credits:
            raise FlowError(f"Este vídeo custaria {cost} créditos, acima do teto de {max_credits}. Abortei.")
        if dry_run:
            return {"dry_run": True, "credits_cost": cost, "model": model, "resolution": resolution,
                    "videos": 1, "item_url": page.url}

        return await self._submit_video(box, prompt, cost, timeout_s)

    @staticmethod
    def _prompt_line(text: str) -> str:
        # Newlines used to act like Enter, even on the path to a price preview.
        if not isinstance(text, str) or re.search(r"[\x00-\x08\x0e-\x1f\x7f-\x84\x86-\x9f]", text):
            raise FlowError("Comando com caractere de controle. Nada enviado.")
        line = " ".join(text.split())
        if not line:
            raise FlowError("Comando vazio. Nada enviado.")
        return line

    def _video_preflight(self, text: str) -> str:
        line = self._prompt_line(text)
        if self.budget is not None and not budget_info(self.budget)["remaining"]:
            raise FlowError("Teto de créditos esgotado. Nada enviado.")
        return line

    async def _prepare_paid_prompt(self, box, text: str, cost: int) -> None:
        line = self._video_preflight(text)
        if type(cost) is not int or cost <= 0:
            raise FlowError("Custo de vídeo inválido. Nada enviado.")
        if self.budget is not None:
            budget_info(self.budget, cost)
        # Locator.fill targets only the intended field. Never type control keys.
        # A failed read-back must not trigger another attempt or a paid click.
        await box.fill(line)
        try:
            await self.page.wait_for_timeout(250)
            actual = await box.evaluate(
                "el => typeof el.value === 'string' ? el.value : el.innerText")
            if not isinstance(actual, str) or actual.strip().replace("\u00a0", " ") != line:
                raise FlowError("O editor mudou ou truncou o comando. Nada enviado.")
            if not self.budget or getattr(self, "approved_once", False):
                raise FlowError("Exige orçamento e uma confirmação por envio.")
            import consent
            if self.credits is None or self.credits < cost or not self.resets_at or self.resets_at <= time.time():
                raise FlowError("Saldo ou renovação insuficiente ou desconhecido.")
            renewal=time.strftime("%Y-%m-%d %H:%M",time.localtime(self.resets_at))
            self.approved_once=True
            await consent.ask("Flow vídeo",dict(operacao=getattr(self,"request_info",{}),
                              comando=line,creditos=cost,saldo=self.credits,restara=self.credits-cost,orcamento=self.budget),cost,renewal)
            if (await box.evaluate("el=>el.value ?? el.innerText")).strip().replace("\u00a0"," ") != line:
                raise FlowError("O comando mudou durante a confirmação")
            if self.resets_at<=time.time() or self.credits<cost:
                raise FlowError("Saldo ou ciclo mudou. Reserva mantida.")
            self._reserve(cost)
        except Exception:
            await box.fill("")
            raise

    def _reserve(self, cost):
        if self.budget is not None:
            budget_info(self.budget, cost, reserve=True)

    def _queue(self, item_id, prompt, cost):
        import mapa
        self.item_enviado = item_id
        try:
            mapa.item(item_id, mapa.endereco_limpo("Flow", self.page.url))
        except Exception:
            pass  # the video was already paid for: a note must not interrupt it
        with _update() as state:
            state.setdefault("pending_videos", {})[item_id] = {
                "at": time.strftime("%Y-%m-%d %H:%M:%S"), "prompt": prompt[:80],
                "credits_cost": cost, "budget_id": (self.budget or {}).get("id"),
                "projeto": pastas.project(), "pasta": self.destination if self.defer else None}

    async def _submit_video(self, box, prompt: str, cost: int, timeout_s: int) -> dict:
        page = self.page
        seen: list[str] = []

        async def collect(r: Response) -> None:
            if "batchexecute" in r.url:
                try:
                    seen.append(await r.text())
                except Exception:
                    pass

        await self._prepare_paid_prompt(box, prompt, cost)
        rede = endpoints.Rede(page)
        page.on("response", collect)
        parou = "O Flow recusou o envio por atividade incomum ou pedidos rápidos demais. Pare os envios por pelo menos 1 hora. Confira o saldo antes de repetir."
        try:
            async with page.expect_response(lambda r: "batchexecute" in r.url and any(n in (re.search(r"rpcids=([\w,%]+)", r.url) or [""])[0] for n in VIDEO_RPCS), timeout=60000) as info:
                self.enviado = True
                await page.locator("button[type=submit]").last.click()
            body = await (await info.value).text()
        except Exception as e:
            if await self._bloqueado():
                raise FlowError(parou) from e
            raise
        nome = next((n for n in VIDEO_RPCS if f'"{n}"' in body), None)
        if not nome or "wrb.fr" not in body:
            raise FlowError(parou if await self._bloqueado() else "Resposta eb1hJf inesperada. Confira o projeto antes de repetir.")
        m = re.search(rf'"{nome}","\[null,(\d+)', body)
        credits_left = int(m.group(1)) if m else None
        # Status polls carry [jobId, projectId, itemId, ...] and a state: 2 running, 3 done. The
        # poll RPC was jwpduf until Dec 2026 and is iFxMud now (the same one images use, so only
        # read the polls of THIS job, named in the eb1hJf answer).
        rx_poll = re.compile(rf'\\*"({UUID})\\*",\\*"({UUID})\\*",\\*"({UUID})\\*",null,null,\[\[')
        mine = rx_poll.search(body)
        job = mine.group(1) if mine else None
        # The item id is in the submit answer itself: keep it, so a timeout still names the video
        # (with several chats on one account the balance and last_item_id do not identify it).
        submitted = mine.group(3) if mine else None
        if submitted:
            self._queue(submitted, prompt, cost)
        if self.defer:
            page.remove_listener("response", collect)
            if not submitted:
                raise FlowError("Envio sem item_id confirmado. Confira o projeto e a reserva. Não reenvie.")
            return {"status": "pending", "item_id": submitted, "credits_cost": cost,
                    "credits_left": credits_left, "files": [], "deferred": True}
        deadline = time.monotonic() + timeout_s
        item_id, status = None, None
        while time.monotonic() < deadline:
            await page.wait_for_timeout(5000)
            if not submitted and await self._bloqueado():
                page.remove_listener("response", collect)
                raise FlowError(parou)
            for text in reversed(seen):
                if '"jwpduf"' not in text and '"iFxMud"' not in text:
                    continue
                if job and job not in text:
                    continue
                matches = list(rx_poll.finditer(text))
                ids = next((m for m in matches if (not job or m.group(1) == job)
                            and (not submitted or m.group(3) == submitted)), None)
                if not ids:
                    continue
                end = next((m.start() for m in matches if m.start() > ids.start()), len(text))
                st = re.findall(r"null,\[(\d)\],1", text[ids.end():end])
                if ids and st:
                    item_id, status = ids.group(3), int(st[-1])
                break
            if status == 3:
                break
            if status is not None and status > 3 and status != 6:  # 6 is reported as "in the queue"
                break
        page.remove_listener("response", collect)
        if status != 3 or not item_id:
            why = f"terminou com estado {status}" if status else f"não ficou pronto em {timeout_s}s"
            got = item_id or submitted
            if got:
                # The video keeps rendering in the project: wait on its own page, in this same Edge
                # profile, instead of making anyone open Flow in another browser.
                if not submitted:
                    self._queue(got, prompt, cost)
                try:
                    files = await self.collect_video(got, wait_s=90)
                except FlowError:
                    raise FlowError(f"O vídeo {why} e ainda não apareceu no projeto (créditos debitados: "
                                    f"{cost}; item_id={got}). Não gere de novo nem abra outro navegador: "
                                    "chame flow_download_video() sem argumentos daqui a alguns minutos; "
                                    "ele baixa pelo Edge do MCP os vídeos pendentes.") from None
                return {"files": files, "credits_cost": cost, "credits_left": credits_left,
                        "item_id": got, "note": f"Passou de {timeout_s}s; baixado depois, do projeto."}
            raise FlowError(f"O vídeo {why} (créditos debitados: {cost}) e o Flow não devolveu o id. "
                            "Não gere de novo nem peça login em outro navegador: o vídeo fica no projeto "
                            "do MCP; passe o item_id (URL /edit/<id>) ao flow_download_video se o usuário tiver.")
        if not submitted:
            self._queue(item_id, prompt, cost)
        files = await self.collect_video(item_id, wait_s=60)  # ready for Google, but the page may still show no player for some seconds
        return {"files": files, "credits_cost": cost, "credits_left": credits_left, "item_id": item_id, "chamadas_do_envio": rede.novas()}

    async def _pick_seconds(self, seconds: int) -> None:
        """Length of the clip in the open settings panel, read back. The price follows it."""
        page = self.page
        rng = page.locator("input[type=range]:visible, [role=slider]:visible")
        exata = page.get_by_role("radio", name=re.compile(rf"^\s*{seconds}\s*s(eg\w*)?\s*$", re.I))
        if not await rng.count() and not await exata.count():
            abre = page.locator("button:visible").filter(has_text=re.compile(r"^\s*\d+\s*s\s*$"))
            if await abre.count():
                await abre.last.click()
                await page.wait_for_timeout(700)
        if await exata.count():
            await exata.first.click()
            await page.wait_for_timeout(500)
            if await exata.first.get_attribute("aria-checked") == "true":
                return
        elif await rng.count():
            async def agora():
                return round(float(await rng.last.evaluate("e => e.value ?? e.getAttribute('aria-valuenow')")))
            minimo = float(await rng.last.evaluate("e => e.min || e.getAttribute('aria-valuemin') || 0"))
            if minimo not in (0, 3):
                raise FlowError(f"Não consegui escolher {seconds} s no Flow: a barra de duração começa em {minimo:g}, e não sei ler isso. Nada enviado.")
            alvo = seconds if minimo == 3 else seconds - 3  # a bar that starts at 0 counts positions: 0 is 3 s
            for _ in range(15):
                n = await agora()
                if n == alvo:
                    escrito = page.locator(".duration-slider-value:visible")
                    lido = re.search(r"\d+", await escrito.last.inner_text()) if await escrito.count() else None
                    if lido and int(lido[0]) != seconds:
                        raise FlowError(f"Não consegui escolher {seconds} s no Flow: a tela mostra {lido[0]} s. Nada enviado.")
                    return
                await rng.last.focus()
                await page.keyboard.press("ArrowRight" if n < alvo else "ArrowLeft")
                await page.wait_for_timeout(250)
        raise FlowError(f"Não consegui escolher {seconds} s no Flow. Nada enviado.")

    async def _video_settings(self, submode: str, aspect: str, model: str, resolution: str, seconds: int | None = None) -> None:
        """Prompt-bar settings for video: Vídeo + submode (frames|ingredientes), aspect, resolution, x1, model."""
        page = self.page

        async def radio(rx, what):
            opt = page.get_by_role("radio", name=rx)
            if not await opt.count():
                raise FlowError(f"O Flow não mostrou a opção {what}.")
            if await opt.first.get_attribute("aria-checked") != "true":
                await opt.first.click()
                await page.wait_for_timeout(700)
            if await opt.first.get_attribute("aria-checked") != "true":
                raise FlowError(f"Não consegui escolher {what}.")

        await page.get_by_role("button", name=RX_SETTINGS_TRIGGER).click()
        await page.wait_for_timeout(1200)
        await radio(re.compile(r"v[ií]deo\s*$", re.I), "Vídeo")
        await radio(re.compile(rf"{submode}\s*$", re.I), submode)
        await radio(re.compile(rf"(^|\s){re.escape(aspect)}\s*$"), f"o formato {aspect}")
        await radio(re.compile(rf"^\s*{re.escape(resolution)}(\s|$)", re.I), f"a resolução {resolution}")
        await radio(re.compile(r"^\s*x1\s*$", re.I), "x1 (um vídeo)")
        picker = page.locator("button,[role=button]").filter(has_text="arrow_drop_down")
        picker = picker.filter(has_text=re.compile(r"omni|veo", re.I)).first
        if not VIDEO_MODELS[model].search(await picker.inner_text()):
            await picker.click()
            await page.wait_for_timeout(800)
            await page.get_by_role("menuitem", name=VIDEO_MODELS[model]).first.click()
            await page.wait_for_timeout(1000)
        if not VIDEO_MODELS[model].search(await picker.inner_text()):
            raise FlowError(f"Não consegui escolher o modelo {model}.")
        if seconds:
            await self._pick_seconds(seconds)
        await page.keyboard.press("Escape")
        await page.wait_for_timeout(800)

    async def ler_precos(self, aspect: str = "9:16", segundos: tuple = (3, 5, 8)) -> dict:
        """What the settings panel charges for each resolution and length. Only moves the panel: nothing is written, attached or sent."""
        page, out = self.page, []
        await self.open_project()
        for resolucao in ("360p", "720p"):
            for s in segundos:
                linha = {"resolucao": resolucao, "segundos": s}
                try:
                    await self._video_settings("ingredientes", aspect, "omni", resolucao, s)
                    await page.get_by_role("button", name=RX_SETTINGS_TRIGGER).click()
                    await page.wait_for_timeout(1500)
                    linha["creditos"] = await self._cost_shown()
                    linha.update(await page.evaluate("""() => {
                        const v = e => e.offsetParent || e.getClientRects().length;
                        const barras = [...document.querySelectorAll('input[type=range],[role=slider]')].filter(v).map(e => ({
                            nome: (e.getAttribute('aria-label') || '').slice(0, 40), valor: e.value ?? e.getAttribute('aria-valuenow'), texto: e.getAttribute('aria-valuetext'),
                            min: e.min || e.getAttribute('aria-valuemin'), max: e.max || e.getAttribute('aria-valuemax'), passo: e.step || null}));
                        const marcadas = [...document.querySelectorAll('[role=radio][aria-checked=true]')].filter(v).map(e => e.innerText.replace(/\\s+/g, ' ').trim().slice(0, 40));
                        const linhas = document.body.innerText.split('\\n').map(x => x.trim());
                        return {barras, marcadas, frases: [...new Set(linhas.filter(x => /cr[ée]dito|credit|^\\d+\\s*s(eg\\w*)?$/i.test(x)))].slice(0, 12).map(x => x.slice(0, 120))} }"""))
                    await page.keyboard.press("Escape")
                except FlowError as e:
                    linha["erro"] = str(e)
                    await page.keyboard.press("Escape")
                out.append(linha)
        return {"envios": 0, "precos": out}

    async def _check_cost_x1(self, max_credits: int, esperado: int | None = None) -> int:
        page = self.page
        await page.get_by_role("button", name=RX_SETTINGS_TRIGGER).click()
        await page.wait_for_timeout(1200)
        cost = await self._cost_shown()
        x1 = await page.get_by_role("radio", name=re.compile(r"^\s*x1\s*$", re.I)).first.get_attribute("aria-checked")
        await page.keyboard.press("Escape")
        if x1 != "true":
            raise FlowError("A quantidade não está em x1; abortei para não gerar vídeos a mais.")
        if cost < 0:
            raise FlowError("Não consegui ler o custo do vídeo; abortei para não gastar créditos às cegas.")
        if esperado and cost != esperado:  # a price of another length means the length on the screen is not the one asked for
            raise FlowError(f"Este vídeo custaria {cost} créditos na tela, e pela tabela do Google seriam {esperado}. A duração escolhida pode não ser a pedida. Abortei.")
        if cost > max_credits:
            raise FlowError(f"Este vídeo custaria {cost} créditos, acima do teto de {max_credits}. Abortei.")
        return cost

    async def _bloqueado(self) -> bool:
        """The site's own notice that it stopped this account for a while."""
        try:
            return bool(RX_BLOQUEIO.search(await self.page.evaluate("() => [...document.querySelectorAll('[role=alert],[role=status],[role=dialog],[aria-live],snack-bar-container,.mat-mdc-snack-bar-container')].map(e => e.innerText).join(' ')")))
        except Exception:
            return False

    async def _add_voice(self, voice: str) -> None:
        page = self.page
        await page.get_by_role("button", name=RX_ADD_INGREDIENT).last.click()
        await page.wait_for_timeout(1500)
        await page.get_by_text(re.compile(r"^\s*(vozes|voices)\s*$", re.I)).last.click()
        await page.wait_for_timeout(1800)
        opt = page.get_by_role("option").filter(has_text=re.compile(rf"{re.escape(voice.strip().capitalize())}(?![a-z])"))
        if not await opt.count():
            names = await page.evaluate(r"""() => [...document.querySelectorAll('[role=option]')].filter(e=>e.offsetParent)
                .map(e=>e.innerText.replace('voice_selection','').trim().split('\n')[0])""")
            await page.keyboard.press("Escape")
            raise FlowError(f"Voz {voice!r} não encontrada. Vozes: {', '.join(n for n in names if n)}")
        await opt.first.click()
        await page.wait_for_timeout(700)
        await page.get_by_role("button", name=RX_ADD_TO_PROMPT).first.click()
        await page.wait_for_timeout(1200)

    async def ingredients_video(self, prompt: str, references: list[str] | None = None, voice: str | None = None,
                                aspect: str = "9:16", model: str = "omni", resolution: str = "720p",
                                max_credits: int = 30, dry_run: bool = False, timeout_s: int = 420, seconds: int | None = None) -> dict:
        """Video from INGREDIENTS (Flow "Ingredientes"): reference images (product, person, style)
        plus optionally one of Flow's voices for narration/dialogue. Always 1 video (x1)."""
        if aspect not in VIDEO_ASPECTS:
            raise FlowError(f"Vídeo só aceita {', '.join(VIDEO_ASPECTS)}.")
        if model not in VIDEO_MODELS:
            raise FlowError(f"Modelo de vídeo inválido: {model}. Opções: {', '.join(VIDEO_MODELS)}.")
        if not references and not voice:
            raise FlowError("Ingredientes precisa de pelo menos uma imagem de referência ou uma voz.")
        prompt = self._video_preflight(prompt)
        page = self.page
        await self.open_project()
        await self._video_settings("ingredientes", aspect, model, resolution, _segundos(seconds, model))
        if references and not dry_run:
            await self._add_references(references)
        if voice and not dry_run:
            await self._add_voice(voice)
        box = page.get_by_role("textbox", name=RX_PROMPT)
        cost = await self._check_cost_x1(max_credits, seconds and OMNI_CREDITOS[resolution] * seconds)
        if dry_run:
            return {"dry_run": True, "credits_cost": cost, "model": model, "resolution": resolution, "videos": 1,
                    "references": [Path(f).name for f in references or []], "voice": voice}
        try:
            r = await self._submit_video(box, prompt, cost, timeout_s)
        except Exception as e:
            if self.defer and isinstance(e, FlowError):
                raise
            if self.defer:
                raise FlowError("Envio sem confirmação. Confira o projeto e o orçamento. Não reenvie.") from e
            if "eb1hJf" not in str(e) and "Timeout" not in e.__class__.__name__ and "Timeout" not in str(e):
                raise
            r = await self._find_video_by_prompt(prompt, cost, timeout_s)
        if voice:
            r["voice"] = voice
        return r

    async def frames_video(self, prompt: str, start_file: str, end_file: str | None = None,
                           aspect: str = "9:16", model: str = "omni", resolution: str = "720p",
                           max_credits: int = 30, dry_run: bool = False, timeout_s: int = 420, seconds: int | None = None) -> dict:
        """Video from a START frame to an END frame (Flow "Frames"): the model only invents the
        motion between two fixed images, so the product looks the same at both ends.
        Always 1 video (forces x1)."""
        if aspect not in VIDEO_ASPECTS:
            raise FlowError(f"Vídeo só aceita {', '.join(VIDEO_ASPECTS)}.")
        if model not in VIDEO_MODELS:
            raise FlowError(f"Modelo de vídeo inválido: {model}. Opções: {', '.join(VIDEO_MODELS)}.")
        prompt = self._video_preflight(prompt)
        page = self.page
        await self.open_project()

        await self._video_settings("frames", aspect, model, resolution, _segundos(seconds, model))

        slots = [("inicial|start", start_file)] + ([("final|end", end_file)] if end_file else [])
        for rx, f in ([] if dry_run else slots):
            btn = page.get_by_role("button", name=re.compile(rf"^\s*({rx})\s*$", re.I)).first
            await self._add_references([f], opener=btn)

        box = page.get_by_role("textbox", name=RX_PROMPT)
        cost = await self._check_cost_x1(max_credits, seconds and OMNI_CREDITOS[resolution] * seconds)
        if dry_run:
            return {"dry_run": True, "credits_cost": cost, "model": model, "resolution": resolution,
                    "videos": 1, "frames": [Path(f).name for _, f in slots]}
        try:
            return await self._submit_video(box, prompt, cost, timeout_s)
        except Exception as e:
            if self.defer and isinstance(e, FlowError):
                raise
            if self.defer:
                raise FlowError("Envio sem confirmação. Confira o projeto e o orçamento. Não reenvie.") from e
            if "eb1hJf" not in str(e) and "Timeout" not in e.__class__.__name__ and "Timeout" not in str(e):
                raise
        # Frames sometimes answers with another RPC: find the new item by its prompt and wait for it.
        return await self._find_video_by_prompt(prompt, cost, timeout_s)

    async def _find_video_by_prompt(self, prompt: str, cost: int, timeout_s: int) -> dict:
        page = self.page
        project = (await self.open_project()).split("/project/")[-1].split("/")[0]
        key = prompt[len(prompt) // 2: len(prompt) // 2 + 60]  # middle: past the shared lock sentence
        deadline = time.monotonic() + timeout_s
        tried: set[str] = set()
        while time.monotonic() < deadline:
            bodies: list[str] = []

            async def grab(r: Response) -> None:
                if "batchexecute" in r.url:
                    try:
                        bodies.append(await r.text())
                    except Exception:
                        pass

            page.on("response", grab)
            await page.reload(wait_until="domcontentloaded")
            await page.wait_for_timeout(9000)
            page.remove_listener("response", grab)
            cands: list[str] = []
            for b in bodies:
                i = b.find(key)
                if i >= 0:
                    ids = [u for u in re.findall(UUID, b[max(0, i - 4000):i]) if u != project]
                    cands += list(reversed(ids))[:3]
            for cid in dict.fromkeys(cands):
                tried.add(cid)
                try:
                    files = await self.download_video(cid, prompt)
                except FlowError:
                    continue
                _remember(files, cid)
                _set_last_item(cid)
                return {"files": files, "credits_cost": cost, "item_id": cid}
            await page.wait_for_timeout(15000)
        if tried:  # found by its prompt but still rendering: flow_download_video() picks them up later
            for cid in tried:
                self._queue(cid, prompt, cost)
        raise FlowError(f"O vídeo foi pedido (créditos: {cost}) mas não ficou pronto em {timeout_s}s. "
                        "Não gere de novo nem abra outro navegador: chame flow_download_video() sem "
                        "argumentos daqui a alguns minutos; ele baixa pelo Edge do MCP os pendentes.")

    async def extend_video(self, prompt: str, item_id: str, seconds: int = 4, max_credits: int = 30,
                           dry_run: bool = False, timeout_s: int = 420) -> dict:
        """Prolongar: continue a video from its last frame by 3-10 s (Omni: 3 credits per second).
        The result is the original plus the new seconds as one continuous clip."""
        if not 3 <= int(seconds) <= 10:
            raise FlowError("Prolongar aceita de 3 a 10 segundos.")
        seconds = int(seconds)
        prompt = self._video_preflight(prompt)
        page = self.page
        await self._open_video_item(item_id)
        await page.get_by_role("button", name=RX_ADD_CLIP).first.click()
        await page.wait_for_timeout(1200)
        await page.get_by_role("menuitem", name=RX_EXTEND).first.click()
        box = page.get_by_role("textbox", name=RX_NEXT)
        await box.wait_for(timeout=15000)
        await page.locator("button").filter(has_text=re.compile(r"^\s*\d+\s*s\s*$")).last.click()
        rng = page.locator("input[type=range]").last
        await rng.wait_for(timeout=10000)
        for _ in range(12):
            now = int(await rng.input_value())
            if now == seconds:
                break
            await rng.focus()
            await page.keyboard.press("ArrowRight" if now < seconds else "ArrowLeft")
            await page.wait_for_timeout(250)
        await page.wait_for_timeout(600)
        if int(await rng.input_value()) != seconds:
            raise FlowError(f"Não consegui escolher {seconds} s no Prolongar.")
        cost = await self._cost_shown()
        await page.keyboard.press("Escape")
        await page.wait_for_timeout(500)
        if cost < 0:
            raise FlowError("Não consegui ler o custo; abortei para não gastar créditos às cegas.")
        if cost > max_credits:
            raise FlowError(f"Prolongar {seconds} s custaria {cost} créditos, acima do teto de {max_credits}. Abortei.")
        if dry_run:
            return {"dry_run": True, "credits_cost": cost, "seconds": seconds, "item_id": item_id}
        r = await self._submit_new_version(item_id, box, prompt, cost, timeout_s, "O Prolongar")
        r["seconds_added"] = seconds
        return r

    async def _video_now(self) -> tuple[str, float]:
        got = await self.page.evaluate("""() => { const v = document.querySelector('video');
            return v ? [v.currentSrc || v.src || '', v.duration || 0] : ['', 0] }""")
        return got[0], got[1]

    async def _submit_new_version(self, item_id: str, box, prompt: str, cost: int, timeout_s: int,
                                  what: str) -> dict:
        """Submit from a video item's own prompt bar (Prolongar / edit). Flow stores the result as
        a NEW VERSION of the same item (a step in its history), not as a new item."""
        page = self.page
        steps = page.locator("flow-editor-history-step-video")
        before = await steps.count()
        old_src, _ = await self._video_now()
        await self._prepare_paid_prompt(box, prompt, cost)
        self.enviado = True
        await page.locator("button[type=submit]").last.click()
        await page.wait_for_timeout(5000)
        deadline = time.monotonic() + timeout_s
        src, dur = "", 0.0
        while time.monotonic() < deadline:
            await page.wait_for_timeout(10000)
            await self._open_video_item(item_id)
            if await steps.count() <= before:
                continue
            await steps.last.click()
            await page.wait_for_timeout(4000)
            src, dur = await self._video_now()
            if "flow-content.google/video/" in src and src.split("?")[0] != old_src.split("?")[0] and dur > 0:
                break
            src = ""
        if not src:
            raise FlowError(f"{what} não ficou pronto em {timeout_s}s (créditos: {cost}). Veja o histórico do vídeo no Flow.")
        files = _remember(await self._download([src], prompt, "mp4"), item_id)
        _set_last_item(item_id)
        media = re.search(UUID, src.split("/video/")[-1])
        return {"files": files, "credits_cost": cost, "duration_s": round(dur, 1), "item_id": item_id,
                "media_id": media.group(0) if media else None,
                "note": "o resultado é uma versão nova do mesmo item (histórico do vídeo)"}

    async def edit_video(self, instruction: str, item_id: str, max_credits: int = 30,
                         dry_run: bool = False, timeout_s: int = 420) -> dict:
        """Edit a whole video by text (the video item's "Descreva como editar este vídeo", Omni):
        change lighting, time of day, background, add or remove an element. 24 credits."""
        instruction = self._video_preflight(instruction)
        page = self.page
        await self._open_video_item(item_id)
        box = page.get_by_role("textbox", name=RX_EDIT_VIDEO)
        await box.wait_for(timeout=15000)
        await page.locator("button[type=submit]").last.hover()
        await page.wait_for_timeout(1500)
        cost = await self._cost_shown()
        if cost < 0:
            raise FlowError("Não consegui ler o custo; abortei para não gastar créditos às cegas.")
        if cost > max_credits:
            raise FlowError(f"Editar este vídeo custaria {cost} créditos, acima do teto de {max_credits}. Abortei.")
        if dry_run:
            return {"dry_run": True, "credits_cost": cost, "item_id": item_id}
        return await self._submit_new_version(item_id, box, instruction, cost, timeout_s, "A edição do vídeo")

    async def _open_video_item(self, item_id: str) -> None:
        page = self.page
        base = (await self.open_project(item_id)).split("/edit/")[0]
        await page.goto(f"{base}/edit/{item_id}", wait_until="domcontentloaded")
        try:
            await page.locator("video").first.wait_for(timeout=30000)
        except Exception:
            raise FlowError("Esse item não abriu como vídeo no Flow.")
        await page.wait_for_timeout(2500)

    async def _seek(self, t: float) -> float:
        """Move Flow's playhead by clicking its timeline ruler (labels 00, 01, 02... one per
        second). Returns where the player actually is."""
        page = self.page
        ruler = await page.evaluate("""() => [...document.querySelectorAll('*')]
            .filter(e => e.children.length == 0 && /^\\d\\d$/.test(e.textContent.trim()))
            .map(e => { const r = e.getBoundingClientRect(); return [parseInt(e.textContent), r.x, r.y, r.width] })
            .filter(a => a[2] > window.innerHeight * 0.45)""")
        if len(ruler) < 2:
            raise FlowError("Não achei a régua de tempo do vídeo.")
        (s0, x0, y0, w0), (s1, x1, _, _) = ruler[0], ruler[1]
        px = (x1 - x0) / (s1 - s0)
        zero = x0 + w0 + 2 - px * s0
        target = t
        for _ in range(3):  # one or two corrections land within ~0.1 s
            await page.mouse.click(zero + px * target, y0 + 4)
            await page.wait_for_timeout(900)
            now = await page.evaluate("() => document.querySelector('video').currentTime")
            if abs(now - t) <= 0.08:
                break
            target += t - now
        return round(now, 2)

    # ------------------------------------------------------------ fix one stretch of a video
    async def _ruler(self) -> tuple[float, float, float]:
        """(x of second 0, pixels per second, y) of the timeline ruler."""
        ruler = await self.page.evaluate("""() => [...document.querySelectorAll('*')]
            .filter(e => e.children.length == 0 && /^\\d\\d$/.test(e.textContent.trim()))
            .map(e => { const r = e.getBoundingClientRect(); return [parseInt(e.textContent), r.x, r.y, r.width] })
            .filter(a => a[2] > window.innerHeight * 0.45)""")
        if len(ruler) < 2:
            raise FlowError("Não achei a régua de tempo do vídeo.")
        (s0, x0, y0, w0), (s1, x1, _, _) = ruler[0], ruler[1]
        px = (x1 - x0) / (s1 - s0)
        return x0 + w0 + 2 - px * s0, px, y0

    async def _scene_time(self) -> float:
        """Playhead of the scene editor, from its 'MM:SS:FF' label (no <video> element there)."""
        labels = await self.page.evaluate("""() => [...document.querySelectorAll('*')]
            .filter(e => e.children.length == 0 && /^\\d\\d:\\d\\d:\\d\\d$/.test(e.textContent.trim()))
            .map(e => e.textContent.trim())""")
        if not labels:
            return -1.0
        mm, ss, ff = (int(x) for x in labels[0].split(":"))
        return mm * 60 + ss + ff / 24

    async def _split_at(self, t: float) -> None:
        page = self.page
        now, target = -1.0, t
        for _ in range(8):
            try:
                zero, px, y = await self._ruler()
            except FlowError:
                await page.wait_for_timeout(1500)
                continue
            await page.mouse.click(zero + px * target, y + 4)
            await page.wait_for_timeout(1000)
            now = await self._scene_time()
            if abs(now - t) <= 0.12:
                break
            if now >= 0:
                target += t - now
        if abs(now - t) > 0.12:
            raise FlowError(f"Não consegui pôr a agulha do Flow em {t:.1f}s (ficou em {now:.2f}s).")
        edge = page.get_by_role("button", name=re.compile(r"extremidade do clipe|edge of the clip", re.I))
        if await edge.count():
            return  # there is already a cut exactly here
        split = page.get_by_role("button", name=re.compile(r"dividir clipe|split clip", re.I))
        try:
            await split.wait_for(timeout=45000)  # "wait for the current split" label first
        except Exception:
            await page.screenshot(path=str(HOME / "last_split_debug.png"))
            labels = await page.evaluate("() => [...document.querySelectorAll('button')].map(b => b.getAttribute('aria-label') || '').filter(l => /divid|split|cursor|aguarde|wait/i.test(l))")
            raise FlowError(f"O botão de dividir não ficou disponível em {t:.1f}s ({'; '.join(labels)}).")
        await split.click()
        for _ in range(60):
            await page.wait_for_timeout(2000)
            if await page.get_by_text(re.compile(r"a prolongar|extending", re.I)).count():
                raise FlowError("Ao dividir, o Flow começou a refazer um prolongamento (gasta créditos). "
                                "Parei aqui; confira a cena no Flow.")
            if not await page.get_by_text(re.compile(r"a dividir o clipe|splitting", re.I)).count():
                break
        else:
            raise FlowError("O Flow não terminou de dividir o clipe.")
        await page.wait_for_url(re.compile(r"/scene/"), timeout=30000)
        # the editor keeps saving the new scene for a few seconds; reloading now duplicates clips
        await page.wait_for_timeout(12000)

    async def fix_segment(self, item_id: str, start: float, end: float, instruction: str,
                          original_file: str | None = None, max_credits: int = 30,
                          dry_run: bool = False, timeout_s: int = 480) -> dict:
        """Fix only seconds start..end of a finished video: split the clip there (free), edit just
        that piece by text (3 credits per second instead of 24 for the whole video) and splice it
        back between the untouched parts."""
        if end - start < 1:
            raise FlowError("O trecho precisa ter pelo menos 1 s.")
        if end - start > 15:
            raise FlowError("O Flow só edita trechos de até 15 s.")
        instruction = self._video_preflight(instruction)
        page = self.page
        await self._open_video_item(item_id)
        # Splitting a video that has a Prolongar attached makes Flow redo the extension on its
        # own ("A prolongar…") and charge 3 credits/s for it: measured 48 credits lost in tests.
        if await page.get_by_role("button", name=re.compile(r"refazer prolongamento|redo extension", re.I)).count():
            raise FlowError("Esse vídeo tem um Prolongar ligado: dividir faz o Flow refazer o prolongamento e "
                            "cobrar por ele. Conserte só vídeos sem Prolongar, ou corte o trecho no "
                            "video_compose (grátis).")
        duration = await page.evaluate("() => document.querySelector('video').duration")
        end = min(end, duration)
        if start > 0.3:
            await self._split_at(start)
        if end < duration - 0.3:
            await self._split_at(end)
        scene = re.search(r"/scene/([0-9a-f-]{36})", page.url)
        zero, px, y = await self._ruler()
        await page.mouse.click(zero + px * (start + end) / 2, y + 75)
        await page.wait_for_timeout(1500)
        box = page.get_by_role("textbox", name=RX_EDIT_VIDEO)
        await box.wait_for(timeout=15000)
        await page.locator("button[type=submit]").last.hover()
        await page.wait_for_timeout(1500)
        cost = await self._cost_shown()
        if cost < 0:
            raise FlowError("Não consegui ler o custo; abortei para não gastar créditos às cegas.")
        if cost > max_credits:
            raise FlowError(f"Consertar esse trecho custaria {cost} créditos, acima do teto de {max_credits}.")
        out = {"credits_cost": cost, "segment": [round(start, 2), round(end, 2)],
               "scene_id": scene.group(1) if scene else None, "item_id": item_id}
        if dry_run:
            return {"dry_run": True, **out}
        await self._prepare_paid_prompt(box, instruction, cost)
        self.enviado = True
        await page.locator("button[type=submit]").last.click()
        await page.wait_for_timeout(8000)
        deadline = time.monotonic() + timeout_s
        busy = re.compile(r"a gerar|a editar|generating|editing|\b\d{1,2}\s*%", re.I)
        while time.monotonic() < deadline:
            await page.wait_for_timeout(8000)
            txt = await page.evaluate("() => document.body.innerText")
            if not busy.search(txt):
                break
        else:
            raise FlowError(f"O conserto não ficou pronto em {timeout_s}s; confira a cena no Flow.")
        await page.wait_for_timeout(3000)
        zero, px, y = await self._ruler()
        await page.mouse.click(zero + px * (start + end) / 2, y + 75, button="right")
        await page.wait_for_timeout(1000)
        fixed = pastas.livre(pastas.out_dir("video") / f"{time.strftime('%Y%m%d-%H%M%S')}_trecho_consertado.mp4")
        async with page.expect_download(timeout=120000) as info:
            await page.get_by_role("menuitem", name=re.compile(r"transferir|download", re.I)).first.click()
        await (await info.value).save_as(fixed)
        original = original_file or (await self.download_video(item_id, "original"))[0]
        files = [_splice3(original, start, end, str(fixed)), str(fixed)]
        _remember(files, item_id)
        return {**out, "files": files,
                "note": "files[0] = vídeo inteiro com o trecho trocado; files[1] = só o trecho novo"}

    async def save_frame(self, video_item_id: str, t: float) -> dict:
        """Save the frame at second t of a Flow video as a new image item ("Guardar frame")."""
        page = self.page
        await self._open_video_item(video_item_id)
        at = await self._seek(t)
        async with page.expect_response(lambda r: "rpcids=jeNy9c" in r.url, timeout=30000) as info:
            await page.get_by_role("button", name=RX_SAVE_FRAME).click()
        body = await (await info.value).text()
        m = re.search(rf'\\*"({UUID})\\*",\\*"({UUID})\\*",\\*"({UUID})\\*"', body)
        if not m:
            raise FlowError("O Flow não confirmou o quadro salvo.")
        return {"item_id": m.group(3), "at": at}

    async def apply_video_notes(self, video_item_id: str, motion_prompt: str, marks: list[dict],
                                instruction: str = "", max_credits: int = 30, dry_run: bool = False,
                                aspect: str | None = None) -> dict:
        """Apply review notes to a video: save the frame at the first note's second, edit that
        frame with the notes (free), animate from it (max_credits) and splice: original up to
        that second + the new clip."""
        times = [float(m["t"]) for m in marks if m.get("t") is not None]
        t = min(times) if times else 0.0
        frame = await self.save_frame(video_item_id, t)
        here = [m for m in marks if m.get("t") is None or abs(float(m["t"]) - t) < 0.75]
        later = [m for m in marks if m not in here]
        extra = " ".join(f"Around second {float(m['t']):.0f}: {m['comment']}." for m in later)
        edited = await self.edit_image(here, instruction, item_id=frame["item_id"]) if (here or instruction) \
            else {"item_id": frame["item_id"], "files": []}
        prompt = f"{motion_prompt} {extra}".strip()
        clip = await self.animate(prompt, item_id=edited["item_id"], max_credits=max_credits,
                                  dry_run=dry_run, aspect=aspect)
        out = {"frame_at": frame["at"], "edited_frame": edited.get("files", []),
               "motion_prompt": prompt, "credits_cost": clip.get("credits_cost")}
        if dry_run:
            return {**out, "dry_run": True}
        original = await self.download_video(video_item_id, "original")
        spliced = _splice(original[0], frame["at"], clip["files"][0])
        return {**out, "files": [spliced] + clip["files"], "item_id": clip.get("item_id"),
                "credits_left": clip.get("credits_left")}

    async def collect_video(self, item_id: str, wait_s: int = 5, budget_id: str = "") -> list[str]:
        info = _load_state().get("pending_videos", {}).get(item_id) or {}
        if budget_id and info.get("budget_id") != budget_id:
            raise FlowError("Este item não está pendente neste orçamento.")
        with pastas.downloading(info.get("projeto")):
            files = await self.download_video(item_id, info.get("prompt") or "flow_video", wait_s=wait_s)
        if not files or any(not Path(f).is_file() or not Path(f).stat().st_size for f in files):
            raise FlowError("Download vazio ou incompleto. Tente baixar novamente sem regenerar.")
        saved = list(files)
        if info.get("pasta"):
            dest = Path(info["pasta"])
            dest.mkdir(parents=True, exist_ok=True)
            for i, f in enumerate(files):
                dst = dest / Path(f).name
                if dst.resolve() != Path(f).resolve():
                    with open(f, "rb") as src, dst.open("xb") as target:
                        shutil.copyfileobj(src, target)
                    saved[i] = str(dst)
        with _update() as state:
            for f in files + saved:
                state.setdefault("files", {})[f] = item_id
            state.get("pending_videos", {}).pop(item_id, None)
        return saved

    async def download_pending(self, budget_id: str = "") -> dict:
        """Only collect this campaign when a budget_id is supplied."""
        pending = _load_state().get("pending_videos", {})
        files, still, items = [], [], []
        for item_id, info in sorted(pending.items(), key=lambda kv: kv[1].get("at", ""), reverse=True):
            if budget_id and info.get("budget_id") != budget_id:
                continue
            try:
                got = await self.collect_video(item_id, wait_s=5, budget_id=budget_id)
            except (FlowError, OSError, TimeoutError):
                still.append(item_id)
                continue
            items.append({"item_id": item_id, "files": got})
            files += got
        return {"files": files, "items": items, "still_pending": still}

    async def download_video(self, item_id: str, name: str = "flow_video", wait_s: int = 30) -> list[str]:
        """Download a finished video item from its player (original 720p file; costs nothing).
        wait_s: how long to wait for the player (a video still rendering shows up when done)."""
        page = self.page
        base = (await self.open_project(item_id)).split("/edit/")[0]
        await page.goto(f"{base}/edit/{item_id}", wait_until="domcontentloaded")
        src = None
        for i in range(wait_s):
            if i and i % 15 == 0:  # the item page does not always refresh itself when rendering ends
                await page.reload(wait_until="domcontentloaded")
            src = await page.evaluate(
                "() => { const v = document.querySelector('video'); return v ? (v.currentSrc || v.src) : null }")
            if src and "flow-content.google/video/" in src:
                break
            await page.wait_for_timeout(1000)
        if not src or "flow-content.google/video/" not in src:
            raise FlowError(f"Não achei o player do vídeo na página do item. item_id={item_id}")
        # An item edited or extended in Flow keeps its versions in a history: take the newest.
        steps = page.locator("flow-editor-history-step-video")
        if await steps.count() > 1:
            await steps.last.click()
            for _ in range(20):
                await page.wait_for_timeout(1000)
                new, dur = await self._video_now()
                if "flow-content.google/video/" in new and dur > 0:
                    src = new
                    break
        return await self._download([src], name, "mp4")

    async def upscale_video(self, item_id: str, resolution: str = "1080p", timeout_s: int = 300, dry_run: bool = False) -> dict:
        """Upscale a finished 360p video in Flow and save it. Google's help says 0 credits up to 10 s, so a longer clip, a price on
        the screen or an offer to subscribe stops before the click. dry_run opens the menu, reads it and leaves."""
        alvo = {"720p": 720, "1080p": 1080}.get(resolution)
        if not alvo or not re.fullmatch(UUID, item_id or ""):
            raise FlowError("Informe o item_id do vídeo e resolução 720p ou 1080p. Nada enviado.")
        page, t0 = self.page, time.monotonic()
        await self._open_video_item(item_id)
        src, dur = await self._video_now()
        lado = await page.evaluate("() => { const v = document.querySelector('video'); return Math.min(v.videoWidth, v.videoHeight) }")
        if not dur or not lado:
            raise FlowError("Não consegui ler a duração e o tamanho do vídeo. Nada enviado.")
        if dur > 10.5:
            raise FlowError(f"O vídeo tem {dur:.0f} s. A ampliação só é gratuita até 10 s, então parei. Nada enviado.")
        if lado > 480:
            raise FlowError(f"O vídeo já tem {lado}p. O Flow só amplia vídeo gerado em 360p. Nada enviado.")

        async def opcao():
            rx = re.compile(rf"\b{resolution}\b", re.I)
            for papel in ("menuitem", "menuitemradio", "option", "radio", "button"):
                x = page.get_by_role(papel, name=rx)
                for i in range(await x.count()):
                    if await x.nth(i).is_visible():
                        return x.nth(i)
            return None
        for porta in (RX_DOWNLOAD, RX_UPSCALE):  # the choice sits in the download menu or in a menu entry of its own
            if await opcao():
                break
            b = page.get_by_role("button", name=porta).or_(page.get_by_role("menuitem", name=porta))
            if await b.count():
                await b.last.click()
                await page.wait_for_timeout(1200)
        vistos = [" ".join(t.split())[:80] for t in await page.locator("[role=menu]:visible, [role=dialog]:visible, [role=listbox]:visible").all_inner_texts()]
        escolha = await opcao()
        pedida = resolution
        if escolha is None and resolution == "1080p":  # some menus only go up to 720p
            resolution, alvo = "720p", 720
            escolha = await opcao()
        if escolha is None:
            raise FlowError(f"O Flow não mostrou a ampliação para {pedida}. Na tela: {' | '.join(vistos) or 'nenhum menu'}. Nada enviado.")

        async def gratis(texto):
            pago = [int(n) for n in RX_CREDITS.findall(texto) if int(n)]
            if pago or RX_LOCKED.search(texto):
                raise FlowError(f"A tela pede crédito ou outro plano para ampliar ({' '.join(texto.split())[:120]}). Parei. Nada enviado.")
        texto = await escolha.inner_text()
        await gratis(texto)
        if dry_run:
            await page.keyboard.press("Escape")
            return {"dry_run": True, "envios": 0, "pronta": True, "item_id": item_id, "ampliaria_para": resolution, "opcoes_na_tela": vistos,
                    "creditos_na_tela": 0 if RX_CREDITS.search(texto) else "a tela não mostrou"}
        antes, baixados, rede = self.credits, [], endpoints.Rede(page)
        page.on("download", baixados.append)
        self.enviado = True
        await escolha.click()
        await page.wait_for_timeout(1000)
        confirma = page.get_by_role("dialog").get_by_role("button", name=RX_UPSCALE)
        if await confirma.count():
            await gratis(await page.get_by_role("dialog").last.inner_text())
            await confirma.last.click()
        dados, fim = None, time.monotonic() + timeout_s
        while time.monotonic() < fim:
            if baixados:
                dados = Path(await baixados[0].path()).read_bytes()
                break
            novo = await page.evaluate("() => { const v = document.querySelector('video'); return v ? [v.currentSrc || v.src || '', Math.min(v.videoWidth, v.videoHeight)] : ['', 0] }")
            if novo[0] != src and novo[1] >= alvo and "flow-content.google/video/" in novo[0]:
                r = await self.ctx.request.get(novo[0])
                dados = await r.body() if r.ok else None
                break
            await page.wait_for_timeout(1000)
        if not dados:
            raise FlowError(f"A ampliação não ficou pronta em {timeout_s} s. O original em 360p continua no projeto do Flow.")
        if b"ftyp" not in dados[:64]:
            raise FlowError("A ampliação chegou, mas veio sem vídeo MP4 válido.")
        chamadas, pronto = rede.novas(), round(time.monotonic() - t0, 1)
        arquivo = pastas.guardar(pastas.out_dir("video"), f"{time.strftime('%Y%m%d-%H%M%S')}_flow_{resolution}", "mp4", dados)
        lado_novo = _lado(arquivo)
        out = {"files": _remember([str(arquivo)], item_id), "item_id": item_id, "resolucao_do_arquivo": f"{lado_novo}p" if lado_novo else "não conferida",
               "chamadas_do_envio": chamadas}
        if resolution != pedida:
            out["aviso"] = f"O Flow só ofereceu {resolution} para este vídeo, não {pedida}."
        if lado_novo and lado_novo < alvo:
            out["aviso"] = f"O Flow entregou {lado_novo}p, e não {resolution}. Este arquivo não está ampliado."
        try:
            depois = (await self.quota()).get("credits")
            out["credits_left"] = depois
            if type(antes) is int and type(depois) is int:
                out["credits_cost"] = antes - depois
                if depois < antes:
                    out["aviso"] = f"O saldo caiu {antes - depois} créditos, e a ajuda do Google dizia zero. Não amplie outro antes de conferir."
        except Exception:
            out["credits_left"] = "não consegui reler"
        out["tempos_s"] = {"ampliar_e_baixar": pronto, "total": round(time.monotonic() - t0, 1)}
        return out

    async def _download(self, urls: list[str], prompt: str, ext: str) -> list[str]:
        folder = pastas.out_dir(pastas.kind_for_ext(ext))
        slug = re.sub(r"[^a-z0-9]+", "_", prompt.lower())[:40].strip("_") or "flow"
        stamp = time.strftime("%Y%m%d-%H%M%S")
        saved = []
        for i, url in enumerate(urls, 1):
            if "googleusercontent.com/" in url and "=" not in url.rsplit("/", 1)[-1]:
                url += "=s0"  # lh3 serves a 512 px preview unless asked for the original size
            r = await self.ctx.request.get(url)
            if not r.ok:
                raise FlowError(f"Falha ao baixar o arquivo gerado (HTTP {r.status}).")
            data = await r.body()
            if ext == "mp4":
                if b"ftyp" not in data[:64] or b"mdat" not in data or b"moov" not in data:
                    raise FlowError("Resposta sem vídeo MP4 válido. Tente baixar de novo.")
            saved.append(str(pastas.guardar(folder, f"{stamp}_{slug}_{i}", ext, data)))
        return saved

    async def quota(self) -> dict:
        self.credits = None
        await self.open_project()
        for _ in range(20):
            if self.credits is not None:
                break
            await self.page.wait_for_timeout(500)
        if self.credits is None:
            raise FlowError("Não consegui ler o saldo de créditos.")
        out = {"credits": self.credits}
        if self.resets_at:
            out["resets_at"] = time.strftime("%Y-%m-%d %H:%M", time.localtime(self.resets_at))
        return out
