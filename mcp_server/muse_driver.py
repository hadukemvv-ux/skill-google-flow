"""Drive Muse (muse.ai, Meta's agent) in the same dedicated Edge profile used for Flow and Gemini.

The Meta login is done once by the user in the normal Edge window opened by `muse_login`
(same profile, so one window serves Google and Meta). Muse has no generation form: everything
is a request typed to the agent in a conversation. This module does what a person would do:
open a new parallel conversation, attach the references, type the request, wait for the media
card, open it and press Save. It never answers a Muse approval card by itself.

Mapped by hand on 2026-12-11 (pt-BR interface, free plan). Labels are localized; PT and EN
are accepted. Nothing here is an official API, and Meta can change the page at any time.
"""
from __future__ import annotations

import re
import time
from pathlib import Path

import pastas
from flow_driver import Flow, FlowError

MUSE = "https://muse.ai/"
LIBRARY_VIDEO = "https://muse.ai/library/media?view=video"
LIBRARY_IMAGE = "https://muse.ai/library/media?view=image"

RX_BOX = re.compile(r"^\s*(mensagem|message)\s*$", re.I)
RX_ATTACH = re.compile(r"anexar arquivo|attach (a )?file", re.I)
RX_ATTACH_ITEM = re.compile(r"carregar|enviar|upload|do (computador|dispositivo)|from (computer|device)|arquivo|file", re.I)
RX_THREADS = re.compile(r"^\s*(conversas|conversations|threads)\s*$", re.I)
RX_NEW_THREAD = re.compile(r"nova conversa paralela|new parallel (conversation|thread)|nova conversa|new conversation", re.I)
RX_OPEN_VIDEO = re.compile(r"^\s*(abrir v[ií]deo (animado|gerado)|open (animated|generated) video)\b", re.I)
RX_OPEN_IMAGE = re.compile(r"^\s*(abrir imagem gerada|open generated image)\b", re.I)
RX_MORE = re.compile(r"mais op[cç][oõ]es|more options", re.I)
RX_SAVE = re.compile(r"^\s*(salvar|save|baixar|download)\s*$", re.I)
RX_PLAY = re.compile(r"reproduzir v[ií]deo|play video", re.I)
RX_SETTINGS = re.compile(r"^\s*(configura[cç][oõ]es|settings)\s*$", re.I)
RX_SETTINGS_ITEM = re.compile(r"^\s*(configura[c\u00e7][o\u00f5]es|settings)\b", re.I)  # menu item, may end in its shortcut
RX_GENERAL = re.compile(r"^\s*(geral|general)\s*$", re.I)
# Muse stops on an approval card for connector actions (e.g. writing to Google Drive).
RX_APPROVAL = re.compile(r"^\s*(sempre permitir|always allow)\s*$", re.I)
RX_REFUSED = re.compile(
    r"n[aã]o (posso|consigo|vou) (criar|gerar|fazer)|n[aã]o [eé] poss[ií]vel (criar|gerar)|"
    r"limite (de uso|semanal|atingido)|cota (esgotada|acabou)|I can(no|')t (create|generate|make)|"
    r"usage limit|limit reached", re.I)
RX_DRIVE_DONE = re.compile(r"salvo no google drive|saved (it )?to (your )?google drive|salvei no (seu )?google drive", re.I)
RX_LOGIN = re.compile(r"^\s*(entrar|log ?in|sign in|continuar com|continue with)\b", re.I)

