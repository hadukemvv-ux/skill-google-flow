"""Teste real da organização, um passo por vez, com o código desta pasta. Não gera nada e não gasta crédito nem cota.

python scripts/teste_organizacao.py contar   conta o que já existe, só lendo este computador
python scripts/teste_organizacao.py flow     cria UM projeto novo no Flow, dá nome e confere se a segunda abertura volta nele
python scripts/teste_organizacao.py nome     dá nome ao projeto que o passo flow criou, sem criar outro
python scripts/teste_organizacao.py vids     cria UM documento novo no Vids, dá nome e confere se a segunda vez reusa o mesmo
python scripts/teste_organizacao.py gemini   abre o menu da primeira conversa, lê os nomes das opções e fecha. Não escolhe nenhuma

O mapa deste teste é um arquivo separado: o modo "ligado" daqui não vale para a skill instalada.
"""
import asyncio
import json
import runpy
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "mcp_server"))
import mapa  # noqa: E402
import pastas  # noqa: E402

VIDEO = "A grilled skewer rests on a wooden board, thin smoke rises slowly, static camera, warm side light, grill sizzle, no music, no voice."


def preparar() -> None:
    mapa.DB = Path(tempfile.gettempdir()) / "teste-organizacao.sqlite3"
    pastas.set_project("Teste organizacao")
    mapa.nomear_projeto("Teste organizacao")
    mapa.definir_peca("primeiro teste")
    mapa.definir_modo("ligado")


async def flow() -> dict:
    from flow_driver import JS_CONTROLS, FLOW, Flow
    async with Flow() as f:
        um = await f.open_project()
        if not mapa.onde("Flow"):
            return {"criou": False, "aviso": getattr(f, "aviso_projeto", None)}
        dois = await f.open_project()
        lugar = mapa.onde("Flow")
        await f.page.goto(FLOW, wait_until="domcontentloaded")
        await f.page.wait_for_timeout(5000)
        botoes = [] if lugar["nome_aplicado"] else await f.page.evaluate(JS_CONTROLS)
    return {"mesmo_projeto": um.split("/edit/")[0] == dois.split("/edit/")[0], "nome": lugar["nome"], "nome_aplicado": bool(lugar["nome_aplicado"]),
            "link": um, "botoes_se_o_nome_falhou": botoes}


async def nome() -> dict:
    """Name the test project that the step "flow" made, without making another."""
    import organizar_tela
    from flow_driver import FLOW, JS_CONTROLS, Flow
    lugar = mapa.onde("Flow")
    if not lugar:
        return {"erro": "Rode flow antes."}
    async with Flow() as f:
        f.so_leitura = True
        ok = await organizar_tela.flow(f.page, FLOW, lugar["endereco"], mapa.nome_do_grupo())
        if ok:
            mapa.guardar_lugar("Flow", lugar["endereco"], aplicado=True)
        return {"nome_aplicado": ok, "nome": mapa.nome_do_grupo(), "botoes_se_falhou": [] if ok else await f.page.evaluate(JS_CONTROLS)}


async def vids() -> dict:
    import vids_video
    r = [await vids_video.gerar_video(VIDEO, "9:16", 3, "720p", None, "", so_conferir=True) for _ in range(2)]
    return {"mesmo_documento": r[0]["documento"] == r[1]["documento"], "nome": mapa.onde("Google Vids", "vertical")["nome"], "link": r[0]["documento"],
            "envios": sum(x["envios"] for x in r)}


async def gemini() -> dict:
    from gemini_driver import Gemini
    from organizar_tela import botao_do_menu
    async with Gemini() as g:
        await g._open_chat()
        p = g.page
        link = p.locator('a[href*="/app/"]').first
        try:
            await link.wait_for(timeout=10000)
        except Exception:
            return {"aviso": "A lista de conversas não apareceu: pode estar recolhida."}
        await link.hover()
        menu = await botao_do_menu(link)
        achados = int(menu is not None)
        opcoes = []
        if achados == 1:
            await menu.click()
            await p.wait_for_timeout(1200)
            opcoes = [" ".join(t.split())[:40] for t in await p.get_by_role("menuitem").all_inner_texts()]
            await p.keyboard.press("Escape")
        return {"menus_achados": achados, "opcoes_do_menu": opcoes}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    passo = sys.argv[1] if len(sys.argv) > 1 else ""
    if passo == "contar":
        runpy.run_path(str(RAIZ / "scripts/inventario.py"), run_name="__main__")
    elif passo in ("flow", "nome", "vids", "gemini"):
        preparar()
        print(json.dumps(asyncio.run(globals()[passo]()), ensure_ascii=False, indent=1))
    else:
        raise SystemExit(__doc__)
