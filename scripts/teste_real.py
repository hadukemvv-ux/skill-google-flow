"""Teste real no PC, um passo por vez, com o código desta pasta (não mexe na versão instalada).

python scripts/teste_real.py menu      mostra "onde você quer criar?" com os saldos reais, sem gastar
python scripts/teste_real.py tela-video   abre Criar vídeo no Gemini e para, sem gastar
python scripts/teste_real.py tela-vids    preenche um vídeo no Vids e para antes de Gerar. Não gasta, mas cria um documento em branco
python scripts/teste_real.py vids      1 vídeo de 3 s no Vids, 3 segundos do saldo do mês
python scripts/teste_real.py agy       1 imagem no Antigravity
python scripts/teste_real.py gratis    tudo o que não gasta: ler, as três telas do Vids e baixar uma música que já existe
python scripts/teste_real.py gera      1 narração, 1 música e 1 imagem no Vids, só do que passou em gratis e uma vez só
python scripts/teste_real.py menu-som  "onde você quer criar?" para narração e música, sem gastar
python scripts/teste_real.py ler       confere a rede e os botões de Flow, Gemini, Vids e Flow Music contra o que o código espera. Não gera, mas cria um documento em branco
python scripts/teste_real.py tela-narracao, tela-musica ou tela-imagem   preenche o painel do Vids e para antes de gerar
python scripts/teste_real.py narracao  1 narração curta no Vids, sem limite no plano
python scripts/teste_real.py musica    1 clipe de 30 s no Vids, 1 dos 50 do mês
python scripts/teste_real.py imagem-vids   1 imagem dentro de um documento do Vids, 1 das 30 do mês
python scripts/teste_real.py baixar-musica   baixa a primeira música da biblioteca do Flow Music, sem gerar
python scripts/teste_real.py flow-360     1 vídeo de 3 s em 360p no Flow, no máximo 3 créditos, uma vez só
python scripts/teste_real.py flow-custo   só lê o preço desse vídeo e as opções da tela, sem gastar
python scripts/teste_real.py ampliar      amplia esse vídeo para 1080p. Para antes do clique se a tela mostrar preço
python scripts/teste_real.py vozes        lista as vozes brasileiras do Vids, sem gerar
python scripts/teste_real.py gem-video, gem-editar ou gem-prolongar   Gemini: 1 vídeo de 5 s, uma mudança nele, e mais 5 s. Um vídeo cada, uma vez só
python scripts/teste_real.py gem-imagem, gem-corrigir ou gem-lote       Gemini: 1 imagem, uma correção nela, e 3 variações. Uma vez só cada
python scripts/teste_real.py flow-precos   lê no painel do Flow o preço de cada duração em 360p e 720p, sem escrever nem enviar
python scripts/teste_real.py tela-organizar   lê os menus de renomear, caderno e mover, sem clicar neles. Cria 1 documento em branco
python scripts/teste_real.py ok CODIGO "PALAVRAS DA PESSOA"   libera o envio que pediu o ok
python scripts/teste_real.py telas     lê os botões das telas, sem gerar e sem gastar cota
python scripts/teste_real.py cota      mostra a franquia de imagens e a sugestão Flow ou Gemini
python scripts/teste_real.py recorte   1 imagem com fundo transparente no Gemini
python scripts/teste_real.py lote      3 variações num envio só no Gemini
python scripts/teste_real.py flow      1 imagem em 1K no Flow com Nano Banana 3
python scripts/teste_real.py video     1 vídeo vertical no Gemini, sem créditos do Flow
python scripts/teste_real.py recuperar LINK_DO_CHAT  só baixa de um chat do Gemini, sem enviar nada

No modo celular os envios seguem pelo chat. Sem ele, a janela de aprovação abre e só a pessoa aprova. Nada é repetido sozinho.
"""
import asyncio
import json
import re
import sys
import tempfile
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
import server  # noqa: E402

FOTO = ("Commercial product photo of a grilled picanha skewer, centred composition, medium shot, 50 mm lens, "
        "soft warm side lighting at 3200 K with gentle shadows, realistic style, {fundo}, no text. "
        "Purpose: menu picture that makes the viewer hungry.")
