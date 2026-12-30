"""Narração, música e imagem do Google Vids, do texto ao arquivo, numa chamada só.

Nomes de botões e comportamento lidos na tela real em 27/12/2026, até o botão de gerar. O que aparece depois dele vem da ajuda
oficial (https://support.google.com/docs/answer/16855124 e /16091479). Botão que não aparece para a
chamada ANTES do envio. O Vids não tem "baixar" para som: o arquivo sai do próprio áudio que a página recebe ou, em documento
novo, da exportação do vídeo. A imagem fica só no documento, porque a ajuda diz que ela é para uso apenas no Slides e no Vids.
"""
from __future__ import annotations

import asyncio
import base64
import re
import shutil
import subprocess
import time
from pathlib import Path

import endpoints
import menu
import pastas
from flow_driver import Flow, FlowError, _update
from vids_video import JS_FETCH, RX_INSERT, RX_LIMIT, RX_PAID, RX_REFUSED

NOMES = {"narracao": "a narração", "musica": "a música", "imagem": "a imagem"}
RX_NARRAR = re.compile(r"^\s*(inserir narra[cç][aã]o|insert voiceover)\s*$", re.I)
RX_NARRADA = re.compile(r"^\s*(atualizar narra[cç][aã]o|update voiceover)\s*$", re.I)
RX_CRIAR = re.compile(r"^\s*(gerar|criar|generate|create)( (m[uú]sica|can[cç][aã]o|imagem|imagens|song|music|image|images))?\s*$", re.I)
RX_SEM_VOZ = re.compile(r"instrumental|sem (?:voz|vocal|canto|letra)|no (?:vocals?|voice|singing)|without vocals?", re.I)
RX_VAZIA = re.compile(r"n[aã]o tem objetos|has no objects|no objects", re.I)
RX_OUVIR = re.compile(r"reproduzir|ouvir|\bplay\b", re.I)
RX_DURACAO = {"30s": re.compile(r"^\s*30\s*(s\b|seg|sec)|clipe|clip", re.I), "completa": re.compile(r"completa|full", re.I)}
RX_FORMATO = {"1:1": re.compile(r"quadrad|square|1:1", re.I), "16:9": re.compile(r"horizontal|paisagem|panor|wide|16:9", re.I),
              "9:16": re.compile(r"vertical|retrato|tall|9:16", re.I)}
RX_RESTAM = re.compile(r"(\d+)\s*(?:m[uú]sicas?|can[cç][oõ]es|can[cç][aã]o|clipes?|imagens|imagem|gera[cç][oõ]es|songs?|clips?|images?|generations?)\s*(?:restantes?|remaining|left)", re.I)
RX_CARTAO = re.compile(r"^(.{2,40}?)\s*·\s*((?:tom|pitch)\b.*|.*\b(?:tom|pitch))$", re.I)  # "Português (Brasil) · Tom grave"
RX_ETIQUETA = re.compile(r"\[([^\[\]]{1,40})\]")
MAX_TEXTO = {"narracao": 2500, "musica": 2500, "imagem": 4000}
MINIMO_S = {"30s": 25, "completa": 60}
JS_AUDIOS = """() => [...document.querySelectorAll('audio')]
  .map(a => a.currentSrc || a.src || (a.querySelector('source') || {}).src || '').filter(Boolean)"""
JS_IMAGENS = """() => [...document.querySelectorAll('[role=complementary] img, aside img')]
  .filter(i => i.complete && i.naturalWidth >= 200).map(i => i.currentSrc || i.src).filter(Boolean)"""
JS_LIVRE = """b => { const r = b.getBoundingClientRect(), e = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
  return !!e && (e === b || b.contains(e)); }"""


def tipo_de_audio(data: bytes) -> str | None:
    """By content, so an error page never becomes an audio file."""
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "wav"
    if data[:3] == b"ID3" or (len(data) > 2 and data[0] == 0xFF and data[1] & 0xE6 == 0xE2):  # MPEG layer III frame
        return "mp3"
    if data[:4] == b"OggS":
        return "ogg"
    return "m4a" if data[4:8] == b"ftyp" else None


def _rodar(*args) -> subprocess.CompletedProcess:
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)


