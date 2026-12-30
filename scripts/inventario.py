"""Conta o que já existe em cada serviço, só lendo este computador. Não abre navegador, não envia, não muda e não apaga nada.

    python -B scripts/inventario.py

A saída tem nomes de projetos: mostre à pessoa, não cole em lugar público.
"""
import json
import os
import subprocess
import sys
from collections import Counter
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
import mapa  # noqa: E402
import pastas  # noqa: E402


def catalogo() -> dict:
    import sqlite3
    import creations
    if not creations.DB.is_file():
        return {"aviso": "Sem catálogo."}
    with closing(sqlite3.connect(creations.DB.as_uri() + "?mode=ro", uri=True)) as c:
        linhas = c.execute("SELECT origem, projeto, original, prompt FROM assets WHERE apoio=0").fetchall()
    saida = {}
    for origem in mapa.SERVICOS:
        meus = [x for x in linhas if x[0] == origem]
        saida[origem] = {"arquivos": len(meus), "por_projeto": dict(Counter(x[1] for x in meus)), "com_pedido": sum(bool(x[3]) for x in meus),
                         "lugares_diferentes_com_link": len({x[2] for x in meus if x[2]})}
    return saida


def estado() -> dict:
    try:
        d = json.loads((mapa.HOME / "state.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"aviso": "Sem estado legível."}
    return {"projetos_do_flow_usados": int(bool(d.get("project_id"))), "itens_do_flow_conhecidos": len(set(d.get("files", {}).values())),
            "videos_esperando": len(d.get("pending_videos", {})), "gemini_esperando": len(d.get("gemini_pending", []))}


def antigravity() -> dict:
    base = Path.home() / ".gemini"
    cerebro, projetos = base / "antigravity-cli/brain", base / "config/projects"
    out = {"conversas_com_pasta": sum(x.is_dir() for x in cerebro.iterdir()) if cerebro.is_dir() else 0,
           "projetos": len(list(projetos.glob("*.json"))) if projetos.is_dir() else 0}
    try:
        import quota_readers
        exe = quota_readers.agy_path()
        if exe:  # "conversations list" is documented as read only
            r = subprocess.run([str(exe), "conversations", "list", "--limit", "0"], capture_output=True, encoding="utf-8", errors="replace",
                               stdin=subprocess.DEVNULL, timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            out["conversations_list"] = r.stdout[-6000:] or r.stderr[-500:]
    except Exception as e:
        out["conversations_list"] = f"não li ({type(e).__name__})"
    return out


def drive() -> dict:
    """Drive for desktop, if it is here. Only names in the root: does it show Vids documents as files?"""
    for letra in "GHIJDEF":
        for nome in ("Meu Drive", "My Drive"):
            raiz = Path(f"{letra}:/") / nome
            if os.name == "nt" and raiz.is_dir():
                return {"raiz": str(raiz), "vids_na_raiz": sum(x.suffix.lower() == ".gvid" for x in raiz.iterdir()),
                        "extensoes_na_raiz": dict(Counter(x.suffix.lower() for x in raiz.iterdir() if x.is_file()))}
    return {"aviso": "Drive para computador não encontrado."}


if __name__ == "__main__":
    print(json.dumps({"projetos_nas_pastas": pastas.projects(), "catalogo": catalogo(), "estado": estado(), "antigravity": antigravity(),
                      "drive": drive(), "mapa": mapa.modo()}, ensure_ascii=False, indent=1))
