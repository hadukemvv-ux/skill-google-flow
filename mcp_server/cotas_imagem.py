"""Franquia diária de imagens do Flow e sugestão entre Flow e Gemini. Só contas locais, sem rede.

O Flow não mostra quanto falta das imagens do dia. Este módulo conta o que o MCP gerou e compara
com a tabela pública da ajuda do Google. O que a pessoa gerar direto no site não entra na conta.
"""
from __future__ import annotations

import os
import time

FONTE = "https://support.google.com/flow/answer/16729550"
CONFERIDO = "2026-12-23"
DIA = 86400
# Imagens por dia. "nb2" é a franquia única do Nano Banana 2.1 e do 2 Lite.
LIMITES = {
    "gratis": {"nb3_1k": 20, "nb3_2k": 0, "nb2": 400},
    "plus": {"nb3_1k": 150, "nb3_2k": 75, "nb2": 1000},
    "pro": {"nb3_1k": 150, "nb3_2k": 75, "nb2": 1000},
    "ultra": {"nb3_1k": 600, "nb3_2k": 300, "nb2": 1000},
}
MODELOS = ("nb3", "nb2.1", "nb2lite")


def plano() -> str:
    nome = os.environ.get("GOOGLE_FLOW_MCP_PLANO", "pro").strip().lower()
    return nome if nome in LIMITES else "pro"


def franquia(modelo: str) -> str:
    return "nb3" if modelo == "nb3" else "nb2"


def anotar(state: dict, modelo: str, resolucao: str, quantidade: int = 1, agora: float | None = None) -> None:
    """Registra imagens entregues. Recusa e falha não contam na franquia do Google."""
    agora = time.time() if agora is None else agora
    # Só a janela aberta de cada franquia fica. Cortar por idade mudaria o início das janelas seguintes.
    velhos = []
    for f in ("nb3", "nb2"):
        velhos += _janela([e for e in state.get("flow_imagens", []) if franquia(e["modelo"]) == f], agora)[0]
    velhos += [{"at": agora, "modelo": modelo, "res": resolucao.upper()}] * quantidade
    state["flow_imagens"] = velhos[-3000:]


def _janela(eventos: list[dict], agora: float) -> tuple[list[dict], float | None]:
    """A franquia volta 24 h depois da primeira imagem, não à meia-noite."""
    atual: list[dict] = []
    for e in sorted(eventos, key=lambda x: x["at"]):
        if atual and e["at"] >= atual[0]["at"] + DIA:
            atual = []
        atual.append(e)
    if not atual or agora >= atual[0]["at"] + DIA:
        return [], None
    return atual, atual[0]["at"] + DIA


def resumo(state: dict, agora: float | None = None) -> dict:
    agora = time.time() if agora is None else agora
    lim = LIMITES[plano()]
    eventos = state.get("flow_imagens", [])
    nb3, volta3 = _janela([e for e in eventos if franquia(e["modelo"]) == "nb3"], agora)
    nb2, volta2 = _janela([e for e in eventos if franquia(e["modelo"]) == "nb2"], agora)
    # A ajuda lista 1K e 2K separados, sem dizer se somam. Conta prudente: uma 2K vale duas 1K.
    gasto = sum(2 if e["res"] == "2K" else 1 for e in nb3)
    em_2k = sum(e["res"] == "2K" for e in nb3)
    sobra = max(0, lim["nb3_1k"] - gasto)
    hora = lambda t: time.strftime("%d/%m %H:%M", time.localtime(t)) if t else None
    return {
        "plano": plano(),
        "nano_banana_3": {"limite_1k": lim["nb3_1k"], "limite_2k": lim["nb3_2k"], "geradas_pelo_mcp": len(nb3),
                          "restam_1k": sobra, "restam_2k": max(0, min(lim["nb3_2k"] - em_2k, sobra // 2)),
                          "renova": hora(volta3)},
        "nano_banana_2": {"limite": lim["nb2"], "geradas_pelo_mcp": len(nb2),
                          "restam": max(0, lim["nb2"] - len(nb2)), "renova": hora(volta2)},
        "creditos": 0,
        "aviso": "Estimativa. Não vê o que foi gerado direto no site. O Google pode mudar os limites.",
        "fonte": FONTE, "conferido_em": CONFERIDO,
    }


def sugerir(flow: dict, gemini: dict, teto_gemini: int = 85) -> dict:
    """Compara a parte livre de cada franquia. Sugestão somente: não envia nem troca de serviço."""
    n = flow["nano_banana_3"]
    livre_flow = round(100 * n["restam_1k"] / n["limite_1k"]) if n["limite_1k"] else 0
    usos = [(gemini.get(k) or {}).get("used_pct") for k in ("current_5h", "weekly")]
    livre_gem = None if any(type(u) is not int for u in usos) else max(0, teto_gemini - max(usos))
    if livre_gem is None:
        servico, motivo = "Flow", "Não consegui ler o uso do Gemini."
    elif not livre_flow and not livre_gem:
        servico, motivo = "Nenhum", "As duas franquias parecem esgotadas."
    elif livre_flow >= livre_gem:
        servico, motivo = "Flow", "Tem mais franquia livre."
    else:
        servico, motivo = "Gemini", "Tem mais franquia livre."
    if servico != "Nenhum" and not livre_flow and livre_gem is None:
        servico, motivo = "Nenhum", "Flow esgotado e Gemini sem leitura."
    return {"sugestao": servico, "motivo": motivo, "livre_flow_pct": livre_flow, "livre_gemini_pct": livre_gem,
            "so_no_gemini": "Fundo transparente e várias imagens num envio só. Nesses pedidos a sugestão não vale, use o Gemini se couber.",
            "rascunho": "Para rascunho no Flow use modelo='nb2.1', que tem franquia separada.",
            "gasto_do_gemini": "O Google não publica o gasto por imagem. Medido em 23/12/2026: 4 imagens não moveram o "
                               f"percentual. A skill para de enviar imagens quando uma das janelas chega a {teto_gemini}%.",
            "autorizado": False}
