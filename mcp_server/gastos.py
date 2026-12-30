"""Uma frase de gasto para mostrar antes de cada geração. Diz se o número é exato, estimado ou desconhecido.

Exato: créditos do Flow, lidos na tela. Estimado: Gemini e Muse, medidos neste computador. O resto não publica preço.
"""
from __future__ import annotations

import cotas_imagem

MEDIDO = {  # medições de dezembro/2026, em FINDINGS.md
    "Gemini generate_video": "perto de 15% da janela de 5 h",
    "Muse generate_video": "perto de 2% da cota gratuita da semana",
}


def previsao(pool: str, creditos: int | None = None, quantidade: int = 1, resolucao: str = "2K", estado=None) -> str:
    if pool in ("Flow generate_image", "Flow edit_image"):
        resolucao = (resolucao or "2K").upper()
        try:  # a bookkeeping error must never hide a finished image
            resta = cotas_imagem.resumo(estado() if callable(estado) else estado)["nano_banana_3"]["restam_" + resolucao.lower()]
            sobra = f" Pela contagem local, restam {resta} em {resolucao} hoje."
        except Exception:
            sobra = ""
        return f"Exato: 0 créditos do Flow. Usa 1 imagem da franquia do dia, em {resolucao}.{sobra}"
    if pool == "Flow upscale_video":
        return "Estimado: 0 créditos. A ajuda do Google diz que ampliar vídeo de até 10 s é gratuito. A skill para se a tela mostrar preço e confere o saldo depois."
    if pool.startswith("Flow"):
        if creditos:
            return f"Exato: {creditos} créditos do Flow."
        return "Desconhecido. Simule com dry_run=true para ler os créditos na tela."
    if pool == "Gemini generate_image":
        return (f"Estimado: {quantidade} {'imagem' if quantidade == 1 else 'imagens'}, até {-(-quantidade // 4)}% da janela de 5 h. Sem crédito pago. "
                "O Google não publica o número.")
    if pool == "Muse generate_image":
        return "Desconhecido. Sai da cota gratuita do Muse, sem crédito pago."
    if pool in MEDIDO:
        return f"Estimado: {MEDIDO[pool]}. Sem crédito pago."
    if pool.startswith("Studio "):
        return "Desconhecido na cota diária do modelo. Sem cobrança, porque a página confirma uso sem chave."
    if pool.startswith("API "):
        return "Desconhecido. Usa a chave da API e pode haver cobrança."
    return "Desconhecido. O serviço não mostra o preço antes de gerar."
