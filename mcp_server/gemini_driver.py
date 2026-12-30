"""Drive gemini.google.com in the same dedicated Edge profile used for Flow.

One Google login serves both: the profile's .google.com cookies are shared. The page is driven
like a person would (type, send, wait, click "download original size"); no cookies are read.
"""
from __future__ import annotations

import asyncio
import base64
import re
import time

from pathlib import Path

import flow_driver
import gemini_diagnostico
import pastas
import telas
from flow_driver import JS_CONTROLS, Flow, FlowError, _load_state, _update

GEMINI = "https://gemini.google.com/app"
RX_DOWNLOAD = re.compile(r"transferir imagem no tamanho original|baixar imagem em tamanho original|"
                         r"download (full[- ]size|original size) image", re.I)
BOX = "rich-textarea [contenteditable=true]"
USAGE = "https://gemini.google.com/usage"
RX_TOOLS = re.compile(r"carregamento e ferramentas|upload (and|&) tools", re.I)
RX_UPLOAD_FILES = re.compile(r"carregar ficheiros|carregar arquivos|upload files", re.I)
RX_CREATE_VIDEO = re.compile(r"^\s*(criar v[ií]deo|create video)\s*$", re.I)
CLIQUE_MS = 8000  # a button that is not there in this time is not coming
RX_TRY = re.compile(r"^\s*(experimentar|try it|try now)\s*$", re.I)
RX_VIDEO_DL = re.compile(r"transferir|baixar|download", re.I)
ORIENT = {"16:9": re.compile(r"horizontal", re.I), "9:16": re.compile(r"vertical", re.I)}


def _parse_usage(txt: str) -> dict:
    """'Utilização atual … 19% usado É reposto à(s) 17:58 Limite semanal É reposto a 9/12 à(s) 19:58 3% usado'"""
    out = {}
    for key, rx in (("current_5h", r"utiliza..o atual(.*?)(limite semanal|$)"), ("weekly", r"limite semanal(.*?)(usufrua|melhorar|defini..es|$)")):
        m = re.search(rx, txt, re.I | re.S)
        if not m:
            continue
        seg = m.group(1)
        pct = re.search(r"(\d+)\s*%", seg)
        reset = re.search(r"(reposto|resets?)[^0-9]*([0-9/]+\s*(?:à\(s\)|at)?\s*[0-9:]*)", seg, re.I)
        out[key] = {"used_pct": int(pct.group(1)) if pct else None,
                    "resets": re.sub(r"\s+", " ", reset.group(2)).strip() if reset else None}
    extra = re.search(r"utiliza..o adicional\s*(\w+)", txt, re.I)
    if extra:
        out["paid_overage"] = extra.group(1)
    return out


GEMINI_LIMIT_PCT = 85
GEMINI_VIDEO_PCT_5H = 16
GEMINI_VIDEO_PCT_WEEK = 1


