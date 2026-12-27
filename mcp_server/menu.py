"""O menu "onde você quer criar?": o que resta, o que esta peça gasta e uma sugestão, em texto que cabe no celular.

Só compara leituras. Não envia, não reserva e não autoriza. Cada número diz se é exato, estimado ou desconhecido.
Um serviço que nunca entregou um arquivo de verdade neste computador aparece com aviso e não é sugerido.
"""
from __future__ import annotations

import datetime
import json
import re
import time

import cotas_imagem

FLOW_VIDEO = {"Flow Omni": 24, "Flow Veo Lite": 10}  # 720p, 8 s, medidos em FINDINGS.md. A tela confirma antes do envio.
FLOW_MES = 1000  # créditos por mês no AI Pro, só para comparar quanto sobra
# https://support.google.com/docs/answer/15609411, conferido em 27/12/2026
VIDS_SEGUNDOS = {"gratis": 60, "plus": 60, "pro": 500, "ultra": 2500}
VIDS_MIN, VIDS_MAX, VIDS_REFERENCIAS = 3, 15, 7
VALE_S = 600  # por quanto tempo uma leitura serve
EM_TESTE = {"Google Vids", "Antigravity"}
OUTROS = {
    "imagem": "Também há 30 imagens por mês no Vids e o AI Studio sem chave. A skill ainda não baixa o arquivo deles.",
    "video": "Vídeo com pessoa mostrando produto: o Muse tem cota própria, fora do Google.",
}


def _pacifico(agora: float) -> datetime.datetime:
    """Google resets the Vids month at midnight Pacific. A fixed -8 h is at most one hour off in summer."""
    return datetime.datetime.fromtimestamp(agora, datetime.timezone(datetime.timedelta(hours=-8)))


def _mes(state: dict, agora: float | None) -> tuple[dict, datetime.datetime]:
    hoje = _pacifico(time.time() if agora is None else agora)
    u = state.get("vids_segundos", {})
    return (dict(u) if u.get("mes") == hoje.strftime("%Y-%m") else {"mes": hoje.strftime("%Y-%m"), "usados": 0}), hoje


def anotar_vids(state: dict, segundos: int, agora: float | None = None) -> None:
    u, _ = _mes(state, agora)
    state["vids_segundos"] = {**u, "usados": u["usados"] + segundos}


def ler_vids(state: dict, restam: int, agora: float | None = None) -> None:
    """The balance shown by Vids itself. It replaces the local count and also covers what was made on the site."""
    u, hoje = _mes(state, agora)
    state["vids_segundos"] = {"mes": u["mes"], "usados": 0, "tela": restam, "lido": hoje.timestamp()}


def vids(state: dict, agora: float | None = None) -> dict:
    u, hoje = _mes(state, agora)
    limite = max(VIDS_SEGUNDOS[cotas_imagem.plano()], u.get("tela", 0))
    virada = (hoje.replace(day=1) + datetime.timedelta(days=32)).replace(day=1)
    return {"limite": limite, "restam": max(0, u.get("tela", limite) - u["usados"]), "usados": u["usados"], "renova": virada.strftime("%d/%m"), "lido": u.get("lido")}


def validar(state: dict, servico: str) -> None:
    """A real file arrived from this service, so the menu may suggest it."""
    state.setdefault("servicos_testados", {}).setdefault(servico, int(time.time()))


def testado(state: dict, servico: str) -> bool:
    return servico not in EM_TESTE or servico in state.get("servicos_testados", {})


def _plural(n: int, um: str, muitos: str) -> str:
    return f"{n} {um if n == 1 else muitos}"


def _data(texto) -> str | None:
    try:
        return datetime.datetime.fromisoformat(str(texto)).strftime("%d/%m")
    except ValueError:
        return None