UGC_FIELDS = {
    "produto": "o produto exato, com marca, cor e tamanho (ex.: 'organizador de geladeira acrílico transparente, 4 divisórias')",
    "diferencial": "o motivo de comprar, que a solução precisa deixar claro sem palavras (ex.: 'carrega "
                   "de 0 a 50% em 30 min', 'cabo trançado que não quebra na ponta')",
    "pessoa": "quem aparece: idade aproximada, estilo, roupa (adulto; nada de criança)",
    "cena": "onde e quando, com os objetos em volta: mesa de cabeceira de quarto à noite, celular no "
            "travesseiro, abajur ao lado...",
    "luz": "padrão: luz natural do ambiente, sem cara de estúdio (ex.: abajur amarelo à noite, janela de manhã)",
    "acao": "o que acontece, em ordem: abre a geladeira bagunçada, encaixa o organizador, mostra o antes e depois",
    "fala": "as palavras exatas entre aspas, em português do Brasil, que cabem em ~10 s (até ~25 palavras)",
    "tom": "jeito de falar: animado, sincero, surpreso, sussurrando...",
    "camera": "padrão: celular na mão, vertical, selfie ou POV, um pouco tremido, sem cara de comercial",
    "som": "padrão: som ambiente claro dos objetos, sem música; ou diga a música (estilo, volume)",
    "manter": "o que não pode mudar das referências: logo, embalagem, cor",
    "evitar": "o que não pode aparecer: texto na tela, marca d'água, dedos extras, outra marca",
    "gancho": "roteiro 0-2 s: a imagem que faz parar de rolar (padrão: abre já no problema, em close e em movimento)",
    "problema": "roteiro 2-5 s: a dor do dia a dia, mostrada sem palavras (padrão: 3 s inteiros da dor que o produto resolve, com impaciência)",
    "solucao": "roteiro 5-8 s: o produto resolvendo (padrão: usa `acao`; entra no lugar do problema, câmera parada no mesmo enquadramento)",
    "fecho": "roteiro 8-10 s: o fim que dá vontade de comprar (padrão: resultado arrumado, produto inteiro em foco, gesto de satisfação)",
    "roteiro": "'livre' desliga o roteiro de venda padrão (o vídeo segue só `acao`); em texto livre, escreva 'sem roteiro' ou 'roteiro: livre'",
    "partes": "roteiro parcial para emendar clipes: lista (ou 'gancho,problema') das partes deste clipe, que se espalham pelos 10 s; ex.: clipe 1 ['gancho','problema'], clipe 2 ['solucao','fecho']",
}
UGC_REQUIRED = ("produto", "diferencial", "pessoa", "cena", "acao")
SCRIPT_FIELDS = ("gancho", "problema", "solucao", "fecho")
MIN_WORDS = 20

# Default sales script for affiliate UGC (Shopee/TikTok) when the request brings none. It is told
# only through images and ambient sound, so it works with no speech and no text on screen.
# Tuned on the 2026-12-10 test (video 20261210-234232): the problem lasted ~1 s, the before/after
# came as a camera move, no sound was perceived and labels came misspelled.
DEFAULT_SCRIPT = {
    "gancho": ("já começa em movimento, em close, no momento do problema: algo falha, cai, escorrega "
               "ou some, ou uma mão entra rápido no quadro. Nada de abertura parada, logo ou "
               "apresentação"),
    "problema": ("dura {dur} segundos inteiros (não corte antes): a dor do dia a dia que este produto "
                 "resolve, bem visível e sem palavras, com o que já está na cena (o objeto que falha, "
                 "a mão que tenta e não consegue), e um gesto de impaciência; o problema ocupa o quadro"),
    "solucao": ("o produto{produto} entra NO MESMO LUGAR do problema e resolve na hora{acao}. Câmera "
                "parada no mesmo enquadramento do problema: nada de corte, zoom, giro ou mudança de "
                "ângulo; o antes e o depois acontecem no mesmo quadro, só muda o que o produto resolve"),
    "fecho": ("o resultado em destaque, o produto inteiro e nítido no centro, um gesto de satisfação "
              "(a mão ajeita, alisa ou dá dois toquinhos) e o último quadro parado e limpo, como se "
              "desse vontade de ter um igual"),
}
# With a first frame the hook cannot jump to a close-up: it starts in the picture it was given.
GANCHO_ANCHORED = ("já começa em movimento, no enquadramento da imagem inicial: algo cai, escorrega ou "
                   "some, ou uma mão entra rápido no quadro. Nada de abertura parada, logo "
                   "ou apresentação")
# Muse makes at most 10 s per generation; the problem gets the most time (2026-12-10 request).
CLIP_S = 10
SCRIPT_DUR = {"gancho": 2, "problema": 3, "solucao": 3, "fecho": 2}
SCRIPT_TIMES = {"gancho": "0-2 s", "problema": "2-5 s", "solucao": "5-8 s", "fecho": "8-10 s"}
SCRIPT_LABELS = {"gancho": "Gancho", "problema": "Problema", "solucao": "Solução", "fecho": "Fecho"}
SOUND_RULE = ("Som ambiente claro e audível do começo ao fim, alto o bastante para se ouvir no celular: "
              "os sons reais do que está sendo mexido na cena (objetos batendo, o clique de um encaixe, "
              "uma gaveta abrindo, o aviso do celular). Sem fala e sem música.")