def duracao(path) -> float | None:
    try:
        return round(float(_rodar("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)).stdout), 1)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def extrair(video: Path, destino: Path) -> bool:
    """The sound track exactly as exported, no new encoding."""
    try:
        r = _rodar("ffmpeg", "-v", "error", "-n", "-i", str(video), "-vn", "-c:a", "copy", str(destino))
        return r.returncode == 0 and destino.is_file() and destino.stat().st_size > 1000
    except (OSError, subprocess.SubprocessError):
        return False


def acaba_falando(path) -> bool:
    """Sound right up to the last instant: the scene may have ended before the voice did."""
    try:
        m = re.search(r"max_volume: (-?[\d.]+|-inf) dB", _rodar("ffmpeg", "-hide_banner", "-sseof", "-0.2", "-i", str(path), "-af", "volumedetect", "-f", "null", "-").stderr)
        return bool(m) and m[1] != "-inf" and float(m[1]) > -30
    except (OSError, subprocess.SubprocessError):
        return False


def conferir(tipo: str, texto: str, opcao: str) -> str:
    limpo = " ".join((texto or "").split())
    if not limpo:
        raise FlowError("Comando vazio. Nada enviado.")
    if len(limpo) > MAX_TEXTO[tipo]:
        raise FlowError(f"O texto deve ser de até {MAX_TEXTO[tipo]} caracteres. Tem {len(limpo)}. Nada enviado.")
    if tipo == "narracao" and re.search("[\U0001F000-\U0001FAFF\u2600-\u27BF]", limpo):
        raise FlowError("Texto inválido: a narração do Vids não aceita emoji. Nada enviado.")
    if tipo == "narracao" and re.search(r"[\[\]]", RX_ETIQUETA.sub("", limpo)):
        raise FlowError("Etiqueta de emoção mal fechada. Use [animado] ou parecido, com até 40 letras. Nada enviado.")
    if tipo == "narracao" and not re.search(r"\w", RX_ETIQUETA.sub("", limpo)):
        raise FlowError("Texto inválido: só há etiqueta, falta o que falar. Nada enviado.")
    if tipo == "musica" and opcao not in RX_DURACAO:
        raise FlowError("duracao deve ser 30s ou completa. Nada enviado.")
    if tipo == "imagem" and opcao not in RX_FORMATO:
        raise FlowError("aspect deve ser 1:1, 16:9 ou 9:16. Nada enviado.")
    return limpo


class Som:
    """Steps on an open Vids editor. `enviado` turns true right before the only click that generates."""

    def __init__(self, page, tipo: str, ctx=None):
        self.p, self.tipo, self.ctx, self.enviado, self.restam = page, tipo, ctx, False, None
        self._inseria, self._mudou_em, self._abre, self._nova, self._linha = False, None, None, None, ""
        self.rede = endpoints.Rede(page)
        self._inserido = False  # the document accepted the media (insertmedia answered well)
        self._sons: list[bytes] = []  # whole files, taken from the page's own answers from the click on
        self._chegou = asyncio.Event()
        self._tarefas: set = set()

    async def _side(self):
        import vids_driver
        return await vids_driver.panel(self.p, self.tipo)

    async def _need(self, locator, nome: str):
        try:
            await locator.first.wait_for(timeout=8000)
        except Exception:
            raise FlowError(f"O Vids não mostrou {nome}. Nada enviado.") from None
        return locator.first

    async def _campo(self, side):
        if self.tipo == "narracao":
            return side.get_by_role("form", name="Scripts", exact=True)
        return side.get_by_role("textbox")

    async def _confere_texto(self, campo, texto: str) -> None:
        if " ".join((await campo.first.evaluate("e => e.value ?? e.innerText")).split()) != texto:
            raise FlowError("Comando divergente. Nada enviado.")

    async def preparar(self, texto: str, opcao: str) -> dict:
        """Fill the panel and read it back. Sends nothing. opcao: voice, song length or picture shape."""
        side, extra = await self._side(), {}
        campo = await self._need(await self._campo(side), "a caixa de texto d" + NOMES[self.tipo])
        if self.tipo == "narracao":
            await self._voz(side, opcao)
        else:
            await self._opcao(side, opcao)
            if self.tipo == "musica":
                extra["instrumental"] = await self._instrumental(side, bool(RX_SEM_VOZ.search(texto)))
            await self._fechar_quadro(side)
        await self._escrever(campo, texto)
        await self._confere_texto(campo, texto)
        tela = await side.inner_text()
        if m := RX_RESTAM.search(tela):
            self.restam = int(m[1])
        if self.restam == 0 or (m := RX_LIMIT.search(tela)):
            raise FlowError(f"Sem margem no Vids para {NOMES[self.tipo]} neste mês. Nada enviado.")
        botao = await self._botao(side)
        for _ in range(15):  # it wakes up a moment after the text is typed
            if await botao.is_enabled():
                break
            await self.p.wait_for_timeout(300)
        else:
            raise FlowError("O botão de gerar do Vids não ficou disponível. Nada enviado.")
        if not await self._livre(botao):
            raise FlowError("O botão de gerar do Vids não ficou disponível: outro quadro está por cima dele. Nada enviado.")
        return {"opcao_na_tela": opcao, **extra, "restam_no_mes": self.restam if self.restam is not None else "não sei, a tela não mostrou"}

    async def _escrever(self, campo, texto: str) -> None:
        """Real keys: the image panel ignores a text that is only pasted into its field."""
        teclado = self.p.keyboard
        await campo.click()
        await teclado.press("Control+a")
        await teclado.press("Backspace")
        await teclado.insert_text(texto[:-1])
        await teclado.type(texto[-1])
        await self.p.wait_for_timeout(700)
        if "[" in texto and await self.p.locator("[role=menu]:visible, [role=listbox]:visible").count():
            await teclado.press("Escape")  # the list of tags opens by itself on "["
            await self.p.wait_for_timeout(300)
        if not await (await self._botao(await self._side())).is_enabled():
            await teclado.press("Control+a")
            await teclado.press("Backspace")
            await teclado.type(texto, delay=4)
            await self.p.wait_for_timeout(700)

    async def _botao_voz(self, side):
        """The button that opens the voices. When it is missing, the error says which buttons the panel has."""
        botao = side.get_by_role("button", name=re.compile(r"^\s*((alterar|mudar|trocar|escolher|selecionar)( a)? voz|change voice)\b", re.I))
        try:
            await botao.first.wait_for(timeout=15000)
            return botao.first
        except Exception:
            nomes = await side.get_by_role("button").evaluate_all("l => l.map(b => (b.getAttribute('aria-label') || b.innerText).trim().slice(0, 40))")
            raise FlowError("O Vids não mostrou o botão Alterar voz. Nada enviado. Botões do painel: " + "; ".join(n for n in nomes if n)[:300]) from None

    async def _voz(self, side, voz: str) -> None:
        """Keep the voice when the panel already shows it. Otherwise search for it in the dialog of cards."""
        p, erro = self.p, FlowError(f"Não consegui escolher a voz {voz} no Vids. Nada enviado.")
        mostra = re.compile(rf"(?m)^\s*{re.escape(voz)}\s*$", re.I)
        abre = await self._botao_voz(side)
        for _ in range(6):  # the name shows up a moment after the panel
            if mostra.search(await side.inner_text()):
                return
            await p.wait_for_timeout(500)
        await abre.click()
        quadro = await self._need(p.get_by_role("dialog").filter(has_text=re.compile("voz|voice", re.I)), "a lista de vozes")
        try:
            busca = quadro.locator("input[type=text], input[type=search], input:not([type])")
            if await busca.count():
                await busca.first.fill(voz)
                await p.wait_for_timeout(900)
            await quadro.get_by_text(re.compile(rf"^\s*{re.escape(voz)}\s*$", re.I)).first.click(timeout=6000)
            await quadro.get_by_role("button", name=re.compile(r"^\s*(selecionar|select)\s*$", re.I)).click(timeout=6000)
            for _ in range(10):
                await p.wait_for_timeout(400)
                if mostra.search(await side.inner_text()):
                    return
        except Exception:
            pass
        await p.keyboard.press("Escape")
        raise erro

    async def vozes(self, filtro: str) -> list[dict]:
        """Names in the dialog of voices, reading the list to the end. Chooses nothing."""
        p, side = self.p, await self._side()
        await self._need(await self._campo(side), "o painel de narração")  # the voice comes after the text box
        await (await self._botao_voz(side)).click()
        quadro = await self._need(p.get_by_role("dialog").filter(has_text=re.compile("voz|voice", re.I)), "a lista de vozes")
        if filtro:
            await quadro.locator("input[type=text], input[type=search], input:not([type])").first.fill(filtro)
            await p.wait_for_timeout(900)
        achadas, parado = {}, 0
        caixa = await quadro.bounding_box()
        await p.mouse.move(caixa["x"] + caixa["width"] / 2, caixa["y"] + caixa["height"] * 0.6)
        for _ in range(80):
            linhas = [x.strip() for x in (await quadro.inner_text()).splitlines() if x.strip()]
            antes = len(achadas)
            for nome, detalhe in zip(linhas, linhas[1:]):
                if (m := RX_CARTAO.match(detalhe)) and not RX_CARTAO.match(nome):
                    achadas[nome, m[1]] = {"voz": nome, "idioma": m[1], "tom": m[2]}
            parado = parado + 1 if len(achadas) == antes else 0
            if parado == 3:
                break
            await p.mouse.wheel(0, 500)
            await p.wait_for_timeout(250)
        await p.keyboard.press("Escape")
        return list(achadas.values())

    async def _instrumental(self, side, sem_voz: bool) -> str:
        """The switch sits in the same box as the length. The wording of the request decides it."""
        nome = re.compile("^instrumental$", re.I)
        if sem_voz and not await self.p.get_by_role("switch", name=nome).or_(self.p.get_by_role("checkbox", name=nome)).count():
            abre = side.get_by_role("button", name=re.compile("|".join(r.pattern for r in RX_DURACAO.values()), re.I))
            if await abre.count():  # the length was already right, so the box was never opened
                self._abre = abre.first
                await self._abre.click()
                await self.p.wait_for_timeout(500)
        for papel in ("switch", "checkbox", "button"):
            chave = self.p.get_by_role(papel, name=nome)
            if not await chave.count():
                continue
            async def ligada():
                estado = await chave.first.evaluate("e => e.getAttribute('aria-checked') ?? e.getAttribute('aria-pressed') ?? String(!!e.checked)")
                return estado == "true"
            if await ligada() != sem_voz:
                await chave.first.click()
                await self.p.wait_for_timeout(400)
            if await ligada() == sem_voz:
                return "ligado" if sem_voz else "desligado"
        return "não confirmado, só pelo texto do pedido"

    async def _livre(self, botao) -> bool:
        await botao.scroll_into_view_if_needed()
        return await botao.evaluate(JS_LIVRE)

    async def _fechar_quadro(self, side) -> None:
        """The box of options stays open on top of the button that generates."""
        p, botao = self.p, await self._botao(side)
        for tentativa in range(3):
            if await self._livre(botao):
                return
            if tentativa == 0 and self._abre is not None:
                await self._abre.click()  # the same button opens and closes it
            elif tentativa == 1:
                await p.keyboard.press("Escape")
            else:
                await side.get_by_role("heading").first.click()
            await p.wait_for_timeout(600)

    async def _botao(self, side):
        rx = RX_NARRAR if self.tipo == "narracao" else RX_CRIAR
        return await self._need(side.get_by_role("button", name=rx), "o botão de gerar")

    async def _opcao(self, side, opcao: str) -> None:
        """The panel shows the current value on a button that opens a short list, or as radios."""
        p, rx = self.p, (RX_DURACAO if self.tipo == "musica" else RX_FORMATO)[opcao]
        todos = [r for r in (RX_DURACAO if self.tipo == "musica" else RX_FORMATO).values()]
        qualquer = re.compile("|".join(f"(?:{r.pattern})" for r in todos) + ("|formato|propor[cç]|aspect" if self.tipo == "imagem" else ""), re.I)

        async def marcado():
            for papel in ("radio", "tab"):
                x = side.get_by_role(papel, name=rx)
                if await x.count() and "true" in (await x.first.get_attribute("aria-checked"), await x.first.get_attribute("aria-selected")):
                    return True
            x = side.get_by_role("button", name=qualquer)
            if not await x.count():
                return False
            nome = f"{await x.first.get_attribute('aria-label') or ''} {await x.first.inner_text()}"
            return bool(rx.search(nome.strip()) or rx.search((await x.first.inner_text()).strip()))
        if await marcado():
            return
        abre = side.get_by_role("button", name=qualquer)
        if not await side.get_by_role("radio", name=rx).count() and not await side.get_by_role("tab", name=rx).count():
            self._abre = await self._need(abre, "a escolha de duração" if self.tipo == "musica" else "a escolha de formato")
            await self._abre.click()
            await p.wait_for_timeout(500)
        for papel in ("radio", "tab", "menuitemradio", "menuitem", "option", "button"):
            alvo = p.get_by_role(papel, name=rx)
            if await alvo.count():
                await alvo.last.click()
                await p.wait_for_timeout(400)
                break
        if not await marcado():
            await p.keyboard.press("Escape")
            await p.wait_for_timeout(300)
            if not await marcado():
                raise FlowError(f"Não consegui escolher {opcao} no Vids. Nada enviado.")

    def _escutar(self, r) -> None:
        if r.status == 200 and (endpoints.nome(r.request.method, r.url) or "").endswith("/insertmedia"):
            self._inserido = True
        tipo = (r.headers.get("content-type") or "").lower()
        if r.status in (200, 206) and (tipo.startswith("audio/") or r.request.resource_type == "media"
                                       or (tipo.startswith("application/octet-stream") and r.request.resource_type in ("fetch", "xhr"))):
            t = asyncio.ensure_future(self._pegar(r))
            self._tarefas.add(t)
            t.add_done_callback(self._tarefas.discard)

    async def _pegar(self, r) -> None:
        """The file straight from the answer, the moment it arrives. A player that asked for a part gets the whole file asked for."""
        try:
            self._aceitar(await self._buscar(r.url) if r.status == 206 else await r.body())
        except Exception:
            pass

    def _aceitar(self, dados: bytes | None) -> None:
        if dados and len(dados) > 2000 and tipo_de_audio(dados):
            self._sons.append(dados)
            self._chegou.set()

    async def _pausa(self, s: float) -> None:
        """Wait, but no longer than the sound takes to arrive."""
        if self._sons:
            await asyncio.sleep(min(s, 0.4))
            return
        try:
            await asyncio.wait_for(self._chegou.wait(), s)
        except asyncio.TimeoutError:
            pass

    async def gerar(self, texto: str, timeout_s: int = 420) -> None:
        """The single click that generates, then wait until the panel shows the result."""
        p, side = self.p, await self._side()
        await self._confere_texto(await self._campo(side), texto)
        botao = await self._botao(side)
        if RX_PAID.search(await botao.inner_text()) or await p.get_by_role("dialog").filter(has_text=RX_PAID).count():
            raise FlowError("O Vids pede crédito ou compra: abortei para não gastar. Nada enviado.")
        linha = p.locator("#timeline-container")
        antes = self._linha = await linha.aria_snapshot() if await linha.count() else ""
        try:  # everything Playwright waits for is checked here, so a covered button never counts as sent
            await botao.click(trial=True, timeout=5000)
        except Exception:
            raise FlowError("O botão de gerar do Vids não ficou disponível para o clique. Nada enviado.") from None
        self.audios, self.fotos = set(await p.evaluate(JS_AUDIOS)), set(await p.evaluate(JS_IMAGENS))
        self._inseria = await self._inserir_pronto(side)
        p.on("response", self._escutar)
        self.rede.marcar()
        self.enviado = True
        await botao.click()
        fim = time.monotonic() + timeout_s
        while time.monotonic() < fim:
            await self._pausa(0.8)
            if self.tipo == "narracao":
                mudou = await linha.count() and await linha.aria_snapshot() != antes
                if mudou and self._mudou_em is None:
                    self._mudou_em = time.monotonic()
                if await side.get_by_role("button", name=RX_NARRADA).count() or (mudou and self._sons):
                    return
                if self._mudou_em and time.monotonic() - self._mudou_em > 20:  # in the scene for a while and no refusal
                    return
            elif self.tipo == "imagem":
                # the panel keeps loading its own examples, so a new picture alone proves nothing
                novas = [x for x in await p.evaluate(JS_IMAGENS) if x not in self.fotos and re.match(r"blob:|data:|https://[^/]*googleusercontent", x)]
                if novas or (not self._inseria and await self._inserir_pronto(side)):
                    self._nova = novas[-1] if novas else None
                    return
            elif self._sons or set(await p.evaluate(JS_AUDIOS)) - self.audios or (not self._inseria and await self._inserir_pronto(side)):
                return
            tela = await side.inner_text()
            if m := (RX_REFUSED.search(tela) or RX_LIMIT.search(tela)):
                raise FlowError(f"O Vids não gerou {NOMES[self.tipo]}: " + m[0].strip()[:200])
        raise FlowError(f"O Vids não ficou pronto em {timeout_s} s com {NOMES[self.tipo]}. O pedido JÁ FOI ENVIADO.")

    async def retrato(self) -> str:
        """Names of the controls on the screen, for whoever has to find out why a step stopped."""
        import vids_driver
        try:
            partes = [await x.aria_snapshot(timeout=3000) for x in [self.p.get_by_role("complementary").first, *(await self.p.get_by_role("dialog").all())[:2]]]
            return "\n".join(l for l in vids_driver.clean("\n".join(partes)).splitlines() if "- img" not in l and "- 'img" not in l)[:3500]
        except Exception:
            return ""

    async def _inserir_pronto(self, side) -> bool:
        b = side.get_by_role("button", name=RX_INSERT)
        return bool(await b.count()) and await b.last.is_enabled()

    async def audio(self) -> bytes | None:
        """The sound the page itself received. Pressing play and exporting are only for a page that never fetched it."""
        for src in set(await self.p.evaluate(JS_AUDIOS)) - self.audios:
            self._aceitar(await self._buscar(src))
        if not self._sons:
            await self._pausa(2)
        if not self._sons:
            ouvir = (await self._side()).get_by_role("button", name=RX_OUVIR)
            if await ouvir.count():
                try:
                    await ouvir.last.click(timeout=4000)
                    await self._pausa(8)
                except Exception:
                    pass
        return max(self._sons, key=len) if self._sons else None

    async def _buscar(self, src: str) -> bytes | None:
        try:
            if src.startswith("http") and self.ctx:
                r = await self.ctx.request.get(src, timeout=120000)
                return await r.body() if r.ok else None
            return base64.b64decode(await self.p.evaluate(JS_FETCH, src))
        except Exception:
            return None

    async def guardar_no_documento(self) -> bool:
        """The panel forgets what it made when the tab closes, so it goes into the scene."""
        import vids_driver
        try:
            if self.tipo != "narracao":  # the narration click already inserts it
                side = await self._side()
                if self.tipo == "imagem" and self._nova and not await self._inserir_pronto(side):
                    for foto in await side.locator("img").all():
                        if await foto.evaluate("i => i.currentSrc || i.src") == self._nova:
                            await foto.click(timeout=5000)
                            break
                    await self.p.wait_for_timeout(1500)
                self._inserido = False  # only what comes after this click counts
                await self.p.get_by_role("button", name=RX_INSERT).last.click(timeout=8000)
            await vids_driver.saved(self.p)
            linha = self.p.locator("#timeline-container")
            if not await linha.count():
                return True
            for _ in range(20):  # saved is not proof: the scene has to show something new
                # A scene with only sound may go on saying it has no objects. There the proof is the document accepting the media
                # (seen on 29/12/2026: the document grew by the size of the sound and the scene text gave no sign).
                if self.tipo != "imagem" and self._inserido:
                    return True
                agora = await linha.aria_snapshot()
                if agora != self._linha and not RX_VAZIA.search(agora):
                    return True
                await self.p.wait_for_timeout(500)
            return False
        except Exception:
            return False


async def listar_vozes(filtro: str, documento: str = "") -> dict:
    import vids_driver
    async with Flow(True) as f:
        p = f.page
        await vids_driver.open_doc(p, documento)
        if not documento:
            await vids_driver.role(p, "button", "Crie um vídeo horizontal").click()
            await p.get_by_text("Vídeo em branco", exact=True).click()
            await vids_driver.step(p, dict(acao="nome", valor="lista de vozes"), False)
        achadas = await Som(p, "narracao", f.ctx).vozes(filtro)
        return {"envios": 0, "filtro": filtro, "quantidade": len(achadas), "vozes": achadas, "documento": vids_driver.target(p.url).split("?")[0]}


async def criar(tipo: str, texto: str, opcao: str, documento: str = "", so_conferir: bool = False) -> dict:
    import vids_driver
    inicio = time.monotonic()
    async with Flow(True) as f:
        p, t0 = f.page, time.monotonic()
        fila = float(f.fila_s)  # another session of the skill was using the browser
        tempos = {"fila": round(fila, 1), "navegador": round(t0 - inicio - fila, 1)}
        def marca(fase):
            nonlocal t0
            tempos[fase], t0 = round(time.monotonic() - t0, 1), time.monotonic()
        import mapa
        documento = documento or mapa.continuar("Google Vids")  # sound fits a document of any shape
        await vids_driver.open_doc(p, documento)
        if not documento:
            await vids_driver.role(p, "button", "Crie um vídeo horizontal").click()
            await p.get_by_text("Vídeo em branco", exact=True).click()
            await vids_driver.step(p, dict(acao="nome", valor=mapa.nome() if mapa.ligado() else f"{pastas.project()} {tipo} {time.strftime('%d-%m %H%M')}"), False)
        link = vids_driver.target(p.url).split("?")[0]
        if mapa.ligado():
            mapa.guardar_lugar("Google Vids", link, "" if documento else "horizontal", aplicado=True)
        s = Som(p, tipo, f.ctx)
        marca("abrir")
        try:
            pronto = await s.preparar(texto, opcao)
            marca("preparar")
            if so_conferir:
                return {"tela": "vids_" + tipo, "envios": 0, "pronta": True, "documento": link, "tempos_s": tempos, **pronto}
            await s.gerar(texto)
            marca("google")
            data = None if tipo == "imagem" else await s.audio()
            marca("baixar")
            preso = await s.guardar_no_documento()
            marca("guardar_no_documento")
        except Exception as e:
            e.enviado, e.documento = s.enviado, link
            e.tela = await s.retrato()
            e.rede = s.rede.novas() if s.enviado else []
            raise
        finally:
            if s.restam is not None or s.enviado:
                with _update() as state:
                    menu.anotar_som(state, tipo + ("_30s" if opcao == "30s" else ""), s.restam, s.enviado)
        out = {"documento": link, "no_documento": preso, **pronto, "chamadas_do_envio": s.rede.novas(), "tempos_s": tempos, "files": []}
        if tipo == "imagem":
            if not preso:
                raise _enviado("A imagem do Vids ficou pronta, mas não consegui pôr no documento. O pedido JÁ FOI ENVIADO.", link)
            mapa.anotar("Google Vids", tipo, texto, None, out, link)
            out["aviso"] = "A imagem ficou no documento. O Google só permite usar essas imagens no Vids e no Slides, então não baixo o arquivo."
            return out
        nome = f"{time.strftime('%Y%m%d-%H%M%S')}_vids_{tipo}_" + (re.sub(r"[^a-z0-9]+", "_", pastas.slug(texto))[:36].strip("_") or "som")
        pasta = pastas.out_dir("musica" if tipo == "musica" else "audio")
        exportado = False
        if data:
            arquivo = pastas.guardar(pasta, nome, tipo_de_audio(data), data)
        elif preso and not documento and shutil.which("ffmpeg"):  # a new document holds only this sound
            video = await vids_driver.exportar(p)
            marca("exportar")
            arquivo, exportado = pastas.livre(pasta / (nome + ".m4a")), True
            if extrair(video, arquivo):
                video.unlink(missing_ok=True)
            else:
                raise _enviado(f"O som do Vids ficou pronto, mas não consegui baixar. O pedido JÁ FOI ENVIADO. Vídeo exportado: {video}", link)
        else:
            raise _enviado("O som do Vids ficou pronto, mas não consegui baixar. O pedido JÁ FOI ENVIADO. "
                           + ("Está no documento." if preso else "Confira o documento."), link)
        out.update(files=[str(arquivo)], duracao_s=duracao(arquivo), baixado_por="exportação do documento" if exportado else "áudio da página")
        curta = tipo == "musica" and out["duracao_s"] is not None and out["duracao_s"] < MINIMO_S[opcao]
        if curta or (exportado and acaba_falando(arquivo)):
            out["aviso"] = "O arquivo pode ter vindo cortado, porque a cena do documento é mais curta que o som. O som inteiro está no documento."
        try:
            import creations
            creations.capture("Google Vids", "generate_" + tipo, {"prompt": texto}, out, link)
        except Exception:
            pass  # the file is saved: the catalog must not hide it
        return out


def _enviado(msg: str, link: str) -> FlowError:
    e = FlowError(msg)
    e.enviado, e.documento = True, link
    return e


def register(mcp, previa=None) -> None:
    """previa turns the answer into the shape that lets the client send the file to the chat."""
    import vids_driver

    async def _tudo(tipo, texto, opcao, documento, executar, conferir_tela, extra):
        import consent, erros
        try:
            limpo = conferir(tipo, texto, opcao)
            link = vids_driver.target(documento) if documento else ""
        except (ValueError, FlowError) as e:
            return erros.explicar(str(e), False)
        gasto = menu.gasto_som(tipo, opcao)
        plano = dict(servico="Google Vids", documento=link or "novo", projeto=pastas.project(), gasto_previsto=gasto, **extra)
        if not executar and not conferir_tela:
            return dict(dry_run=True, envios=0, texto_final=limpo, **plano, proximo="Se a pessoa já pediu, repita com executar=true.")
        t0 = time.monotonic()
        try:
            if not conferir_tela:
                pastas.require_project()
                menu.esquecer_leitura()
                await consent.ask("Vids generate_" + tipo, dict(destino=link or "documento novo", comando=limpo, gasto=gasto, **extra))
            autorizar = round(time.monotonic() - t0, 1)
            r = await criar(tipo, limpo, opcao, link, so_conferir=conferir_tela)
            r["tempos_s"] = {"autorizar": autorizar, **r["tempos_s"], "total": round(time.monotonic() - t0, 1)}
            if conferir_tela:
                return r
            r = {**r, **extra, "gasto_previsto": gasto}
            if tipo == "narracao" and RX_ETIQUETA.search(limpo) and r["files"]:
                import tts
                sobra = await asyncio.to_thread(tts._extra_words, Path(r["files"][0]), limpo, None, True)
                r["etiquetas"] = "não conferidas no som" if sobra is None else "não foram lidas em voz alta" if len(sobra) < 2 else "ouça antes de usar: pode ter lido a etiqueta em voz alta"
            return previa(r) if previa and r["files"] else r
        except Exception as e:
            enviado = getattr(e, "enviado", False)
            msg = str(e) if isinstance(e, (ValueError, FlowError)) else f"Falha inesperada ({type(e).__name__}): " + (str(e).splitlines() or [""])[0][:200]
            if enviado and "JÁ FOI ENVIADO" not in msg and "não gerou" not in msg:
                msg += " O pedido JÁ FOI ENVIADO."
            r = erros.explicar(msg, enviado)
            if getattr(e, "documento", ""):
                r["documento"] = e.documento
            if enviado:  # names only: tells whether the page really talked to Google after the click
                r["chamadas_do_envio"] = getattr(e, "rede", [])
            if getattr(e, "tela", ""):
                r["tela"] = e.tela
            if r["enviado"] == erros.SIM:
                r["o_que_fazer"] = "Abra o documento e confira a cena. Se o som ou a imagem estiver lá, use vids_exportar. Não gere de novo sem a pessoa decidir."
            return r

    @mcp.tool()
    async def vids_vozes(filtro: str = "Português (Brasil)", documento: str = "") -> dict:
        """Lista as vozes de narração do Google Vids com idioma e tom, sem gerar nada. São mais de 200, com sotaques regionais.
        filtro: nome, idioma ou região, como o campo de busca do Vids. Vazio traz todas, e demora mais.
        documento: link de um Vids que já existe. Vazio cria um documento em branco no Drive só para abrir a lista."""
        import erros
        try:
            return await listar_vozes(" ".join(filtro.split())[:60], vids_driver.target(documento) if documento else "")
        except (ValueError, FlowError) as e:
            return erros.explicar(str(e), False)
        except Exception as e:
            return erros.explicar(f"Falha inesperada ({type(e).__name__}): " + (str(e).splitlines() or [""])[0][:200], False)

    @mcp.tool()
    async def vids_gerar_narracao(texto: str, voz: str = "Mata", documento: str = "", executar: bool = False, conferir_tela: bool = False) -> list | dict:
        """Narração com IA no Google Vids, salva como arquivo de áudio na pasta do projeto. Sem limite no AI Pro e sem chave de API.
        texto: até 2.500 caracteres, sem emoji, exatamente o que será falado. Aceita marcas como [sussurrando].
        voz: nome na lista do Vids. Brasileiras vistas na tela: Mata (tom médio), Lix (agudo), Riko e Wesi (grave). Outras em vids_vozes.
        Emoção: etiqueta entre colchetes antes do trecho, no texto, como [animado], [sussurrando] ou [pausa curta].
        documento: link de um Vids para pôr a narração na cena dele. Vazio cria um documento privado novo no Drive.
        executar=false só mostra o plano. conferir_tela=true preenche tudo e para antes de gerar, mas cria o documento."""
        return await _tudo("narracao", texto, voz.strip() or "Mata", documento, executar, conferir_tela, dict(voz=voz.strip() or "Mata"))

    @mcp.tool()
    async def vids_gerar_musica(comando: str, duracao: str = "30s", documento: str = "", executar: bool = False, conferir_tela: bool = False) -> list | dict:
        """Música com IA no Google Vids (Lyria), salva na pasta de músicas do projeto. Usa a franquia mensal do Vids.
        comando: estilo, instrumentos, ritmo, clima e se tem voz. Não cite artista, marca nem música existente.
        duracao: 30s ou completa, perto de 3 minutos. documento, executar e conferir_tela como em vids_gerar_narracao."""
        return await _tudo("musica", comando, duracao, documento, executar, conferir_tela, dict(duracao=duracao))

    @mcp.tool()
    async def vids_gerar_imagem(comando: str, aspect: str = "16:9", documento: str = "", executar: bool = False, conferir_tela: bool = False) -> dict:
        """Imagem com IA dentro de um documento do Google Vids. NÃO baixa o arquivo: o Google só permite usar essas imagens no Vids e
        no Slides. Para um arquivo de imagem use gemini_generate_image ou flow_generate_image. aspect: 1:1, 16:9 ou 9:16.
        documento, executar e conferir_tela como em vids_gerar_narracao."""
        return await _tudo("imagem", comando, aspect, documento, executar, conferir_tela, dict(aspect=aspect))
