"""Local-only dashboard. No network listener or MCP write endpoint."""

import asyncio
import datetime
import json
from pathlib import Path
import subprocess
import sys
import os

import consent
import pastas


def cache_path():
    return consent.DB.with_name("barras-central.json")


def save_metrics(data):
    rows = []

    def add(name, label, percent=None):
        rows.append([name, str(label)[:130], percent])

    flow = data.get("flow", {})
    if isinstance(flow, dict):
        add("Flow • créditos", flow.get("credits", "indisponível"))
    for key, val in data.get("barras_uso", {}).items():
        n = (
            data.get("gemini", {}).get("current_5h" if key == "5h" else "weekly") or {}
        ).get("used_pct")
        add("Gemini • uso " + key, val, n)
    other = data.get("outras_fontes", {})
    st = other.get("stitch", {})
    if st.get("limite_diario"):
        add(
            "Stitch • uso diário",
            st["barra_usada"],
            100 * st["usados_hoje"] / st["limite_diario"],
        )
    else:
        add("Stitch", "indisponível")
    for name in ("atual", "semanal"):
        window = other.get("notebooklm", {}).get("janelas", {}).get(name, {})
        add(
            "NotebookLM • " + name,
            window.get("barra_usada", "indisponível")
            + "  "
            + window.get("reposicao_tela", ""),
            window.get("usado_pct"),
        )
    add(
        "Flow Music • créditos",
        other.get("flow_music", {}).get("creditos_disponiveis", "indisponível"),
    )
    add(
        "Pomelli • uso diário",
        other.get("pomelli", {}).get("barra_usada", "desconhecido"),
    )
    add("Playground", "Cota diária desconhecida")
    add("Muse / Vids", "Sem medição integrada nesta tela")
    for key in ("antigravity", "api"):
        items = other.get(key, {}).get(
            "cotas" if key == "antigravity" else "modelos", []
        )
        if not items:
            add(key, "indisponível")
        for x in items:
            if key == "api":
                add("API • pico RPD • " + x["modelo"], x["pico_rpd"])
            else:
                add(
                    "Antigravity • " + x["grupo"],
                    str(x["restante"]) + " restantes • " + str(x["janela"]),
                )
    path = cache_path()
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(
        json.dumps([datetime.datetime.now().strftime("%d/%m/%Y %H:%M"), rows]),
        encoding="utf8",
    )
    tmp.replace(path)


async def refresh():
    import server

    data = await server.google_quota(incluir_barras=True)
    if "cache" in data:
        raise OSError(data["cache"])


def google_central() -> dict:
    """Abra a central local para o usuário editar limites, orçamentos e consultar barras. Nunca opere a janela pelo usuário."""
    subprocess.Popen(
        [sys.executable, "-B", str(Path(__file__).resolve()), pastas.project()],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    return {
        "projeto": pastas.project(),
        "envios": 0,
        "acao": "Central iniciada. Alterações somente na janela local.",
    }


if __name__ == "__main__":
    if sys.argv[1:] == ["--refresh"]:
        asyncio.run(refresh())
    else:
        import control_ui

        control_ui.show(project=sys.argv[1] if len(sys.argv) > 1 else pastas.project())
