"""MCP server for Google Flow: generate images with the user's own Flow session.

Run:  python server.py   (stdio transport; add it to your MCP client)
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

try:  # mcp >= 2
    from mcp.server.mcpserver import MCPServer
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as MCPServer

sys.path.insert(0, str(Path(__file__).parent))
from flow_driver import Flow, FlowError, open_login_window  # noqa: E402

mcp = MCPServer("google-flow")
_lock = asyncio.Lock()  # one browser on the profile at a time


@mcp.tool()
def flow_login() -> str:
    """Open a normal Edge window on the MCP's own profile so the user can sign in to Google
    and open Flow once. The user must close that window afterwards. Call this when another
    tool says the profile is not set up or not signed in."""
    return open_login_window()


@mcp.tool()
async def flow_quota() -> dict:
    """Read the Google Flow credit balance and when it refills. Image generation costs 0
    credits; video costs credits (Veo 3.1 Lite = 10)."""
    async with _lock:
        try:
            async with Flow() as f:
                return await f.quota()
        except FlowError as e:
            return {"error": str(e)}


@mcp.tool()
async def flow_generate_image(prompt: str, count: int = 1, resolution: str = "2K") -> dict:
    """Generate image(s) in Google Flow with Nano Banana 3 (free on the PRO plan) and save them
    to the user's Downloads/google-flow folder. Returns the saved file paths and an item_id
    (pass it to flow_animate_image to turn the image into a video). Open the files to review
    the result before telling the user it is done.

    prompt: what to draw. Concrete numbers beat adjectives ("12mm fisheye", "lens 15 cm away").
    count: 1 to 4 images.
    resolution: "1K" or "2K".
    The tool refuses to run if Flow says the generation would cost credits."""
    if not 1 <= count <= 4:
        return {"error": "count deve ser de 1 a 4."}
    if resolution.upper() not in ("1K", "2K"):
        return {"error": "resolution deve ser 1K ou 2K."}
    async with _lock:
        try:
            async with Flow() as f:
                return await f.generate_image(prompt, count=count, resolution=resolution)
        except FlowError as e:
            return {"error": str(e)}


@mcp.tool()
async def flow_animate_image(prompt: str, item_id: str | None = None, max_credits: int = 10,
                             dry_run: bool = False) -> dict:
    """Turn a Flow image into an ~8 s video with sound (Flow's "Animar") and save the MP4 to
    Downloads/google-flow. THIS SPENDS CREDITS: confirm with the user first.

    prompt: how the image should move, plus any sound ("soft jazz plays").
    item_id: the image's item_id from flow_generate_image; omit to use the last generated image.
    max_credits: refuse if Flow says it would cost more (Veo 3.1 Lite = 10; Omni 1.2 Flash 720p = 24).
      If the current model is over budget the tool switches to Veo 3.1 Lite.
    dry_run: go up to reading the cost and stop, spending nothing.
    Takes ~1-3 minutes."""
    async with _lock:
        try:
            async with Flow() as f:
                return await f.animate(prompt, item_id=item_id, max_credits=max_credits, dry_run=dry_run)
        except FlowError as e:
            return {"error": str(e)}


@mcp.tool()
async def flow_download_video(item_id: str) -> dict:
    """Download a finished Flow video (original 720p MP4) by its item_id. Costs nothing.
    Use it when flow_animate_image timed out but the video finished later."""
    async with _lock:
        try:
            async with Flow() as f:
                return {"files": await f.download_video(item_id)}
        except FlowError as e:
            return {"error": str(e)}


if __name__ == "__main__":
    mcp.run()
