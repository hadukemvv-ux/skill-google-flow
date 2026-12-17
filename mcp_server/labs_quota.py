"""Read only visible quota controls in the dedicated Edge session."""

import asyncio
import re
from labs_driver import URLS, Flow, ready, gate, require_origin


def unknown(reason):
    return {"estado": "desconhecido", "aviso": reason}


def notebook(text):
    rows = {}
    lines = [s.strip() for s in text.splitlines() if s.strip()]
    for i, line in enumerate(lines):
        m = re.fullmatch(r"(\d{1,3})\s*%\s*(?:usado|usada|utilizado|used)", line, re.I)
        if not m or not i or int(m[1]) > 100:
            continue
        title = lines[i - 1].lower()
        if re.match(r"limite semanal|weekly limit", title):
            key = "semanal"
        elif re.match(r"utilização atual|uso atual|current .*usage", title):
            key = "atual"
        else:
            continue
        n = int(m[1])
        size = round(n * 12 / 100)
        rows[key] = dict(
            usado_pct=n, barra_usada="█" * size + "░" * (12 - size) + f" {n}%"
        )
        if i + 1 < len(lines) and re.match(
            "é reposto|reset|redefin|renova", lines[i + 1], re.I
        ):
            rows[key]["reposicao_tela"] = lines[i + 1][:80]
    return dict(janelas=rows) if rows else unknown("Uso do Notebook não identificado.")


def music(text):
    m = re.fullmatch(r"(\d+)\s+(credits|créditos)", text.strip(), re.I)
    if not m:
        return unknown("Saldo não identificado.")
    return dict(
        creditos_disponiveis=int(m[1]), aviso="Sem denominador. Não indica cota diária."
    )


def stitch(current, maximum):
    if not all(str(x).isdigit() for x in (current, maximum)):
        return unknown("Barra diária ausente.")
    n, total = int(current), int(maximum)
    if not 0 <= n <= total or not total:
        return unknown("Valores diários inconsistentes.")
    from consent import bar

    return dict(
        usados_hoje=n,
        limite_diario=total,
        restantes_calculados=total - n,
        barra_usada=bar(n, total),
    )


def pomelli(text):
    matches = re.findall(
        r"^(?:Daily credits used|Créditos diários usados)\s+(\d+)\s*/\s*(\d+)\s*$",
        text,
        re.M | re.I,
    )
    if len(matches) == 1:
        return stitch(*matches[0])
    return unknown(
        "Sem contador diário confirmado no perfil ou nas configurações. Não assumir saldo."
    )


async def inspect(service, p):
    p.set_default_timeout(6500)
    await p.goto(URLS[service], wait_until="domcontentloaded", timeout=30000)
    r = await ready(p, service)
    if gate(service, p.url, await r.locator("body").inner_text()):
        return unknown("Acesso pendente. Verifique labs_status.")
    require_origin(service, p, r)
    if service == "flow_music":
        await r.get_by_role("button", name="Settings menu", exact=True).click()
        item = r.get_by_role(
            "menuitem", name=re.compile(r"^\d+\s+(credits|créditos)$", re.I)
        )
        return music(await item.inner_text())
    if service == "notebooklm":
        await r.get_by_role(
            "button", name=re.compile("^(Definições|Configurações|Settings)$")
        ).click()
        await r.get_by_role(
            "menuitem", name=re.compile("utilização|uso|usage", re.I)
        ).click()
        dialog = r.locator('[role="dialog"]:visible').last
        await dialog.get_by_text(
            re.compile("limite semanal|weekly limit", re.I)
        ).first.wait_for()
        for _ in range(24):
            result = notebook(await dialog.inner_text())
            rows = result.get("janelas", {})
            if len(rows) == 2 and all("reposicao_tela" in v for v in rows.values()):
                break
            await p.wait_for_timeout(300)
        return result
    if service == "stitch":
        await r.get_by_role("button", name="Account Menu", exact=True).click()
        await r.get_by_text("Stitch Settings", exact=True).click()
        await r.get_by_role("heading", name="Usage Today", exact=True).wait_for()
        meter = r.get_by_role("progressbar", name="Daily Credits", exact=True)
        await p.wait_for_timeout(900)
        return stitch(
            *await meter.evaluate(
                "e=>[e.getAttribute('aria-valuenow'),e.getAttribute('aria-valuemax')]"
            )
        )
    start = r.get_by_role("button", name="Let's go!", exact=True)
    if await start.count() == 1:
        await start.click()
    await r.locator("button").filter(has_text=re.compile("^more_vert$")).click()
    await r.get_by_role("menuitem", name="Account Settings", exact=True).click()
    await p.wait_for_timeout(1800)
    require_origin(service, p, r)
    return pomelli(await r.locator("body").inner_text())


async def read(source):
    keys = list(URLS) if source in ("labs", "todas") else [source]

    async def one(ctx, key):
        try:
            p = await ctx.new_page()
            try:
                return await inspect(key, p)
            finally:
                await p.close()
        except Exception:
            return unknown("Interface indisponível ou alterada. Sem estimativa.")

    try:
        async with Flow(True) as f:
            values = await asyncio.gather(*(one(f.ctx, k) for k in keys))
            return dict(zip(keys, values))
    except Exception:
        return {k: unknown("Edge dedicado indisponível.") for k in keys}
