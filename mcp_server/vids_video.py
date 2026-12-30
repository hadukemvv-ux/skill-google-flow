"""Vídeo com IA no Google Vids, do comando ao MP4, numa chamada só.

Os nomes dos botões vêm da tela real em português, lida em 27/12/2026, e da ajuda oficial
(https://support.google.com/docs/answer/16143507). Qualquer botão que não apareça para a chamada ANTES do envio. A própria tela
mostra quantos segundos restam no mês e quantos a geração vai usar: os dois são conferidos antes do clique. O histórico do painel some quando a aba fecha, então o clipe é baixado e inserido na mesma sessão.
"""
from __future__ import annotations

import base64
import re
import time
from pathlib import Path

import menu
import pastas
from flow_driver import Flow, FlowError, _load_state, _update

RX_TAB = re.compile(r"^\s*(criar|create)\s*$", re.I)
RX_CONFIG = re.compile(r"^(defini[cç][oõ]es de gera|configura[cç][oõ]es de gera|generation settings)", re.I)
RX_DURATION = re.compile(r"dura[cç][aã]o|duration", re.I)
RX_ONE = re.compile(r"^(x|×)?1( varia[cç][aã]o| variation)?$", re.I)
RX_LEFT = re.compile(r"(\d[\d.,]*)\s*(?:segundos?|seg\.?|seconds?|secs?\.?)\s*(?:restantes?|remaining|left)", re.I)
RX_USES = re.compile(r"(?:vai usar|will use)\s*(\d+)\s*(?:seg|sec)", re.I)
RX_ORIENT = {"16:9": re.compile(r"horizontal|paisagem|landscape|16:9", re.I), "9:16": re.compile(r"vertical|retrato|portrait|9:16", re.I)}
RX_INGREDIENTS = re.compile(r"ingredientes|ingredients", re.I)
RX_UPLOAD = re.compile(r"carregar|fazer upload|upload", re.I)
RX_GENERATE = re.compile(r"^\s*(gerar|generate)( (v[ií]deo|clipe|video|clip))?\s*$", re.I)
RX_INSERT = re.compile(r"^\s*(inserir|insert)\s*$", re.I)
RX_PAID = re.compile(r"cr[eé]ditos? de ia|ai credits?|comprar|buy|fazer upgrade|upgrade", re.I)
RX_LIMIT = re.compile(r"[^.\n]*(atingiu|esgotou|esgotad|hit your limit|limit reached)[^.\n]*", re.I)
RX_REFUSED = re.compile(r"[^.\n]*(n[aã]o foi poss[ií]vel gerar|n[aã]o conseguimos|can't generate|couldn't generate|pol[ií]tica|policy)[^.\n]*", re.I)
RESOLUCOES = ("720p", "1080p")
JS_VIDEOS = """() => [...document.querySelectorAll('[role=complementary] video, aside video')]
  .map(v => v.currentSrc || v.src || (v.querySelector('source') || {}).src || '').filter(Boolean)"""
JS_FETCH = """async src => { const b = await (await fetch(src)).blob();
  return await new Promise((ok, no) => { const f = new FileReader(); f.onerror = no;
    f.onload = () => ok(f.result.split(',')[1]); f.readAsDataURL(b); }); }"""


def conferir(aspect: str, segundos: int, resolucao: str, references: list[str] | None) -> None:
    if aspect not in RX_ORIENT:
        raise FlowError("Vídeo no Vids só aceita 16:9 ou 9:16.")
    if type(segundos) is not int or not menu.VIDS_MIN <= segundos <= menu.VIDS_MAX:
        raise FlowError(f"segundos deve ser de {menu.VIDS_MIN} a {menu.VIDS_MAX}.")
    if resolucao not in RESOLUCOES:
        raise FlowError("resolucao deve ser 720p ou 1080p.")
    if len(references or []) > menu.VIDS_REFERENCIAS:
        raise FlowError(f"O Vids aceita de 0 a {menu.VIDS_REFERENCIAS} fotos.")
    for r in references or []:
        if not Path(r).expanduser().is_file():
            raise FlowError(f"Referência não encontrada: {r}")


RX_TEMPO = re.compile(r"(?<![\d.,/])\d{1,2}(?:[.,]\d+)?\s*(?:-|–|to|a|até)\s*(\d{1,2}(?:[.,]\d+)?)\s*(?:s\b|sec|seg)", re.I)


