"""Compara o que está instalado neste computador com uma versão do GitHub. Só lê: não copia, não instala, não envia.

python scripts/comparar_instalacao.py            compara com origin/main
python scripts/comparar_instalacao.py REF        compara com outra branch ou commit

Mostra nomes de arquivos e quantidade de linhas, nunca o conteúdo. Rode dentro de um clone do repositório.
"""
import difflib
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
# The installer copies these next to the skill, and turns the links of SKILL.md into local ones.
COPIAS = {"references/APRENDIZADOS.md", "references/FINDINGS.md", "references/FERRAMENTAS.md"}


def linhas(data: bytes) -> list[str]:
    return data.decode("utf-8", "replace").replace("\r\n", "\n").rstrip("\n").split("\n")


def comparar(instalado: Path, prefixo: str, ref: str) -> list[str]:
    git = lambda *a: subprocess.run(["git", "-C", str(RAIZ), *a], capture_output=True, check=True).stdout
    nomes = [n for n in git("ls-tree", "-r", "--name-only", ref, prefixo).decode().splitlines() if n]
    out, vistos = [], set()
    for nome in nomes:
        rel = Path(nome).relative_to(prefixo)
        vistos.add(rel.as_posix())
        local = instalado / rel
        if not local.is_file():
            out.append(f"falta no computador: {rel.as_posix()}")
            continue
        a, b = linhas(git("show", f"{ref}:{nome}")), linhas(local.read_bytes())
        if a != b:
            if rel.name == "SKILL.md":
                a, b = ([re.sub(r"\]\([^)]*\)", "]()", x) for x in y] for y in (a, b))
            d = [x for x in difflib.unified_diff(a, b, lineterm="", n=0) if x[:1] in "+-" and x[:3] not in ("+++", "---")]
            if not d:
                continue
            out.append(f"diferente: {rel.as_posix()} (+{sum(x[0] == '+' for x in d)} -{sum(x[0] == '-' for x in d)} linhas no computador)")
    for f in instalado.rglob("*"):
        rel = f.relative_to(instalado).as_posix()
        if f.is_file() and f.suffix in (".py", ".md", ".html") and rel not in vistos | COPIAS and "__pycache__" not in rel:
            out.append(f"só no computador: {rel}")
    return out


def main(ref: str) -> None:
    casa = Path.home()
    for nome, pasta, prefixo in (("servidor e Hub", casa / ".google-flow-mcp/mcp_server", "mcp_server"),
                                 ("skill do Claude", casa / ".claude/skills/google-flow", "skills/google-flow"),
                                 ("skill do Codex", casa / ".codex/skills/google-flow", "skills/google-flow")):
        print(f"\n{nome}:")
        if not pasta.is_dir():
            print("  não instalado")
            continue
        for x in comparar(pasta, prefixo, ref) or ["igual ao GitHub"]:
            print("  " + x)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1] if len(sys.argv) > 1 else "origin/main")
