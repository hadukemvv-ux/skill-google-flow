"""Drive Google Flow (flow.google.com) through a real, logged-in Edge profile.

The Google login is done once by the user in a normal Edge window opened on the
same profile (see `open_login_window`). This module only reuses that session.
Every generation goes through the page's own reCAPTCHA, so it must run in a real
browser; nothing here tries to hide automation or get around that check.
"""
from __future__ import annotations

import asyncio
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
OUT = Path(os.environ.get("GOOGLE_FLOW_MCP_OUT", Path.home() / "Downloads" / "google-flow"))
FLOW = "https://flow.google.com"
EDGE_PATHS = [
    Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe",
    Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Microsoft/Edge/Application/msedge.exe",
]

# UI labels are localized; accept Portuguese (PT/BR) and English.
RX_NEW_PROJECT = re.compile(r"novo projeto|new project", re.I)
# The prompt bar's settings button; the page header also has a plain "Definições"/"Settings" button.
RX_SETTINGS_TRIGGER = re.compile(r"acionador de defini|settings trigger|generation settings", re.I)
RX_PROMPT = re.compile(r"o que quer criar|o que voc[eê] quer criar|what do you want to create", re.I)
RX_IMAGE_TAB = re.compile(r"\b(imagem|image)\b", re.I)
RX_COST = re.compile(r"usar\s+(\d+)\s*cr[ée]ditos?|use\s+(\d+)\s*credits?", re.I)


class FlowError(RuntimeError):
    """A problem the agent should report to the user as-is."""


def _load_state() -> dict:
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save_state(state: dict) -> None:
    HOME.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def _edge() -> Path:
    for p in EDGE_PATHS:
        if p.exists():
            return p
    raise FlowError("Microsoft Edge não encontrado.")


def open_login_window() -> str:
    """Open a plain (non-automated) Edge on the MCP profile so the user can sign in."""
    PROFILE.mkdir(parents=True, exist_ok=True)
    subprocess.Popen([str(_edge()), f"--user-data-dir={PROFILE}", "--no-first-run", FLOW])
    return (f"Abri o Edge no perfil do MCP ({PROFILE}). Faça login no Google e abra o Flow; "
            "depois FECHE essa janela do Edge antes de usar as outras ferramentas.")


def _signed_urls(text: str, kind: str) -> list[str]:
    # The URL sits inside a JSON string nested in another JSON string, so "=" and "&"
    # arrive as = / \\u003d (one or more backslashes).
    text = re.sub(r"\\+u003d", "=", text)
    text = re.sub(r"\\+u0026", "&", text)
    return list(dict.fromkeys(re.findall(rf"https://flow-content\.google/{kind}/[^\"\\\s]+", text)))


def _hidden() -> bool:
    return os.environ.get("GOOGLE_FLOW_MCP_SHOW", "0") != "1"