SOUND_RULE_SPEECH = "Som ambiente claro e audível por baixo da fala (os sons reais do que está sendo mexido)."
LABEL_RULE = ("Rótulos, etiquetas e embalagens que aparecerem: em português do Brasil, escritos "
              "corretamente, sem letras inventadas (é escrita do próprio objeto, não legenda na tela).")
NO_SPEECH_RULE = ("Sem fala, sem narração e sem texto ou legenda na tela: a história é contada pelas "
                  "imagens, pelos gestos e pelo som ambiente.")
# A clip that is one piece of a sequence (spec.partes): it must end open, or start mid-story.
OPEN_END_RULE = ("Este vídeo é um trecho de uma sequência: termine no meio da história, sem fechamento, "
                 "com a câmera no mesmo enquadramento e o último quadro nítido, sem borrão de movimento "
                 "(o próximo vídeo começa exatamente dele).")
CONTINUE_RULE = ("Este vídeo continua um anterior: não abra com gancho nem recomece a cena; siga a ação "
                 "de onde ela parou.")

# Attached images: the first frame first, then each reference with its role named in the request.
REF_ROLES = {
    "produto": "Produto: copie exatamente forma, cor, material, tamanho e detalhes",
    "cenario": "Cenário: mesmo móvel, mesma parede, mesma luz e mesmos objetos",
    "pessoa": "Pessoa: mesma pele, mãos, roupa e jeito",
    "estilo": "Estilo: só o jeito de filmar, a luz e as cores; não copie o conteúdo",
    "referencia": "Referência",
}
_ROLE_ALIASES = {"product": "produto", "cenário": "cenario", "scene": "cenario", "set": "cenario",
                 "person": "pessoa", "style": "estilo", "reference": "referencia", "referência": "referencia",
                 "": "referencia"}
FIRST_FRAME_RULE = ("A imagem 1 é o PRIMEIRO QUADRO exato deste vídeo: o vídeo começa nela, com o mesmo "
                    "enquadramento, a mesma posição da câmera, a mesma luz e os mesmos objetos nos "
                    "mesmos lugares. Não recrie, não troque e não reorganize a cena; só continue o "
                    "movimento a partir dela. Câmera parada nesse enquadramento do começo ao fim, sem "
                    "corte e sem zoom.")
FIRST_FRAME_CAMERA = "celular parado no enquadramento da imagem inicial, sem zoom e sem corte"


def _ref_entry(item) -> tuple[str, str, str]:
    """(file, role, note) from a path or {"arquivo"|"file"|"path", "papel"|"role", "nota"}."""
    if isinstance(item, dict):
        f = str(item.get("arquivo") or item.get("file") or item.get("path") or "").strip()
        role = str(item.get("papel") or item.get("role") or "").strip().lower()
        note = str(item.get("nota") or item.get("note") or item.get("descricao") or "").strip()
    else:
        f, role, note = str(item).strip(), "", ""
    if not f:
        raise FlowError("Referência sem arquivo: use {\"arquivo\": caminho, \"papel\": produto|cenario|pessoa|estilo}.")
    role = _ROLE_ALIASES.get(role, role)
    if role not in REF_ROLES:
        raise FlowError(f"Papel de referência desconhecido: {role!r}. Use: {', '.join(REF_ROLES)}.")
    return f, role, note


def attachment_plan(references=None, imagem_inicial: str | None = None) -> tuple[list[str], list[str]]:
    """Files in the order they are attached, and the request lines that name each one.
    references: paths or {"arquivo", "papel", "nota"}; imagem_inicial is attached first."""
    files, lines = [], []
    entries = [_ref_entry(r) for r in references or []]
    if imagem_inicial:
        files.append(str(imagem_inicial))
        lines.append("1. Primeiro quadro do vídeo (veja a regra abaixo)")
    for f, role, note in entries:
        files.append(f)
        lines.append(f"{len(files)}. {REF_ROLES[role]}" + (f" ({note})" if note else ""))
    if not files:
        return [], []
    return files, ["Imagens anexadas, nesta ordem:", *lines]


