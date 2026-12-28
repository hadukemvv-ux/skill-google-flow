"""Teste real no PC, um passo por vez, com o código desta pasta (não mexe na versão instalada).

python scripts/teste_real.py menu      mostra "onde você quer criar?" com os saldos reais, sem gastar
python scripts/teste_real.py tela-video   abre Criar vídeo no Gemini e para, sem gastar
python scripts/teste_real.py tela-vids    preenche um vídeo no Vids e para antes de Gerar. Não gasta, mas cria um documento em branco
python scripts/teste_real.py vids      1 vídeo de 3 s no Vids, 3 segundos do saldo do mês
python scripts/teste_real.py agy       1 imagem no Antigravity
python scripts/teste_real.py menu-som  "onde você quer criar?" para narração e música, sem gastar
python scripts/teste_real.py ler       lê os botões reais de narração, música e imagem do Vids e o menu de uma música no Flow Music. Não gera, mas cria um documento em branco
python scripts/teste_real.py tela-musica   preenche a música no Vids e para antes de gerar
python scripts/teste_real.py narracao  1 narração curta no Vids, sem limite no plano
python scripts/teste_real.py musica    1 clipe de 30 s no Vids, 1 dos 50 do mês
python scripts/teste_real.py imagem-vids   1 imagem dentro de um documento do Vids, 1 das 30 do mês
python scripts/teste_real.py baixar-musica   baixa a primeira música da biblioteca do Flow Music, sem gerar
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
import sys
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


async def ler():
    """Names of the real controls, so the code can follow the screen and not the help page. Sends nothing."""
    import labs_driver as labs
    import vids_driver as vids
    out = {}
    async with vids.Flow(True) as f:
        p = f.page
        await vids.open_doc(p, "")
        await vids.role(p, "button", "Crie um vídeo horizontal").click()
        await p.get_by_text("Vídeo em branco", exact=True).click()
        await vids.step(p, dict(acao="nome", valor="teste leitura de telas"), False)
        for painel in ("narracao", "musica", "imagem"):
            try:
                side = await vids.panel(p, painel)
                await p.wait_for_timeout(1500)
                out["vids " + painel] = vids.clean(await side.aria_snapshot())
            except Exception as e:
                out["vids " + painel] = "falhou: " + str(e).splitlines()[0][:200]
    try:
        async with labs.session("flow_music", labs.BIBLIOTECA) as (p, r):
            linhas = await labs._faixas(p, r)
            out["flow music linhas"] = await linhas.count()
            if out["flow music linhas"]:
                linha = linhas.first
                await linha.hover()
                out["flow music botões da linha"] = await linha.locator("button").evaluate_all(
                    "es => es.map(e => e.getAttribute('aria-label') || e.innerText.trim() || '(sem nome)')")
                mais = linha.get_by_role("button", name=labs.RX_MAIS)
                if await mais.count():
                    await mais.last.click()
                    await p.wait_for_timeout(1000)
                    out["flow music menu"] = await p.locator("[role=menu]:visible").all_inner_texts()
                    await p.keyboard.press("Escape")
    except ValueError as e:
        out["flow music"] = str(e)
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
    if passo == "menu-som":
        return [(await server.google_onde_criar(t))["texto"] for t in ("narracao", "musica")]
    if passo == "ler":
        return await ler()
    if passo == "narracao":
        return await ferramenta("vids_gerar_narracao")("Hoje tem picanha na brasa. Vem pra cá!", executar=True)
    if passo in ("tela-musica", "musica"):
        return await ferramenta("vids_gerar_musica")("Instrumental curto de samba leve, violão e pandeiro, clima alegre, sem voz",
                                                     executar=passo == "musica", conferir_tela=passo == "tela-musica")
    if passo == "imagem-vids":
        return await ferramenta("vids_gerar_imagem")(FOTO.format(fundo=CENARIO), aspect="16:9", executar=True)
    if passo == "baixar-musica":
        return await server.labs_driver.flow_music_baixar()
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
        return await server.gemini_recuperar(chat_url=sys.argv[2])
    raise SystemExit(__doc__)


if __name__ == "__main__":
    out = asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else ""))
    print(json.dumps(out, ensure_ascii=False, indent=1) if isinstance(out, dict) else
          "\n".join(x if isinstance(x, str) else json.dumps(x, ensure_ascii=False, indent=1) if isinstance(x, dict) else f"[{type(x).__name__}]" for x in out))