class Flow:
    """One browser session. Use as `async with Flow() as f: ...`."""

    def __init__(self, headless: bool | None = None):
        # Headless by default (no window, no taskbar icon). GOOGLE_FLOW_MCP_HEADLESS=0 shows a
        # browser kept off-screen; GOOGLE_FLOW_MCP_SHOW=1 on top of that puts it on screen.
        self.headless = headless if headless is not None else os.environ.get("GOOGLE_FLOW_MCP_HEADLESS", "1") != "0"
        self._pw = None
        self.ctx: BrowserContext | None = None
        self.page: Page | None = None
        self.credits: int | None = None
        self.resets_at: int | None = None

    async def __aenter__(self) -> "Flow":
        if not PROFILE.exists():
            raise FlowError("Perfil não configurado: rode a ferramenta de login primeiro.")
        self._pw = await async_playwright().start()
        args = ["--no-first-run"]
        if not self.headless and _hidden():
            args.append("--window-position=-32000,-32000")  # keep the window off-screen
        try:
            self.ctx = await self._pw.chromium.launch_persistent_context(
                str(PROFILE), channel="msedge", headless=self.headless, args=args,
                viewport={"width": 1280, "height": 800}, accept_downloads=True)
        except Exception as e:  # profile in use by the login window, usually
            await self._pw.stop()
            raise FlowError(f"Não consegui abrir o perfil do Edge ({e.__class__.__name__}). "
                            "Feche a janela de login do Edge e tente de novo.") from e
        self.page = self.ctx.pages[0] if self.ctx.pages else await self.ctx.new_page()
        self.page.on("response", self._watch_quota)
        return self

    async def __aexit__(self, *exc) -> None:
        if self.ctx:
            await self.ctx.close()
        if self._pw:
            await self._pw.stop()

    async def _watch_quota(self, r: Response) -> None:
        if "rpcids=nzlxg" in r.url or "rpcids=eb1hJf" in r.url:
            try:
                body = await r.text()
                m = re.search(r'"(?:nzlxg|eb1hJf)","\[(?:null,)?(\d+)', body)
                if m:
                    self.credits = int(m.group(1))
                t = re.search(r'"nzlxg","\[[^"]*\[(\d{10}),', body)
                if t:
                    self.resets_at = int(t.group(1))
            except Exception:
                pass

    # ---------- navigation ----------
    async def open_project(self) -> str:
        page = self.page
        state = _load_state()
        pid = state.get("project_id")
        await page.goto(f"{FLOW}/project/{pid}" if pid else FLOW, wait_until="domcontentloaded")
        await page.wait_for_load_state("networkidle", timeout=30000)
        if "accounts.google.com" in page.url or page.url.rstrip("/").endswith("/about"):
            raise FlowError("Não está logado no Flow neste perfil: rode a ferramenta de login.")
        if "/project/" not in page.url:
            await page.get_by_text(RX_NEW_PROJECT).first.click()
            await page.wait_for_url(re.compile(r"/project/[0-9a-f-]{36}"), timeout=30000)
            pid = re.search(r"/project/([0-9a-f-]{36})", page.url).group(1)
            state["project_id"] = pid
            _save_state(state)
        await page.get_by_role("textbox", name=RX_PROMPT).wait_for(timeout=30000)
        return page.url

    async def _cost_shown(self) -> int:
        """Credit cost printed in the open settings panel ("A geração vai usar N créditos")."""
        txt = await self.page.evaluate("() => document.body.innerText")
        m = RX_COST.search(txt)
        return int(next(g for g in m.groups() if g)) if m else -1

    async def ensure_image_mode(self, aspect: str = "16:9", count: int = 1, resolution: str = "2K") -> int:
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
        # Options live in radio groups; scope to them so item cards ("16:9" etc.) are not hit.
        groups = page.locator("[role=radiogroup]")
        for label in (aspect, resolution.upper(), f"x{count}"):
            opt = groups.get_by_role("radio", name=label, exact=True)
            if await opt.count():
                await opt.first.click()
                await page.wait_for_timeout(250)
        checked = await image_tab.get_attribute("aria-checked")
        cost = await self._cost_shown()
        await page.keyboard.press("Escape")
        if checked != "true":
            raise FlowError("Não consegui trocar o Flow para o modo Imagem.")
        return cost

    # ---------- actions ----------
    async def generate_image(self, prompt: str, aspect: str = "16:9", count: int = 1,
                             resolution: str = "2K", timeout_s: int = 180) -> dict:
        await self.open_project()
        cost = await self.ensure_image_mode(aspect, count, resolution)
        if cost != 0:
            raise FlowError(f"O Flow diz que esta geração custaria {cost} créditos; esperado 0 para imagem. Abortei.")
        page = self.page
        box = page.get_by_role("textbox", name=RX_PROMPT)
        await box.click()
        await box.fill("")
        await page.keyboard.type(prompt)
        async with page.expect_response(lambda r: "rpcids=ogiZ0b" in r.url, timeout=timeout_s * 1000) as info:
            await page.locator("button[type=submit]").last.click()
        resp = await info.value
        body = await resp.text()
        urls = _signed_urls(body, "image")
        if not urls:
            snippet = re.sub(r"\s+", " ", body)[:300]
            raise FlowError(f"O Flow não devolveu imagem (HTTP {resp.status}). Resposta: {snippet}")
        return {"files": await self._download(urls, prompt, "jpg"), "credits_cost": 0}

    async def _download(self, urls: list[str], prompt: str, ext: str) -> list[str]:
        OUT.mkdir(parents=True, exist_ok=True)
        slug = re.sub(r"[^a-z0-9]+", "_", prompt.lower())[:40].strip("_") or "flow"
        stamp = time.strftime("%Y%m%d-%H%M%S")
        saved = []
        for i, url in enumerate(urls, 1):
            r = await self.ctx.request.get(url)
            if not r.ok:
                raise FlowError(f"Falha ao baixar o arquivo gerado (HTTP {r.status}).")
            path = OUT / f"{stamp}_{slug}_{i}.{ext}"
            path.write_bytes(await r.body())
            saved.append(str(path))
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


async def _cli() -> None:
    import sys
    cmd = sys.argv[1] if len(sys.argv) > 1 else "quota"
    if cmd == "login":
        print(open_login_window())
        return
    async with Flow() as f:
        if cmd == "quota":
            print(json.dumps(await f.quota(), ensure_ascii=False))
        elif cmd == "image":
            print(json.dumps(await f.generate_image(" ".join(sys.argv[2:])), ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(_cli())
