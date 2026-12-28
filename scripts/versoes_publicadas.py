"""Grava em installer/publicados.json a impressão digital de cada versão já publicada dos arquivos que a instalação copia.

Serve para atualizar quem instalou antes de o recibo guardar os arquivos que já estavam iguais (até a 2.10.0): o instalador
reconhece uma cópia intacta de uma versão antiga e continua barrando a edição local. Rode num clone completo.
"""
import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "installer"))
import install  # noqa: E402


def git(*a):
    return subprocess.run(["git", "-C", str(RAIZ), *a], capture_output=True, check=True).stdout


def main(ref="HEAD"):
    pastas = ["mcp_server", "skills/google-flow/references", "APRENDIZADOS.md", "FINDINGS.md", "docs/FERRAMENTAS.md"]
    out, blobs = {}, set()
    for commit in git("rev-list", ref, "--", *pastas).decode().split():
        for linha in git("ls-tree", "-r", commit, "--", *pastas).decode().splitlines():
            meta, nome = linha.split("\t", 1)
            blobs.add((nome, meta.split()[2]))
    for nome, blob in blobs:
        data = install.document(Path(nome).name, git("cat-file", "blob", blob))
        out.setdefault(Path(nome).name, set()).add(install.digest(data))
    destino = RAIZ / "installer/publicados.json"
    destino.write_text(json.dumps({k: sorted(v) for k, v in sorted(out.items())}, indent=0) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(out)} arquivos, {sum(map(len, out.values()))} versões")


if __name__ == "__main__":
    main(*sys.argv[1:])