CENARIO = "setting: rustic wooden table in a dark steakhouse"
VIDEO = dict(setting="rustic wooden table in a dark steakhouse at night", lighting="steady warm side light at 3200 K",
             start="a grilled picanha skewer rests on a wooden board", motion="thin smoke rises slowly and fat glistens on the meat",
             physics="smoke curls upward and fades, juice drips once and settles", camera_move="static camera with a very slow zoom in",
             pace="0-2 s still, 2-6 s smoke rises, 6-8 s hold", end="the skewer fills the frame", purpose="make the viewer hungry",
             sound="grill sizzle, quiet room tone, no music, no voice")
VIDEO_3S = dict(VIDEO, motion="thin smoke rises slowly", camera_move="static camera, locked frame", pace="0-1 s still, 1-3 s smoke rises",
                end="the whole skewer stays inside the frame")


def ferramenta(nome: str):
    """A tool that is registered inside a module, by name."""
    achadas = {}

    class Registro:
        def tool(self):
            return lambda f: achadas.setdefault(f.__name__, f)
    server.register_vids(Registro(), server.Image, server._with_previews)
    server.vids_som.register(Registro())
    server.antigravity_driver.register(Registro(), server._refine, server._with_previews)
    return achadas[nome]


ITEM_360 = Path(tempfile.gettempdir()) / "teste-google-flow-360p.json"
REGISTRO = Path(tempfile.gettempdir()) / "teste-google-flow-2-11.json"
GEM = Path(tempfile.gettempdir()) / "teste-google-flow-gemini.json"
# The scene Google refused twice on 27/12/2026, now without the people in the background and with the short exclusions.
PRAIA = dict(setting="wide empty sandy beach at dusk with coconut palms and gentle waves", lighting="warm low sunset backlight at 3500 K",
             start="a caramel-coloured short-haired dog walks along the wet sand, full body in frame",
             motion="the dog walks, stops and turns its head to look at the camera", physics="paws press shallow prints into wet sand, waves roll in and recede",
             camera_move="smooth side tracking shot at the dog's eye level", pace="0-3 s walks, 3-5 s stops and looks",
             end="the dog looks at the camera, full body in frame", purpose="a cheerful everyday moment", sound="soft waves and light wind, no music, no voice")
# The same scene in one plain sentence, to tell whether the long request is what makes Gemini fail.
CURTO = "A caramel-coloured dog walks along an empty beach at sunset, stops and looks at the camera. Slow side tracking shot. Sound of soft waves."
GERA = {"narracao": "tela-narracao", "musica": "tela-musica", "imagem-vids": "tela-imagem"}


async def varios(passos):
    """One browser at a time. A step that fails is written down and the next one runs."""
    out = {}
    for passo in passos:
        t0 = time.monotonic()
        try:
            r = await main(passo)
        except Exception as e:
            r = {"error": f"{type(e).__name__}: {str(e)[:400]}"}
        out[passo] = {"segundos": round(time.monotonic() - t0, 1), "resultado": r}
        print(f"##### {passo}", json.dumps(out[passo], ensure_ascii=False, indent=1), flush=True)
    return out


