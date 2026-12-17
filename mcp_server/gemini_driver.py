"""Drive gemini.google.com in the same dedicated Edge profile used for Flow.

One Google login serves both: the profile's .google.com cookies are shared. The page is driven
like a person would (type, send, wait, click "download original size"); no cookies are read.
"""
from __future__ import annotations

import re
import time

from pathlib import Path

import pastas
from flow_driver import Flow, FlowError

GEMINI = "https://gemini.google.com/app"
RX_DOWNLOAD = re.compile(r"transferir imagem no tamanho original|baixar imagem em tamanho original|"
                         r"download (full[- ]size|original size) image", re.I)
BOX = "rich-textarea [contenteditable=true]"
USAGE = "https://gemini.google.com/usage"
RX_TOOLS = re.compile(r"carregamento e ferramentas|upload (and|&) tools", re.I)
RX_UPLOAD_FILES = re.compile(r"carregar ficheiros|carregar arquivos|upload files", re.I)
RX_CREATE_VIDEO = re.compile(r"^\s*(criar v[ií]deo|create video)\s*$", re.I)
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


class Gemini(Flow):
    """Same browser/profile as Flow; adds Gemini actions."""

    async def _open_chat(self) -> None:
        page = self.page
        await page.goto(GEMINI, wait_until="domcontentloaded")
        if "accounts.google.com" in page.url:
            raise FlowError("Não está logado no Google neste perfil: rode a ferramenta de login.")
        try:
            await page.locator(BOX).first.wait_for(timeout=30000)
        except Exception:
            raise FlowError("A caixa de mensagem do Gemini não apareceu.")

    async def _last_response_text(self) -> str:
        txt = await self.page.evaluate(
            "() => { const r = [...document.querySelectorAll('model-response')].pop();"
            " return r ? r.innerText : '' }")
        return re.sub(r"\s+", " ", txt or "").strip()

    async def generate_image(self, prompt: str, aspect: str = "16:9", timeout_s: int = 240,
                             references: list[str] | None = None) -> dict:
        """Ask Gemini (Nano Banana) for one image and save the original-size file."""
        page = self.page
        q=(await self.quota()).get("gemini",{})
        if any((q.get(k) or {}).get("used_pct") is None or q[k]["used_pct"]>=GEMINI_LIMIT_PCT for k in ("weekly","current_5h")):
            raise FlowError("Cota indisponível ou sem margem para imagem.")
        if q.get("paid_overage","").lower() not in ("desativado","desativada","off","disabled"):
            raise FlowError("Não foi possível confirmar que o excedente pago está desativado.")
        await self._open_chat()
        if references:
            await self._upload(references)
        buttons = page.get_by_role("button", name=RX_DOWNLOAD)
        before = await buttons.count()
        await page.locator(BOX).first.click()
        field=page.locator(BOX).first
        line=self._prompt_line(f"Generate an image ({aspect} aspect ratio): {prompt}")
        await field.fill(line)
        if (await field.evaluate("e=>e.value ?? e.innerText")).strip()!=line:
            raise FlowError("Comando divergente. Nada enviado.")
        await field.press("Enter")
        deadline = time.monotonic() + timeout_s
        while await buttons.count() <= before:
            if time.monotonic() > deadline:
                said = (await self._last_response_text())[:300]
                raise FlowError("O Gemini não devolveu imagem" + (f". Resposta: {said}" if said else "."))
            await page.wait_for_timeout(2000)
        await page.wait_for_timeout(1500)
        async with page.expect_download(timeout=60000) as info:
            await buttons.last.click()
        dl = await info.value
        ext = (dl.suggested_filename.rsplit(".", 1)[-1] or "png").lower()
        slug = re.sub(r"[^a-z0-9]+", "_", prompt.lower())[:40].strip("_") or "gemini"
        path = pastas.out_dir(pastas.kind_for_ext(ext)) / f"{time.strftime('%Y%m%d-%H%M%S')}_gemini_{slug}.{ext}"
        await dl.save_as(path)
        return {"files": [str(path)], "chat_url": page.url.split("?")[0]}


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
            await page.wait_for_timeout(900)
            async with page.expect_file_chooser(timeout=15000) as fc:
                item = page.get_by_role("menuitem", name=RX_UPLOAD_FILES)
                if not await item.count():
                    item = page.locator("[role=menuitem], button").filter(has_text=RX_UPLOAD_FILES)
                await item.first.click()
            await (await fc.value).set_files(f)
            await page.wait_for_timeout(4000)

    async def generate_video(self, prompt: str, aspect: str = "9:16", references: list[str] | None = None,
                             timeout_s: int = 480, dry_run: bool = False) -> dict:
        """One video with the Gemini app's "Criar vídeo" (Gemini Omni). Uses the GEMINI usage
        windows, not Flow credits. references: images the video starts from / must follow."""
        if aspect not in ORIENT:
            raise FlowError("Vídeo no Gemini só aceita 16:9 ou 9:16.")
        page = self.page
        before = await self.quota()
        if not videos_left(before.get("gemini", {})):
            raise FlowError(f"Sem margem para um vídeo no Gemini até {GEMINI_LIMIT_PCT}% "
                            "ou cota incompleta. Nada enviado.")
        if before["gemini"].get("paid_overage","").lower() not in ("desativado","desativada","off","disabled"):
            raise FlowError("Excedente pago ativo ou desconhecido.")
        await self._open_chat()
        await page.get_by_role("button", name=RX_TOOLS).first.click()
        await page.wait_for_timeout(1000)
        await page.get_by_text(RX_CREATE_VIDEO).first.click()
        await page.wait_for_timeout(1800)
        try_btn = page.get_by_role("button", name=RX_TRY)
        if await try_btn.count():
            await try_btn.first.click()
            await page.wait_for_timeout(1200)
        orient = page.get_by_role("button", name=re.compile(r"horizontal|vertical", re.I)).last
        if not ORIENT[aspect].search(await orient.inner_text()):
            await orient.click()
            await page.wait_for_timeout(800)
            await page.get_by_text(ORIENT[aspect]).last.click()
            await page.wait_for_timeout(800)
        if not ORIENT[aspect].search(await orient.inner_text()):
            raise FlowError(f"Não consegui escolher {aspect} no Gemini.")
        fmt = page.get_by_role("button", name=re.compile(r"formato|format|gif", re.I)).last
        if re.search(r"gif", await fmt.inner_text(), re.I):
            await fmt.click()
            await page.wait_for_timeout(700)
            await page.get_by_text(re.compile(r"^\s*v[ií]deo\s*$", re.I)).last.click()
        if references:
            await self._upload(references)
        if dry_run:
            return {"dry_run": True, "service": "gemini", "aspect": aspect, "videos": 1,
                    "references": [Path(f).name for f in references or []], "quota_before": before["gemini"]}
        await page.locator(BOX).first.click()
        field=page.locator(BOX).first
        line=self._prompt_line(prompt)
        await field.fill(line)
        if (await field.evaluate("e=>e.value ?? e.innerText")).strip()!=line:
            raise FlowError("Comando divergente. Nada enviado.")
        await field.press("Enter")
        deadline = time.monotonic() + timeout_s
        src = None
        while time.monotonic() < deadline:
            await page.wait_for_timeout(4000)
            src = await page.evaluate("""() => { const r = [...document.querySelectorAll('model-response')].pop();
                const v = r && r.querySelector('video'); return v ? (v.currentSrc || v.src || '') : null }""")
            if src:
                break
            said = await self._last_response_text()
            if re.search(r"n[aã]o (consigo|posso)|can't|cannot|limite|limit reached|tente novamente", said, re.I) \
                    and len(said) > 20 and not re.search(r"a criar|creating|gerando", said, re.I):
                raise FlowError("O Gemini não gerou o vídeo: " + said[:300])
        if not src:
            raise FlowError(f"O vídeo do Gemini não ficou pronto em {timeout_s}s; confira o chat.")
        slug = re.sub(r"[^a-z0-9]+", "_", prompt.lower())[:40].strip("_") or "gemini"
        path = pastas.out_dir("video") / f"{time.strftime('%Y%m%d-%H%M%S')}_gemini_video_{slug}.mp4"
        dl_btn = page.locator("model-response").last.get_by_role("button", name=RX_VIDEO_DL)
        saved = False
        if await dl_btn.count():
            try:
                async with page.expect_download(timeout=90000) as info:
                    await dl_btn.last.click()
                await (await info.value).save_as(path)
                saved = True
            except Exception:
                saved = False
        if not saved and src.startswith("http"):
            resp = await page.context.request.get(src, timeout=120000)
            if resp.ok:
                path.write_bytes(await resp.body())
                saved = True
        if not saved:
            raise FlowError("O vídeo apareceu no Gemini mas não consegui baixar; baixe pelo chat.")
        chat_url = page.url.split("?")[0]
        after = await self.quota()
        return {"files": [str(path)], "service": "gemini", "chat_url": chat_url,
                "note": "a página de uso do Gemini pode levar alguns minutos para refletir o gasto",
                "quota_before": before["gemini"], "quota_after": after["gemini"]}
