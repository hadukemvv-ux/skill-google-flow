"""O que cada serviço do Google precisa ter na rede e na tela para a skill funcionar, e a leitura que confere isso.

Só observa o que a página já faz. Não chama nenhum endpoint, não envia pedido e não gera. Guarda apenas nomes: serviço,
caminho sem identificadores e `rpcids`. Nunca guarda cookie, corpo, token, conta, título nem link assinado.
"""
from __future__ import annotations

import json
import re
from urllib.parse import parse_qs, urlsplit

IGUAL, SUMIU, SEM_GERAR, SEM_VER = "igual", "sumiu", "não conferido sem gerar", "não deu para ver"
GOOGLE = re.compile(r"(^|\.)(google\.com|googleapis\.com|googleusercontent\.com|flow-content\.google|flowmusic\.app|gstatic\.com)$")
# Chamadas que o código procura pelo nome. ao_abrir: aparece só de abrir a página. Os outros só nascem quando a pessoa gera,
# envia uma foto ou guarda um quadro, por isso a leitura não consegue conferir.
REDE = {
    "flow": {
        "nzlxg": ("saldo de créditos", True),
        "Z9cAtf": ("criar imagem", False), "iFxMud": ("andamento de imagem e vídeo", False), "ogiZ0b": ("imagem, protocolo antigo", False),
        "eb1hJf": ("criar vídeo", False), "jwpduf": ("andamento de vídeo, protocolo antigo", False),
        "maseQ": ("enviar foto de referência", False), "jeNy9c": ("guardar quadro de um vídeo", False)},
}
# Vistas ao abrir o Flow e já anotadas em FINDINGS.md. Uma chamada fora daqui pode ser o nome novo de outra.
CONHECIDAS = {"flow": {"jHPbke", "ngNC2", "as29s", "mYWVGd", "o30O0e", "WuwhI", "QLXvEd", "KV2T2d", "xI9TVb", "NfrxTb",
                       "DTaVef", "HTrJv", "LPzVkd", "Yizz8d", "Zzl0ze", "cPZSdc", "mrlkwd", "qJcgMc", "tRARke", "ve2Lsc", "yBhWQ"}}  # second line: 29/12/2026
# Serviço que a skill dirige pelos botões: função -> (papel, nome). Lidos na tela real em 27/12/2026.
BOTOES = {
    "vids video": {"comando": ("textbox", ""), "definições": ("button", r"^(defini[cç][oõ]es|configura[cç][oõ]es) de gera|^generation settings"),
                   "gerar": ("button", r"^(gerar|generate)\b")},
    "vids narracao": {"roteiro": ("form", r"^Scripts$"), "voz": ("button", r"^(Alterar voz|Change voice)$"),
                      "inserir": ("button", r"^(Inserir narra[cç][aã]o|Insert voiceover)$")},
    "vids musica": {"comando": ("textbox", ""), "duração e voz": ("button", r"(Completa|Full|30 s)"), "gerar": ("button", r"^(Gerar|Generate)$")},
    "vids imagem": {"comando": ("textbox", ""), "formato": ("button", r"^(Formato|Aspect ratio|Format)$"), "criar": ("button", r"^(Criar|Create)$")},
    "flow music": {"menu da faixa": ("button", r"^More options")},
    "gemini": {"ferramentas": ("button", r"carregamento e ferramentas|upload (and|&) tools")},
}


def nome(metodo: str, url: str) -> str | None:
    """A call as service + path + rpcids, with everything that could identify a person or a file replaced by *."""
    u = urlsplit(url)
    if u.scheme != "https" or not GOOGLE.search(u.hostname or ""):
        return None
    partes = [p if re.fullmatch(r"[A-Za-z_.$:-]{1,40}", p) and not re.search(r"[a-z]-[a-z]+-[a-z]", p) and "@" not in p else "*"
              for p in u.path.split("/")[1:8] if p]
    rpc = [r for r in parse_qs(u.query).get("rpcids", [""])[0].split(",") if re.fullmatch(r"\w{4,12}", r)]
    return f"{metodo} {u.hostname}/" + "/".join(partes) + (" " + ",".join(rpc) if rpc else "")


class Rede:
    """Names of the data calls a page makes. `marcar` separates what comes after a click from what was there before."""

    def __init__(self, page):
        self.antes: set[str] = set()
        self.agora: dict[str, int] = {}
        page.on("request", self._anotar)

    def _anotar(self, r) -> None:
        try:
            if r.resource_type in ("xhr", "fetch", "media", "eventsource", "websocket") and (n := nome(r.method, r.url)):
                self.agora[n] = self.agora.get(n, 0) + 1
        except Exception:
            pass  # observing must never break the page being observed

    def marcar(self) -> None:
        self.antes |= set(self.agora)
        self.agora = {}

    def novas(self) -> list[str]:
        return sorted(set(self.agora) - self.antes)

    def rpcs(self) -> set[str]:
        return {r for n in {*self.antes, *self.agora} if " " in n.split("/", 1)[-1] for r in n.rsplit(" ", 1)[-1].split(",")}


def comparar(servico: str, vistos: set[str]) -> dict:
    """What the code looks for by name against what the page called on opening."""
    precisa = REDE.get(servico, {})
    estado = {k: {"para": para, "estado": IGUAL if k in vistos else SUMIU if ao_abrir else SEM_GERAR} for k, (para, ao_abrir) in precisa.items()}
    if not vistos:
        for v in estado.values():
            v["estado"] = SEM_VER if v["estado"] == SUMIU else v["estado"]
    return {"chamadas": estado, "desconhecidas": sorted(vistos - set(precisa) - CONHECIDAS.get(servico, set()))}


