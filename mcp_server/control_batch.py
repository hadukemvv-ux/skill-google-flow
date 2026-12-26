"""One-shot, ordered approvals scoped to an exact Labs destination and project."""

import asyncio
import re
import time
from contextvars import ContextVar
from typing import Literal

import consent
import pastas
import labs_driver as labs

_active = ContextVar("active_manifest", default=None)


def consume(pool, details):
    ticket = _active.get()
    if ticket is None:
        return False
    expected = ticket["item"]
    if (
        ticket["used"]
        or ticket["task"] is not asyncio.current_task()
        or ticket["project"] != pastas.project()
        or ticket["pool"] != pool
        or ticket["day"] != consent.day()
        or time.monotonic() > ticket["until"]
        or details.get("pedido") != expected
    ):
        raise ValueError("Lote divergente, expirado ou já usado.")
    with consent.closing(consent.connect()) as c:
        state = consent.snapshot(c)
        for key in consent.scopes(pool, pastas.project(), 1):
            used, cap = state.get(key, (0, 0))
            if not cap or used > cap:
                raise ValueError("Limite reduzido. Lote interrompido.")
    ticket["used"] = True
    return True


async def google_lote(
    servico: Literal["notebooklm", "stitch", "flow_music"],
    projeto: str,
    identificador: str,
    comandos: list[str],
    destino: str = "",
    executar: bool = False,
) -> dict:
    """Simule localmente 2 a 10 pedidos distintos em um projeto. NotebookLM e Flow Music exigem link.
    Executar exige aprovação humana da lista inteira. Custo variável. Não usar para teto em créditos.
    Reserva todos os envios. Para ao primeiro erro. Cliques não confirmam conclusão remota."""
    if not re.fullmatch("[a-z0-9][a-z0-9_-]{2,63}", identificador):
        raise ValueError(
            "Use identificador único de 3 a 64 caracteres minúsculos, números, - ou _."
        )
    if not projeto or projeto != pastas.project() or projeto == pastas.NO_PROJECT:
        raise ValueError("Selecione o mesmo projeto com pasta_projeto antes do lote.")
    if not 2 <= len(comandos) <= 10 or len({x.strip() for x in comandos}) != len(
        comandos
    ):
        raise ValueError("Use de 2 a 10 comandos distintos.")
    if servico == "stitch" and not destino:
        action = labs.stitch_design
        prefix = ()
    elif servico == "notebooklm" and destino:
        action = labs.notebooklm_perguntar
        prefix = (destino,)
    elif servico == "flow_music" and destino:
        action = labs.flow_music_criar
        prefix = (destino,)
    else:
        raise ValueError("Serviço ou destino inválido.")
    manifest = []
    for text in comandos:
        plan = await action(*prefix, text, executar=False)
        manifest.append({k: plan[k] for k in ("servico", "destino", "comando")})
    summary = dict(
        lote=identificador,
        projeto=projeto,
        pedidos=manifest,
        aviso="Custo variável por envio. Cada pedido pode produzir várias saídas. Reservas mantidas em caso de falha.",
    )
    if not executar:
        import gastos
        return dict(**summary, envios=0, simulacao=True, gasto_previsto=gastos.previsao("Labs"))
    pool = "Labs " + servico
    date = consent.day()
    await asyncio.to_thread(
        consent.authorize,
        pool,
        summary,
        quantity=len(manifest),
        batch=identificador,
        project=projeto,
    )
    deadline = time.monotonic() + 600
    results = []
    with pastas.downloading(projeto):
        for item in manifest:
            ticket = dict(
                pool=pool,
                project=projeto,
                item=item,
                used=False,
                until=deadline,
                day=date,
                task=asyncio.current_task(),
            )
            token = _active.set(ticket)
            try:
                response = await action(*prefix, item["comando"], executar=True)
                if not ticket["used"] or response.get("envios") != 1:
                    raise ValueError("Sem confirmação.")
                results.append("clique enviado")
            except Exception:
                results.append(
                    "incerto, conferir histórico"
                    if ticket["used"]
                    else "bloqueado antes do envio"
                )
                break
            finally:
                _active.reset(token)
    return dict(
        lote=identificador,
        reservados=len(manifest),
        cliques_confirmados=results.count("clique enviado"),
        resultados=results,
        nao_iniciados=len(manifest) - len(results),
        aviso="Confira os resultados. Não repetir.",
    )
