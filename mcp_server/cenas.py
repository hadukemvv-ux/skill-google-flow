"""Em quantos envios um vídeo fica, contando as cenas antes de gerar.

Uma cena contínua usa o clipe mais longo do motor e segue do último quadro. Um cenário diferente é outro clipe, com o tempo dele.
Nenhum motor da skill faz 30 s num envio só (conferido em 30/12/2026).
"""
from __future__ import annotations

MINIMO = 3
PASSO = 10  # what Gemini makes at once, and what "continue" adds at once in Gemini and in Flow
FLOW_MAX = 15
VIDS_MAX = 15
VEO_S = 8


def creditos_flow(resolucao: str, segundos: int) -> int:
    """Omni, in one send. After the tenth second each one costs double: https://support.google.com/flow/answer/16526234"""
    base = {"360p": 1, "720p": 3}[resolucao]
    return base * (segundos + max(0, segundos - PASSO))


def partes(segundos: int, unico: int = PASSO) -> list[int]:
    """[10, 10, 10] for one scene of 30 s: the first is made, the others continue it. No part is shorter than a motor accepts."""
    if segundos <= unico:
        return [max(MINIMO, segundos)]
    out = [PASSO] * (segundos // PASSO)
    if resto := segundos % PASSO:
        out.append(resto)
        if resto < MINIMO:
            out[-2:] = [PASSO - (MINIMO - resto), MINIMO]
    return out


def planos(cenas: list[int]) -> dict[str, dict]:
    """For each motor: the sends of each scene, or why it does not fit."""
    longa = max(cenas)
    omni = [partes(s, FLOW_MAX) for s in cenas]
    preco = {r: sum(creditos_flow(r, p[0]) + sum(p[1:]) * creditos_flow(r, 1) for p in omni) for r in ("720p", "360p")}
    out = {
        "Gemini": {"partes": [partes(s) for s in cenas]},
        "Google Vids": {"partes": [[max(MINIMO, s)] for s in cenas]},
        "Flow Omni": {"partes": omni, "creditos": preco["720p"], "creditos_360p": preco["360p"]},
        "Flow Veo Lite": {"partes": [[VEO_S] for _ in cenas]}}
    if longa > VIDS_MAX:
        out["Google Vids"]["nao"] = f"Faz até {VIDS_MAX} s por cena e não continua do último quadro."
    if longa > VEO_S:
        out["Flow Veo Lite"]["nao"] = f"Faz {VEO_S} s fixos, e há cena de {longa} s."
    for x in out.values():
        x["envios"] = sum(len(p) for p in x["partes"])
    return out


def frase(plano: dict) -> str:
    """How the sends are split, in words that fit a phone."""
    n, ps = plano["envios"], plano["partes"]
    if n == 1:
        return "1 envio"
    if len(ps) == 1:
        return f"{n} envios na mesma cena, um seguindo do outro: " + " + ".join(map(str, ps[0])) + " s"
    return f"{n} envios, um clipe por cena: " + ", ".join(" + ".join(map(str, p)) for p in ps) + " s"