def conferir_ritmo(prompt: str, segundos: int) -> None:
    """A command timed for a longer clip makes the camera and the action rush, as the first real clip showed."""
    fim = max((float(x.replace(",", ".")) for x in RX_TEMPO.findall(prompt)), default=0)
    if fim > segundos:
        raise FlowError(f"O ritmo do comando vai até {fim:g} s e o vídeo tem {segundos} s. O ritmo deve ser reescrito para caber em 0-{segundos} s, "
                        "com uma ação só e câmera quase parada se for curto. Nada enviado.")


def saldo(segundos: int) -> dict:
    v = menu.vids(_load_state())
    if segundos > v["restam"]:
        raise FlowError(f"Sem margem no Vids: restam {v['restam']} de {v['limite']} segundos pela contagem local. Renova {v['renova']}. Nada enviado.")
    return v


def gasto(segundos: int) -> str:
    v = menu.vids(_load_state())
    resta = (f"{segundos} dos {v['restam']} segundos que restavam na última leitura da tela" if v["lido"] else
             f"{segundos} segundos. O plano dá {v['limite']} por mês, e o saldo real só aparece na tela do Vids, conferida antes do envio")
    return (f"Estimado: {resta}. Renova {v['renova']}.")


class VidsVideo:
    """Steps on an open Vids editor page. `enviado` turns true right before the only click that spends."""

    def __init__(self, page, ctx=None):
        self.p, self.ctx, self.enviado, self.restam = page, ctx, False, None

    async def _side(self):
        import vids_driver
        return await vids_driver.panel(self.p, "video")

    async def _need(self, locator, nome: str, timeout: int = 8000):
        try:
            await locator.first.wait_for(timeout=timeout)
        except Exception:
            raise FlowError(f"O Vids não mostrou {nome}. Nada enviado.") from None
        return locator.first

    async def preparar(self, prompt: str, aspect: str, segundos: int, resolucao: str, references: list[str] | None) -> dict:
        """Fill everything and read it back. Sends nothing."""
        p, side = self.p, await self._side()
        tab = side.get_by_role("tab", name=RX_TAB)
        if await tab.count():
            await tab.first.click()
            await p.wait_for_timeout(400)
        field = await self._need(side.get_by_role("textbox"), "a caixa de comando")
        if references:
            for f in references:
                await (await self._need(side.get_by_role("button", name=RX_INGREDIENTS), "o botão Ingredientes")).click()
                await p.wait_for_timeout(500)
                item = p.get_by_role("menuitem", name=RX_UPLOAD).or_(p.get_by_role("button", name=RX_UPLOAD))
                async with p.expect_file_chooser(timeout=10000) as chooser:
                    await (await self._need(item, "a opção de carregar foto")).click()
                await (await chooser.value).set_files(str(Path(f).expanduser()))
                await p.wait_for_timeout(3500)
        config = await self._need(side.get_by_role("button", name=RX_CONFIG), "as definições do vídeo")
        await config.click()
        dialog = await self._need(p.get_by_role("dialog", name=RX_CONFIG), "o quadro de definições")
        await self._radio(dialog, RX_ORIENT[aspect], "o formato " + aspect)
        await self._radio(dialog, RX_ONE, "1 variação")
        await self._resolucao(dialog, resolucao)
        slider = await self._need(dialog.get_by_role("slider", name=RX_DURATION), "a duração")
        for _ in range(3):  # the dialog redraws after each choice and can drop or delay a key
            await slider.focus()
            await p.keyboard.press("Home")
            for _ in range(segundos - menu.VIDS_MIN):
                await p.keyboard.press("ArrowRight")
            await p.wait_for_timeout(500)
            lido = await slider.evaluate("e => e.getAttribute('aria-valuenow') ?? e.value")
            if lido and float(lido) == segundos:
                break
        if not lido or float(lido) != segundos:
            raise FlowError(f"Não consegui escolher {segundos} s no Vids, a tela mostra {lido}. Nada enviado.")
        await p.wait_for_timeout(400)
        tela = " ".join((await dialog.inner_text()).split())
        usa, restam = RX_USES.search(tela), RX_LEFT.search(tela)
        if not usa or int(usa.group(1)) != segundos:
            raise FlowError(f"O Vids não mostrou que vai usar {segundos} segundos. Nada enviado.")
        self.restam = int(re.sub(r"\D", "", restam.group(1))) if restam else None
        if self.restam is None:
            raise FlowError("Cota indisponível no Vids: a tela não mostrou os segundos restantes. Nada enviado.")
        if self.restam < segundos:
            raise FlowError(f"Sem margem no Vids: restam {self.restam} segundos no mês. Nada enviado.")
        await p.keyboard.press("Escape")
        await p.wait_for_timeout(400)
        await field.fill(prompt)
        await self._conferir_texto(field, prompt)
        aviso = await side.inner_text()
        if m := RX_LIMIT.search(aviso):
            raise FlowError("Sem margem no Vids. A tela diz: " + m.group(0).strip()[:200] + ". Nada enviado.")
        gerar = await self._need(side.get_by_role("button", name=RX_GENERATE), "o botão Gerar")
        for _ in range(10):  # it wakes up a moment after the text is typed
            if await gerar.is_enabled():
                break
            await p.wait_for_timeout(300)
        else:
            raise FlowError("O botão Gerar do Vids não ficou disponível. Nada enviado.")
        rotulo = (await config.get_attribute("aria-label") or await config.inner_text() or "").strip()[:160]
        if resolucao not in rotulo or not RX_ORIENT[aspect].search(rotulo) or not re.search(rf"\b{segundos} s", rotulo):
            raise FlowError(f"Não consegui escolher as definições do Vids, a tela mostra: {rotulo}. Nada enviado.")
        return {"definicoes_na_tela": rotulo, "segundos_restantes": self.restam, "vai_usar": segundos}

    async def preparar_de_novo(self, *args) -> dict:
        """A new document can redraw the panel mid-way. Filling it sends nothing, so one more try is safe."""
        from playwright.async_api import TimeoutError as Demorou
        try:
            return await self.preparar(*args)
        except Demorou:
            if self.enviado or args[-1]:  # references would be uploaded twice
                raise
            await self.p.keyboard.press("Escape")
            await self.p.wait_for_timeout(2000)
            return await self.preparar(*args)

    async def _radio(self, dialog, rx, nome: str) -> None:
        alvo = await self._need(dialog.get_by_role("radio", name=rx), nome)
        if not await alvo.is_checked():
            await alvo.click()
            await self.p.wait_for_timeout(300)
        if not await alvo.is_checked():
            raise FlowError(f"Não consegui escolher {nome} no Vids. Nada enviado.")

    async def _resolucao(self, dialog, resolucao: str) -> None:
        """The dialog shows the current value on a button that opens a short list."""
        p, qual = self.p, re.compile(rf"^\s*{resolucao}\b", re.I)
        atual = await self._need(dialog.get_by_role("button", name=re.compile(r"^\s*\d{3,4}p\b", re.I)), "a resolução")
        if qual.search(await atual.inner_text()):
            return
        await atual.click()
        await p.wait_for_timeout(500)
        for papel in ("menuitemradio", "menuitem", "option", "radio"):
            alvo = p.get_by_role(papel, name=qual)
            if await alvo.count():
                await alvo.last.click()
                await p.wait_for_timeout(400)
                break
        if not qual.search(await atual.inner_text()):
            raise FlowError(f"Não consegui escolher a resolução {resolucao} no Vids. Nada enviado.")

    @staticmethod
    async def _conferir_texto(field, prompt: str) -> None:
        if " ".join((await field.evaluate("e => e.value ?? e.innerText")).split()) != prompt:
            raise FlowError("Comando divergente. Nada enviado.")

    async def gerar(self, prompt: str, timeout_s: int = 900) -> str:
        """The single paid click, then wait for a clip that was not there before. Returns its address."""
        p, side = self.p, await self._side()
        await self._conferir_texto(side.get_by_role("textbox").first, prompt)
        botao = side.get_by_role("button", name=RX_GENERATE).last
        if RX_PAID.search(await botao.inner_text()) or await p.get_by_role("dialog").filter(has_text=RX_PAID).count():
            raise FlowError("O Vids pede crédito ou compra: abortei para não gastar. Nada enviado.")
        antes = set(await p.evaluate(JS_VIDEOS))
        try:
            await botao.click(trial=True, timeout=5000)
        except Exception:
            raise FlowError("O botão Gerar do Vids não ficou disponível para o clique. Nada enviado.") from None
        self.enviado = True
        await botao.click()
        fim = time.monotonic() + timeout_s
        while time.monotonic() < fim:
            await p.wait_for_timeout(700)
            novos = [v for v in await p.evaluate(JS_VIDEOS) if v not in antes]
            if novos:
                return novos[-1]
            tela = await side.inner_text()
            if m := (RX_REFUSED.search(tela) or RX_LIMIT.search(tela)):
                raise FlowError("O Vids não gerou o vídeo: " + m.group(0).strip()[:200])
        raise FlowError(f"O vídeo do Vids não ficou pronto em {timeout_s} s. O pedido JÁ FOI ENVIADO.")

    async def baixar(self, src: str) -> bytes | None:
        try:
            if src.startswith("http") and self.ctx:
                r = await self.ctx.request.get(src, timeout=120000)
                data = await r.body() if r.ok else b""
            else:
                data = base64.b64decode(await self.p.evaluate(JS_FETCH, src))
            return data if data[4:8] == b"ftyp" else None
        except Exception:
            return None

    async def inserir(self) -> bool:
        """Keep the clip in the document, because the panel forgets it when the tab closes."""
        import vids_driver
        try:
            await self.p.get_by_role("complementary").get_by_role("button", name=RX_INSERT).last.click(timeout=8000)
            await vids_driver.saved(self.p)
            return True
        except Exception:
            return False


