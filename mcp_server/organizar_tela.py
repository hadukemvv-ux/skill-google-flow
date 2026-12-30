"""Dá nome, no site, ao que a skill acabou de criar. Só renomeia: nunca abre um menu de apagar, mover ou compartilhar.

Os botões vêm da ajuda oficial (Gemini: More > Rename; Flow: Edit project > Check). Vistos em português em 30/12/2026: Gemini "Mudar o nome"
na conversa e Flow "Editar título do projeto".
Quem não acha o botão certo desiste sem clicar em outro, e o mapa guarda que o nome ficou pendente.
"""
from __future__ import annotations

import re

RX_MAIS = re.compile(r"^\s*(mais op[cç][oõ]es|mais|op[cç][oõ]es|more options|more)\b", re.I)
RX_RENOMEAR = re.compile(r"^\s*(renomear|mudar o nome|rename)\b", re.I)
RX_CADERNO = re.compile(r"^\s*(adicionar a(o)? (notebook|caderno)|add to notebook)\b", re.I)
RX_NOVO_CADERNO = re.compile(r"^\s*(novo (notebook|caderno)|criar (notebook|caderno)|new notebook)\b", re.I)
RX_CRIAR = re.compile(r"^\s*(criar|create|adicionar|add|conclu[ií]do|conclu[ií]r|done|guardar|salvar|save)\s*$", re.I)
RX_EDITAR = re.compile(r"^\s*(editar (o )?(projeto|nome|t[ií]tulo)|edit (project|title))\b", re.I)
RX_ABA_PROJETOS = re.compile(r"\b(projetos|projects)\s*$", re.I)
RX_PULAR = re.compile(r"^\s*(skip|pular|saltar|ignorar)\s*$", re.I)
RX_CONFIRMAR = re.compile(r"^\s*(renomear|mudar o nome|rename|guardar|salvar|save|conclu[ií]do|conclu[ií]r|done|check|ok)\s*$", re.I)


async def _um(alvo, espera: int = 6000):
    """The control, only when there is exactly one. Two candidates means we do not know which is right."""
    try:
        await alvo.first.wait_for(timeout=espera)
        return alvo.first if await alvo.count() == 1 else None
    except Exception:
        return None


async def _escrever(page, nome: str, confirmar=RX_CONFIRMAR) -> bool:
    campo = await _um(page.get_by_role("dialog").get_by_role("textbox"))
    if campo is None:
        return False
    await campo.fill(nome)
    if (await campo.input_value()).strip() != nome:
        return False
    botao = await _um(page.get_by_role("dialog").get_by_role("button", name=confirmar))
    if botao is None:
        return False
    await botao.click()
    await page.wait_for_timeout(1200)
    return True


async def botao_do_menu(link):
    """The "more" button that belongs to this row: the nearest level that has exactly one. A level with more is already the whole list."""
    nivel = link
    for _ in range(5):
        botao = nivel.get_by_role("button", name=RX_MAIS)
        n = await botao.count()
        if n:
            return botao if n == 1 else None
        nivel = nivel.locator("xpath=..")
    return None


async def menu_da_conversa(page, chat_url: str):
    """Open the menu of one conversation, found by its own address in the side list. Answers its link, or None."""
    ident = chat_url.rstrip("/").split("/")[-1]
    if not re.fullmatch(r"[\w-]{6,}", ident):
        return None
    link = page.locator(f'a[href*="/app/{ident}"]:visible').first  # the same address twice is still the same conversation
    try:
        await link.wait_for(timeout=10000)
    except Exception:
        return None
    await link.hover()
    menu = await botao_do_menu(link)
    if menu is None:
        return None
    await menu.click()
    return link


async def _escolher_caderno(page, chat_url: str, grupo: str) -> str:
    """Try to pick the notebook in the conversation's own menu. Answers "" when done, "não existe" or "não achei"."""
    if await menu_da_conversa(page, chat_url) is None:
        return "não achei"
    item = await _um(page.get_by_role("menuitem", name=RX_CADERNO))
    if item is None:
        await page.keyboard.press("Escape")
        return "não achei"
    await item.click()
    igual, novo = page.get_by_role("dialog").get_by_text(grupo, exact=True), page.get_by_role("dialog").get_by_text(RX_NOVO_CADERNO)
    for _ in range(16):  # the list of notebooks comes from the network
        if await igual.count() or await novo.count():
            break
        await page.wait_for_timeout(250)
    n = await igual.count()
    if n == 1:
        await igual.click()
    elif n == 0 and (criar := await _um(novo, 500)) is not None:
        await criar.click()
        if not await _escrever(page, grupo, RX_CRIAR):
            await page.keyboard.press("Escape")
            return "não achei"
    else:
        await page.keyboard.press("Escape")
        return "não achei" if n else "não existe"
    if (botao := await _um(page.get_by_role("dialog").get_by_role("button", name=RX_CRIAR), 1500)) is not None:
        await botao.click()
    await page.wait_for_timeout(1200)
    return "" if await page.get_by_role("dialog").count() == 0 else "não achei"