def parse_parts(spec: dict) -> list[str] | None:
    raw = spec.get("partes")
    if raw in (None, "", []):
        return None
    items = raw if isinstance(raw, (list, tuple)) else re.split(r"[,;\s]+", str(raw))
    norm = {"solução": "solucao", "solution": "solucao", "hook": "gancho", "problem": "problema",
            "close": "fecho", "ending": "fecho"}
    parts = [norm.get(str(p).strip().lower(), str(p).strip().lower()) for p in items if str(p).strip()]
    bad = [p for p in parts if p not in SCRIPT_FIELDS]
    if bad:
        raise FlowError(f"Partes do roteiro desconhecidas: {', '.join(bad)}. Use: {', '.join(SCRIPT_FIELDS)}.")
    return [p for p in SCRIPT_FIELDS if p in parts]  # canonical order, no repeats


def _fmt_s(x: float) -> str:
    return (f"{x:.1f}".rstrip("0").rstrip(".")).replace(".", ",")


def part_times(parts: list[str]) -> dict[str, tuple[float, float]]:
    """Spread the chosen parts over one clip, keeping their default proportions."""
    total = sum(SCRIPT_DUR[p] for p in parts)
    out, t = {}, 0.0
    for p in parts:
        d = round(SCRIPT_DUR[p] * CLIP_S / total * 2) / 2
        end = CLIP_S if p == parts[-1] else min(CLIP_S, t + d)
        out[p] = (t, end)
        t = end
    return out


RX_SCRIPT_OFF = re.compile(r"\b(sem roteiro|roteiro\s*[:=]?\s*(livre|nenhum|off))\b", re.I)
RX_HAS_SCRIPT = re.compile(r"\b(gancho|roteiro|hook)\b", re.I)
RX_HAS_SPEECH = re.compile(r"[\"“”]|\bfala\s*:", re.I)
_OFF = ("livre", "nenhum", "off", "nao", "não")


def _script_lines(spec: dict, kind: str, speech: bool, first_frame: bool = False) -> list[str]:
    """Sales script for a video: the spec's own gancho/problema/solucao/fecho, the rest from the
    default script (spec may be empty: free-text requests). Images get none (a single moment).
    spec.partes keeps only some parts, spread over the whole clip, to chain clips."""
    if kind != "video":
        return []
    produto = str(spec.get("produto", "")).strip()
    acao = str(spec.get("acao", "")).strip().rstrip(".")
    parts = parse_parts(spec)
    chosen = parts or list(SCRIPT_FIELDS)
    times = part_times(chosen) if parts else None
    lines = ["Roteiro de venda (contado só por imagem e som ambiente, funciona sem fala e sem texto na "
             "tela; respeite os tempos de cada parte):"]
    for key in chosen:
        if times:
            a, b = times[key]
            when, dur = f"{_fmt_s(a)}-{_fmt_s(b)} s", _fmt_s(b - a)
        else:
            when, dur = SCRIPT_TIMES[key], str(SCRIPT_DUR[key])
        dif = str(spec.get("diferencial", "")).strip().rstrip(".")
        fill = {"produto": f" ({produto})" if produto else "",
                "acao": (f": {acao}" if acao else "") + (f"; mostre na imagem que {dif}" if dif else ""),
                "dur": dur}
        default = GANCHO_ANCHORED if key == "gancho" and first_frame else DEFAULT_SCRIPT[key]
        val = str(spec.get(key, "")).strip() or default.format(**fill)
        lines.append(f"- {SCRIPT_LABELS[key]} ({when}): {val}")
    if parts and "gancho" not in parts:
        lines.append(CONTINUE_RULE)
    if parts and "fecho" not in parts:
        lines.append(OPEN_END_RULE)
    lines.append(SOUND_RULE_SPEECH if speech else SOUND_RULE)
    if not speech:
        lines.append(NO_SPEECH_RULE)
    return lines