async def botoes(raiz, tela: str) -> dict:
    """Buttons and fields the skill presses, found or not. Shows only the function, never the text on the screen."""
    out = {}
    for funcao, (papel, padrao) in BOTOES[tela].items():
        alvo = raiz.get_by_role(papel, **({"name": re.compile(padrao, re.I)} if padrao else {}))
        try:
            out[funcao] = IGUAL if await alvo.count() else SUMIU
        except Exception:
            out[funcao] = SEM_VER
    return out


def forma(x, nivel: int = 0):
    """The shape of an answer: field names, small numbers and fixed words in capitals. Any other text becomes "texto"."""
    if nivel > 8:
        return "..."
    if isinstance(x, dict):
        return {(k if re.fullmatch(r"[A-Za-z_]{1,40}", str(k)) else "*"): forma(v, nivel + 1) for k, v in list(x.items())[:30]}
    if isinstance(x, list):
        return [forma(v, nivel + 1) for v in x[:30]]
    if x is None or isinstance(x, bool):
        return x
    if isinstance(x, (int, float)):
        return x if abs(x) < 1e6 else "número"
    return x if re.fullmatch(r"\d{1,6}|[A-Z]{2,}(_[A-Z0-9]+)+", str(x)) else "texto"


async def _servico(nome_, f) -> dict:
    try:
        return await f()
    except Exception as e:
        return {"estado": SEM_VER, "motivo": (str(e).splitlines() or [""])[0][:200]}


async def ler() -> dict:
    """Open each service, read and close. Creates one blank document in Vids. Generates nothing."""
    import labs_driver as labs
    import vids_driver as vids
    from flow_driver import Flow
    from gemini_driver import Gemini, GEMINI

    async def flow():
        async with Flow() as f:
            rede = Rede(f.page)
            saldo = await f.quota()
            tela = await f.inspect_ui()
            return {**comparar("flow", rede.rpcs()), "saldo_lido": bool(saldo.get("credits") is not None),
                    "botoes": {**{k: IGUAL for k in tela["encontrados"]}, **{k: SUMIU for k in tela["faltando"]}}}

    async def gemini():
        async with Gemini() as g:
            rede = Rede(g.page)
            uso = await g.quota()
            await g.page.goto(GEMINI, wait_until="domcontentloaded")
            await g.page.wait_for_timeout(5000)
            return {"botoes": await botoes(g.page, "gemini"), "uso_lido": bool(uso["gemini"].get("current_5h")), "chamadas_vistas": sorted(rede.agora)}

    async def google_vids():
        async with Flow(True) as f:
            p, out = f.page, {}
            rede, saldos = Rede(p), []
            p.on("response", lambda r: saldos.append(r) if (nome(r.request.method, r.url) or "").endswith("/quotaSummary") else None)
            await vids.open_doc(p, "")
            await vids.role(p, "button", "Crie um vídeo horizontal").click()
            await p.get_by_text("Vídeo em branco", exact=True).click()
            await vids.step(p, dict(acao="nome", valor="teste leitura de telas"), False)
            rede.marcar()
            for painel in ("video", "narracao", "musica", "imagem"):
                async def um(painel=painel):
                    side = await vids.panel(p, painel)
                    await p.wait_for_timeout(1500)
                    r = {"botoes": await botoes(side, "vids " + painel), "chamadas_novas": rede.novas()}
                    rede.marcar()
                    return r
                out[painel] = await _servico(painel, um)
            out["chamadas_ao_abrir"] = sorted(rede.antes)
            out["saldo_na_rede"] = SEM_VER  # the panels show no balance: this tells whether the page receives it
            for r in saldos[:1]:
                try:
                    out["saldo_na_rede"] = forma(json.loads((await r.text()).removeprefix(")]}'")))
                except Exception:
                    pass
            return out

    async def flow_music():
        async with labs.session("flow_music", labs.BIBLIOTECA) as (p, r):
            rede = Rede(p)
            await p.reload(wait_until="domcontentloaded")
            linhas = await labs._faixas(p, r)
            n = await linhas.count()
            if not n:
                menus = await r.get_by_role("button", name=re.compile("^More options for ", re.I)).count()
                return {**({"botoes": {"selecionar faixa": SUMIU}} if menus else {"estado": SEM_VER, "motivo": "a biblioteca está vazia"}),
                        "chamadas_vistas": sorted(rede.agora)}
            # The rows are found by this button, by its label. On the page it only turns visible with the pointer over the row.
            out = {"faixas": n, "botoes": {"selecionar faixa": IGUAL, **await botoes(linhas.first, "flow music")}}
            rede.marcar()
            await linhas.first.hover()
            await linhas.first.get_by_role("button", name=labs.RX_MAIS).last.click()
            await p.wait_for_timeout(1200)
            # Menu entries are fixed words of the site. Anything long could be a title, so it stays out.
            itens = [t.strip() for t in await p.get_by_role("menuitem").all_inner_texts()]
            out["menu"] = [t for t in itens if len(t) <= 30 and "\n" not in t]
            baixar = p.get_by_role("menuitem", name=labs.RX_BAIXAR)
            out["botoes"]["baixar"] = IGUAL if await baixar.count() else SUMIU
            if await baixar.count():
                await baixar.first.hover()  # only shows the formats, a click could start the download
                await p.wait_for_timeout(1000)
                depois = [t.strip() for t in await p.get_by_role("menuitem").all_inner_texts()]
                out["formatos"] = [t for t in depois if t not in itens and len(t) <= 30]
            out["chamadas_vistas"], out["chamadas_novas_no_menu"] = sorted(rede.antes), rede.novas()
            await p.keyboard.press("Escape")
            return out

    return {"envios": 0, "flow": await _servico("flow", flow), "gemini": await _servico("gemini", gemini),
            "vids": await _servico("vids", google_vids), "flow_music": await _servico("flow_music", flow_music)}