def videos_left(usage):
    """Conservative projection. Unknown usage blocks a video."""
    cur = (usage.get("current_5h") or {}).get("used_pct")
    week = (usage.get("weekly") or {}).get("used_pct")
    if any(type(n) is not int or not 0 <= n <= 100 for n in (cur, week)):
        return 0
    return max(0, min((GEMINI_LIMIT_PCT - cur) // GEMINI_VIDEO_PCT_5H,
                      (GEMINI_LIMIT_PCT - week) // GEMINI_VIDEO_PCT_WEEK))


RX_CHAT = re.compile(r"^https://gemini\.google\.com/(?:u/\d+/)?app/[0-9a-zA-Z_-]{6,}$")
RX_ANY_DL = re.compile(r"transferir|baixar|descarregar|download", re.I)
RX_MORE = re.compile(r"^\s*(mais opções|more options)\s*$", re.I)
PENDING_DAYS = 7
RX_VIDEO_NO = re.compile(r"encounter(?:ing|ed) an error|something went wrong|(?:ocorreu|encontr\w+|tive) um erro|algo (?:deu errado|correu mal)|can(?:[’']|no)t|couldn[’']t|unable to|having a hard time|n[aã]o (?:consigo|consegui|posso|foi poss[ií]vel)|limite|limit reached|"
                         r"try (?:another prompt|again)|tent[ea] (?:novamente|outr[oa])|experimente outr[oa]", re.I)
# Gemini's own hiccup, not an answer to the request. "Can't generate your video. Try another prompt" is not one of these.
RX_PASSAGEIRO = re.compile(r"encounter(?:ing|ed) an error|something went wrong|having a hard time|(?:ocorreu|encontr\w+|tive) um erro|algo (?:deu errado|correu mal)", re.I)
# "Can't generate your video. Try another prompt" gives no reason either: asked again in the same chat on 30/12/2026, Gemini started the video.
RX_SEM_MOTIVO = re.compile(r"(?:can(?:[’']|no)t|couldn[’']t) generate (?:your|the|this) video|n[aã]o (?:consigo|consegui|foi poss[ií]vel) (?:gerar|criar) (?:o seu |o |seu |este )?v[ií]deo", re.I)
# A rule or a limit is an answer. Asking again would be pushing against it.
RX_REGRA = re.compile(r"limit|quota|cota|polic|pol[ií]tica|guideline|diretri|safety|seguran|\bage\b|idade|minor|menor|child|crian[cç]a|real (?:person|people)|pessoa[s]? rea|public figure|"
                      r"celebr|copyright|direitos|trademark|marca registrada|violat|viola|not allowed|permitid|upgrade|subscri|assinatura|tomorrow|amanh", re.I)
INSISTIR = "tente novamente"
PAUSA_MIN = 10  # after a hiccup the skill waits this long before another video in Gemini
AVISA_MIN = 60  # and the menu tells about it for this long
RX_VIDEO_BUSY = re.compile(r"a (?:criar|gerar)\b|creating|generating|gerando|criando", re.I)
VIDEO_SLOW_MIN = 60  # after this long without a player, the request was probably dropped
# Newest answer only. The host filter leaves out avatars, icons and web-search thumbnails.
JS_MEDIA = """() => {
  const r = [...document.querySelectorAll('model-response')].pop();
  if (!r) return null;
  const v = r.querySelector('video');
  const vs = v && (v.currentSrc || v.src);
  if (vs) return {kind: 'video', src: vs};
  const ok = [...r.querySelectorAll('img')].filter(i => i.complete && i.naturalWidth >= 256
    && i.naturalHeight >= 256 && /^(blob:|data:image\\/|https:\\/\\/[^/]*googleusercontent\\.com\\/)/.test(i.currentSrc || i.src));
  const i = ok.pop();
  return i ? {kind: 'imagem', src: i.currentSrc || i.src} : null; }"""
JS_IMAGES = """() => {
  const r = [...document.querySelectorAll('model-response')].pop();
  if (!r) return [];
  return [...new Set([...r.querySelectorAll('img')].filter(i => i.complete && i.naturalWidth >= 256
    && i.naturalHeight >= 256 && /^(blob:|data:image\\/|https:\\/\\/[^/]*googleusercontent\\.com\\/)/.test(i.currentSrc || i.src))
    .map(i => i.currentSrc || i.src))]; }"""
MAX_IMAGES = 10  # one request, Google AI Pro and Ultra (4 without them)
SCREENS = {"gemini_imagens": "https://gemini.google.com/images", "gemini_estilos": "https://gemini.google.com/library/styles/create"}
JS_FETCH = """async src => { const b = await (await fetch(src)).blob();
  return await new Promise((ok, no) => { const f = new FileReader(); f.onerror = no;
    f.onload = () => ok(f.result.split(',')[1]); f.readAsDataURL(b); }); }"""


def _media_ext(data: bytes) -> str | None:
    """Real type by content, so an error page is never saved as if it were the picture."""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:3] == b"\xff\xd8\xff":
        return "jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return "mp4" if data[4:8] == b"ftyp" else None


def _alpha(path) -> bool:
    """True only when part of the picture is really see-through (a drawn checkerboard is not)."""
    from PIL import Image
    with Image.open(path) as im:
        if "A" not in im.getbands() and "transparency" not in im.info:
            return False
        low, high = im.convert("RGBA").getchannel("A").getextrema()
        return low < 128 <= high  # an all-clear picture is empty, not a cut-out


def image_request(prompt: str, aspect: str, quantidade: int = 1, transparente: bool = False) -> str:
    what = f"Generate {quantidade} separate images, each a different variation" if quantidade > 1 else "Generate an image"
    bg = (" on a fully transparent background, PNG with a real alpha channel, no backdrop, no drawn checkerboard"
          if transparente else "")
    return f"{what} ({aspect} aspect ratio){bg}: {prompt}"


MAX_SEGUNDOS = 10  # the most Gemini gives in one video, for the same use of the quota
VIDEO_FILES = {".mp4", ".mov", ".webm", ".m4v"}


def video_request(prompt: str, aspect: str, segundos: int | None = None) -> str:
    """Say first that a video is wanted. Gemini Omni has no field for the length or for what to avoid: both go in plain words,
    and Google's guide asks for short exclusions (https://aistudio.google.com/docs/omni)."""
    prompt = prompt.replace("rigid stiff objects sliding like flat cut-outs or stickers, layers moving as solid blocks, "
                            "morphing, warping, flicker, unreadable or changing logos", "morphing, flicker, changing logos")
    fim = f" The whole video lasts {segundos} seconds." if segundos and segundos < MAX_SEGUNDOS else ""  # 10 s is what it does by itself
    return f"Create a {f'{segundos}-second ' if segundos else ''}{'vertical 9:16' if aspect == '9:16' else 'horizontal 16:9'} video. {prompt}{fim}"


def conferir_referencias(files: list[str] | None) -> None:
    """The Gemini app takes one video and up to five pictures for each video."""
    videos = [f for f in files or [] if Path(f).suffix.lower() in VIDEO_FILES]
    if len(videos) > 1 or len(files or []) - len(videos) > 5:
        raise FlowError("O Gemini aceita de 0 a 1 vídeo e até 5 imagens por pedido. Nada enviado.")


def _original_size(url: str) -> str:
    """lh3 serves a reduced preview unless the size suffix is =s0."""
    if "googleusercontent.com/" not in url or "?" in url:
        return url
    head, _, last = url.rpartition("/")
    return f"{head}/{last.split('=', 1)[0]}=s0"


def _video_refused(said: str) -> bool:
    """Gemini can refuse many minutes after it accepted, for example "Can't generate your video. Try another prompt"."""
    return len(said) > 20 and bool(RX_VIDEO_NO.search(said)) and not RX_VIDEO_BUSY.search(said)


def falha_recente(state: dict | None = None, agora: float | None = None) -> int | None:
    """Minutes since Gemini's last video hiccup, while it still matters. A video that comes out clears it."""
    em = ((_load_state() if state is None else state).get("gemini_video_falhou") or 0)
    minutos = int(((agora or time.time()) - em) / 60)
    return minutos if em and 0 <= minutos < AVISA_MIN else None


def _marcar_falha(em: float) -> None:
    try:
        with _update() as state:
            state["gemini_video_falhou"] = em
    except Exception:
        pass  # a busy state file must not hide what happened


def _frase_da_falha(said: str, chamado: bool | None) -> str:
    """Two different failures: the generator refused this request, or Gemini stumbled before calling it."""
    if chamado or not RX_PASSAGEIRO.search(said):
        return "O Gemini não gerou o vídeo: " + said[:300]
    onde = " antes de chamar o gerador de vídeo" if chamado is False else ""
    return (f"Falha passageira no Gemini{onde}, sem relação provada com o pedido: {said[:200]}. Nenhum vídeo saiu. "
            f"A skill segura outro vídeo no Gemini por {PAUSA_MIN} min.")


def _pode_insistir(said: str) -> bool:
    """Only a failure without a reason. A rule, a limit or anything unclear is never pushed."""
    return _video_refused(said) and len(said) <= 200 and bool(RX_PASSAGEIRO.search(said) or RX_SEM_MOTIVO.search(said)) and not RX_REGRA.search(said)


def pending() -> list[dict]:
    limit = time.time() - PENDING_DAYS * 86400
    return [p for p in _load_state().get("gemini_pending", []) if p.get("at", 0) > limit]


def _set_pending(url: str, entry: dict | None) -> None:
    """Add (entry) or clear (None) the chat of a request already sent."""
    limit = time.time() - PENDING_DAYS * 86400
    with _update() as state:
        keep = [p for p in state.get("gemini_pending", []) if p["chat_url"] != url and p.get("at", 0) > limit]
        state["gemini_pending"] = (keep + ([entry] if entry else []))[-20:]


class Gemini(Flow):
    """Same browser/profile as Flow; adds Gemini actions."""

    diagnostico: dict | None = None  # what a failed video request leaves behind
    insistiu: int = 0  # times it asked again in the same conversation
    insistiu_pedido: str = ""
    _tracked: str | None = None
    _wanted: tuple[int, bool] = (1, False)  # pictures asked for, transparent background
    _antes: int = 0  # answers the conversation already had when the request was sent

    def _track(self, prompt: str, kind: str) -> None:
        """Once the sent request has its own address, note it. If anything fails later the file
        can be fetched from that chat, so the browser never has to stay open waiting."""
        url = self.page.url.split("?")[0]
        if self._tracked or not RX_CHAT.match(url):
            return
        self._tracked = url
        try:
            _set_pending(url, {"chat_url": url, "tipo": kind, "pedido": prompt[:60],
                               "projeto": pastas.project(), "at": int(time.time()),
                               "quantidade": self._wanted[0], "transparente": self._wanted[1],
                               "antes": self._antes})
        except Exception:
            pass  # a busy state file must not interrupt a request already sent

    def _forget(self) -> None:
        """A refused request has no file to wait for."""
        if self._tracked:
            try:
                _set_pending(self._tracked, None)
            except Exception:
                pass  # a busy state file must not hide the refusal

    def _working(self, minutes: int | None = None) -> dict:
        since = f" O pedido saiu há {minutes} min." if minutes is not None else ""
        return {"files": [], "service": "gemini", "status": "pending", "enviado": "sim", "chat_url": self._tracked,
                "aviso": "O Gemini aceitou o pedido e o vídeo ainda não apareceu no chat." + since,
                "proximo": f"Avise a pessoa e tente gemini_recuperar(chat_url=\"{self._tracked}\") daqui a uns 5 minutos. "
                           "Só baixa, não gasta cota. Não gere de novo."}

    def _hint(self) -> str:
        if self._tracked:
            return (f" O pedido JÁ FOI ENVIADO. Não gere de novo: use gemini_recuperar(chat_url=\"{self._tracked}\"), "
                    "que só baixa e não gasta cota.")
        return " O pedido pode ter sido enviado. Não gere de novo antes de conferir o histórico do Gemini."

    async def _fetch(self, src: str, want_video: bool = False) -> bytes | None:
        """The media itself, original size first. None when nothing valid came back."""
        for url in dict.fromkeys((src if want_video else _original_size(src), src)):
            try:
                if url.startswith("http"):
                    r = await self.ctx.request.get(url, timeout=120000)
                    got = await r.body() if r.ok else b""
                else:
                    got = base64.b64decode(await self.page.evaluate(JS_FETCH, url))
                if (_media_ext(got) == "mp4") == want_video and _media_ext(got):
                    return got
            except Exception:
                continue
        return None

    async def _menu_download(self, src: str) -> bytes | None:
        """One picture through its own "Mais opções > Transferir" menu. Since December 2026 Gemini shows
        pictures as blob: addresses that the page itself can no longer read, so this is the main path."""
        page = self.page
        try:
            box = page.locator("model-response").last.locator("single-image")
            box = box.filter(has=page.locator(f'img[src="{src}"]')).first
            await box.locator("img").first.hover(timeout=5000)
            await box.get_by_role("button", name=RX_MORE).first.click(timeout=5000)
            async with page.expect_download(timeout=45000) as info:
                await page.get_by_role("menuitem", name=RX_ANY_DL).first.click(timeout=5000)
            got = Path(await (await info.value).path()).read_bytes()
            return got if _media_ext(got) in ("png", "jpg", "webp") else None
        except Exception:
            try:
                await page.keyboard.press("Escape")  # an open menu would cover the next picture
            except Exception:
                pass
            return None

    async def _todas_juntas(self, srcs: list[str]) -> list[bytes]:
        """Ask for every picture and only then wait. Gemini takes 10 to 20 s to prepare each one, and one after the other that adds up.
        Fewer than asked is fine: the caller goes back for the rest, one at a time."""
        page, chegando = self.page, []

        def chegou(d):
            chegando.append(asyncio.ensure_future(d.path()))
        page.on("download", chegou)
        try:
            for src in srcs:
                box = page.locator("model-response").last.locator("single-image")
                box = box.filter(has=page.locator(f'img[src="{src}"]')).first
                await box.locator("img").first.hover(timeout=5000)
                await box.get_by_role("button", name=RX_MORE).first.click(timeout=5000)
                await page.get_by_role("menuitem", name=RX_ANY_DL).first.click(timeout=5000)
            for _ in range(120):
                if len(chegando) >= len(srcs):
                    break
                await page.wait_for_timeout(500)
        except Exception:
            try:
                await page.keyboard.press("Escape")
            except Exception:
                pass
        finally:
            page.remove_listener("download", chegou)
        prontos = await asyncio.gather(*chegando, return_exceptions=True)
        dados = [Path(p).read_bytes() for p in prontos if p and not isinstance(p, BaseException)]
        return [d for d in dict.fromkeys(dados) if _media_ext(d) in ("png", "jpg", "webp")]

    async def _picture(self, src: str) -> tuple[bytes | None, str]:
        """Best way first: the menu for blob: pictures, the address for the older layout, then the other one."""
        async def menu():
            return await self._menu_download(src), "menu Mais opções"

        async def shown():
            return await self._fetch(src), "arquivo exibido no chat"
        for way in ((menu, shown) if src.startswith("blob:") else (shown, menu)):
            data, how = await way()
            if data is not None:
                return data, how
        return None, ""

    @staticmethod
    def _write(data: bytes, name: str, want_video: bool = False) -> Path:
        ext = _media_ext(data)
        slug = re.sub(r"[^a-z0-9]+", "_", name.lower())[:40].strip("_") or "gemini"
        mark = "gemini_video" if want_video else "gemini"
        return pastas.guardar(pastas.out_dir(pastas.kind_for_ext(ext)),
                              f"{time.strftime('%Y%m%d-%H%M%S')}_{mark}_{slug}", ext, data)

    async def _save_images(self, srcs: list[str], name: str) -> dict:
        """Save every picture of the newest answer. The chat stays pending while one is missing."""
        files, ways, lost = [], set(), 0
        vistas = await self._todas_juntas(srcs) if len(srcs) > 1 and all(s.startswith("blob:") for s in srcs) else []
        for data in vistas:
            files.append(str(self._write(data, name)))
            ways.add("menu Mais opções")
        for src in srcs if len(vistas) < len(srcs) else []:
            data, how = await self._picture(src)
            if data is not None and data in vistas:
                continue
            if data is None:
                lost += 1
            else:
                files.append(str(self._write(data, name)))
                ways.add(how)
        if not files:
            raise FlowError("As imagens apareceram no Gemini, mas não consegui baixar." + self._hint())
        out = {"files": files, "chat_url": self.page.url.split("?")[0], "baixado_por": " e ".join(sorted(ways))}
        if lost:
            out["aviso"] = f"{lost} imagem(ns) não baixaram." + self._hint()
        elif self._tracked and len(files) >= self._wanted[0]:
            try:
                _set_pending(self._tracked, None)
            except Exception:
                pass  # the files are already saved
        return out

    async def inspect_ui(self, tela: str = "gemini_imagens") -> dict:
        """Names of the controls of a Gemini page. Reads only, sends nothing."""
        await self.page.goto(SCREENS[tela], wait_until="domcontentloaded")
        if "accounts.google.com" in self.page.url:
            raise FlowError("Não está logado no Google neste perfil: rode a ferramenta de login.")
        await self.page.wait_for_timeout(5000)
        return telas.limpar(tela, await self.page.evaluate(JS_CONTROLS))

    async def _save_media(self, media: dict, name: str) -> dict:
        """Save what the newest answer shows: Gemini's own button first, then the media itself."""
        page = self.page
        answer = page.locator("model-response").last
        want_video = media["kind"] == "video"
        data = how = None
        if want_video:  # the player already holds the whole file: no menu and no wait
            data, how = await self._fetch(media["src"], True), "arquivo exibido no chat"
        try:  # some layouts only show the button with the pointer over the picture
            if data is None:
                await answer.locator("video" if want_video else "img").last.hover(timeout=3000)
        except Exception:
            pass
        for rx in () if data else ((RX_VIDEO_DL,) if want_video else (RX_DOWNLOAD, RX_ANY_DL)):
            button = answer.get_by_role("button", name=rx)
            try:
                if not await button.count():
                    continue
                async with page.expect_download(timeout=90000 if want_video else 45000) as info:
                    await button.last.click(timeout=8000)
                got = Path(await (await info.value).path()).read_bytes()
                if (_media_ext(got) == "mp4") == want_video and _media_ext(got):
                    data, how = got, "botão do Gemini"
                    break
            except Exception:
                continue
        if data is None and not want_video:
            data, how = await self._picture(media["src"])
        if data is None:
            raise FlowError("A mídia apareceu no Gemini, mas não consegui baixar." + self._hint())
        path = self._write(data, name, want_video)
        out = {"files": [str(path)], "chat_url": page.url.split("?")[0], "baixado_por": how}
        if not want_video:
            try:
                from PIL import Image
                with Image.open(path) as im:
                    out["dimensoes"] = f"{im.width}x{im.height}"
            except Exception:
                pass
        if self._tracked:
            try:
                _set_pending(self._tracked, None)
            except Exception:
                pass  # the file is already saved
        return out

    async def recover_media(self, chat_url: str, wait_s: int = 60) -> dict:
        """Download the media of a chat that already exists. Never types or sends anything."""
        url = (chat_url or "").split("?")[0].rstrip("/")
        if not RX_CHAT.match(url):
            raise FlowError("Informe o link de um chat do Gemini (https://gemini.google.com/app/...).")
        page = self.page
        await page.goto(url, wait_until="domcontentloaded")
        if "accounts.google.com" in page.url:
            raise FlowError("Não está logado no Google neste perfil: rode a ferramenta de login.")
        note = next((p for p in pending() if p["chat_url"] == url), {})
        self._tracked = url
        deadline = time.monotonic() + wait_s
        old = note.get("antes", 0)  # in a continued chat the earlier answers hold files of their own
        while not (media := await page.evaluate(JS_MEDIA) if not old or await page.locator("model-response").count() > old else None):
            if time.monotonic() > deadline:
                said = (await self._last_response_text())[:300]
                if note.get("tipo") == "video" and _video_refused(said):
                    self._forget()
                    if RX_PASSAGEIRO.search(said):
                        raise FlowError("Falha passageira no Gemini. Nenhum vídeo saiu e o pedido deixou a lista de pendentes: " + said)
                    raise FlowError("O Gemini não gerou o vídeo e o pedido saiu da lista de pendentes: " + said)
                if note.get("tipo") == "video":
                    minutes = max(0, int((time.time() - note["at"]) / 60))
                    if minutes < VIDEO_SLOW_MIN:
                        return {**self._working(minutes), "tela_diz": (await self._last_response_text())[:200], "envios": 0}
                    raise FlowError(f"O pedido de vídeo saiu há {minutes} min e o chat ainda não mostra vídeo. Ele pode ter se perdido no Gemini. "
                                    f"Abra o chat com a pessoa: {url}. Gerar de novo gasta cota outra vez, então só com o ok dela.")
                raise FlowError("Este chat ainda não mostra imagem nem vídeo na última resposta. Nada foi enviado."
                                + (f" Resposta: {said}" if said else ""))
            await page.wait_for_timeout(1000)
        await page.wait_for_timeout(1000)
        media = await page.evaluate(JS_MEDIA) or media
        self._wanted = wanted, clear = note.get("quantidade", 1), note.get("transparente", False)
        srcs = []
        if media["kind"] == "imagem":
            deadline = max(deadline, time.monotonic() + 15)
            still, last = 0, None  # pictures of one answer show up one by one
            while (len(srcs) < wanted or not still) and still < 8 and time.monotonic() < deadline:
                srcs = await page.evaluate(JS_IMAGES)
                still, last = (still + 1 if srcs == last else 0), srcs
                await page.wait_for_timeout(1000)
        name = note.get("pedido") or "recuperado"
        result = await (self._save_images(srcs, name) if len(srcs) > 1 or wanted > 1 else self._save_media(media, name))
        if wanted > len(result["files"]):
            result["faltam"] = wanted - len(result["files"])
            result["conferir"] = (f"Pedidas {wanted}, o chat mostra {len(result['files'])}. O pedido continua na lista de pendentes. "
                                  "Abra o chat_url para ver as outras. Só gere mais com o ok da pessoa.")
        if clear:
            missing = result.get("conferir")
            result = self._check_alpha(result)
            if missing:
                result["conferir"] = missing + (" " + result["conferir"] if not result["transparencia_real"] else "")
        return {**result, "recuperado": True, "envios": 0}

    async def _open_chat(self, chat_url: str = "") -> None:
        """A new conversation, or the one given. The only place that decides where a request is written."""
        page = self.page
        url = (chat_url or "").split("?")[0].rstrip("/")
        if url and not RX_CHAT.match(url):
            raise FlowError("Informe o link de um chat do Gemini (https://gemini.google.com/app/...). Nada enviado.")
        await page.goto(url or GEMINI, wait_until="domcontentloaded")
        if "accounts.google.com" in page.url:
            raise FlowError("Não está logado no Google neste perfil: rode a ferramenta de login.")
        try:
            await page.locator(BOX).first.wait_for(timeout=30000)
        except Exception:
            raise FlowError("A caixa de mensagem do Gemini não apareceu.")
        if url:  # the old answers have to be there, or one of them would pass for the new one
            answers, last = page.locator("model-response"), -1
            for _ in range(40):
                n = await answers.count()
                if n and n == last:
                    return
                last = n
                await page.wait_for_timeout(500)
            raise FlowError("A conversa do Gemini não abriu com as respostas anteriores. Nada enviado.")

    async def _abrir_da_peca(self) -> str:
        """The conversation of the piece in hand, when organization is on. Else, or if it is gone or still busy, a new one."""
        import mapa
        chat = mapa.continuar("Gemini")
        if chat and not mapa.ultimo_falhou("Gemini", chat) and not any(p["chat_url"] == chat for p in pending()):
            try:
                await self._open_chat(chat)
                return chat
            except FlowError as e:
                if "logado" in str(e):
                    raise
        await self._open_chat()
        return ""

    async def _last_response_text(self) -> str:
        txt = await self.page.evaluate(
            "() => { const r = [...document.querySelectorAll('model-response')].pop();"
            " return r ? r.innerText : '' }")
        return re.sub(r"\s+", " ", txt or "").strip()

    async def generate_image(self, prompt: str, aspect: str = "16:9", timeout_s: int = 240,
                             references: list[str] | None = None, quantidade: int = 1,
                             transparente: bool = False, chat_url: str = "") -> dict:
        """One request to Gemini (Nano Banana 3): 1 to 10 images, optionally with a transparent background.
        chat_url: go on in that conversation, so the prompt is a change to its last picture."""
        if type(quantidade) is not int or not 1 <= quantidade <= MAX_IMAGES:
            raise FlowError(f"quantidade deve ser de 1 a {MAX_IMAGES}. Nada enviado.")
        self._wanted = quantidade, bool(transparente)
        page = self.page
        q=(await self.quota()).get("gemini",{})
        if any((q.get(k) or {}).get("used_pct") is None or q[k]["used_pct"]>=GEMINI_LIMIT_PCT for k in ("weekly","current_5h")):
            raise FlowError("Cota indisponível ou sem margem para imagem.")
        if q.get("paid_overage","").lower() not in ("desativado","desativada","off","disabled"):
            raise FlowError("Não foi possível confirmar que o excedente pago está desativado.")
        await (self._open_chat(chat_url) if chat_url else self._abrir_da_peca())
        if references:
            await self._upload(references)
        answers = page.locator("model-response")
        before = self._antes = await answers.count()
        await page.locator(BOX).first.click()
        field=page.locator(BOX).first
        line=self._prompt_line(prompt if chat_url else image_request(prompt, aspect, quantidade, transparente))
        await field.fill(line)
        if (await field.evaluate("e=>e.value ?? e.innerText")).strip()!=line:
            raise FlowError("Comando divergente. Nada enviado.")
        self.enviado = True
        await field.press("Enter")
        timeout_s += 45 * (quantidade - 1)
        deadline = time.monotonic() + timeout_s
        if quantidade > 1:
            srcs = await self._wait_images(answers, before, quantidade, deadline, prompt)
            result = await self._save_images(srcs, prompt)
            if len(srcs) < quantidade:
                result["aviso"] = (f"Pedidas {quantidade}, o Gemini mostrou {len(srcs)}. Não reenviei. "
                                   + result.get("aviso", "")).strip()
            return self._check_alpha(result) if transparente else result
        media = None
        while True:
            await page.wait_for_timeout(800)
            self._track(prompt, "imagem")
            seen = await page.evaluate(JS_MEDIA) if await answers.count() > before else None
            if seen and seen["kind"] == "imagem":
                if media and media["src"] == seen["src"]:
                    break  # same picture in two readings: no longer a partial preview
                media = seen
            if time.monotonic() > deadline:
                if media:
                    break
                said = (await self._last_response_text())[:300]
                raise FlowError("Não reconheci imagem na resposta do Gemini." + self._hint()
                                + (f" Resposta: {said}" if said else ""))
        result = await self._save_media(media, prompt)
        return self._check_alpha(result) if transparente else result

    async def _wait_images(self, answers, before: int, wanted: int, deadline: float, prompt: str) -> list[str]:
        """Wait for all pictures. When fewer arrive and nothing changes for 40 s, take what is there."""
        last, still = [], 0
        while True:
            await self.page.wait_for_timeout(2000)
            self._track(prompt, "imagem")
            now = await self.page.evaluate(JS_IMAGES) if await answers.count() > before else []
            still = still + 1 if now and now == last else 0
            last = now
            if now and ((len(now) >= wanted and still) or still >= 20):
                return now  # more than asked is still theirs
            if time.monotonic() > deadline:
                if now:
                    return now
                said = (await self._last_response_text())[:300]
                raise FlowError("Não reconheci imagem na resposta do Gemini." + self._hint()
                                + (f" Resposta: {said}" if said else ""))

    @staticmethod
    def _check_alpha(result: dict) -> dict:
        def clear(f) -> bool:
            try:
                return _alpha(f)
            except Exception:  # a cut file must not hide the ones already saved
                return False
        solid = [Path(f).name for f in result["files"] if not clear(f)]
        result["transparencia_real"] = not solid
        if solid:
            result["conferir"] = "Fundo sólido, imagem vazia ou arquivo com defeito em: " + ", ".join(solid) + ". Não reenviei."
        return result


    # ---------------------------------------------------------------- quota
    async def quota(self) -> dict:
        """Gemini usage windows (compute-based): current ~5 h window and weekly, in % used.
        Reads only the usage panel (never the chat list)."""
        page = self.page
        await page.goto(USAGE, wait_until="domcontentloaded")
        if "accounts.google.com" in page.url:
            raise FlowError("Não está logado no Google neste perfil: rode a ferramenta de login.")
        for _ in range(15):
            txt = await page.evaluate("""() => { const m = document.querySelector('main') || document.body;
                const t = m.innerText; const i = t.search(/limites de utiliza|usage limits/i);
                return i >= 0 ? t.slice(i, i + 1500) : '' }""")
            if re.search(r"\d+\s*%", txt or ""):
                break
            await page.wait_for_timeout(1000)
        usage = _parse_usage(re.sub(r"\s+", " ", txt or ""))
        if not usage.get("current_5h") and not usage.get("weekly"):
            raise FlowError("Não consegui ler os limites do Gemini na página de utilização.")
        return {"gemini": usage}

    # ---------------------------------------------------------------- video
    async def _upload(self, files: list[str]) -> None:
        page = self.page
        for f in files:
            if not Path(f).exists():
                raise FlowError(f"Referência não encontrada: {f}")
            await page.get_by_role("button", name=RX_TOOLS).first.click()
            async with page.expect_file_chooser(timeout=15000) as fc:
                await page.locator("[role=menuitem], button").filter(has_text=RX_UPLOAD_FILES).first.click()
            abertos, fim, falhou = set(), [], []

            def saiu(r):
                if r.method in ("POST", "PUT") and "upload" in r.url:
                    abertos.add(r)

            def chegou(r):
                if r in abertos:
                    abertos.discard(r)
                    fim.append(time.monotonic())

            def caiu(r):
                if r in abertos:
                    falhou.append(r)
                chegou(r)
            page.on("request", saiu); page.on("requestfinished", chegou); page.on("requestfailed", caiu)
            try:  # the page itself says when the file has gone up: a photo takes a moment, a video much longer
                await (await fc.value).set_files(f)
                inicio = time.monotonic()
                while time.monotonic() - inicio < 120:
                    await page.wait_for_timeout(400)
                    # one file goes up in two or three calls in a row: over only after a quiet moment
                    if not abertos and (time.monotonic() - fim[-1] > 1.2 if fim else time.monotonic() - inicio > 4):
                        break
                else:
                    raise FlowError(f"O arquivo {Path(f).name} não terminou de subir ao Gemini. Nada enviado.")
                if falhou:
                    raise FlowError(f"O arquivo {Path(f).name} não subiu ao Gemini. Nada enviado.")
            finally:
                for nome, f_ in (("request", saiu), ("requestfinished", chegou), ("requestfailed", caiu)):
                    page.remove_listener(nome, f_)

    async def _video_mode(self, aspect: str) -> None:
        """Open a chat, turn on "Criar vídeo" and pick the shape. Types and sends nothing.
        A conversation that already exists may show other buttons: then a new one is used instead."""
        if await self._abrir_da_peca():
            try:
                return await self._ligar_video(aspect)
            except FlowError:
                await self._open_chat()
        await self._ligar_video(aspect)

    async def _clicar(self, alvo, nome: str) -> None:
        try:
            await alvo.click(timeout=CLIQUE_MS)
        except Exception:
            raise FlowError(f"O Gemini não mostrou {nome}. Nada enviado.")

    async def _ligar_video(self, aspect: str) -> None:
        page = self.page
        try_btn = page.get_by_role("button", name=RX_TRY)
        orient = page.get_by_role("button", name=re.compile(r"horizontal|vertical", re.I)).last
        if not await orient.count():  # already there when the conversation kept "Criar vídeo" on
            await self._clicar(page.get_by_role("button", name=RX_TOOLS).first, "o botão de ferramentas")
            # the same words may be in an old answer or in a chat title: what is in the open menu comes first
            menu = page.locator("[role=menu], .cdk-overlay-container").get_by_text(RX_CREATE_VIDEO)
            solto = page.get_by_text(RX_CREATE_VIDEO)
            for _ in range(CLIQUE_MS // 250):
                if await menu.count() or await solto.count():
                    break
                await page.wait_for_timeout(250)
            await self._clicar(menu.first if await menu.count() else solto.first, "a opção Criar vídeo no menu")
        for _ in range(40):  # one of the two shows up: the welcome screen or the shape of the video
            if await try_btn.count():
                await self._clicar(try_btn.first, "o botão Experimentar")
                await page.wait_for_timeout(500)
            elif await orient.count():
                break
            await page.wait_for_timeout(250)
        else:
            raise FlowError("O Gemini não mostrou a escolha de formato do vídeo. Nada enviado.")
        if not ORIENT[aspect].search(await orient.inner_text()):
            await self._clicar(orient, "a escolha de formato do vídeo")
            await page.wait_for_timeout(800)
            await self._clicar(page.get_by_text(ORIENT[aspect]).last, f"o formato {aspect}")
            await page.wait_for_timeout(800)
        if not ORIENT[aspect].search(await orient.inner_text()):
            raise FlowError(f"Não consegui escolher {aspect} no Gemini.")
        fmt = page.get_by_role("button", name=re.compile(r"formato|format|gif", re.I)).last
        if await fmt.count() and re.search(r"gif", await fmt.inner_text(), re.I):
            await self._clicar(fmt, "a escolha entre vídeo e GIF")
            await page.wait_for_timeout(700)
            await self._clicar(page.get_by_text(re.compile(r"^\s*v[ií]deo\s*$", re.I)).last, "a opção Vídeo")

    async def check_video(self, aspect: str = "9:16") -> dict:
        """The real screen up to the point of typing, to know whether the video path still works. Nothing is sent."""
        await self._open_chat()
        await self.page.get_by_role("button", name=RX_TOOLS).first.click()
        await self.page.get_by_text(RX_CREATE_VIDEO).first.wait_for(timeout=8000)
        itens = [" ".join(t.split())[:40] for t in await self.page.get_by_role("menuitem").all_inner_texts()]
        await self._video_mode(aspect)
        return {"tela": "gemini_video", "ferramentas_no_menu": [t for t in itens if t], "envios": 0, "pronta": True, "faltando": [], "formato": aspect,
                "na_caixa": await gemini_diagnostico.caixa(self.page), "modo": await gemini_diagnostico.modos(self.page),
                "falha_ha_min": falha_recente(),
                "aviso": "Abri Criar vídeo e escolhi o formato. Nada foi escrito nem enviado."}

    async def ler_conversa(self, chat_url: str) -> dict:
        """What Gemini stored about one conversation, as numbers and short words, to compare a video that came with one that failed. Read only."""
        escuta = gemini_diagnostico.Escuta(self.page)
        await self._open_chat(chat_url)
        await self.page.wait_for_timeout(2500)
        escuta.parar()
        said, video = await self._last_response_text(), await self.page.locator("model-response video").count()
        return {"envios": 0, "chat_url": chat_url, "tem_video": bool(video), "resposta": said[:200], "na_caixa": await gemini_diagnostico.caixa(self.page),
                **escuta.resumo(), **gemini_diagnostico.conversa(escuta.corpos, chat_url.rstrip("/").rsplit("/", 1)[-1])}

    async def _formato_ligado(self, aspect: str) -> bool:
        """The shape button only exists while "Criar vídeo" is on."""
        botao = self.page.get_by_role("button", name=re.compile(r"horizontal|vertical", re.I))
        return bool(await botao.count()) and bool(ORIENT[aspect].search(await botao.last.inner_text()))

    async def _insistir(self, field, answers) -> bool | None:
        """Ask once more in the same conversation, without changing the request. None when the screen is no longer a plain failure."""
        page, quantas = self.page, await self._respostas_paradas(answers)
        if quantas is None:
            return None
        await field.click()
        await field.fill(INSISTIR)
        if (await field.evaluate("e=>e.value ?? e.innerText")).strip() != INSISTIR:
            return False
        self.insistiu, self._antes = 1, quantas  # counted before the key: a crash must not lead to a second one
        await field.press("Enter")
        tracked, self._tracked = self._tracked, None  # note it again: the file to wait for now is the one of the next answer
        self._track(self.insistiu_pedido, "video")
        self._tracked = self._tracked or tracked
        return True

    async def _respostas_paradas(self, answers) -> int | None:
        """How many answers there are, only if the last one is still a plain failure two seconds later and no video is there or on its way."""
        n = await answers.count()
        await self.page.wait_for_timeout(2000)
        if await answers.count() != n or await answers.last.locator("video").count() or not _pode_insistir(await self._last_response_text()):
            return None
        return n

    async def _guardar_falha(self, escuta) -> None:
        """Beside the error: what was chosen, what came back, and a picture of the failed answer alone (not the list of conversations)."""
        self.diagnostico = {**(self.diagnostico or {}), **escuta.resumo()}
        try:
            pasta = flow_driver.HOME / "diagnostico"
            pasta.mkdir(parents=True, exist_ok=True)
            foto = pasta / f"gemini-video-{time.strftime('%Y%m%d-%H%M%S')}.png"
            await self.page.locator("model-response").last.screenshot(path=str(foto), timeout=5000)
            self.diagnostico["foto_no_pc"] = str(foto)
        except Exception:
            pass

    async def generate_video(self, prompt: str, aspect: str = "9:16", references: list[str] | None = None,
                             timeout_s: int = 480, dry_run: bool = False, segundos: int | None = None, chat_url: str = "") -> dict:
        """One video with the Gemini app's "Criar vídeo" (Gemini Omni). Uses the GEMINI usage
        windows, not Flow credits. references: up to five pictures and one video to follow or change.
        chat_url: go on in that conversation, so the prompt changes or extends its last video."""
        if aspect not in ORIENT:
            raise FlowError("Vídeo no Gemini só aceita 16:9 ou 9:16.")
        if segundos is not None and (type(segundos) is not int or not 3 <= segundos <= 10):
            raise FlowError("segundos vai de 3 a 10 no Gemini. Nada enviado.")
        conferir_referencias(references)
        pedida = segundos
        if segundos is None and not chat_url and not any(Path(f).suffix.lower() in VIDEO_FILES for f in references or []):
            segundos = MAX_SEGUNDOS  # changing a video keeps the length of that video
        falhou = falha_recente()
        if not dry_run and falhou is not None and falhou < PAUSA_MIN:
            raise FlowError(f"O vídeo do Gemini falhou no Google há {falhou} min. Nada enviado. "
                            f"Dá para tentar daqui a {PAUSA_MIN - falhou} min ou usar o Google Vids agora.")
        page, t0, tempos = self.page, time.monotonic(), {}
        before = await self.quota()
        if not videos_left(before.get("gemini", {})):
            raise FlowError(f"Sem margem para um vídeo no Gemini até {GEMINI_LIMIT_PCT}% "
                            "ou cota incompleta. Nada enviado.")
        if before["gemini"].get("paid_overage","").lower() not in ("desativado","desativada","off","disabled"):
            raise FlowError("Excedente pago ativo ou desconhecido.")
        if chat_url:
            await self._open_chat(chat_url)
        else:
            await self._video_mode(aspect)
        if references:
            await self._upload(references)
        if dry_run:
            return {"dry_run": True, "service": "gemini", "aspect": aspect, "videos": 1,
                    "references": [Path(f).name for f in references or []], "quota_before": before["gemini"]}
        await page.locator(BOX).first.click()
        field=page.locator(BOX).first
        line=self._prompt_line(prompt if chat_url else video_request(prompt, aspect, segundos))
        await field.fill(line)
        if (await field.evaluate("e=>e.value ?? e.innerText")).strip()!=line:
            raise FlowError("Comando divergente. Nada enviado.")
        if not chat_url and not await self._formato_ligado(aspect):
            raise FlowError("O Gemini não mostrou a escolha de formato do vídeo na hora do envio. Nada enviado.")
        self.diagnostico = {"na_caixa_antes_do_envio": await gemini_diagnostico.caixa(page), "formato": aspect, "segundos_no_texto": segundos}
        answers = page.locator("model-response")
        antes = self._antes = await answers.count()
        escuta = gemini_diagnostico.Escuta(page)
        self.insistiu, self.insistiu_pedido = 0, prompt
        self.enviado = True
        await field.press("Enter")
        tempos["preparar"], t0 = round(time.monotonic() - t0, 1), time.monotonic()
        deadline = time.monotonic() + timeout_s
        src = None
        while time.monotonic() < deadline:
            await page.wait_for_timeout(700)
            self._track(prompt, "video")
            if self.defer and self._tracked:
                return {"files": [], "service": "gemini", "status": "pending", "deferred": True, "chat_url": self._tracked,
                        "proximo": f"Enviado. Em alguns minutos chame gemini_recuperar(chat_url=\"{self._tracked}\"). Não gere de novo.",
                        "quota_before": before["gemini"]}
            if await answers.count() <= antes:  # what is on the screen belongs to the earlier request
                continue
            src = await page.evaluate("""() => { const r = [...document.querySelectorAll('model-response')].pop();
                const v = r && r.querySelector('video'); return v ? (v.currentSrc || v.src || '') : null }""")
            if src:
                break
            said = await self._last_response_text()
            if _video_refused(said):
                if not self.insistiu and _pode_insistir(said):
                    pediu = await self._insistir(field, answers)
                    if pediu:
                        antes, deadline = self._antes, time.monotonic() + timeout_s
                        self.diagnostico["primeira_resposta"] = said
                    if pediu is not False:  # None: the answer changed meanwhile, so look at it again
                        continue
                self._forget()
                await self._guardar_falha(escuta)
                chamado = self.diagnostico.get("gerador_chamado")
                if _pode_insistir(said):
                    _marcar_falha(time.time())
                raise FlowError(_frase_da_falha(said, chamado) + (" Já pedi uma vez na mesma conversa para tentar de novo." if self.insistiu else ""))
        if not src:
            await self._guardar_falha(escuta)
            if self._tracked:  # Gemini keeps working on its own: this is a wait, not a failure
                return {**self._working(), "tela_diz": (await self._last_response_text())[:200], "insistiu": self.insistiu, "quota_before": before["gemini"]}
            raise FlowError(f"O vídeo do Gemini não ficou pronto em {timeout_s}s." + self._hint())
        _marcar_falha(0)
        tempos["google"], t0 = round(time.monotonic() - t0, 1), time.monotonic()
        saved = await self._save_media({"kind": "video", "src": src}, prompt)
        tempos["baixar"] = round(time.monotonic() - t0, 1)
        from vids_som import duracao
        real = duracao(saved["files"][0])
        if pedida and real and abs(real - pedida) > 0.6:
            saved["aviso_duracao"] = f"Pedidos {pedida} s, vieram {real:g} s. O Gemini não tem controle de duração. Diga à pessoa e ofereça cortar no video_compose, sem custo."
        return {**saved, "service": "gemini", "duracao_s": real, "tempos_s": tempos, "insistiu": self.insistiu,
                "note": "Para o gasto, veja google_quota daqui a alguns minutos: a página de uso do Gemini demora a mostrar.",
                "quota_before": before["gemini"]}