def ugc_prompt(prompt: str | None, spec: dict | None, kind: str, aspect: str,
               has_references: bool = False, attachments: list[str] | None = None,
               first_frame: bool = False) -> str:
    """Muse is talked to in Portuguese, like a person would. With spec, assemble the request
    (videos get the sales script); with free text, refuse it if it is too vague to judge the
    result. Without references, `manter` is not phrased as "same as the references".
    attachments: the lines of attachment_plan() naming each attached image; first_frame: the
    first attached image is the video's first frame."""
    kind_pt = "vídeo" if kind == "video" else "imagem"
    if first_frame and kind != "video":
        raise FlowError("imagem_inicial só vale para vídeo (é o primeiro quadro).")
    head = list(attachments or [])
    if first_frame:
        head.append(FIRST_FRAME_RULE)
    has_references = has_references or bool(attachments)
    if spec:
        missing = [f for f in UGC_REQUIRED if not str(spec.get(f, "")).strip()]
        if missing:
            raise FlowError("Faltam campos no spec do Muse: " + ", ".join(
                f"{f} ({UGC_FIELDS[f]})" for f in missing))
        lines = [f"Crie 1 {kind_pt} {'vertical ' if aspect == '9:16' else ''}{aspect}, estilo UGC realista "
                 f"(parece gravado no celular por uma pessoa comum, não comercial).",
                 f"Objetivo: quem está rolando o feed para no primeiro segundo, se reconhece no problema "
                 f"e termina querendo comprar, porque fica claro que {spec['diferencial'].strip().rstrip('.')}.",
                 *head]
        keep_label = "Manter igual às referências" if has_references else "Manter do começo ao fim"
        for key, label in (("produto", "Produto"), ("pessoa", "Pessoa"), ("cena", "Cena"), ("luz", "Luz"),
                           ("acao", "Ação"),
                           ("fala", "Fala (palavras exatas, português do Brasil)"), ("tom", "Tom"),
                           ("camera", "Câmera"), ("som", "Som"), ("manter", keep_label),
                           ("evitar", "Evitar")):
            val = str(spec.get(key, "")).strip()
            if key == "camera" and not val:
                val = FIRST_FRAME_CAMERA if first_frame else "celular na mão, vertical, leve tremido natural"
            if key == "luz" and not val:
                val = "luz natural do próprio ambiente, sem cara de estúdio, o produto bem visível"
            if val:
                lines.append(f"{label}: {val}")
        if str(spec.get("roteiro", "")).strip().lower() not in _OFF:
            lines += _script_lines(spec, kind, speech=bool(str(spec.get("fala", "")).strip()),
                                   first_frame=first_frame)
        lines.append(LABEL_RULE)
        if kind == "video":
            lines.append("Com som. Só gere o vídeo, sem perguntas, e não publique nem compartilhe nada.")
        else:
            lines.append("Só gere a imagem, sem perguntas, e não publique nem compartilhe nada.")
        return "\n".join(lines)
    text = (prompt or "").strip()
    if len(text.split()) < MIN_WORDS:
        raise FlowError(
            f"Pedido vago para o Muse ({len(text.split())} palavras). Use spec com "
            + ", ".join(f"{f}" for f in UGC_FIELDS) + f" (obrigatórios: {', '.join(UGC_REQUIRED)}) "
            f"ou escreva pelo menos {MIN_WORDS} palavras com produto, pessoa, cena e ação.")
    if aspect not in text:
        text += f"\nFormato {aspect}{' vertical' if aspect == '9:16' else ''}."
    if head:
        text += "\n" + "\n".join(head)
    # free text gets the default sales script too, unless it brings its own or turns it off
    if not RX_SCRIPT_OFF.search(text) and not RX_HAS_SCRIPT.search(text):
        text += "\n" + "\n".join(_script_lines({}, kind, speech=bool(RX_HAS_SPEECH.search(text)),
                                                 first_frame=first_frame))
    text += "\n" + LABEL_RULE
    return text + "\nNão publique nem compartilhe nada."


def _parse_quota(txt: str) -> dict:
    """'Plano gratuito O limite semanal é redefinido em 18 de dez 2% usado Tokens adicionais Nunca
    expira 0% usados (restam 31 bi tokens)'. The reset date may come before or after the %."""
    out: dict = {}
    s = re.search(r"plano gratuito|free plan", txt, re.I)
    if s:
        # the free-plan block runs until the extra-tokens block (or ~200 chars)
        e = re.search(r"tokens adicionais|additional tokens|extra tokens", txt[s.end():], re.I)
        block = txt[s.end():s.end() + (e.start() if e else 200)]
        m = re.search(r"(\d+)\s*%\s*(usad|used)", block, re.I)
        if m:
            out["free_plan_used_pct"] = int(m.group(1))
            r = re.search(r"(?:redefin\w*|reinicia\w*|renova\w*|resets?)\s*(?:em|on|at)?\s*"
                          r"(.{3,30}?)\s*(?=\d+\s*%|[.\n]|$)", block, re.I)
            if r:
                out["free_plan_resets"] = r.group(1).strip(" .,")
    m = re.search(r"(tokens adicionais|additional tokens|extra tokens)\D{0,40}?(\d+)\s*%\s*(usad|used)", txt, re.I)
    if m:
        out["extra_tokens_used_pct"] = int(m.group(2))
    m = re.search(r"(?:restam|remaining|left)\D{0,10}?([\d.,]+\s*(?:bi|mi|mil|b|m|k)?)\s*tokens", txt, re.I) \
        or re.search(r"([\d.,]+\s*(?:bi|mi|mil|b|m|k)?)\s*tokens\s*(?:restantes|remaining|left)", txt, re.I)
    if m:
        out["extra_tokens_left"] = m.group(1).strip()
    return out