def _gemini(uso: dict, tipo: str, quantidade: int, teto: int, por_video: int) -> dict:
    n = {k: (uso.get(k) or {}).get("used_pct") for k in ("current_5h", "weekly")}
    item = {"servico": "Gemini", "ferramenta": "gemini_generate_video" if tipo == "video" else "gemini_generate_image",
            "certeza": "estimado", "renova": (uso.get("current_5h") or {}).get("resets")}
    custo = por_video * quantidade if tipo == "video" else -(-quantidade // 4)
    item["gasta"] = f"perto de {custo}% da janela de 5 h" if tipo == "video" else f"até {custo}% da janela de 5 h"
    if any(type(v) is not int for v in n.values()):
        return {**item, "cabe": None, "livre": None, "resta": "não consegui ler"}
    livre = max(0, teto - max(n.values()))
    item.update(livre=livre, cabe=n["current_5h"] + custo <= teto and n["weekly"] + (quantidade if tipo == "video" else 1) <= teto,
                resta=f"{100 - n['current_5h']}% da janela de 5 h e {100 - n['weekly']}% da semana")
    if str(uso.get("paid_overage", "")).lower() not in ("desativado", "desativada", "off", "disabled"):
        item.update(cabe=False, aviso="A cobrança extra está ligada ou não deu para ler. A skill não envia assim.")
    elif not item["cabe"]:
        item["aviso"] = f"Não cabe agora. A skill para em {teto}%."
    return item


def _antigravity(leitura: dict, quantidade: int) -> dict:
    item = {"servico": "Antigravity", "ferramenta": "antigravity_generate_image", "certeza": "desconhecido", "renova": None,
            "gasta": "o Google não mostra o gasto", "livre": None, "cabe": None, "resta": "não consegui ler"}
    grupos = [c for c in leitura.get("cotas", []) if "gemini" in str(c.get("grupo", "")).lower() and c.get("restante_pct") is not None]
    if not grupos:
        return {**item, "aviso": leitura.get("aviso", "Sem leitura.")}
    menor = min(grupos, key=lambda c: c["restante_pct"])
    # Both windows, each with its name: one bare percentage reads like the Gemini app's own balance.
    prazos = {}
    for c in grupos:
        nome = _prazo(c.get("janela"))
        prazos[nome] = min(prazos.get(nome, 100), c["restante_pct"])
    resta = " e ".join(f"{int(v)}% {nome}" for nome, v in sorted(prazos.items(), key=lambda x: x[0] != "da janela de 5 h"))
    item.update(livre=int(menor["restante_pct"]), cabe=menor["restante_pct"] > 15 and quantidade == 1, resta=resta,
                aviso="Cota separada do app Gemini. " + ("Sai em cerca de 1K, e o limite só de imagens não aparece." if quantidade == 1 else "Uma imagem por envio."))
    try:
        hora = datetime.datetime.fromisoformat(str(menor.get("renova_utc")).replace("Z", "+00:00")).astimezone()
        item["renova"] = hora.strftime("%d/%m %H:%M") + (" (semana)" if _prazo(menor.get("janela")) == "da semana" else "")
    except ValueError:
        pass
    return item


def _prazo(janela) -> str:
    nome = str(janela or "").lower()
    if "week" in nome or "seman" in nome:
        return "da semana"
    if re.search(r"\b5\s*-?_?h|five", nome) or nome.startswith("5"):
        return "da janela de 5 h"
    return "de um prazo que a leitura não diz"


def montar(tipo: str, leituras: dict, state: dict, *, quantidade: int = 1, segundos: int = 8, resolucao: str = "2K",
           referencias: int = 0, quadro_final: bool = False, transparente: bool = False, teto_gemini: int = 85,
           por_video: int = 16, agora: float | None = None) -> dict:
    """Pure comparison: readings in, menu out."""
    uso, flow = leituras.get("gemini") or {}, leituras.get("flow") or {}
    itens = [_gemini(uso, tipo, quantidade, teto_gemini, por_video)]
    if tipo == "video":
        itens[0].update(duracao="uns 10 s")
        v = vids(state, agora)
        custo = segundos * quantidade
        x = {"servico": "Google Vids", "ferramenta": "vids_gerar_video", "certeza": "estimado", "gasta": f"{custo} s",
             "resta": f"{v['restam']} de {v['limite']} s no mês" if v["lido"] else "não consegui ler", "renova": v["renova"], "lido": v["lido"],
             "livre": round(100 * v["restam"] / v["limite"]) if v["lido"] else None, "cabe": v["restam"] >= custo, "duracao": f"{segundos} s"}
        if not v["lido"]:  # the plan's allowance is not the balance: videos made on the site also count
            x["aviso"] = f"O plano dá {v['limite']} s por mês. Não sei quanto resta até abrir a tela do Vids, e ela confere antes do envio."
        if not VIDS_MIN <= segundos <= VIDS_MAX:
            x.update(cabe=False, aviso=f"Aceita de {VIDS_MIN} a {VIDS_MAX} segundos.")
        elif referencias > VIDS_REFERENCIAS:
            x.update(cabe=False, aviso=f"Aceita até {VIDS_REFERENCIAS} fotos.")
        itens.append(x)
        saldo = flow.get("credits")
        for nome, preco in FLOW_VIDEO.items():
            total = preco * quantidade
            ok = type(saldo) is int
            itens.append({"servico": nome, "ferramenta": "flow_frames_video", "certeza": "exato", "gasta": f"{total} créditos",
                          "creditos": total, "resta": f"{saldo} créditos" if ok else "não consegui ler",
                          "sobra": f"{saldo - total} créditos" if ok and saldo >= total else None, "renova": _data(flow.get("resets_at")),
                          "livre": round(100 * saldo / FLOW_MES) if ok else None, "cabe": saldo >= total if ok else None, "duracao": "8 s"})
        if not referencias:
            itens[2]["aviso"] = "Parte de uma imagem, que eu crio antes sem gastar crédito."
        if quadro_final:
            for x in itens[:2]:
                x.update(cabe=False, aviso="Não termina numa foto exata. Só o Flow faz isso.")
    else:
        r = cotas_imagem.resumo(state, agora)["nano_banana_3"]
        k = resolucao.lower()
        resta, limite = r["restam_" + k], r["limite_" + k]
        itens.append({"servico": "Flow", "ferramenta": "flow_generate_image", "certeza": "exato", "livre": round(100 * resta / limite) if limite else 0,
                      "gasta": f"{_plural(quantidade, 'imagem', 'imagens')} da franquia do dia, 0 créditos", "cabe": resta >= quantidade,
                      "resta": f"{resta} em {resolucao} hoje", "renova": r["renova"],
                      **({"aviso": "Um envio para cada imagem."} if quantidade > 1 else {})})
        itens.append(_antigravity(leituras.get("antigravity") or {}, quantidade))
        if transparente:
            for x in itens[1:]:
                x.update(cabe=False, aviso="Não entrega fundo transparente de verdade.")
        elif quantidade > 10:
            itens[0].update(cabe=False, aviso="Até 10 imagens por envio.")
    for x in itens:
        x["testado"] = testado(state, x["servico"])
        if not x["testado"]:
            x["aviso"] = " ".join(filter(None, [x.get("aviso"), "Falta o primeiro teste real."]))
    bons = [x for x in itens if x["cabe"] and x["testado"]]
    # What the plan includes comes before credits. Then the one with more left.
    escolha = max(bons, key=lambda x: (not x.get("creditos"), x["livre"] or 0, x.get("creditos", 0)), default=None)
    itens.sort(key=lambda x: (x is not escolha, not x["cabe"], not x["testado"], bool(x.get("creditos")), -(x["livre"] or 0)))
    for i, x in enumerate(itens, 1):
        x["numero"] = i
    if not escolha:
        motivo = "Nada já testado cabe agora. Dá para esperar a renovação."
    elif escolha.get("creditos"):
        motivo = "O que está incluso não atende este pedido. Este gasta crédito."
    elif len(bons) == 1:
        motivo = "É o que atende e tem espaço agora."
    else:
        motivo = "Já vem no plano e é o que tem mais espaço livre" + ("." if all(x["testado"] for x in itens if x["cabe"]) else " entre os já testados.")
    return {"tipo": tipo, "quantidade": quantidade, "opcoes": itens, "sugestao": escolha["servico"] if escolha else None,
            "motivo": motivo, "outros": OUTROS[tipo], "envios": 0, "autorizado": False}


def texto(menu: dict, lido: str = "") -> str:
    """Ready to paste in any chat. Plain lines and numbers, no table and no window."""
    n, video = menu["quantidade"], menu["tipo"] == "video"
    if n == 1:
        peca = "este vídeo" if video else "esta imagem"
    else:
        peca = f"estes {n} vídeos" if video else f"estas {n} imagens"
    linhas = [f"Onde você quer criar {peca}?", ""]
    for x in menu["opcoes"]:
        gasto = x["gasta"] if x["certeza"] == "desconhecido" else f"gasta {x['gasta']}"
        if x["certeza"] == "estimado":
            gasto += " (estimado)"
        resta = "saldo sem leitura" if "não consegui" in x["resta"] else f"resta {x['resta']}"
        frases = [f"gasta {x['creditos']} de {x['resta']}" if x.get("sobra") else f"{gasto}, {resta}"]
        if x.get("duracao"):
            frases.append(f"Sai com {x['duracao']}")
        if x.get("renova"):
            frases.append(f"Renova {x['renova']}")
        marca = " (sugestão)" if x["servico"] == menu["sugestao"] else ""
        linhas.append(f"{x['numero']}. **{x['servico']}{marca}:** " + ". ".join(frases) + "." + (f" {x['aviso']}" if x.get("aviso") else ""))
    fim = f"Sugiro o {menu['sugestao']}. {menu['motivo']}" if menu["sugestao"] else menu["motivo"]
    contagem = [x["servico"] for x in menu["opcoes"] if x["servico"] == "Flow"]
    nota = f" No {contagem[0]} eu conto só o que a skill gerou." if contagem else ""
    lida = next((x["lido"] for x in menu["opcoes"] if x.get("lido")), None)
    if lida:
        nota = f" O saldo do Vids é da tela dele, lido em {time.strftime('%d/%m às %H:%M', time.localtime(lida))}."
    linhas += ["", fim, "", "Responda com o número." + (f" Li os saldos às {lido}." if lido else "") + nota]
    return "\n".join(linhas)


def _arquivo():
    import flow_driver
    return flow_driver.HOME / "leituras.json"


def guardar_leitura(leituras: dict) -> None:
    f = _arquivo()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"em": time.time(), **leituras}), encoding="utf-8")


def ler_leitura() -> dict | None:
    try:
        d = json.loads(_arquivo().read_text(encoding="utf-8"))
        return d if 0 <= time.time() - d["em"] < VALE_S else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def esquecer_leitura() -> None:
    """After any send the saved balances are old."""
    try:
        _arquivo().unlink(missing_ok=True)
    except OSError:
        pass