async def _criar_caderno(page, grupo: str) -> bool:
    """Seen on 30/12/2026: the conversation's window only lists notebooks. A new one is made from the side list, if its button is there, once."""
    novo = await _um(page.locator("button:visible, a:visible, [role=button]:visible").filter(has_text=RX_NOVO_CADERNO), 3000) \
        or await _um(page.get_by_role("button", name=RX_NOVO_CADERNO), 500)
    if novo is None:
        return False
    await novo.click()
    if not await _escrever(page, grupo, RX_CRIAR):
        await page.keyboard.press("Escape")
        return False
    return True


async def caderno(page, chat_url: str, grupo: str) -> str:
    """Put one conversation in the project's notebook, making the notebook only when none has that exact name. Answers "" or what the person can do."""
    como = await _escolher_caderno(page, chat_url, grupo)
    if como == "não existe":
        feito = await _criar_caderno(page, grupo)
        await page.goto(chat_url, wait_until="domcontentloaded")  # whatever is open is left behind
        if feito:
            como = await _escolher_caderno(page, chat_url, grupo)
        else:
            return (f"O Gemini ainda não tem um caderno chamado \"{grupo}\", e a skill não achou o botão de criar. Crie um com esse nome uma vez: "
                    "as próximas conversas do projeto entram nele sozinhas.")
    return f"A conversa não entrou no caderno \"{grupo}\" sozinha." if como else ""


async def gemini(page, chat_url: str, nome: str) -> bool:
    """Name one conversation, found by its own address in the side list."""
    link = await menu_da_conversa(page, chat_url)
    if link is None:
        return False
    item = await _um(page.get_by_role("menuitem", name=RX_RENOMEAR))
    if item is None:
        await page.keyboard.press("Escape")
        return False
    await item.click()
    if not await _escrever(page, nome):
        await page.keyboard.press("Escape")
        return False
    return nome.casefold() in (await link.inner_text()).casefold()


async def aba_projetos(page) -> bool:
    """Show the list of projects on Flow's home page. It may open on the quick flows tab, behind a tour that only "skip" closes."""
    try:
        aba = page.get_by_role("tab", name=RX_ABA_PROJETOS)
        if await aba.count() != 1:
            return False
        pular = page.get_by_role("button", name=RX_PULAR)
        if await pular.count() == 1 and await pular.is_visible():
            await pular.click(timeout=3000)
        await aba.click(timeout=5000)
        return True
    except Exception:
        return False


async def flow(page, inicio: str, projeto_id: str, nome: str) -> bool:
    """Name one Flow project from the home list, found by its own address. The caller goes back to the project."""
    await page.goto(inicio, wait_until="domcontentloaded")
    link = await _um(page.locator(f'a[href*="/project/{projeto_id}"]'), 5000)
    if link is None and await aba_projetos(page):
        link = await _um(page.locator(f'a[href*="/project/{projeto_id}"]'), 15000)
    if link is None:
        return False
    await link.hover()
    cartao = link.locator("xpath=..")
    for _ in range(5):  # the nearest level that has exactly one edit button is this project's card
        n = await cartao.get_by_role("button", name=RX_EDITAR).count()
        if n:
            break
        cartao = cartao.locator("xpath=..")
    if n != 1 or await cartao.locator('a[href*="/project/"]').evaluate_all("l => new Set(l.map(a => a.href.split('?')[0])).size") != 1:
        return False
    await cartao.get_by_role("button", name=RX_EDITAR).click()
    campo = await _um(cartao.get_by_role("textbox"))
    # The current title is never empty. An empty box is the one that generates, and must not receive the name.
    if campo is None or not (await campo.input_value()).strip():
        await page.keyboard.press("Escape")
        return False
    await campo.fill(nome)
    ok = cartao.get_by_role("button", name=RX_CONFIRMAR)
    if await ok.count() == 1:
        await ok.click()
    else:
        await campo.press("Enter")
    await page.wait_for_timeout(1200)
    return await campo.count() == 0 and nome.casefold() in (await cartao.inner_text()).casefold()
