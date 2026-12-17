"""Verify the server using MCP stdio without launching a browser or reading the user's state."""
from PySide6 import QtWidgets, QtSvg
import asyncio
import os
import sys
from tempfile import TemporaryDirectory

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def check():
    with TemporaryDirectory(prefix="flow-check-") as work:
        env = {"GOOGLE_FLOW_MCP_HOME": work, "GOOGLE_FLOW_MCP_OUT": work}
        server = StdioServerParameters(command=sys.executable, args=["-B", sys.argv[1]], env=env)
        async with stdio_client(server) as (read, write):
            async with ClientSession(read, write) as client:
                await client.initialize()
                names = {t.name for t in (await client.list_tools()).tools}
                if not {"flow_login", "google_quota", "flow_queue", "criar_midia",
                        "pomelli_perfil","stitch_projeto","notebooklm_ler","flow_music_biblioteca",
                        "google_criacoes","google_criacao","google_central","google_lote","google_planejar", "google_barras", "google_recursos", "studio_inspecionar",
                        "studio_prompt", "vids_inspecionar", "vids_editar", "google_opcoes"} <= names:
                    raise RuntimeError("Ferramentas essenciais ausentes")
                print(len(names))


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(check(), 45))