async def gemini_uma_vez(passo: str) -> dict:
    """Each step sends once. It is written down before the send, so a crash or a second run never repeats it: 3 videos and 5 pictures in all."""
    d = json.loads(GEM.read_text()) if GEM.exists() else {"feitos": [], "chats": {}}
    if passo in d["feitos"]:
        raise SystemExit(f"{passo} já foi enviado. Não repito.")
    videos = {"gem-video", "gem-video-curto", "gem-video-final", "gem-editar", "gem-prolongar"}
    if passo in videos and len(videos & set(d["feitos"])) >= 3:
        raise SystemExit("Os 3 vídeos combinados já foram enviados. Nada enviado.")
    if "gem-video-curto" in d["chats"]:  # the first one failed: go on from this one
        d["chats"].setdefault("gem-video", d["chats"]["gem-video-curto"])
    s, de = server, {"gem-editar": "gem-video", "gem-prolongar": "gem-video", "gem-corrigir": "gem-imagem"}.get(passo)
    if de and de not in d["chats"]:
        raise SystemExit(f"Falta o resultado de {de}. Nada enviado.")
    chat = d["chats"].get(de)
    foto = FOTO.format(fundo=CENARIO)
    envio = {"gem-video": lambda: s.gemini_generate_video(spec=PRAIA, aspect="9:16", dry_run=False),
             "gem-video-curto": lambda: s._run(s.Gemini, "generate_video", CURTO, aspect="9:16"),
             "gem-video-final": lambda: s._run(s.Gemini, "generate_video", CURTO, aspect="9:16"),
             "gem-editar": lambda: s.gemini_continuar(chat, "add a red bandana around the dog's neck", "editar_video", executar=True),
             "gem-prolongar": lambda: s.gemini_continuar(chat, "the dog walks away along the shore", "prolongar_video", executar=True),
             "gem-imagem": lambda: s.gemini_generate_image(foto, aspect="1:1", executar=True),
             "gem-corrigir": lambda: s.gemini_continuar(chat, "replace the wooden table with a dark stone table", "editar_imagem", executar=True),
             "gem-lote": lambda: s.gemini_generate_image(foto, aspect="1:1", quantidade=3, executar=True)}.get(passo)
    if not envio:
        raise SystemExit(__doc__)
    d["feitos"].append(passo)
    GEM.write_text(json.dumps(d))
    t0 = time.monotonic()
    r = await envio()
    out = r if isinstance(r, dict) else json.loads(r[0])
    if out.get("enviado") == "não" or out.get("precisa_ok"):  # stopped before the send: it may run again
        d["feitos"].remove(passo)
    if out.get("files"):
        d["chats"][passo] = out["chat_url"]
    elif out.get("status") == "pending":
        d.setdefault("esperando", {})[passo] = out["chat_url"]
    GEM.write_text(json.dumps(d))
    return {"segundos": round(time.monotonic() - t0, 1), **out}


async def tela_organizar() -> dict:
    """What the menus of Gemini and Vids offer for naming, notebooks and folders. Opens menus and one dialog, confirms nothing."""
    import organizar_tela
    import vids_driver as vids
    out = {"envios": 0}
    curto = lambda nomes: [" ".join(n.split())[:40] for n in nomes if n.strip()][:40]  # noqa: E731
    chats = list(json.loads(GEM.read_text())["chats"].values()) if GEM.exists() else []
    if chats:
        async with server.Gemini() as g:
            p = g.page
            await g._open_chat(chats[-1])
            achou = await organizar_tela.menu_da_conversa(p, chats[-1])
            out["gemini_menu"] = curto(await p.get_by_role("menuitem").all_inner_texts()) if achou else {
                "não achei": "a conversa na lista lateral", "links_dela": await p.locator(f'a[href*="{chats[-1].rsplit("/", 1)[-1]}"]').count(),
                "links_de_conversa": await p.locator('a[href*="/app/"]').count(), "botoes": curto([await b.get_attribute("aria-label") or "" for b in await p.locator("button[aria-label]:visible").all()])}
            item = p.get_by_role("menuitem", name=organizar_tela.RX_CADERNO)
            if achou and await item.count() == 1:
                await item.click()
                await p.wait_for_timeout(2500)
                caixa = p.get_by_role("dialog")
                out["gemini_caderno"] = {k: curto(await caixa.get_by_role(k).all_inner_texts()) for k in ("button", "option", "menuitem", "radio", "textbox")}
                out["gemini_caderno"]["texto"] = " ".join((await caixa.all_inner_texts() or [""])[0].split())[:400]
            await p.keyboard.press("Escape")
            out["gemini_criar_caderno"] = curto(await p.locator("button:visible, a:visible").filter(has_text=re.compile("notebook|caderno", re.I)).all_inner_texts()) + curto(
                [await b.get_attribute("aria-label") or "" for b in await p.get_by_role("button", name=re.compile("notebook|caderno", re.I)).all()])
            out["gemini_botoes_do_topo"] = curto([await b.get_attribute("aria-label") or "" for b in await p.get_by_role("banner").get_by_role("button").all()])
    async with server.Flow(True) as f:
        p = f.page
        await vids.open_doc(p, "")
        await vids.role(p, "button", "Crie um vídeo horizontal").click()
        await p.get_by_text("Vídeo em branco", exact=True).click()
        await vids.step(p, dict(acao="nome", valor="teste organizar"), False)
        await p.locator("#docs-file-menu").click()
        await p.wait_for_timeout(800)
        out["vids_arquivo"] = curto(await p.get_by_role("menuitem").all_inner_texts())
        await p.keyboard.press("Escape")  # only read: on 30/12/2026 a click on "Mover" here hit "Mover para o lixo"
        out["vids_topo"] = curto(await p.evaluate("""() => [...document.querySelectorAll('#docs-titlebar-container [aria-label], #docs-titlebar-container [data-tooltip], .docs-titlebar-badges [aria-label]')]
            .filter(e => e.getClientRects().length).map(e => e.getAttribute('aria-label') || e.getAttribute('data-tooltip') || '')"""))
    return out


