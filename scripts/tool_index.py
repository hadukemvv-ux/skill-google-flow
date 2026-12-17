"""Generate an offline tool reference from the public MCP stdio schema."""
import argparse
import asyncio
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp_server"))
from planner import ROUTES


async def inventory():
    with TemporaryDirectory() as tmp:
        cfg = StdioServerParameters(
            command=sys.executable, args=["-B", str(ROOT / "mcp_server/server.py")],
            env={"GOOGLE_FLOW_MCP_HOME": tmp, "GOOGLE_FLOW_MCP_OUT": tmp}
        )
        async with stdio_client(cfg) as (reader, writer):
            async with ClientSession(reader, writer) as client:
                await client.initialize()
                tools = (await client.list_tools()).tools
                available = {tool.name for tool in tools}
                missing = {name for routes in ROUTES.values() for route in routes
                           for name in route.ferramentas} - available
                if missing:
                    raise RuntimeError(f"Referências ausentes {sorted(missing)}")
                return sorted(tools, key=lambda tool: tool.name)


def render(tools):
    lines = [
        "# Ferramentas do Google Flow MCP", "",
        f"Referência de {len(tools)} ferramentas obtida via stdio sem executar ações. "
        "Para atualizar, rode `python scripts/tool_index.py`. Para conferir, acrescente `--check`.",
        "", "Comece com [CENTRAL.md](../skills/google-flow/references/CENTRAL.md). "
        "Os parâmetros opcionais também podem ser obrigatórios para um envio real. "
        "Consulte [controle de cotas](../skills/google-flow/references/LIMITES.md) antes de gerar.",
        "", "| Ferramenta | Obrigatórios | Opcionais |", "|---|---|---|"
    ]
    def names(items):
        return ", ".join(f"`{item}`" for item in items) or "—"
    for tool in tools:
        schema = tool.model_dump(by_alias=True)["inputSchema"]
        required = schema.get("required", [])
        optional = [key for key in schema.get("properties", {}) if key not in required]
        lines.append(f"| `{tool.name}` | {names(required)} | {names(optional)} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    doc = ROOT / "docs/FERRAMENTAS.md"
    content = render(asyncio.run(inventory()))
    if args.check:
        if doc.read_text(encoding="utf-8") != content:
            raise SystemExit("Índice desatualizado")
    else:
        doc.write_text(content, encoding="utf-8", newline="\n")