class Muse(Flow):
    """Same browser, profile and lock as Flow (one generation at a time across Flow, Gemini, Muse)."""

    # ---------------------------------------------------------------- basics
    async def _home(self) -> None:
        page = self.page
        await page.goto(MUSE, wait_until="domcontentloaded")
        box = page.get_by_role("textbox", name=RX_BOX)
        for _ in range(40):
            if await box.count():
                return
            if re.search(r"facebook\.com/login|meta\.com/.*login|accounts\.meta|/login", page.url):
                break
            await page.wait_for_timeout(1000)
        if not await box.count():
            raise FlowError("Não está logado no Muse neste perfil (ou a página não carregou): rode muse_login, "
                            "entre com a conta Meta e feche a janela.")

    async def _visible_text(self) -> str:
        loc = self.page.locator("main")
        try:
            txt = await (loc.first.inner_text() if await loc.count() else self.page.locator("body").inner_text())
        except Exception:
            txt = ""
        return re.sub(r"[ \t]+", " ", txt or "")

    async def _new_thread(self) -> None:
        """A new parallel conversation, so generations never pile up in the main chat."""
        page = self.page
        # the sidebar already shows a "Nova conversa paralela" button next to "Conversas paralelas"
        direct = page.get_by_role("button", name=RX_NEW_THREAD)
        if await direct.count():
            try:
                await direct.first.click(timeout=8000)
                await page.wait_for_timeout(1500)
                await page.get_by_role("textbox", name=RX_BOX).first.wait_for(timeout=15000)
                return
            except Exception as e:
                raise FlowError("Não consegui abrir uma conversa nova no Muse (botão Nova conversa paralela "
                                f"da barra lateral): {e.__class__.__name__}.") from e
        # older layout: open the conversations menu first
        try:
            await page.get_by_role("button", name=RX_THREADS).first.click(timeout=8000)
            await page.wait_for_timeout(800)
            item = page.get_by_role("menuitem", name=RX_NEW_THREAD)
            if not await item.count():
                item = page.get_by_role("button", name=RX_NEW_THREAD)
            if not await item.count():
                item = page.get_by_text(RX_NEW_THREAD)
            await item.first.click(timeout=8000)
            await page.wait_for_timeout(1500)
        except Exception as e:
            raise FlowError("Não consegui abrir uma conversa nova no Muse (botão Conversas → Nova conversa "
                            f"paralela): {e.__class__.__name__}.") from e
        await page.get_by_role("textbox", name=RX_BOX).first.wait_for(timeout=15000)

    async def _attach(self, files: list[str]) -> None:
        page = self.page
        for f in files:
            if not Path(f).exists():
                raise FlowError(f"Referência não encontrada: {f}")
            btn = page.get_by_role("button", name=RX_ATTACH).first
            try:
                async with page.expect_file_chooser(timeout=6000) as fc:
                    await btn.click()
                await (await fc.value).set_files(f)
            except Exception:  # the "+" opens a menu first
                await page.keyboard.press("Escape")
                await page.wait_for_timeout(500)
                async with page.expect_file_chooser(timeout=10000) as fc:
                    await btn.click()
                    await page.wait_for_timeout(700)
                    item = page.get_by_role("menuitem", name=RX_ATTACH_ITEM)
                    if not await item.count():
                        item = page.locator("[role=menuitem], [role=option], button").filter(has_text=RX_ATTACH_ITEM)
                    await item.first.click()
                await (await fc.value).set_files(f)
            await page.wait_for_timeout(3000)

    async def _send(self, text: str) -> None:
        page = self.page
        box = page.get_by_role("textbox", name=RX_BOX).first
        await box.click()
        await box.fill(text)
        await page.wait_for_timeout(600)
        self.enviado = True
        await page.keyboard.press("Enter")

    async def _wait_media(self, rx_open: re.Pattern, before: int, sent: str, timeout_s: int) -> None:
        """Wait until a new 'Abrir vídeo/imagem' card shows. Stops on an approval card or a refusal."""
        page = self.page
        cards = page.get_by_role("button", name=rx_open)
        key = sent.strip().splitlines()[0][:40]
        deadline = time.monotonic() + timeout_s
        quiet_since = None
        last = ""
        while time.monotonic() < deadline:
            await page.wait_for_timeout(4000)
            if await cards.count() > before:
                return
            if await page.get_by_role("button", name=RX_APPROVAL).count():
                raise FlowError("O Muse parou pedindo aprovação (aba Aprovações). Aprove no muse.ai uma vez "
                                "(\"Sempre permitir\" evita as próximas) e chame de novo.")
            txt = await self._visible_text()
            i = txt.rfind(key)
            reply = txt[i + len(key):] if i >= 0 else ""
            if RX_REFUSED.search(reply) and not re.search(r"criando|gerando|creating|generating", reply[-300:], re.I):
                if reply == last:
                    quiet_since = quiet_since or time.monotonic()
                    if time.monotonic() - quiet_since > 20:
                        raise FlowError("O Muse não gerou: " + reply.strip()[:400])
                else:
                    quiet_since = None
            last = reply
        raise FlowError(f"O Muse não entregou a mídia em {timeout_s}s. Confira a conversa: {page.url}")

    async def _save_open_media(self, kind: str, slug: str) -> str:
        """In the open media viewer: ... (Mais opções) → Salvar, and catch the download."""
        page = self.page
        ext_default = "mp4" if kind == "video" else "png"
        more = page.get_by_role("button", name=RX_MORE)
        await more.last.wait_for(timeout=20000)
        async with page.expect_download(timeout=120000) as info:
            await more.last.click()
            await page.wait_for_timeout(700)
            item = page.get_by_role("menuitem", name=RX_SAVE)
            if not await item.count():
                item = page.get_by_role("button", name=RX_SAVE)
            await item.first.click()
        dl = await info.value
        ext = (dl.suggested_filename.rsplit(".", 1)[-1] if "." in dl.suggested_filename else ext_default).lower()
        path = pastas.livre(pastas.out_dir(pastas.kind_for_ext(ext)) / f"{time.strftime('%Y%m%d-%H%M%S')}_muse_{kind}_{slug}.{ext}")
        await dl.save_as(path)
        await page.keyboard.press("Escape")
        return str(path)

    async def _download_latest(self, kind: str, rx_open: re.Pattern, slug: str) -> str:
        page = self.page
        try:
            await page.get_by_role("button", name=rx_open).last.click()
            return await self._save_open_media(kind, slug)
        except Exception:
            # Fallback: the newest item in the Library (same Save menu there).
            await page.goto(LIBRARY_VIDEO if kind == "video" else LIBRARY_IMAGE, wait_until="domcontentloaded")
            await page.wait_for_timeout(4000)
            tile = page.get_by_role("button", name=RX_PLAY) if kind == "video" else page.locator("main img")
            if not await tile.count():
                raise FlowError("A mídia ficou pronta no Muse mas não consegui baixar; baixe pela Biblioteca.")
            await tile.first.click()
            return await self._save_open_media(kind, slug)

    # ---------------------------------------------------------------- quota
    async def quota(self) -> dict:
        """Free weekly plan (% used, reset day) and extra tokens (% used, how many left).
        Reads only Settings → General (never the conversations)."""
        page = self.page
        await self._home()
        await page.get_by_role("button", name=RX_SETTINGS).or_(page.get_by_role("link", name=RX_SETTINGS)).first.click()
        await page.wait_for_timeout(1200)
        # that button only opens a small menu (shortcuts, apps, report, Settings): open its Settings item
        item = page.get_by_role("menuitem", name=RX_SETTINGS_ITEM)
        if await item.count():
            await item.first.click()
            await page.wait_for_timeout(1500)
        gen = page.get_by_role("tab", name=RX_GENERAL).or_(page.get_by_role("button", name=RX_GENERAL))
        if await gen.count():
            await gen.first.click()
            await page.wait_for_timeout(1200)
        txt = ""
        for _ in range(10):
            dlg = page.get_by_role("dialog")
            txt = await (dlg.last.inner_text() if await dlg.count() else page.locator("body").inner_text())
            if re.search(r"\d+\s*%\s*(usad|used)", txt or "", re.I):
                break
            await page.wait_for_timeout(1000)
        await page.keyboard.press("Escape")
        q = _parse_quota(re.sub(r"\s+", " ", txt or ""))
        if "free_plan_used_pct" not in q and "extra_tokens_used_pct" not in q:
            raise FlowError("Não consegui ler a utilização do Muse em Configurações → Geral.")
        return {"muse": q}

    # ---------------------------------------------------------------- generate
    async def _generate(self, kind: str, request: str, references: list[str] | None, timeout_s: int,
                        drive_folder: str | None, dry_run: bool) -> dict:
        page = self.page
        rx_open = RX_OPEN_VIDEO if kind == "video" else RX_OPEN_IMAGE
        before_q = (await self.quota())["muse"]
        import celular
        if not dry_run and celular.ligado() and before_q.get("free_plan_used_pct", 100) >= 98:
            raise FlowError("A cota gratuita do Muse está no fim ou não apareceu. Sem margem para enviar pelo chat. Nada enviado.")
        await self._home()
        await self._new_thread()
        if references:
            await self._attach(references)
        if dry_run:
            return {"dry_run": True, "service": "muse", "kind": kind, "request": request,
                    "references": [Path(f).name for f in references or []], "quota_before": before_q,
                    "note": ("conversa nova aberta e referências anexadas; nada foi enviado" if references
                             else "conversa nova aberta, sem referências; nada foi enviado")}
        cards = await page.get_by_role("button", name=rx_open).count()
        t0 = time.monotonic()
        await self._send(request)
        await self._wait_media(rx_open, cards, request, timeout_s)
        thread_url = page.url.split("?")[0]
        slug = re.sub(r"[^a-z0-9]+", "_", request.lower())[:40].strip("_") or "muse"
        path = await self._download_latest(kind, rx_open, slug)
        result = {"files": [path], "service": "muse", "kind": kind, "thread_url": thread_url,
                  "seconds": round(time.monotonic() - t0), "quota_before": before_q}
        if drive_folder:
            result["drive"] = await self._save_to_drive(Path(path).name, drive_folder)
        try:
            result["quota_after"] = (await self.quota())["muse"]
        except FlowError:
            pass
        return result

    async def _save_to_drive(self, filename: str, folder: str, timeout_s: int = 180) -> dict:
        """Ask Muse (Google Drive connector on in Muse) to save the media of this conversation."""
        page = self.page
        url = page.url
        if "/thread/" not in url:
            return {"saved": False, "why": "sem conversa aberta"}
        await page.goto(url, wait_until="domcontentloaded")
        await page.get_by_role("textbox", name=RX_BOX).first.wait_for(timeout=20000)
        msg = (f"Salve a mídia que você acabou de criar nesta conversa no meu Google Drive, na pasta {folder}, "
               f"com o nome {filename}. Crie as pastas se não existirem. Não compartilhe com ninguém.")
        await self._send(msg)
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            await page.wait_for_timeout(4000)
            if await page.get_by_role("button", name=RX_APPROVAL).count():
                return {"saved": False, "waiting_approval": True,
                        "why": "O Muse pediu aprovação para gravar no Drive. Aprove no muse.ai (\"Sempre permitir\" "
                               "uma vez libera as próximas)."}
            txt = await self._visible_text()
            tail = txt[txt.rfind(msg[:40]):] if msg[:40] in txt else ""
            if RX_DRIVE_DONE.search(tail):
                return {"saved": True, "folder": folder, "name": filename}
        return {"saved": False, "why": f"sem confirmação em {timeout_s}s; confira a conversa {url}"}

    async def generate_video(self, request: str, references: list[str] | None = None, timeout_s: int = 600,
                             drive_folder: str | None = None, dry_run: bool = False) -> dict:
        """One UGC video (~8-10 s, with sound) from a request already written by ugc_prompt()."""
        return await self._generate("video", request, references, timeout_s, drive_folder, dry_run)

    async def generate_image(self, request: str, references: list[str] | None = None, timeout_s: int = 300,
                             drive_folder: str | None = None, dry_run: bool = False) -> dict:
        return await self._generate("image", request, references, timeout_s, drive_folder, dry_run)