async def main(passo: str):
    server.pasta_projeto("teste-novidades-google")
    if passo == "menu":
        return [(await server.google_onde_criar(t, atualizar=t == "video"))["texto"] for t in ("video", "imagem")]
    if passo == "tela-video":
        return await server.google_conferir_tela("gemini_video")
    if passo in ("tela-vids", "vids"):
        return await ferramenta("vids_gerar_video")(spec=VIDEO_3S, aspect="9:16", segundos=3, resolucao="720p",
                                                    dry_run=False, conferir_tela=passo == "tela-vids")
    if passo == "gratis":
        r = await varios(["ler", "tela-narracao", "tela-musica", "tela-imagem", "baixar-musica"])
        prontas = {k: bool(isinstance(r[t]["resultado"], dict) and r[t]["resultado"].get("pronta")) for k, t in GERA.items()}
        ja = json.loads(REGISTRO.read_text())["gerados"] if REGISTRO.exists() else []
        REGISTRO.write_text(json.dumps({"prontas": prontas, "gerados": ja}))
        return {"pode_gerar": prontas}
    if passo == "gera":
        if not REGISTRO.exists():
            raise SystemExit("Rode gratis antes.")
        d = json.loads(REGISTRO.read_text())
        fila = [k for k in GERA if d["prontas"].get(k) and k not in d["gerados"]]
        REGISTRO.write_text(json.dumps({**d, "gerados": d["gerados"] + fila}))  # before the first send: a crash must not repeat it
        await varios(fila)
        return {"rodou": fila, "pulou": [k for k in GERA if k not in fila]}
    if passo == "menu-som":
        return [(await server.google_onde_criar(t))["texto"] for t in ("narracao", "musica")]
    if passo == "ler":
        import endpoints
        return await endpoints.ler()
    if passo in ("tela-narracao", "narracao"):
        return await ferramenta("vids_gerar_narracao")("Hoje tem picanha na brasa. Vem pra cá!", executar=passo == "narracao", conferir_tela=passo == "tela-narracao")
    if passo in ("tela-musica", "musica"):
        return await ferramenta("vids_gerar_musica")("Instrumental curto de samba leve, violão e pandeiro, clima alegre, sem voz",
                                                     executar=passo == "musica", conferir_tela=passo == "tela-musica")
    if passo in ("tela-imagem", "imagem-vids"):
        return await ferramenta("vids_gerar_imagem")(FOTO.format(fundo=CENARIO), aspect="16:9", executar=passo == "imagem-vids", conferir_tela=passo == "tela-imagem")
    if passo == "baixar-musica":
        return await server.labs_driver.flow_music_baixar()
    if passo == "vozes":
        return await ferramenta("vids_vozes")()
    if passo == "flow-precos":
        async with server.Flow() as f:
            f.so_leitura = True
            return await f.ler_precos()
    if passo in ("flow-custo", "flow-360"):
        # The budget is stored by the skill: the same id never spends more than 3 credits in total, even if this runs again.
        fotos = sorted((f for f in server.pastas.paths()["imagem"].glob("*") if f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")), key=lambda f: f.stat().st_mtime)
        if not fotos:
            raise SystemExit("Falta uma foto no projeto de teste para servir de referência. Rode gem-imagem antes.")
        r = await server.flow_ingredients_video(spec=VIDEO_3S, references=[str(fotos[-1])], aspect="9:16", resolution="360p", segundos=3, max_credits=3,
                                                dry_run=passo == "flow-custo", budget={"id": "teste-360p", "limit": 3})
        d = json.loads(r[0])
        if d.get("item_id"):
            ITEM_360.write_text(json.dumps({"item_id": d["item_id"]}))
        return d
    if passo in ("ampliar-tela", "ampliar"):
        if not ITEM_360.exists():
            raise SystemExit("Rode flow-360 antes.")
        return json.loads((await server.flow_ampliar_video(json.loads(ITEM_360.read_text())["item_id"], executar=passo == "ampliar",
                                                           conferir_tela=passo == "ampliar-tela"))[0])
    if passo == "gem-diagnostico":  # reads the video conversations already made and the video screen. Sends nothing
        achados = {}
        for f in (GEM, Path.home() / ".google-flow-mcp" / "state.json"):
            if f.exists():
                for u in re.findall(r"https://gemini\.google\.com/app/[\w-]{6,}", f.read_text(encoding="utf-8")):
                    achados.setdefault(u, f.name)
        for u in sys.argv[2:]:
            achados[u] = "pedido"
        out = {"tela": await server.google_conferir_tela("gemini_video"), "conversas": []}
        for u, de in list(achados.items())[:8]:
            r = await server._run(server.Gemini, "ler_conversa", u)
            out["conversas"].append({"de": de, **r})
        return out
    if passo == "tela-organizar":
        return await tela_organizar()
    if passo.startswith("gem-"):
        return await gemini_uma_vez(passo)
    if passo == "agy":
        return await ferramenta("antigravity_generate_image")(FOTO.format(fundo=CENARIO), aspect="1:1", executar=True)
    if passo == "ok" and len(sys.argv) > 3:
        return server.celular.liberar(sys.argv[2], sys.argv[3])
    if passo == "telas":
        return [await server.google_conferir_tela(t) for t in ("gemini_imagens", "gemini_estilos", "flow")]
    if passo == "cota":
        return (await server.google_quota())
    if passo == "recorte":
        return await server.gemini_generate_image(FOTO.format(fundo="isolated on a transparent background"), aspect="1:1", transparente=True, executar=True)
    if passo == "lote":
        return await server.gemini_generate_image(FOTO.format(fundo=CENARIO), aspect="1:1", quantidade=3, executar=True)
    if passo == "flow":
        return await server.flow_generate_image(FOTO.format(fundo=CENARIO), aspect="1:1", resolution="1K",
                                                modelo="nb3", executar=True)
    if passo == "video":
        return await server.gemini_generate_video(spec=VIDEO, aspect="9:16", dry_run=False)
    if passo == "recuperar" and len(sys.argv) > 2:
        r = await server.gemini_recuperar(chat_url=sys.argv[2])
        out = json.loads(r[0]) if isinstance(r, (list, tuple)) else r
        if out.get("files") and GEM.exists():  # the video came late: the steps that depend on it may go on
            d = json.loads(GEM.read_text())
            if "gem-video" in d["feitos"] and "gem-video" not in d["chats"] and out["files"][0].endswith(".mp4"):  # sent before this was written down
                d["chats"]["gem-video"] = sys.argv[2]
            for nome in [n for n, u in d.get("esperando", {}).items() if u == sys.argv[2]]:
                d["chats"][nome] = d["esperando"].pop(nome)
            GEM.write_text(json.dumps(d))
        return out
    raise SystemExit(__doc__)


if __name__ == "__main__":
    out = asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else ""))
    print(json.dumps(out, ensure_ascii=False, indent=1) if isinstance(out, dict) else
          "\n".join(x if isinstance(x, str) else json.dumps(x, ensure_ascii=False, indent=1) if isinstance(x, dict) else f"[{type(x).__name__}]" for x in out))
