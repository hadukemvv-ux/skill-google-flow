"""MCP server for Google Flow and Gemini, using the user's own Google login in a dedicated
Edge profile.

- Commands are refined and enforced: vague prompts are refused with what is missing; a
  structured `spec` lets the server write the final prompt (prompt_refiner.py).
- The user's own photos can be used as references ("ingredients").
- Results come back with a visual preview; the user can circle and comment on a result in a
  review window, and those notes are applied with Flow's point-and-comment editing.

Run:  python server.py   (stdio transport; add it to your MCP client)
"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

from mcp.types import ResourceLink

try:  # mcp >= 2
    from mcp.server.mcpserver import MCPServer
    from mcp.server.mcpserver.utilities.types import Image
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as MCPServer
    from mcp.server.fastmcp import Image

sys.path.insert(0, str(Path(__file__).parent))
from flow_driver import IMAGE_ASPECTS, Flow, FlowError, _remember, item_for_file, open_login_window  # noqa: E402
from flow_driver import budget_info, _load_state  # noqa: E402
from gemini_driver import Gemini, videos_left, GEMINI_LIMIT_PCT, GEMINI_VIDEO_PCT_5H  # noqa: E402
from muse_driver import MUSE, UGC_FIELDS, UGC_REQUIRED, Muse, attachment_plan, ugc_prompt  # noqa: E402
import frames  # noqa: E402
import router  # noqa: E402
import prompt_refiner as refiner  # noqa: E402
import post  # noqa: E402
import tts  # noqa: E402
import watch  # noqa: E402
import review  # noqa: E402
import pastas  # noqa: E402

INSTRUCTIONS = """Google Flow + Gemini studio driven with the user's own Google login (one
subscription, two quotas). Workflow: understand what the user wants (for ads and products, first ask in ONE message for
what you do not know for sure: product name, real ingredients, price, brand text; never guess
them from a photo unless the user says it is a test) -> write a precise command
(spec or detailed prompt; vague ones are refused: every command states its purpose and is specific
about camera, light, pace in seconds and sound; for Muse UGC also ask the exact product type,
its selling point and who appears) -> generate -> show the preview -> offer
review_open so the user can circle and comment -> apply (flow_edit_image, flow_edit_video,
flow_apply_video_notes).
Images: flow_generate_image(s), free. Always pass the user's own photos in `references`.
Videos (spend credits or Gemini quota: dry_run and confirm first; always pass item_id):
- with a reference image, the image rules: the command describes only motion, physics, camera
  and sound, never the product's look;
- real product that must end exactly on a photo: flow_frames_video (end = the improved photo);
- otherwise google_generate_video (service=auto spends the Gemini allowance first);
- text in the video: CAPTIONS by default (video_compose), music only, no voice; a voice only
  when the user asks: gemini_tts (emotion tags), then video_compose "voice";
- with a photo the camera stays still (zoom in, or back out to the original framing): moving
  it makes the model invent the room; the product moves instead (float, turn, assemble);
