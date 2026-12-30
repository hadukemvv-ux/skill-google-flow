"""Why a Gemini video failed: what was chosen on the screen before the send, and what the page received. Reads only, never types or sends.

Nothing here carries the request, the answer, account data, links or keys: only button names, call names, numbers and short words.
"""
from __future__ import annotations

import json
import re

# Buttons around the message box, from the nearest known container. The typed text is not a button, so it never comes along.
JS_CAIXA = """() => {
  const c = document.querySelector('rich-textarea [contenteditable=true]'); if (!c) return null;
  let r = c.closest('input-area-v2, input-container'); if (!r) { r = c; for (let i = 0; i < 9 && r.parentElement; i++) r = r.parentElement; }
  return [...r.querySelectorAll('button,[role=button],[role=combobox],mat-chip')].filter(e => e.getClientRects().length).map(e => {
    const n = ((e.getAttribute('aria-label') || '') + ' | ' + (e.innerText || '')).replace(/\\s+/g, ' ').trim().slice(0, 70);
    const s = ['aria-pressed', 'aria-checked', 'aria-disabled'].filter(a => e.hasAttribute(a)).map(a => a.slice(5) + '=' + e.getAttribute(a));
    return [n, ...s].join(' ; '); }).slice(0, 25); }"""
RX_CODIGO = re.compile(r'BardErrorInfo\\*"\s*,\s*\[\s*(\d+)')
RX_CHAMADA = re.compile(r"StreamGenerate|batchexecute")


def codigos(corpo: str) -> list[int]:
    """Error numbers Gemini sends beside an answer that failed."""
    return sorted({int(n) for n in RX_CODIGO.findall(corpo or "")})


def partes(corpo: str) -> list:
    """The JSON blocks of a batchexecute or StreamGenerate answer, with the inner JSON strings opened."""
    out = []
    for linha in (corpo or "").splitlines():
        if linha.startswith("[["):
            try:
                out.append(_abrir(json.loads(linha)))
            except ValueError:
                pass
    return out


def _abrir(x):
    if isinstance(x, list):
        return [_abrir(i) for i in x]
    if isinstance(x, str) and x[:1] in "[{" and len(x) > 1:
        try:
            return _abrir(json.loads(x))
        except ValueError:
            return x
    return x


def folhas(x, caminho: str = "", pedido: str = "") -> list[str]:
    """`path=value` for numbers and short words. A long text, an address, an e-mail, a key or an id shows only its size."""
    if isinstance(x, (list, dict)):
        pares = x.items() if isinstance(x, dict) else enumerate(x)
        return [f for k, v in pares for f in folhas(v, f"{caminho}.{k}" if caminho else str(k), pedido)]
    if x is None:
        return []
    if isinstance(x, str):
        t = " ".join(x.split())
        if not t:
            return []
        if len(t) > 60 or "://" in t or "@" in t or re.fullmatch(r"(?=.*\d)[\w\-+/=.]{12,}", t):
            return [f"{caminho}=<{len(t)}>"]
        return [f"{caminho}={t}"]
    return [f"{caminho}={x}"]


class Escuta:
    """Keeps the answers of the calls that carry a conversation, from the moment it is made. Only numbers and call names leave it."""

    def __init__(self, page):
        self.page, self.corpos, self.vistas = page, [], []
        page.on("response", self._guardar)

    async def _guardar(self, r) -> None:
        try:
            if not RX_CHAMADA.search(r.url) or r.request.resource_type not in ("xhr", "fetch"):
                return
            rpc = re.search(r"rpcids=([\w,]+)", r.url)
            nome = rpc.group(1) if rpc else "StreamGenerate"
            self.vistas.append(f"{nome} {r.status}")
            self.corpos.append((nome, await r.text()))
        except Exception:
            pass  # observing must never break the page being observed

    def parar(self) -> None:
        self.page.remove_listener("response", self._guardar)

    def resumo(self) -> dict:
        envio = [n for n in self.vistas if n.startswith("StreamGenerate")]
        return {"envio": envio[-3:], "codigos_de_erro": sorted({c for _, corpo in self.corpos for c in codigos(corpo)})}


async def caixa(page) -> list[str]:
    try:
        return await page.evaluate(JS_CAIXA) or []
    except Exception:
        return []


def conversa(corpos: list, ident: str) -> dict:
    """The calls that brought this conversation, as `path=value` lines, to compare one that worked with one that failed."""
    out = {}
    for nome, corpo in corpos:
        if ident in corpo and nome != "StreamGenerate":
            linhas = [f for p in partes(corpo) if ident in json.dumps(p) for f in folhas(p)]
            if len(linhas) > len(out.get(nome, [])):
                out[nome] = linhas[:350]
    return out
