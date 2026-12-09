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
from gemini_driver import Gemini  # noqa: E402

mcp = MCPServer("google-flow")
_lock = asyncio.Lock()  # one browser on the profile at a time


@mcp.tool()
def flow_login() -> str:
    """Open a normal Edge window on the MCP's own profile so the user can sign in to Google
    once. That one login serves both Flow and Gemini. The user must close that window
    afterwards. Call this when another tool says the profile is not set up or not signed in."""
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
async def flow_generate_image(prompt: str, aspect: str = "16:9", count: int = 1,
                              resolution: str = "2K") -> dict:
    """Generate image(s) in Google Flow with Nano Banana 3 (free on the PRO plan) and save them
    to the user's Downloads/google-flow folder. Returns the saved file paths and an item_id
    (pass it to flow_animate_image to turn the image into a video). Open the files to review
    the result before telling the user it is done.

    prompt: what to draw. Concrete numbers beat adjectives ("12mm fisheye", "lens 15 cm away").
    aspect: "16:9" (YouTube) or "9:16" (Reels/Shorts/TikTok); also 1:1, 4:5, 3:4, 4:3, 3:2,
      2:3, 5:4, 21:9, 4:1, 1:4, 8:1, 1:8. Ask the user which format if they did not say.
      An image meant to become a video must be 16:9 or 9:16.
    count: 1 to 4 variations of the same prompt.
    resolution: "1K" or "2K".
    The tool refuses to run if Flow says the generation would cost credits."""
    if not 1 <= count <= 4:
        return {"error": "count deve ser de 1 a 4."}
    if resolution.upper() not in ("1K", "2K"):
        return {"error": "resolution deve ser 1K ou 2K."}
    async with _lock:
        try:
            async with Flow() as f:
                return await f.generate_image(prompt, aspect=aspect, count=count, resolution=resolution)
        except FlowError as e:
            return {"error": str(e)}


@mcp.tool()
async def flow_generate_images(prompts: list[str], aspect: str = "16:9", resolution: str = "2K") -> dict:
    """Generate several DIFFERENT images at once: all prompts are sent back to back and Flow
    runs them in parallel (3 images take about as long as 1). Free on the PRO plan. Use it for
    storyboards, scene keyframes or variations of an idea. Returns one entry per prompt, in order,
    each with its files (or an error). Same aspect options as flow_generate_image."""
    if not 1 <= len(prompts) <= 8:
        return {"error": "Envie de 1 a 8 prompts por vez."}
    async with _lock:
        try:
            async with Flow() as f:
                return await f.generate_images(prompts, aspect=aspect, resolution=resolution)
        except FlowError as e:
            return {"error": str(e)}


@mcp.tool()
async def flow_animate_image(prompt: str, item_id: str | None = None, aspect: str | None = None,
                             max_credits: int = 10, dry_run: bool = False) -> dict:
    """Turn a Flow image into an ~8 s video with sound (Flow's "Animar") and save the MP4 to
    Downloads/google-flow. THIS SPENDS CREDITS: confirm with the user first.

    prompt: how the image should move, plus any sound ("soft jazz plays").
    item_id: the image's item_id from flow_generate_image; omit to use the last generated image.
    aspect: "16:9" or "9:16" (use the same format as the image); omit to keep Flow's current one.
    max_credits: refuse if Flow says it would cost more (Veo 3.1 Lite = 10; Omni 1.2 Flash 720p = 24).
      If the current model is over budget the tool switches to Veo 3.1 Lite.
    dry_run: go up to reading the cost and stop, spending nothing.
    Takes ~1-3 minutes."""
    async with _lock:
        try:
            async with Flow() as f:
                return await f.animate(prompt, item_id=item_id, max_credits=max_credits,
                                       dry_run=dry_run, aspect=aspect)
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


@mcp.tool()
async def gemini_generate_image(prompt: str, aspect: str = "16:9") -> dict:
    """Generate one image in the Gemini app (Nano Banana) with the user's Google login, and save
    the original-size file to Downloads/google-flow. Uses the GEMINI daily image quota, which is
    separate from Flow's; prefer flow_generate_image (free on PRO) and use this one when Flow is
    unavailable or the user asks for Gemini. Each call creates a chat in the user's Gemini
    history (chat_url). aspect: e.g. "16:9", "9:16", "1:1". Takes ~30-60 s."""
    async with _lock:
        try:
            async with Gemini() as g:
                return await g.generate_image(prompt, aspect=aspect)
        except FlowError as e:
            return {"error": str(e)}


if __name__ == "__main__":
    mcp.run()