async def gerar_video(prompt: str, aspect: str, segundos: int, resolucao: str, references: list[str] | None, documento: str,
                      so_conferir: bool = False) -> dict:
    """Open or create the document, prepare, send once, save the MP4 and leave the clip in the document."""
    import vids_driver
    async with Flow(True) as f:
        p = f.page
        tempos, t0 = {}, time.monotonic()
        def marca(fase):
            nonlocal t0
            tempos[fase], t0 = round(time.monotonic() - t0, 1), time.monotonic()
        import mapa
        formato = "vertical" if aspect == "9:16" else "horizontal"
        documento = documento or mapa.continuar("Google Vids", formato)
        await vids_driver.open_doc(p, documento)
        if not documento:
            await vids_driver.role(p, "button", "Crie um vídeo " + ("vertical" if aspect == "9:16" else "horizontal")).click()
            await p.get_by_text("Vídeo em branco", exact=True).click()
            await vids_driver.step(p, dict(acao="nome", valor=mapa.nome() if mapa.ligado() else f"{pastas.project()} {time.strftime('%d-%m %H%M')}"), False)
        link = vids_driver.target(p.url).split("?")[0]
        if mapa.ligado():  # now, not at the end: if this fails, the retry reuses this document instead of leaving an empty one
            mapa.guardar_lugar("Google Vids", link, formato, aplicado=True)
        v = VidsVideo(p, f.ctx)
        marca("abrir")
        try:
            pronto = await v.preparar_de_novo(prompt, aspect, segundos, resolucao, references)
            if so_conferir:
                return {"tela": "vids_video", "envios": 0, "pronta": True, "documento": link, **pronto}
            marca("preparar")
            src = await v.gerar(prompt)
            marca("google")
            data = await v.baixar(src)
            marca("baixar")
            preso = await v.inserir()
            marca("guardar_no_documento")
        except Exception as e:
            e.enviado, e.documento = v.enviado, link
            raise
        finally:
            if v.restam is not None or v.enviado:
                with _update() as state:
                    if v.restam is not None:
                        menu.ler_vids(state, v.restam)
                    if v.enviado:
                        menu.anotar_vids(state, segundos)
        out = {"documento": link, "no_documento": preso, "tempos_s": tempos, **pronto}
        if data:
            slug = re.sub(r"[^a-z0-9]+", "_", prompt.lower())[:40].strip("_") or "vids"
            out["files"] = [str(pastas.guardar(pastas.out_dir("video"), f"{time.strftime('%Y%m%d-%H%M%S')}_vids_{slug}", "mp4", data))]
        elif preso:
            out["files"] = [str(await vids_driver.exportar(p))]
            out["aviso"] = "Baixei pela exportação do documento. Se ele tinha outras cenas, elas vieram juntas."
        else:
            raise FlowError(f"O vídeo do Vids ficou pronto, mas não consegui baixar. O pedido JÁ FOI ENVIADO. Documento: {link}")
        try:
            import creations
            creations.capture("Google Vids", "generate_video", {"prompt": prompt}, out, link)
        except Exception:
            pass  # the file is saved: the catalog must not hide it
        mapa.anotar("Google Vids", "video", prompt, references, out, link)
        return out
