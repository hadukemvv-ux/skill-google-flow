"""MCP server for Google Flow and Gemini, using the user's own Google login in a dedicated
Edge profile. Results come back with a visual preview; the user can circle and comment on a
result in a review window, and those notes are applied with Flow's point-and-comment editing.

Run:  python server.py   (stdio transport; add it to your MCP client)
"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

try:  # mcp >= 2
    from mcp.server.mcpserver import MCPServer
    from mcp.server.mcpserver.utilities.types import Image
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as MCPServer
    from mcp.server.fastmcp import Image

sys.path.insert(0, str(Path(__file__).parent))
from flow_driver import Flow, FlowError, item_for_file, open_login_window  # noqa: E402
from gemini_driver import Gemini  # noqa: E402
import review  # noqa: E402

mcp = MCPServer("google-flow")
_lock = asyncio.Lock()  # one browser on the profile at a time (parallelism happens inside it)


def _with_previews(result: dict) -> list:
    """Return the JSON result plus a preview image of every file, so it shows in the chat."""
    out: list = [json.dumps(result, ensure_ascii=False, indent=1)]
    files = list(result.get("files", []))
    for r in result.get("results", []):
        files += r.get("files", [])
    for f in files[:8]:
        data = review.preview(f)
        if data:
            out.append(Image(data=data, format="jpeg"))
    return out


async def _run(cls, method: str, *args, **kwargs):
    async with _lock:
        try:
            async with cls() as obj:
                return await getattr(obj, method)(*args, **kwargs)
        except FlowError as e:
            return {"error": str(e)}


@mcp.tool()
def flow_login() -> str:
    """Open a normal Edge window on the MCP's own profile so the user can sign in to Google
    once. That one login serves both Flow and Gemini. The user must close that window
    afterwards. Call this when another tool says the profile is not set up or not signed in."""
    return open_login_window()


@mcp.tool()
async def flow_quota() -> dict:
    """Read the Google Flow credit balance and when it refills. Images and image edits cost 0
    credits; video costs credits (Veo 3.1 Lite = 10, Omni 1.2 Flash 720p = 24)."""
    return await _run(Flow, "quota")


@mcp.tool()
async def flow_generate_image(prompt: str, aspect: str = "16:9", count: int = 1,
                              resolution: str = "2K") -> list:
    """Generate image(s) in Google Flow with Nano Banana 3 (free on the PRO plan), save them to
    Downloads/google-flow and show a preview. Returns the file paths and an item_id.

    prompt: what to draw. Concrete numbers beat adjectives ("12mm fisheye", "lens 15 cm away").
    aspect: "16:9" (YouTube) or "9:16" (Reels/Shorts/TikTok); also 1:1, 4:5, 3:4, 4:3, 3:2,
      2:3, 5:4, 21:9, 4:1, 1:4, 8:1, 1:8. Ask the user which format if they did not say.
      An image meant to become a video must be 16:9 or 9:16.
    count: 1 to 4 variations of the same prompt. resolution: "1K" or "2K".
    Afterwards offer review_open so the user can circle and comment on what to change."""
    if not 1 <= count <= 4:
        return [json.dumps({"error": "count deve ser de 1 a 4."})]
    if resolution.upper() not in ("1K", "2K"):
        return [json.dumps({"error": "resolution deve ser 1K ou 2K."})]
    r = await _run(Flow, "generate_image", prompt, aspect=aspect, count=count, resolution=resolution)
    return _with_previews(r)


@mcp.tool()
async def flow_generate_images(prompts: list[str], aspect: str = "16:9", resolution: str = "2K") -> list:
    """Generate several DIFFERENT images at once: all prompts are sent back to back and Flow
    runs them in parallel (3 images take about as long as 1). Free on the PRO plan. Use it for
    storyboards, scene keyframes or variations of an idea. Returns one entry per prompt, in
    order, with previews. Same aspect options as flow_generate_image."""
    if not 1 <= len(prompts) <= 8:
        return [json.dumps({"error": "Envie de 1 a 8 prompts por vez."})]
    return _with_previews(await _run(Flow, "generate_images", prompts, aspect=aspect, resolution=resolution))


@mcp.tool()
async def flow_edit_image(marks: list[dict] | None = None, instruction: str = "",
                          item_id: str | None = None, file: str | None = None) -> list:
    """Edit a Flow image by commenting on points of it (Flow's Editar > Selecionar), all in one
    generation. Free on the PRO plan. Returns the edited file with a preview.

    marks: [{"x": 0-1, "y": 0-1, "comment": "what to change there"}] — x/y are fractions of the
      image width/height (0,0 = top-left). Flow recognises the object under each point and the
      comment applies to it. Use the marks from review_result as they are.
    instruction: optional change for the whole image ("warmer sunset light").
    item_id / file: which image; a file this MCP downloaded is resolved to its item. Omit both
      to edit the last generated image."""
    marks = marks or []
    if file and not item_id:
        item_id = item_for_file(file)
        if not item_id:
            return [json.dumps({"error": "Esse arquivo não veio do Flow por este MCP; não sei qual item editar."})]
    return _with_previews(await _run(Flow, "edit_image", marks, instruction, item_id=item_id))


@mcp.tool()
async def flow_animate_image(prompt: str, item_id: str | None = None, aspect: str | None = None,
                             max_credits: int = 10, dry_run: bool = False) -> list:
    """Turn a Flow image into an ~8 s video with sound (Flow's "Animar") and save the MP4 to
    Downloads/google-flow, with a preview strip of frames. THIS SPENDS CREDITS: confirm with
    the user first.

    prompt: how the image should move, plus any sound ("soft jazz plays").
    item_id: the image's item_id; omit to use the last generated or edited image.
    aspect: "16:9" or "9:16" (use the same format as the image); omit to keep Flow's current one.
    max_credits: refuse if Flow says it would cost more (Veo 3.1 Lite = 10; Omni 1.2 Flash 720p = 24).
      If the current model is over budget the tool switches to Veo 3.1 Lite.
    dry_run: go up to reading the cost and stop, spending nothing.
    Takes ~1-3 minutes."""
    r = await _run(Flow, "animate", prompt, item_id=item_id, max_credits=max_credits,
                   dry_run=dry_run, aspect=aspect)
    return _with_previews(r)


@mcp.tool()
async def flow_apply_video_notes(video_item_id: str, motion_prompt: str, marks: list[dict],
                                 instruction: str = "", max_credits: int = 10, dry_run: bool = True,
                                 aspect: str | None = None) -> list:
    """Apply the user's review notes (from review_result on a Flow video) to that video:
    1) save the frame at the first note's second ("Guardar frame"), 2) edit that frame with the
    point comments (free), 3) animate from the edited frame (Veo 3.1 Lite = 10 credits),
    4) splice: the original up to that second + the new clip, in one MP4.

    marks: [{"t": seconds, "x": 0-1, "y": 0-1, "comment": "..."}] as review_result returns them.
      Notes at later seconds are folded into the motion prompt.
    motion_prompt: how the new clip should move (usually the original video's prompt).
    dry_run defaults to True: it saves and edits the frame (free) and reports the cost of the
      animation without spending. Show the user the edited frame and the cost, and call again
      with dry_run=False only after they approve."""
    r = await _run(Flow, "apply_video_notes", video_item_id, motion_prompt, marks, instruction=instruction,
                   max_credits=max_credits, dry_run=dry_run, aspect=aspect)
    if isinstance(r, dict) and r.get("dry_run"):
        return _with_previews({**r, "files": r.get("edited_frame", [])})
    return _with_previews(r)


@mcp.tool()
async def flow_download_video(item_id: str) -> list:
    """Download a finished Flow video (original 720p MP4) by its item_id. Costs nothing.
    Use it when flow_animate_image timed out but the video finished later."""
    r = await _run(Flow, "download_video", item_id)
    return _with_previews(r if isinstance(r, dict) else {"files": r})


@mcp.tool()
async def gemini_generate_image(prompt: str, aspect: str = "16:9") -> list:
    """Generate one image in the Gemini app (Nano Banana) with the user's Google login, and save
    the original-size file to Downloads/google-flow. Uses the GEMINI daily image quota, which is
    separate from Flow's; prefer flow_generate_image (free on PRO) and use this one when Flow is
    unavailable or the user asks for Gemini. Each call creates a chat in the user's Gemini
    history (chat_url). aspect: e.g. "16:9", "9:16", "1:1". Takes ~30-60 s."""
    return _with_previews(await _run(Gemini, "generate_image", prompt, aspect=aspect))


@mcp.tool()
def show_media(file: str) -> list:
    """Show an image or video (as a strip of frames) from disk in the chat."""
    data = review.preview(file)
    if not data:
        return [json.dumps({"error": "Não consegui gerar a prévia desse arquivo."})]
    return [file, Image(data=data, format="jpeg")]


@mcp.tool()
def review_open(file: str) -> dict:
    """Open a review window (Edge) on an image or video so the USER can click/circle spots and
    write what to change at each one (and a note for the whole image). For videos each mark
    also records the second it refers to. Tell the user to press "Enviar para o Claude" and
    say "pronto"; then call review_result with the returned review_id."""
    try:
        r = review.open_review(file, item_for_file(file))
    except (FileNotFoundError, ValueError) as e:
        return {"error": str(e)}
    r.pop("url", None)
    return r


@mcp.tool()
async def review_result(review_id: str, wait_s: int = 60) -> list:
    """Get what the user marked in review_open: marks [{x, y, r, comment, t?}] plus an optional
    whole-image instruction, and a picture with the numbered circles. Waits up to wait_s for the
    user to send. For a Flow image pass marks/instruction/item_id straight to flow_edit_image.
    For a Flow video (item_id present, marks with t in seconds) use flow_apply_video_notes,
    first with dry_run=True."""
    try:
        r = await asyncio.to_thread(review.get_review, review_id, wait_s)
    except KeyError as e:
        return [json.dumps({"error": str(e)})]
    out: list = [json.dumps(r, ensure_ascii=False, indent=1)]
    if r.get("status") == "submitted" and r.get("marks"):
        data = await asyncio.to_thread(review.annotated, r["file"], r["marks"])
        if data:
            out.append(Image(data=data, format="jpeg"))
    return out


if __name__ == "__main__":
    mcp.run()
