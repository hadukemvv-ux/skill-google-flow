"""Dá nome, no site, ao que a skill acabou de criar. Só renomeia: nunca abre um menu de apagar, mover ou compartilhar.

Os botões vêm da ajuda oficial (Gemini: More > Rename; Flow: Edit project > Check). NÃO vistos ainda na tela em português da pessoa.
Quem não acha o botão certo desiste sem clicar em outro, e o mapa guarda que o nome ficou pendente.
"""
from __future__ import annotations

import re

RX_MAIS = re.compile(r"^\s*(mais op[cç][oõ]es|mais|op[cç][oõ]es|more options|more)\b", re.I)
RX_RENOMEAR = re.compile(r"^\s*(renomear|mudar o nome|rename)\b", re.I)
RX_EDITAR = re.compile(r"^\s*(editar (o )?(projeto|nome)|edit project)\b", re.I)
RX_CONFIRMAR = re.compile(r"^\s*(renomear|mudar o nome|rename|guardar|salvar|save|conclu[ií]do|conclu[ií]r|done|check|ok)\s*$", re.I)


async def _um(alvo, espera: int = 6000):
    """The control, only when there is exactly one. Two candidates means we do not know which is right."""
    try:
        await alvo.first.wait_for(timeout=espera)
        return alvo.first if await alvo.count() == 1 else None
    except Exception:
        return None


async def _escrever(page, nome: str) -> bool:
    campo = await _um(page.get_by_role("dialog").get_by_role("textbox"))
    if campo is None:
        return False
    await campo.fill(nome)
    if (await campo.input_value()).strip() != nome:
        return False
    botao = await _um(page.get_by_role("dialog").get_by_role("button", name=RX_CONFIRMAR))
    if botao is None:
        return False
    await botao.click()
    await page.wait_for_timeout(1200)
    return True


async def gemini(page, chat_url: str, nome: str) -> bool:
    """Name one conversation, found by its own address in the side list."""
    ident = chat_url.rstrip("/").split("/")[-1]
    if not re.fullmatch(r"[\w-]{6,}", ident):
        return False
    link = await _um(page.locator(f'a[href*="/app/{ident}"]'))
    if link is None:
        return False
    await link.hover()
    linha = link.locator("xpath=ancestor-or-self::*[.//button or following-sibling::*//button or following-sibling::button][1]")
    menu = await _um(linha.get_by_role("button", name=RX_MAIS).or_(linha.locator("xpath=following-sibling::*").get_by_role("button", name=RX_MAIS)))
    if menu is None:
        return False
    await menu.click()
    item = await _um(page.get_by_role("menuitem", name=RX_RENOMEAR))
    if item is None:
        await page.keyboard.press("Escape")
        return False
    await item.click()
    if not await _escrever(page, nome):
        await page.keyboard.press("Escape")
        return False
    return nome.casefold() in (await link.inner_text()).casefold()


async def flow(page, inicio: str, projeto_id: str, nome: str) -> bool:
    """Name one Flow project from the home list, found by its own address. The caller goes back to the project."""
    await page.goto(inicio, wait_until="domcontentloaded")
    link = await _um(page.locator(f'a[href*="/project/{projeto_id}"]'), 15000)
    if link is None:
        return False
    await link.hover()
    editar = await _um(link.locator("xpath=..").get_by_role("button", name=RX_EDITAR))
    if editar is None:
        return False
    await editar.click()
    campo = await _um(link.locator("xpath=..").get_by_role("textbox"))
    if campo is None:
        await page.keyboard.press("Escape")
        return False
    await campo.fill(nome)
    ok = await _um(link.locator("xpath=..").get_by_role("button", name=RX_CONFIRMAR))
    if ok is None:
        await page.keyboard.press("Escape")
        return False
    await ok.click()
    await page.wait_for_timeout(1200)
    return nome.casefold() in (await link.locator("xpath=..").inner_text()).casefold()
