"""Gera references/ERROS.md a partir da tabela em mcp_server/erros.py. Use --check para só conferir."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp_server"))
import erros  # noqa: E402

doc = ROOT / "skills/google-flow/references/ERROS.md"
if "--check" in sys.argv:
    if doc.read_text(encoding="utf-8") != erros.guia():
        raise SystemExit("ERROS.md desatualizado")
else:
    doc.write_text(erros.guia(), encoding="utf-8", newline="\n")
