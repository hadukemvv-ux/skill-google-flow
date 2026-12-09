"""Drive gemini.google.com in the same dedicated Edge profile used for Flow.

One Google login serves both: the profile's .google.com cookies are shared. The page is driven
like a person would (type, send, wait, click "download original size"); no cookies are read.
"""
from __future__ import annotations

import asyncio
import json
import re
import time

from flow_driver import OUT, Flow, FlowError

GEMINI = "https://gemini.google.com/app"
RX_DOWNLOAD = re.compile(r"transferir imagem no tamanho original|baixar imagem em tamanho original|"
                         r"download (full[- ]size|original size) image", re.I)
BOX = "rich-textarea [contenteditable=true]"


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

    async def generate_image(self, prompt: str, aspect: str = "16:9", timeout_s: int = 240) -> dict:
        """Ask Gemini (Nano Banana) for one image and save the original-size file."""
        page = self.page
        await self._open_chat()
        buttons = page.get_by_role("button", name=RX_DOWNLOAD)
        before = await buttons.count()
        await page.locator(BOX).first.click()
        await page.keyboard.type(f"Generate an image ({aspect} aspect ratio): {prompt}")
        await page.keyboard.press("Enter")
        deadline = time.monotonic() + timeout_s
        while await buttons.count() <= before:
            if time.monotonic() > deadline:
                said = (await self._last_response_text())[:300]
                raise FlowError("O Gemini não devolveu imagem" + (f". Resposta: {said}" if said else "."))
            await page.wait_for_timeout(2000)
        await page.wait_for_timeout(1500)
        OUT.mkdir(parents=True, exist_ok=True)
        async with page.expect_download(timeout=60000) as info:
            await buttons.last.click()
        dl = await info.value
        ext = (dl.suggested_filename.rsplit(".", 1)[-1] or "png").lower()
        slug = re.sub(r"[^a-z0-9]+", "_", prompt.lower())[:40].strip("_") or "gemini"
        path = OUT / f"{time.strftime('%Y%m%d-%H%M%S')}_gemini_{slug}.{ext}"
        await dl.save_as(path)
        return {"files": [str(path)], "chat_url": page.url.split("?")[0]}


async def _cli() -> None:
    import sys
    args = sys.argv[1:]
    aspect = args.pop(0) if args and re.fullmatch(r"\d+:\d+", args[0]) else "16:9"
    async with Gemini() as g:
        print(json.dumps(await g.generate_image(" ".join(args), aspect=aspect), ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(_cli())