- longer with continuity: flow_extend_video; change a finished video: flow_edit_video.
Check both quotas with google_quota. For parallel Flow videos supply defer=True (Frames,
Ingredients, Animate) and budget={"id":"batch-01","limit":48} on every call for the same batch.
Always dry_run and confirm first. Check flow_queue and use flow_download_video by item_id.
Do not submit again if a response times out. Finish with video_compose (ffmpeg, free).
Muse (muse.ai, Meta's agent, same Edge profile, Meta login once with muse_login): UGC for
affiliates (a person with the product, "phone video"), spends the user's free Muse plan, not
Google. muse_generate_video / muse_generate_image; muse_quota.
One door for bots: criar_midia reads the request and picks Muse (UGC) or Flow (ad motion and
EVERY image: unlimited and free on PRO); Gemini images only when named or as the fallback when
Flow fails and the Gemini window has room; a tool named in the request wins.
Chaining Muse clips (same set and product): make the references free in Flow (product sheet,
the set in each state), pass them with roles ({"arquivo", "papel"}), start clip 1 on the set
image (imagem_inicial) with spec.partes ["gancho","problema"], take video_frame(clip1, "fim")
as imagem_inicial of clip 2 with ["solucao","fecho"], then video_seam on every joint.
Delivery: results list the saved files in `anexar`; send them to the user with the client's
file-sending tool (e.g. SendUserFile) right away. An MCP result cannot attach a video itself."""

mcp = MCPServer("google-flow", instructions=INSTRUCTIONS)
_lock = asyncio.Lock()  # one browser per server process; a file lock covers other sessions


def _err(msg: str) -> list:
    return [json.dumps({"error": msg}, ensure_ascii=False)]


def _refine(prompt: str | None, spec: dict | None, kind: str,
            anchored: bool = False) -> tuple[str | None, list | None]:
    try:
        return refiner.resolve(prompt, spec, kind, anchored), None
    except ValueError as e:
        return None, _err(str(e))


def _to_folder(r, pasta: str | None):
    """Copy the saved files to the user's folder (pasta) and point the result at the copies.
    The copies keep their Flow item, so they can be edited or animated later."""
    if not pasta or not isinstance(r, dict) or "error" in r or r.get("deferred"):
        return r
    import shutil
    dest = Path(pasta).expanduser()
    dest.mkdir(parents=True, exist_ok=True)

    def move(files: list) -> list:
        out = []
        for f in files:
            src = Path(f)
            if not src.is_file():
                out.append(f)
                continue
            dst = dest / src.name
            if dst.resolve() != src.resolve():
                shutil.copy2(src, dst)
            item = item_for_file(str(src))
            if item:
                _remember([str(dst)], item)
            out.append(str(dst))
        return out
    if "files" in r:
        r["files"] = move(r["files"])
    for x in r.get("results", []):
        if "files" in x:
            x["files"] = move(x["files"])
    r["pasta"] = str(dest)
    return r


def _closest_aspect(path: str) -> str:
    """The Flow image aspect closest to a picture's shape."""
    from PIL import Image as _Img
    with _Img.open(path) as im:
        ratio = im.width / im.height
    a, b = min(((float(x.split(":")[0]) / float(x.split(":")[1]), x) for x in IMAGE_ASPECTS),
               key=lambda t: abs(t[0] - ratio))
    return b


def _done(r, final: str, pasta: str | None = None) -> list:
    """Attach the command that was sent and return the result with previews."""
    if isinstance(r, dict) and "error" not in r:
        r["prompt_used"] = final
    return _with_previews(_to_folder(r, pasta))


_MIME = {".mp4": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm", ".png": "image/png",
         ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".wav": "audio/wav",
         ".mp3": "audio/mpeg"}
ATTACH_HOWTO = ("Envie estes arquivos ao usuário agora, com a ferramenta de envio de arquivos do seu "
                "cliente (no Claude Code e no app Claude: SendUserFile, display='render'). Um MCP não "
                "consegue anexar vídeo na conversa: o cliente só exibe imagens vindas do MCP, e um "
                "vídeo chega como link ou caminho em disco.")


def _file_link(f: str) -> ResourceLink:
    """A resource_link to the saved file: the MCP way to hand the file itself to the client."""
    path = Path(f)
    return ResourceLink(type="resource_link", name=path.name, uri=path.resolve().as_uri(),
                        mime_type=_MIME.get(path.suffix.lower(), "application/octet-stream"),
                        size=path.stat().st_size)


def _with_previews(result: dict) -> list:
    """Return the JSON result, a link to every saved file and a preview image of each, so it
    shows in the chat. `anexar` tells the agent to send the files with the client's own tool,
    because an MCP result cannot become a file attachment (see ATTACH_HOWTO)."""
    files = list(result.get("files", []))
    for r in result.get("results", []):
        files += r.get("files", [])
    saved = [f for f in files if Path(f).is_file()]
    links = [_file_link(f) for f in saved]
    if saved:
        result["anexar"] = {"arquivos": [str(Path(f).resolve()) for f in saved], "como": ATTACH_HOWTO}
    out: list = [json.dumps(result, ensure_ascii=False, indent=1)]
    out += links
    for f in files[:8]:
        data = review.preview(f)
        if data:
            out.append(Image(data=data, format="jpeg"))
    return out


async def _run(cls, method: str, *args, budget=None, defer=False, destination=None, **kwargs):
    async with _lock:
        try:
            if budget is not None:
                budget_info(budget)
            async with cls() as obj:
                obj.budget, obj.defer = budget, defer
                if defer and destination:
                    obj.destination = str(Path(destination).expanduser().resolve())
                result = await getattr(obj, method)(*args, **kwargs)
                if isinstance(result, dict):
                    if budget is not None:
                        cost = result.get("credits_cost", 0) if result.get("dry_run") else 0
                        result["budget"] = budget_info(budget, cost)
                    if defer and result.get("dry_run"):
                        result["deferred"] = True
                return result
        except FlowError as e:
            return {"error": str(e)}
        except Exception as e:  # browser/page failures: report them instead of an opaque tool error
            return {"error": f"Falha inesperada ({e.__class__.__name__}): {str(e).splitlines()[0][:300]}. "
                             "Se for vídeo, confira no Flow se algo foi gerado antes de repetir."}


@mcp.tool()
def refine_prompt(kind: str, spec: dict | None = None, prompt: str = "") -> dict:
    """Build or check a generation command WITHOUT generating. kind: "image", "video" or "edit".

    With spec: returns the final English prompt the server will send. With prompt: returns
    what is missing. Without either: returns the fields to fill. Use it to show the user the
    refined command before generating, and whenever a tool refused a prompt as vague.

    image spec fields: style*, subject*, action, setting*, composition*, camera, lighting*, mood,
      keep (what must stay exactly as in the references), text (exact text or 'no text'), avoid
    video spec fields: start, motion*, physics*, camera_move*, pace, end, sound*, voiceover,
      keep, avoid
    edit spec fields: change*, where, keep, avoid      (* = required)"""
    if kind not in ("image", "video", "edit"):
        return {"error": "kind deve ser image, video ou edit."}
    if spec:
        try:
            return {"final_prompt": refiner.build(spec, kind)}
        except ValueError as e:
            return {"error": str(e)}
    if prompt:
        gaps = refiner.check(prompt, kind)
        return {"ok": not gaps, "missing": gaps} if gaps else {"ok": True, "final_prompt": prompt.strip()}
    return {"fields": refiner.fields(kind), "required": list(refiner.required(kind))}


@mcp.tool()
def flow_login() -> str:
    """Open a normal Edge window on the MCP's own profile so the user can sign in to Google
    once. That one login serves both Flow and Gemini. The user must close that window
    afterwards. Call this when another tool says the profile is not set up or not signed in."""
    return open_login_window()


@mcp.tool()
def pasta_projeto(nome: str = "") -> dict:
    """Choose the folder where everything of this chat is saved: Downloads/google-flow/<projeto>/<tipo>/<projeto>/
    with imagens/, videos/, montagens/, audio/, quadros/ and conferencia/. Call it FIRST in any work
    for a client or project, with the client or project name from the conversation (e.g.
    "Pizzas Lá de Casa"); ask the user only if it is not clear. Without nome: shows the current
    folder and the existing projects. Only this chat is affected (parallel chats keep their own)."""
    if nome.strip():
        pastas.set_project(nome)
    atual = pastas.project()
    return {"projeto": atual, "pasta": str(pastas.BASE / atual),
            "subpastas": list(pastas.KINDS.values()), "projetos_existentes": pastas.projects(),
            **({"aviso": "Sem projeto: os arquivos vão para _sem-projeto. Passe o nome do cliente."}
               if atual == pastas.NO_PROJECT else {})}


@mcp.tool()
async def flow_quota() -> dict:
    """Read the Google Flow credit balance and when it refills. Images and image edits cost 0
    credits; video costs credits (Omni 1.2 Flash 720p = 24, the default; Veo 3.1 Lite = 10)."""
    return await _run(Flow, "quota")


@mcp.tool()
async def flow_generate_image(prompt: str = "", spec: dict | None = None, aspect: str = "16:9",
                              count: int = 1, resolution: str = "2K",
                              references: list[str] | None = None, pasta: str | None = None) -> list:
    """Generate image(s) in Google Flow with Nano Banana 3 (free on the PRO plan), save them to
    Downloads/google-flow/<projeto>/<tipo> and show a preview. Returns files, item_id and the prompt used.

    COMMAND QUALITY IS ENFORCED: pass `spec` (preferred; see refine_prompt for fields) or a
    detailed `prompt` covering style, subject, setting, composition and lighting. Vague prompts
    are refused with what is missing; ask the user for anything you do not know.
    aspect: "16:9" (YouTube) or "9:16" (Reels/Shorts/TikTok); also 1:1, 4:5, 3:4, 4:3, 3:2,
      2:3, 5:4, 21:9, 4:1, 1:4, 8:1, 1:8. Ask the user which format if they did not say.
      An image meant to become a video must be 16:9 or 9:16.
    references: paths of the user's own images (product, logo, place, person, style). ALWAYS
      pass the photo when the user gives or mentions one, and state in spec.keep what must stay
      identical (brand, logo, packaging, shape, colours).
    count: 1 to 4 variations. resolution: "1K" or "2K".
    pasta: folder to save the result in too (the user's project folder), e.g. the kit folder.
    To pull the camera back (zoom out / show more around the subject) use flow_zoom_out: asking
      for "zoom out" here returns the same picture.
    Afterwards offer review_open so the user can circle and comment on what to change."""
    if not 1 <= count <= 4:
        return _err("count deve ser de 1 a 4.")
    if resolution.upper() not in ("1K", "2K"):
        return _err("resolution deve ser 1K ou 2K.")
    final, err = _refine(prompt, spec, "image")
    if err:
        return err
    r = await _run(Flow, "generate_image", final, aspect=aspect, count=count, resolution=resolution,
                   references=references)
    return _done(r, final, pasta)


@mcp.tool()
async def flow_generate_images(prompts: list[str] | None = None, specs: list[dict] | None = None,
                               aspect: str = "16:9", resolution: str = "2K", pasta: str | None = None) -> list:
    """Generate several DIFFERENT images at once: all are sent back to back and Flow runs them
    in parallel (3 images take about as long as 1). Free on the PRO plan. Use it for
    storyboards, keyframes, site/landing assets or variations. Returns one entry per image, in
    order, with files and item_id. Give `specs` (one brief per image, preferred) or detailed
    `prompts`; each one is checked like in flow_generate_image."""
    items = specs or prompts or []
    if not 1 <= len(items) <= 8:
        return _err("Envie de 1 a 8 imagens por vez.")
    finals = []
    for i, it in enumerate(items, 1):
        final, err = _refine(None if specs else it, it if specs else None, "image")
        if err:
            return _err(f"Imagem {i}: " + json.loads(err[0])["error"])
        finals.append(final)
    return _with_previews(_to_folder(await _run(Flow, "generate_images", finals, aspect=aspect,
                                                resolution=resolution), pasta))


@mcp.tool()
async def flow_edit_image(marks: list[dict] | None = None, instruction: str = "",
                          item_id: str | None = None, file: str | None = None,
                          references: list[str] | None = None, pasta: str | None = None) -> list:
    """Edit a Flow image by commenting on points of it (Flow's Editar > Selecionar), all in one
    generation. Free on the PRO plan. Returns the edited file (new item_id) with a preview.

    marks: [{"x": 0-1, "y": 0-1, "comment": "what to change there"}] — x/y are fractions of the
      image width/height (0,0 = top-left). Flow recognises the object under each point and the
      comment applies to it. Use the marks from review_result as they are, but rewrite each
      comment into a precise instruction (concrete colour, material, size, style).
    instruction: optional change for the whole image (detailed, at least a full sentence).
    references: the user's own images to copy something from (a logo, a product).
    item_id / file: which image; a file this MCP downloaded is resolved to its item. A local file
      that did not come from Flow works with `instruction` only (no marks): it becomes a new
      generation with the file as the reference.
    pasta: folder to save the result in too."""
    marks = marks or []
    for i, m in enumerate(marks, 1):
        if len(str(m.get("comment", "")).split()) < 4:
            return _err(f"Marcação {i}: comentário vago. Descreva a mudança com detalhes concretos.")
    if instruction:
        gaps = refiner.check(instruction, "edit")
        if gaps:
            return _err(refiner.missing_message("edit", gaps))
    if file and not item_id:
        item_id = item_for_file(file) or item_for_file(str(Path(file).resolve()))
        if not item_id:
            if marks or not instruction:
                return _err("Esse arquivo não veio do Flow por este MCP: marcações só funcionam em imagens "
                            "do Flow. Mande só `instruction` (a mudança em frase completa) que eu gero a "
                            "partir da foto.")
            if not Path(file).is_file():
                return _err(f"Arquivo não encontrado: {file}")
            final = ("Edit the attached photo. Change ONLY this: " + instruction.strip() + " Keep everything "
                     "else identical: same framing, camera angle, product, colours, light and background.")
            r = await _run(Flow, "generate_image", final, aspect=_closest_aspect(file), count=1,
                           resolution="2K", references=[file] + list(references or []))
            return _done(r, final, pasta)
    return _with_previews(_to_folder(await _run(Flow, "edit_image", marks, instruction, item_id=item_id,
                                                references=references), pasta))


ZOOM_OUT_PROMPT = (
    "Outpainting. The attached picture is a photo shrunk in the centre of a flat grey border. Fill the "
    "whole grey border by extending the scene outward naturally: same surface, background, light, "
    "perspective, colour and grain, so the result is ONE seamless photo where the subject looks smaller "
    "and complete, with its full outline and space around it. Keep the centre photo identical (same "
    "product, same ingredients, same position). No grey left, no frame, no visible seam, no new objects "
    "on the subject, no text, and no brand names, logos or labels added to any object (keep bottles, "
    "boxes and packaging exactly as plain as they are in the photo).")


@mcp.tool()
async def flow_zoom_out(file: str, amount: float = 0.7, instruction: str = "",
                        pasta: str | None = None) -> list:
    """Pull the camera back on a photo (outpaint), free on PRO. Use it when the subject is cut
    by the frame: a product that will split or move in a Frames video (a pizza slice, burger
    layers) must show its WHOLE outline with margin, or the video model invents the missing edge.
    Asking flow_generate_image for "zoom out" returns the same picture; this shrinks the photo
    into a grey border locally and asks Flow to fill the border.
    amount: size of the original inside the new frame (0.5-0.9; 0.7 = the photo fills 70%).
    instruction: optional detail for what the border should show (e.g. "the rest of the round
      pizza on the same wooden board"). Keeps the photo's aspect."""
    if not 0.4 <= amount <= 0.95:
        return _err("amount deve ficar entre 0.4 e 0.95 (0.7 = a foto ocupa 70% do quadro novo).")
    src = Path(file)
    if not src.is_file():
        return _err(f"Arquivo não encontrado: {file}")
    from PIL import Image as _Img
    with _Img.open(src) as im:
        im = im.convert("RGB")
        W, H = im.size
        small = im.resize((max(2, int(W * amount)), max(2, int(H * amount))), _Img.LANCZOS)
    canvas = _Img.new("RGB", (W, H), (128, 128, 128))
    canvas.paste(small, ((W - small.width) // 2, (H - small.height) // 2))
    padded = Path(pasta).expanduser() if pasta else src.parent
    padded.mkdir(parents=True, exist_ok=True)
    padded = padded / f"{src.stem}_zoomout_base.jpg"
    canvas.save(padded, quality=95)
    final = ZOOM_OUT_PROMPT + (" Border detail: " + instruction.strip() if instruction.strip() else "")
    r = await _run(Flow, "generate_image", final, aspect=_closest_aspect(str(src)), count=1,
                   resolution="2K", references=[str(padded)])
    if isinstance(r, dict) and "error" not in r:
        r["base_com_margem"] = str(padded)
        r["conferir"] = ("Olhe o resultado: se ainda houver cinza ou uma emenda, rode de novo com amount "
                         "maior (0.8) ou com instruction descrevendo o que fica em volta.")
    return _done(r, final, pasta)


@mcp.tool()
async def flow_ingredients_video(references: list[str] | None = None, voice: str | None = None,
                                 prompt: str = "", spec: dict | None = None, aspect: str = "9:16",
                                 model: str = "omni", resolution: str = "720p", max_credits: int = 30,
                                 dry_run: bool = False,
                                 budget: dict | None = None, defer: bool = False) -> list:
    """Video built from INGREDIENTS (Flow "Ingredientes", ~8 s, 24 credits on Omni 720p): the
    user's reference images (product, person, place, style) and optionally a VOICE that speaks a
    narration or a line of dialogue. Use it for a spokesperson or a scene that must contain the
    real product. Confirm with the user first; dry_run reads the cost. For a voice-over on a
    finished video prefer gemini_tts (free, emotion tags) + video_compose "voice"; Flow voices
    only when the voice must be generated inside the clip.

    voice: one of Flow's voices: Achernar (F, soft, high), Achird (M, friendly, mid),
      Algenib (M, gravelly, low), Algieba (M, easy-going), Alnilam (M, firm), Aoede (F, breezy),
      Autonoe (F, bright), Callirrhoe (F, easy-going), Charon (M, informative, low),
      Despina (F, smooth), Enceladus (M, breathy, low), Erinome (F, clear),
      Fenrir (M, excitable, young), Gacrux (F, mature), Iapetus (M, clear).
    spec.voiceover: the exact words in quotes, with language and tone, e.g.
      in Brazilian Portuguese, warm and confident: "Lá de Casa Burger. Feito na hora."
      Max ~20 words for 8 s. Tested: the words come out exactly as written, in Portuguese.
    The references are ingredients, not the first frame: describe the scene (start allowed) and
    use spec.keep to lock the product and logo exactly as in the reference.
    Flow budget: {"id":"batch-01","limit":48} shared across calls. Pass on each request.
    defer=True on Flow returns a pending item_id. Collect with flow_download_video."""
    final, err = _refine(prompt, spec, "video")
    if err:
        return err
    r = await _run(Flow, "ingredients_video", final, references, voice, aspect=aspect, model=model,
                   resolution=resolution, max_credits=max_credits, dry_run=dry_run,
                   budget=budget, defer=defer)
    return _done(r, final)


VIDEO_EDIT_LOCK = ("Keep the same motion, camera move, timing, product, logos, voice and music; "
                   "change nothing that was not asked.")


@mcp.tool()
async def flow_edit_video(item_id: str, instruction: str = "", spec: dict | None = None,
                          max_credits: int = 30, dry_run: bool = False,
                          budget: dict | None = None) -> list:
    """Edit a whole Flow VIDEO by text (Omni; the cost grows with the length: 8 s = 24 credits,
    12 s after one Prolongar = 42; always dry_run first): time of day, lighting, background,
    weather, add or remove an element, change a colour. Motion, timing, voice and music stay.
    Tested: day -> night with neon kept the burger, the hand, the logo and the voiceover word
    for word. Confirm with the user first; dry_run reads the cost.

    item_id: the VIDEO item (the result stays the same item_id, as a new version in its history).
    Pass spec (change*, where, keep, avoid) or a precise instruction (6+ words). For a change at
    one moment of the video, use flow_apply_video_notes instead.
    Flow budget: {"id":"batch-01","limit":48} shared across calls. Pass on each request."""
    final, err = _refine(instruction, spec, "edit")
    if err:
        return err
    final = f"{final} {VIDEO_EDIT_LOCK}"
    r = await _run(Flow, "edit_video", final, item_id, max_credits=max_credits, dry_run=dry_run,
                   budget=budget)
    return _done(r, final)


@mcp.tool()
async def flow_fix_segment(item_id: str, start: float, end: float, instruction: str = "",
                           spec: dict | None = None, original_file: str | None = None,
                           max_credits: int = 30, dry_run: bool = True,
                           budget: dict | None = None) -> list:
    """Fix ONLY seconds start..end of a Flow video, not the whole thing: splits the clip there
    in Flow's scene editor (free), edits just that piece by text (3 credits per second: a 3 s
    piece = 9, instead of 24 for the whole video) and splices it back between the untouched
    parts. Use after checking the video frame by frame (video_beats) and finding one bad stretch.

    EXPERIMENTAL: dry_run defaults to true (splits and reads the cost, generates nothing). Never
    use it on a video that has a Prolongar attached: splitting makes Flow redo the extension and
    charge for it (it refuses). Confirm the cost with the user before dry_run=false.
    Flow budget: {"id":"batch-01","limit":48} shared across calls. Pass on each request."""
    final, err = _refine(instruction, spec, "edit")
    if err:
        return err
    final = f"{final} {VIDEO_EDIT_LOCK}"
    r = await _run(Flow, "fix_segment", item_id, start, end, final, original_file=original_file,
                   max_credits=max_credits, dry_run=dry_run,
                   budget=budget)
    return _done(r, final)


@mcp.tool()
async def flow_extend_video(item_id: str, prompt: str = "", spec: dict | None = None,
                            seconds: int = 4, max_credits: int = 30, dry_run: bool = False,
                            budget: dict | None = None) -> list:
    """Make a Flow video LONGER with real continuity (Flow's "Prolongar"): the model continues
    from the video's last frame and returns ONE clip = original + `seconds` new (3-10 s).
    Cost: 3 credits per second on Omni (4 s = 12, 10 s = 30). Confirm with the user first;
    dry_run reads the cost without generating. Chain it for 15-20 s videos (8 + 4 + 4...).

    item_id: the VIDEO item (from flow_animate_image / flow_frames_video / a previous extend;
      the result keeps the same item_id, as a new version in its history).
    The command describes only what happens NEXT (motion, physics, camera, sound), continuing
    the previous clip's pace and music; never re-describe the product (the image rules).
    Flow budget: {"id":"batch-01","limit":48} shared across calls. Pass on each request."""
    final, err = _refine(prompt, spec, "video", anchored=True)
    if err:
        return err
    r = await _run(Flow, "extend_video", final, item_id, seconds=seconds,
                   max_credits=max_credits, dry_run=dry_run,
                   budget=budget)
    return _done(r, final)


@mcp.tool()
async def flow_animate_image(item_id: str, prompt: str = "", spec: dict | None = None,
                             aspect: str | None = None, model: str = "omni",
                             resolution: str = "720p", max_credits: int = 30,
                             dry_run: bool = False,
                             budget: dict | None = None, defer: bool = False) -> list:
    """Turn a Flow image into an ~8 s video with sound (Flow's "Animar") and save the MP4 to
    Downloads/google-flow/<projeto>/<tipo>, with a preview strip of frames. THIS SPENDS CREDITS: confirm with
    the user first.

    item_id (required): the exact image to animate — the item_id returned by the generate/edit
      call for that image. Never guess it.
    THE IMAGE RULES: the video starts from item_id, so the command describes only what CHANGES
      (motion, physics, camera, pace, sound). Never re-describe how the product looks (that makes
      the model redesign it); `start`/`end` are refused here. The server prepends a lock that
      keeps every object, colour and logo identical. The motion must match the image (e.g. if the
      image shows all layers floating, the layers descend; nothing new enters the frame).
    COMMAND QUALITY IS ENFORCED: pass `spec` (motion*, physics*, camera_move*, sound*,
      pace, keep, avoid) or a detailed `prompt` covering motion, physics, camera and sound.
      physics is what makes it look alive: describe how EACH material deforms and reacts
      (cheese stretches and drips, meat strands separate and settle, leaves flutter, slices
      wobble, crumbs and droplets fly, bread squashes on impact). Without it the model moves objects
      as rigid flat blocks ("looks like a JPEG falling").
    aspect: "16:9" or "9:16" (same as the image); omit to keep Flow's current one.
    model: "omni" (default: Omni 1.2 Flash, Flow's newest and best; 720p = 24 credits) or
      "veo_lite" (Veo 3.1 Lite, 10 credits; only when the user asks for economy/tests).
      The model is never switched automatically.
    resolution: "720p" (default) or "360p".
    Always ONE video per call (Flow's Animar has no 1x-4x count).
    max_credits: refuse if Flow says it would cost more (default 30).
    dry_run: go up to reading the cost and stop, spending nothing. Takes ~1-3 minutes.
    Flow budget: {"id":"batch-01","limit":48} shared across calls. Pass on each request.
    defer=True on Flow returns a pending item_id. Collect with flow_download_video."""
    final, err = _refine(prompt, spec, "video", anchored=True)
    if err:
        return err
    r = await _run(Flow, "animate", final, item_id=item_id, max_credits=max_credits,
                   model=model, resolution=resolution,
                   dry_run=dry_run, aspect=aspect,
                   budget=budget, defer=defer)
    return _done(r, final)


@mcp.tool()
async def flow_frames_video(start_file: str, end_file: str | None = None, prompt: str = "",
                            spec: dict | None = None, aspect: str = "9:16", model: str = "omni",
                            resolution: str = "720p", max_credits: int = 30,
                            dry_run: bool = False, pasta: str | None = None,
                            budget: dict | None = None, defer: bool = False) -> list:
    """Video between a START image and an END image (Flow "Frames"): the model only invents the
    motion between two fixed pictures, so the product is guaranteed to look right at both ends.
    THE BEST CHOICE WHEN THE USER HAS A REAL PRODUCT PHOTO: use the user's photo as end_file — the
    IMPROVED version if the user had it improved in this chat, otherwise the original (extended to
    the video aspect with flow_generate_image + references if needed), and a free image
    made from it (e.g. exploded view) as start_file. Spends credits (Omni 720p = 24): confirm
    with the user and dry_run first. Always ONE video (the tool forces x1).

    start_file / end_file: local image paths (they are uploaded to the Flow project).
    prompt / spec: ONLY what changes between the frames (motion*, physics*, camera_move*, sound*,
      pace, keep, avoid); never describe how the product looks — the frames rule.
    aspect: "9:16" or "16:9" (both images should already be in that aspect).
    model: "omni" (default) or "veo_lite" (economy, only when asked).
    FRAMES THAT SPLIT OR SEPARATE (a slice lifted, layers falling): both frames must show the
      WHOLE object with all its edges and margin around it (flow_zoom_out if the photo is cut),
      and the start frame must already show the cut lines. Prefer a side (profile) view of the
      slice. Before spending, check the full outline of what moves is inside both frames.
    camera_move is the only field read as camera: "no pan, never tilts" is fine, and "the slice
      tilts" in motion is the product moving.
    pasta: folder to save the video in too.
    Flow budget: {"id":"batch-01","limit":48} shared across calls. Pass on each request.
    defer=True on Flow returns a pending item_id. Collect with flow_download_video."""
    final, err = _refine(prompt, spec, "video", anchored=True)
    if err:
        return err
    r = await _run(Flow, "frames_video", final, start_file, end_file, aspect=aspect, model=model,
                   resolution=resolution, max_credits=max_credits, dry_run=dry_run,
                   budget=budget, defer=defer, destination=pasta)
    return _done(r, final, pasta)


@mcp.tool()
async def flow_apply_video_notes(video_item_id: str, marks: list[dict], motion_prompt: str = "",
                                 motion_spec: dict | None = None, instruction: str = "",
                                 max_credits: int = 30, dry_run: bool = True,
                                 aspect: str | None = None,
                                 budget: dict | None = None) -> list:
    """EXPERIMENTAL (not validated end to end yet). Apply the user's review notes (from
    review_result on a Flow video) to that video:
    1) save the frame at the first note's second ("Guardar frame"), 2) edit that frame with the
    point comments (free), 3) animate from the edited frame (Omni 1.2 Flash, 24 credits),
    4) splice: the original up to that second + the new clip, in one MP4.

    marks: [{"t": seconds, "x": 0-1, "y": 0-1, "comment": "..."}] as review_result returns them
      (rewrite each comment into a precise instruction). Later notes go into the motion prompt.
    motion_prompt / motion_spec: how the new clip moves — enforced like flow_animate_image.
    dry_run defaults to True: it saves and edits the frame (free) and reports the animation
      cost without spending. Show the user the edited frame and cost; only then dry_run=False.
    Flow budget: {"id":"batch-01","limit":48} shared across calls. Pass on each request."""
    final, err = _refine(motion_prompt, motion_spec, "video", anchored=True)
    if err:
        return err
    r = await _run(Flow, "apply_video_notes", video_item_id, final, marks, instruction=instruction,
                   max_credits=max_credits, dry_run=dry_run, aspect=aspect,
                   budget=budget)
    if isinstance(r, dict) and r.get("dry_run"):
        return _with_previews({**r, "files": r.get("edited_frame", [])})
    return _with_previews(r)


@mcp.tool()
async def flow_download_video(item_id: str = "", budget_id: str = "") -> list:
    """Collect a submitted video by item_id or collect pendings, optionally by budget_id.
    Free. If still rendering, try the same ID later. Do not resubmit the generation."""
    if item_id:
        r = await _run(Flow, "collect_video", item_id, budget_id=budget_id)
        if isinstance(r, list):
            r = {"files": r, "item_id": item_id}
    else:
        r = await _run(Flow, "download_pending", budget_id=budget_id)
    return _with_previews(r)


@mcp.tool()
def flow_queue(budget_id: str = "") -> dict:
    """Local pending IDs and reserved Flow credits. No Edge, no prompts, no remote status check."""
    state = _load_state()
    pending = [{"item_id": k, "at": v.get("at"), "budget_id": v.get("budget_id"),
                "credits_cost": v.get("credits_cost")}
               for k, v in state.get("pending_videos", {}).items()
               if not budget_id or v.get("budget_id") == budget_id]
    budgets = [v for k, v in state.get("budgets", {}).items() if not budget_id or k == budget_id]
    return {"pending": pending, "budgets": budgets}


async def _both_quotas() -> dict:
    flow = await _run(Flow, "quota")
    gem = await _run(Gemini, "quota")
    out = {"flow": flow, "gemini": gem.get("gemini", gem)}
    g = out["gemini"] if isinstance(out["gemini"], dict) else {}
    cur = (g.get("current_5h") or {}).get("used_pct")
    week = (g.get("weekly") or {}).get("used_pct")
    image_ok = cur is not None and week is not None and cur < GEMINI_LIMIT_PCT and week < GEMINI_LIMIT_PCT
    available = videos_left(g)
    gem_ok = available > 0
    out["gemini_image_has_room"] = image_ok
    out["gemini_videos_left_now"] = available
    flow_left = flow.get("credits") if isinstance(flow, dict) else None
    out["video_plan"] = (
        "Gemini primeiro (não gasta créditos do Flow), menos Frames, prolongar e editar vídeo, que só "
        "existem no Flow" if gem_ok else
        f"Flow (Gemini sem margem projetada até {GEMINI_LIMIT_PCT}% ou indisponível)")
    out["gemini_has_room"] = gem_ok
    out["image_plan"] = ("Flow: imagem ilimitada e grátis no PRO (0 créditos). Gemini só se o Flow falhar "
                         "e ele tiver cota" + ("" if image_ok else " (agora está sem folga)") + ".")
    out["flow_videos_left_omni"] = (flow_left // 24) if isinstance(flow_left, int) else None
    if cur is not None and week is not None:
        out["gemini_estimate_note"] = (f"estimativa: ~{GEMINI_VIDEO_PCT_5H}% da janela de 5 h por vídeo "
                                       f"(medido); a janela repõe às {(g.get('current_5h') or {}).get('resets')}")
    return out


@mcp.tool()
async def google_quota() -> dict:
    """Both quotas of the user's ONE Google subscription, side by side, and where the next video
    should go. Flow: credits (Omni 720p = 24 per video; images free). Gemini: usage windows
    (current ~5 h and weekly, % used; images and videos there do NOT spend Flow credits).
    Images: always Flow (unlimited, free on PRO), see image_plan; Gemini images spend its window.
    Call it before planning videos; prefer spending the Gemini allowance first, EXCEPT for what
    only Flow does: Frames (start + end image), extend, edit video, ingredients. Those always go
    to Flow, whatever video_plan says."""
    return await _both_quotas()


@mcp.tool()
async def gemini_generate_video(prompt: str = "", spec: dict | None = None, aspect: str = "9:16",
                                references: list[str] | None = None, dry_run: bool = False) -> list:
    """One video in the Gemini app ("Criar vídeo", Gemini Omni), 16:9 or 9:16, with sound.
    Spends the GEMINI usage windows, NOT Flow credits: the way to use the part of the
    subscription that otherwise sits idle. references: the user's images (the video follows
    them); with references the command describes only motion (the image rules). No end frame:
    for an exact final product shot use flow_frames_video. Takes ~1-4 min. Confirm with the user
    first; dry_run sets everything up without sending. Each call creates a chat in Gemini."""
    final, err = _refine(prompt, spec, "video", anchored=bool(references))
    if err:
        return err
    r = await _run(Gemini, "generate_video", final, aspect=aspect, references=references, dry_run=dry_run)
    return _done(r, final)


@mcp.tool()
async def google_generate_video(start_file: str, prompt: str = "", spec: dict | None = None,
                                end_file: str | None = None, aspect: str = "9:16",
                                service: str = "auto", dry_run: bool = False,
                                budget: dict | None = None, defer: bool = False) -> list:
    """Make one video from the user's image using the BEST PLACE of the subscription:
    service="auto" (default): with end_file -> Flow Frames (exact final shot, 24 credits);
    otherwise Gemini if its usage windows have room (no Flow credits), else Flow Frames from
    the start image (24 credits). service="gemini" or "flow" forces one. The command describes
    only motion/physics/camera/sound (the image rules). Confirm with the user before spending;
    dry_run reports the choice and the cost without generating.
    Flow budget: {"id":"batch-01","limit":48} shared across calls. Pass on each request.
    defer=True on Flow returns a pending item_id. Collect with flow_download_video."""
    final, err = _refine(prompt, spec, "video", anchored=True)
    if err:
        return err
    if service not in ("auto", "gemini", "flow"):
        return _err("service deve ser auto, gemini ou flow.")
    choice, why = service, "pedido"
    if service == "auto":
        if end_file:
            choice, why = "flow", "tem quadro final: só o Flow Frames garante o produto no fim"
        else:
            q = await _both_quotas()
            choice = "gemini" if q.get("gemini_has_room") else "flow"
            why = q["video_plan"]
    if choice == "gemini" and defer:
        return _err("O envio assíncrono é exclusivo do Flow. Selecione o serviço e simule novamente.")
    if choice == "gemini":
        r = await _run(Gemini, "generate_video", final, aspect=aspect, references=[start_file], dry_run=dry_run)
    else:
        r = await _run(Flow, "frames_video", final, start_file, end_file, aspect=aspect, dry_run=dry_run,
                       budget=budget, defer=defer)
    if isinstance(r, dict):
        r.setdefault("service", choice)
        r["why"] = why
        if "error" not in r:
            r["prompt_used"] = final
    return _with_previews(r)


@mcp.tool()
async def gemini_generate_image(prompt: str = "", spec: dict | None = None, aspect: str = "16:9",
                                references: list[str] | None = None) -> list:
    """Generate one image in the Gemini app (Nano Banana) with the user's Google login, and save
    the original-size file to Downloads/google-flow/<projeto>/<tipo>. Uses the GEMINI usage windows (see
    google_quota), which are separate from Flow's credits; prefer flow_generate_image (free on PRO) and use this one when Flow is
    unavailable or the user asks for Gemini. Each call creates a chat in the user's Gemini
    history (chat_url). Same command rules as flow_generate_image. Takes ~30-60 s."""
    final, err = _refine(prompt, spec, "image")
    if err:
        return err
    return _with_previews(await _run(Gemini, "generate_image", final, aspect=aspect, references=references))


@mcp.tool()
async def video_compose(spec: dict, plan_only: bool = False) -> list:
    """Assemble a finished video locally with ffmpeg (free, no credits): Flow/Gemini clips and
    images in order, with transitions, camera motion, colour grade, captions (labels with
    arrows), voice-over, music with ducking, transition whooshes, logo and fades. Output 1080p MP4 in
    Downloads/google-flow/<projeto>/<tipo>, normalised to -14 LUFS (social media standard).

    spec = {
      "aspect": "9:16" | "16:9" | "1:1" | "4:5",   "name": "short_name",   "fps": 60 (default) | 24/25/30/50,   # video is encoded on the NVIDIA GPU
            # (h264_nvenc p7 hq) only, ffmpeg capped at 4 threads; if NVENC fails it stops, no CPU
      "scenes": [ {                                   # in order
        "file": path (mp4 or image),
        "start": s, "duration": s,                    # duration = OUTPUT seconds (images default 3 s);
            # with speed the source used is start .. start + duration*speed (plan_only shows it)
        "speed": 1.0,                                 # 0.5 slow-motion .. 2 fast
        "interpolate": false,                         # OFF by default (plain fps=60, repeats
            # frames). true = motion-compensated in-between frames, ONLY when the user asks: it
            # runs on the CPU only (~35 s of render per second of video, ~1 core). Without
            # "interpolate_ok": true at the top level, video_compose renders nothing and returns
            # "interpolacao" with the estimate: tell the user and ask before repeating with it.
        "keep_audio": true, "volume": 1.0,            # the clip's own Veo sound
        "motion": none | zoom_in | zoom_out | pan_left | pan_right | pan_up | pan_down | path,
            # subtle (6-8%). Real motion comes from the video clips; still images as short
            # beats or end cards, or a guided tour with "path":
        "path": [{"t": s, "x": 0.5, "y": 0.63, "zoom": 1.35}, ...],   # images, motion=path:
            # view centre (0-1 of the photo) and zoom per keyframe, eased; equal neighbours =
            # the camera holds (e.g. stop on each layer, then move up to the next)
        "grade": none | warm | cool | teal_orange | vivid | moody | film | bw,
        "fit": cover | blur,                          # blur = 16:9 clip inside 9:16 on blurred fill
        "transition": cut | fade | fadeblack | fadewhite | dissolve | slideleft | slideright |
            slideup | slidedown | smoothleft | smoothup | wipeleft | wipeup | circleopen |
            circleclose | zoomin | radial | pixelize | hblur | distance,   # to the NEXT scene
        "transition_s": 0.5 } ],
      "captions": {                                   # defaults; every item may override any key
        "font": Windows: moderna | impacto | pesada | limpa | elegante | classica | manuscrita |
            assinatura;  Google Fonts (python fonts.py baixa): anton | bebas | poppins |
            poppins_bold | archivo | bangers | luckiest | alfa | abril | dmserif | righteous |
            lobster | pacifico | yellowtail | marker | kalam,
        "effect": nenhum | sombra | sombra3d | relevo | neon | contorno | degrade,
        "anim": rise | pop | drop | stamp | fade | type | words | blur | spread,
        "wrap": true,                                 # long phrase -> two balanced lines
        "position": bottom | center | top | lower_third,   "size": s | m | l | xl,
        "color": "#FFFFFF", "accent": "#FFC83D",   "box": bool,   "uppercase": bool,
        "items": [{"text": "Queijo *derretendo*", "start": s, "end": s, "anim": "drop"}]},
            # label with a blinking arrow: {"text": "Tomate", "arrow": "left"|"right" (edge the
            #   label sits on), "y": 0.46 (height of the target on screen), "tip": 0.55 (x of the
            #   target: the arrow stretches from the label to touch it), "start", "end"}
            # *word* = accent colour; "\\n" = second line. Long text shrinks to stay on one line.
            # Pick the animation by meaning: drop when something lands, stamp for price/offer,
            # words for a short phrase, spread/blur for the brand at the end, rise as default.
      "voice": {"file": wav (gemini_tts), "start": s, "volume": 1.6},   # music ducks under it
      "music": {"file": path, "volume": 0.5, "duck": true, "start": s, "fade_in": 1, "fade_out": 2},
      "clip_volume": 1.0,
      "look": {"grade": ..., "vignette": bool, "grain": bool, "letterbox": bool,
               "fade_in": 0.3, "fade_out": 0.6},
      "whoosh": bool,                                 # sound effect on each transition
      "logo": {"file": png, "position": top_right | top_left | bottom_right | bottom_left | center |
               top | bottom, "width": 0.18, "opacity": 0.95,
               "start": s, "end": s, "anim": pop | fade} }   # start = timed end card, else watermark

    Editing taste: one subject/story per video (never mix unrelated clips), mostly cuts or
    short fades (0.2-0.4 s); flashy transitions at most once; captions short (1-3 words).
    Never stitch two different generations of the same action (the second one restarts it:
    "the burger is built, then chicken falls again"); to make it longer, slow it down
    (speed 0.5) or end on a still/turning product.
    Each caption enters ON the moment it names: call video_beats on the clip to get the
    impacts (layer lands, cut, splash), multiply by 1/speed, then time the captions. Times are
    on the FINAL timeline: plan_only=true gives each scene's start/end after transitions. Show the result to the user
    and offer review_open for notes."""
    try:
        if plan_only:
            return [json.dumps(await asyncio.to_thread(post.plan, spec), ensure_ascii=False, indent=1)]
        r = await asyncio.to_thread(post.compose, spec)
    except (post.PostError, KeyError, ValueError) as e:
        return _err(str(e))
    return _with_previews(r)


def _ugc(prompt: str, spec: dict | None, kind: str, aspect: str, references: list | None = None,
         imagem_inicial: str | None = None) -> tuple[str | None, list[str], list | None]:
    """The Muse request, the files to attach in order (first frame first), or an error."""
    try:
        if imagem_inicial and not Path(imagem_inicial).is_file():
            raise FlowError(f"imagem_inicial não encontrada: {imagem_inicial}")
        files, lines = attachment_plan(references, imagem_inicial)
        final = ugc_prompt(prompt, spec, kind, aspect, has_references=bool(files), attachments=lines,
                           first_frame=bool(imagem_inicial))
        return final, files, None
    except FlowError as e:
        return None, [], _err(str(e))


def _ref_files(references: list | None, imagem_inicial: str | None = None) -> list[str] | None:
    """Plain paths for Flow/Gemini (they take no roles); the first frame goes first."""
    try:
        files, _ = attachment_plan(references, imagem_inicial)
    except FlowError:
        files = [str(r.get("arquivo") or r.get("file") or r.get("path")) if isinstance(r, dict) else str(r)
                 for r in references or []]
        files = ([imagem_inicial] if imagem_inicial else []) + files
    return files or None


def _check_seam(r, imagem_inicial: str | None):
    """After a video that had to start on imagem_inicial: compare its first frame with it."""
    if not imagem_inicial or not isinstance(r, dict) or "error" in r or r.get("dry_run"):
        return r
    video = next((f for f in r.get("files", []) if frames.is_video(f)), None)
    if not video:
        return r
    try:
        seam = frames.seam(imagem_inicial, video)
    except frames.FramesError as e:
        r["emenda"] = {"error": str(e)}
        return r
    r["emenda"] = {k: v for k, v in seam.items() if k != "files"}
    r["files"] = list(r.get("files", [])) + seam["files"]
    return r


@mcp.tool()
def muse_login() -> str:
    """Open a normal Edge window on the same MCP profile at muse.ai so the user signs in to the
    Meta account once (the Google login stays). The user must close that window afterwards.
    Call this when a muse_ tool says the profile is not signed in to Muse."""
    return open_login_window(MUSE)


@mcp.tool()
async def muse_quota() -> dict:
    """Muse usage (Settings > General): free weekly plan % used and reset day, extra tokens %
    used and how many are left. Measured 2026-12-11: one 10 s UGC video = ~2% of the free plan
    (~50 videos/week); the free plan is spent before the extra tokens."""
    return await _run(Muse, "quota")


@mcp.tool()
async def muse_generate_video(prompt: str = "", spec: dict | None = None, aspect: str = "9:16",
                              references: list[str | dict] | None = None, imagem_inicial: str | None = None,
                              drive_folder: str | None = None, dry_run: bool = False) -> list:
    """One realistic UGC video (~8-10 s, with sound) made by Muse (Meta's agent at muse.ai),
    in a NEW parallel conversation, downloaded to Downloads/google-flow/<projeto>/<tipo>. Spends the user's free
    Muse plan (~2% per video), not Google credits. Best for affiliate videos: a person showing,
    using or talking about a product, filmed like a phone video. ~2 min.

    spec fields (Portuguese; * = required): produto*, diferencial* (why buy it), pessoa*, cena*, acao*, luz, fala (exact words in
      quotes, pt-BR, ~25 words max), tom, camera, som, manter, evitar. Or a free prompt of 20+ words.
    Sales script (every video, spec or free text; Muse makes at most 10 s): gancho (0-2 s, the
      image that stops the scroll), problema (2-5 s), solucao (5-8 s, the product takes the mess's
      place, camera still, same framing), fecho (8-10 s, the ending that makes people want to
      buy). Missing ones come from a default affiliate (Shopee/TikTok) script told only with
      images and clear ambient sound, so it works with no speech, no music and no text on screen.
      Off: spec.roteiro="livre", or "sem roteiro" in a free prompt (a free prompt that already
      mentions gancho/roteiro keeps its own). Labels on objects are asked in correct pt-BR.
    references: paths, or {"arquivo": path, "papel": produto|cenario|pessoa|estilo, "nota": "..."}
      so the request names what each image is for (e.g. a product sheet with front/side/top, the
      set in its messy state). Describe in spec.manter what must stay identical.
    imagem_inicial: an image that must be the video's FIRST FRAME (attached first and named as
      such; the camera stays on its framing). To chain clips: video_frame(clip1, "fim") ->
      imagem_inicial of clip 2. Afterwards the first frame is compared with it (`emenda`: SSIM,
      verdict, cuts and a sheet A | B | difference); still look at the sheet yourself.
    spec.partes: only some parts of the script, spread over the 10 s, to chain clips: clip 1
      ["gancho", "problema"] (ends open, last frame sharp), clip 2 ["solucao", "fecho"]
      (continues, no new hook).
    drive_folder: also ask Muse to save the video in the user's Google Drive (needs the Google
      Drive connector ON inside Muse; the first time Muse asks for approval on muse.ai, and
      "Sempre permitir" frees the next ones).
    Muse refuses some requests (children, real people). Confirm with the user before spending;
    dry_run opens the conversation and attaches the references without sending.
    The result lists the saved files in `anexar`: send them to the user with your client's
    file-sending tool (an MCP result cannot attach a video to the chat)."""
    final, files, err = _ugc(prompt, spec, "video", aspect, references, imagem_inicial)
    if err:
        return err
    r = await _run(Muse, "generate_video", final, references=files, drive_folder=drive_folder,
                   dry_run=dry_run)
    return _done(_check_seam(r, imagem_inicial), final)


@mcp.tool()
async def muse_generate_image(prompt: str = "", spec: dict | None = None, aspect: str = "9:16",
                              references: list[str | dict] | None = None, drive_folder: str | None = None,
                              dry_run: bool = False) -> list:
    """One realistic UGC-style image made by Muse, same rules and spec fields as
    muse_generate_video. Muse has no area selection: to change only part of an image, edit it
    with flow_edit_image (circles + text) and pass the result to Muse as a reference."""
    final, files, err = _ugc(prompt, spec, "image", aspect, references)
    if err:
        return err
    r = await _run(Muse, "generate_image", final, references=files, drive_folder=drive_folder,
                   dry_run=dry_run)
    return _done(r, final)


@mcp.tool()
async def criar_midia(pedido: str, prompt: str = "", spec: dict | None = None,
                      references: list[str | dict] | None = None, formato: str = "9:16",
                      ferramenta: str = "auto", fallback: bool = True, dry_run: bool = False,
                      imagem_inicial: str | None = None,
                      budget: dict | None = None, defer: bool = False) -> list:
    """ONE door for every bot. Reads `pedido` (what the person asked, in their words) and picks:
    - UGC for affiliates (person with the product, phone video, review, Shopee/TikTok) -> Muse
    - motion for an ad (cinematic, logo animation, layers, launch) -> Google Flow (needs a start
      image in references; make it first for free with flow_generate_image)
    - any image (brand image, thumbnail, cover, art) -> Google Flow: unlimited and free on PRO.
      Gemini only when the request names it, or as the fallback when Flow fails AND the Gemini
      usage window still has room (checked before spending it)
    ferramenta: auto | muse | flow | gemini (a tool named in pedido also wins).
    prompt/spec: the command, in the format of the chosen tool (Muse: Portuguese UGC spec with
    produto, pessoa, cena, acao...; Flow/Gemini: the English spec of refine_prompt). Call with
    dry_run=True first: it returns the choice, the reason and the fields that tool needs.
    fallback: if Muse refuses or its plan is out, the video goes to the Gemini allowance; if a
      Flow image fails, it goes to Gemini only when its quota has room.
    Muse videos get the sales script (gancho, problema, solucao, fecho; see muse_generate_video). Video spends quota: confirm with the user before a real call.
    references: paths or {"arquivo", "papel": produto|cenario|pessoa|estilo, "nota"} (Muse names
    each role in the request; Flow/Gemini get the plain paths). imagem_inicial: the video's
    first frame (Muse: attached first + checked afterwards in `emenda`; Flow/Gemini: the start
    image). spec.partes splits the script between chained clips (see muse_generate_video).
    Afterwards send every path in `anexar` to the user with your client's file-sending tool.
    Flow budget: {"id":"batch-01","limit":48} shared across calls. Pass on each request.
    defer=True on Flow returns a pending item_id. Collect with flow_download_video."""
    try:
        choice = router.route(pedido, ferramenta)
    except ValueError as e:
        return _err(str(e))
    tool, kind = choice["tool"], choice["kind"]
    if defer and (tool != "flow" or kind != "video"):
        return _err("defer só se aplica a vídeo pelo Flow.")
    if dry_run and not (prompt or spec):
        need = ({"fields": UGC_FIELDS, "required": list(UGC_REQUIRED)} if tool == "muse"
                else {"fields": refiner.fields(kind), "required": list(refiner.required(kind))})
        return [json.dumps({**choice, "needs": need}, ensure_ascii=False, indent=1)]
    if tool == "muse":
        final, files, err = _ugc(prompt, spec, kind, formato, references,
                                 imagem_inicial if kind == "video" else None)
        if err:
            return err
        r = await _run(Muse, "generate_video" if kind == "video" else "generate_image", final,
                       references=files, dry_run=dry_run)
        if fallback and kind == "video" and not dry_run and isinstance(r, dict) and "error" in r:
            first = r["error"]
            r = await _run(Gemini, "generate_video", final, aspect=formato, references=files or None)
            if isinstance(r, dict):
                r["fallback_from_muse"] = first
                choice["why"] += "; o Muse falhou, foi para a cota do Gemini"
        if kind == "video":
            r = _check_seam(r, imagem_inicial)
    elif tool == "flow":
        references = _ref_files(references, imagem_inicial if kind == "video" else None)
        if kind == "image":
            final, err = _refine(prompt, spec, "image")
            if err:
                return err
            r = await _run(Flow, "generate_image", final, aspect=formato, references=references)
            if fallback and isinstance(r, dict) and "error" in r:
                # Flow images are unlimited, so a failure is a login/site problem: try Gemini, but
                # only if its usage window still has room
                first = r["error"]
                q = await _both_quotas()
                if q.get("gemini_image_has_room"):
                    r = await _run(Gemini, "generate_image", final, aspect=formato, references=references)
                    if isinstance(r, dict):
                        r["fallback_from_flow"] = first
                        choice["why"] += "; o Flow falhou e o Gemini tinha cota: gerado no Gemini"
                else:
                    r["gemini_sem_cota"] = ("O Flow falhou e o Gemini está acima do limite de uso; não "
                                            "gerei em nenhum dos dois.")
        else:
            if not references:
                return _err("Motion no Flow parte de uma imagem: gere a primeira com flow_generate_image "
                            "(grátis) e passe o arquivo em references.")
            final, err = _refine(prompt, spec, "video", anchored=True)
            if err:
                return err
            r = await _run(Flow, "frames_video", final, references[0],
                           references[1] if len(references) > 1 else None, aspect=formato, dry_run=dry_run,
                           budget=budget, defer=defer)
    else:
        references = _ref_files(references, imagem_inicial if kind == "video" else None)
        final, err = _refine(prompt, spec, kind, anchored=kind == "video" and bool(references))
        if err:
            return err
        if kind == "image":
            r = await _run(Gemini, "generate_image", final, aspect=formato, references=references)
        else:
            r = await _run(Gemini, "generate_video", final, aspect=formato, references=references,
                           dry_run=dry_run)
    if isinstance(r, dict):
        r["route"] = choice
        if "error" not in r:
            r["prompt_used"] = final
    return _with_previews(r)


@mcp.tool()
async def gemini_tts(text: str, voice: str = "Kore", style: str = "", speakers: dict | None = None) -> dict:
    """Voice-over with emotion (Gemini TTS, the user's free Gemini API key). Steer the delivery
    with audio tags inside the text, before the words they change: [excited] [whispers]
    [shouting] [scared] [angry] [sad] [sighs] [laughs] [surprised] [slow] [fast] [softly]
    (200+ exist). [sighs] tends to become a spoken "Ai": use [softly]. `style` = a SHORT
    direction, 3-5 words ("playful Brazilian radio announcer"): long styles get read aloud.
    Dialogue: speakers={"Ana": "Kore", "Beto": "Puck"} with text 'Ana: ...\nBeto: ...'.
    Each take is transcribed and redone (up to 3x) if the model speaks extra words; the result
    has `words` = [[start_s, word], ...] to time scenes and captions. Returns a WAV: pass it
    to video_compose as {"voice": {"file", "start"}} (music ducks under it).
    Voices: Kore, Puck, Charon, Aoede, Fenrir, Leda, Orus, Zephyr and 22 more (error lists all).
    Only when the user asks for a voice; the default for text in videos is captions."""
    try:
        return await asyncio.to_thread(tts.speak, text, voice, style, speakers)
    except tts.TTSError as e:
        return {"error": str(e)}


@mcp.tool()
async def video_beats(file: str, start: float = 0, end: float | None = None, every: float = 0.5) -> list:
    """Where things happen in a video clip (free, local): impact moments (something lands, a cut,
    a splash) and still stretches (dead time), from frame-to-frame motion, plus a contact sheet
    with timestamps. Use it before timing captions or cuts, and to check a clip frame by frame
    for glitches (an object that appears from nowhere, a restart) before delivering it.
    every: seconds between frames on the sheet (0.1-2; use 0.1-0.2 on a short window to find
    the exact frame where a layer lands)."""
    try:
        r = await asyncio.to_thread(post.beats, file, start, end)
        sheet = await asyncio.to_thread(post.contact_sheet, file, start, end, max(0.1, min(float(every), 2)))
    except post.PostError as e:
        return _err(str(e))
    r.pop("energy_0.1s", None)
    return [json.dumps(r, ensure_ascii=False, indent=1), Image(data=sheet.read_bytes(), format="jpeg")]


@mcp.tool()
async def video_frame(file: str, at: str = "fim") -> list:
    """Save one frame of a video as PNG in Downloads/google-flow/<projeto>/<tipo> (free, local, ffmpeg).
    at: "fim" (the last frame, default), "inicio" or a number of seconds ("4.5").
    To chain Muse clips: video_frame(clip1) -> muse_generate_video(imagem_inicial=that PNG)."""
    try:
        where = at if at in ("fim", "inicio") else float(at)
        r = await asyncio.to_thread(frames.frame, file, where)
    except (frames.FramesError, ValueError) as e:
        return _err(str(e))
    return _with_previews(r)


@mcp.tool()
async def video_seam(a: str, b: str) -> list:
    """Is there a jump where B starts after A? (free, local, ffmpeg). A video on side A counts by
    its LAST frame, on side B by its FIRST frame; an image counts as it is. Returns the SSIM of
    the two frames (small and slightly blurred, so grain does not count), a verdict (>=0.75 no
    jump; 0.35-0.75 same set but something moved; below: a jump), hard cuts inside B, and a sheet
    A | B | difference (black = same) to look at. Use it on image -> clip 1, clip 1 -> clip 2,
    and look at the sheet: the number alone does not tell WHAT changed."""
    try:
        r = await asyncio.to_thread(frames.seam, a, b)
    except frames.FramesError as e:
        return _err(str(e))
    return _with_previews(r)


@mcp.tool()
async def video_watch(file: str, question: str = "", fps: float = 4) -> dict:
    """Have Gemini WATCH a whole video and HEAR its audio (the user's free Gemini API key; the
    file is uploaded to the Gemini Files API, analysed and deleted). Sees motion between frames
    (something falling twice, ghost images in a transition, a jump cut) and hears the voice and
    music (odd pauses, extra words, voice out of sync, music too loud). Returns timeline,
    speech, problems (t, issue, severity, fix) and an honest verdict; `question` adds a
    specific check. Also takes a voice take (.wav/.mp3/.m4a) to check delivery and extra words.
    Use it on every generated clip, every finished video_compose result and each TTS take,
    together with video_beats (exact frame timings and arrow positions): timestamps here are
    approximate (~0.5 s; more on audio alone). fps: frames per second it samples (default 4)."""
    try:
        return await asyncio.to_thread(watch.watch, file, question, fps)
    except watch.WatchError as e:
        return {"error": str(e)}


@mcp.tool()
def show_media(file: str) -> list:
    """Show an image or video (as a strip of frames) from disk in the chat."""
    data = review.preview(file)
    if not data:
        return _err("Não consegui gerar a prévia desse arquivo.")
    return [file, Image(data=data, format="jpeg")]


@mcp.tool()
def review_open(file: str, where: str = "claude") -> dict:
    """Open a review page on an image or video so the USER can click/circle spots and write
    what to change at each one (and a note for the whole image). For videos each mark also
    records the second it refers to (pause on the moment, then click).
    where="claude" (default): returns `url` (local, 127.0.0.1): open it in the Claude app's
    browser pane next to the chat (built-in browser: preview_start with that url). If there is
    no browser pane, use where="edge" (separate window). Tell the user to press "Enviar para o
    Claude" and say "pronto"; then call review_result with the returned review_id."""
    try:
        r = review.open_review(file, item_for_file(file), where=where)
    except (FileNotFoundError, ValueError) as e:
        return {"error": str(e)}
    if where == "edge":
        r.pop("url", None)
    return r


@mcp.tool()
async def review_result(review_id: str, wait_s: int = 60) -> list:
    """Get what the user marked in review_open: marks [{x, y, r, comment, t?}] plus an optional
    whole-image instruction, and a picture with the numbered circles. Waits up to wait_s for the
    user to send. For a Flow image pass marks/instruction/item_id to flow_edit_image. For a Flow
    video (marks with t in seconds) use flow_apply_video_notes, first with dry_run=True."""
    try:
        r = await asyncio.to_thread(review.get_review, review_id, wait_s)
    except KeyError as e:
        return _err(str(e))
    out: list = [json.dumps(r, ensure_ascii=False, indent=1)]
    if r.get("status") == "submitted" and r.get("marks"):
        data = await asyncio.to_thread(review.annotated, r["file"], r["marks"])
        if data:
            out.append(Image(data=data, format="jpeg"))
    return out


if __name__ == "__main__":
    mcp.run()
