"""User-scoped MCP clients. No project scanning and no changes to trust settings."""
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import shutil


class Problem(Exception):
    pass


@dataclass(frozen=True)
class Client:
    config: Path | None
    skills: Path | None
    style: str = "mcpServers"
    detected: bool = False


def catalog(home, codex, claude, base):
    app = Path(os.getenv("APPDATA") or home / "AppData/Roaming")
    local = Path(os.getenv("LOCALAPPDATA") or home / "AppData/Local")
    programs = local / "Programs"
    cursor = home / ".cursor"
    gemini = home / ".gemini"
    gravity = gemini / "config"
    if not (gravity / "mcp_config.json").exists() and (gemini / "antigravity/mcp_config.json").is_file():
        gravity = gemini / "antigravity"
    wind = home / ".codeium/windsurf"
    desktop = app / "Claude"
    kiro = home / ".kiro"
    copilot = Path(os.getenv("COPILOT_HOME") or home / ".copilot")
    oc = Path(os.getenv("XDG_CONFIG_HOME") or home / ".config") / "opencode"
    oc_file = next((p for p in [oc / "opencode.jsonc", oc / "opencode.json"] if p.is_file()),
                   oc / "opencode.json")
    code = app / "Code/User"

    def present(*bins, paths=()):
        return any(shutil.which(b) for b in bins) or any(p.exists() for p in paths)

    vscode_copilot = any((home / ".vscode/extensions").glob("github.copilot*-*"))
    return {
        "codex": Client(codex / "config.toml", codex / "skills", "toml",
                        present("codex", paths=[codex / "config.toml", codex / "sessions"])),
        "claude": Client(None, claude / "skills", "cli", present("claude")),
        "claude-desktop": Client(desktop / "claude_desktop_config.json", None,
                                 detected=present(paths=[desktop, local / "AnthropicClaude/Claude.exe"])),
        "cursor": Client(cursor / "mcp.json", cursor / "skills",
                         detected=present("cursor", "cursor-agent", paths=[cursor, app / "Cursor/User",
                                                                          programs / "cursor/Cursor.exe"])),
        "windsurf": Client(wind / "mcp_config.json", wind / "skills",
                           detected=present("windsurf", paths=[wind, app / "Windsurf/User",
                                                                programs / "Windsurf/Windsurf.exe"])),
        "gemini": Client(gemini / "settings.json", gemini / "skills", "gemini",
                         present("gemini", paths=[gemini / "settings.json"])),
        "antigravity": Client(gravity / "mcp_config.json", gravity / "skills",
                              detected=present("antigravity", "agy", paths=[
                                  gravity / "mcp_config.json", gemini / "antigravity",
                                  app / "Antigravity/User", programs / "Antigravity/Antigravity.exe"])),
        "kiro": Client(kiro / "settings/mcp.json", kiro / "skills",
                       detected=present("kiro", "kiro-cli", paths=[kiro, app / "Kiro/User"])),
        "copilot": Client(copilot / "mcp-config.json", copilot / "skills", "copilot",
                          present("copilot", paths=[copilot]) or vscode_copilot),
        "opencode": Client(oc_file, oc / "skills", "opencode", present("opencode", paths=[oc_file])),
        # Editor-managed profiles are separate from Copilot's portable user config.
        "vscode": Client(code / "mcp.json", None, "servers",
                         not vscode_copilot and present("code", paths=[
                             code / "settings.json", code / "mcp.json", programs / "Microsoft VS Code/Code.exe"])),
        "generic": Client(None, base / "skills"),
    }


def choose(clients, names):
    if not names or names == ["auto"]:
        return [k for k, v in clients.items() if v.detected] or ["generic"]
    selected = []
    for name in names:
        if name == "auto":
            raise Problem("Use auto sozinho ou escolha os agentes por nome.")
        for agent in (["codex", "claude"] if name == "both" else [name]):
            if agent not in selected:
                selected.append(agent)
    return selected


def entry(style, python, server):
    exe, args = str(python), ["-B", str(server)]
    if style == "opencode":
        return {"type": "local", "command": [exe, *args]}
    result = {"command": exe, "args": args}
    if style in ("servers", "copilot"):
        result["type"] = "stdio"
    if style == "copilot":
        result["tools"] = ["*"]
    if style == "gemini":
        result["timeout"] = 900000
    return result


def keys(style, data):
    if style == "opencode":
        mcp = data.get("mcp", {})
        # Preserve an existing V1 map. V2 also accepts V1 entries.
        if isinstance(mcp, dict) and mcp and not ({"servers", "timeout", "disabled"} & mcp.keys()):
            return ("mcp",)
        return ("mcp", "servers")
    return ("servers" if style == "servers" else "mcpServers",)


def snippet(style, python, server):
    config = {"google-flow": entry(style, python, server)}
    for key in reversed(keys(style, {})):
        config = {key: config}
    return config


# Keep byte offsets intact when ignoring comments and trailing commas in JSONC.
_TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|//[^\r\n]*|/\*.*?\*/', re.S)
_DECODER = json.JSONDecoder()


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate key")
    return obj


def _parse(text):
    masked = _TOKEN.sub(lambda m: m[0] if m[0][0] == '"' else ' ' * len(m[0]), text)
    masked = re.sub(r'"(?:\\.|[^"\\])*"|,(?=\s*[}\]])',
                    lambda m: " " if m[0] == "," else m[0], masked)
    data = json.loads(masked, object_pairs_hook=_unique)
    if not isinstance(data, dict):
        raise ValueError("object required")
    return masked, data


def _skip(text, pos):
    return re.compile(r"\s*").match(text, pos).end()


def _member(text, start, key):
    """Location of a known member in one validated JSON object."""
    pos = _skip(text, start + 1)
    while pos < len(text) and text[pos] != "}":
        name, end = _DECODER.raw_decode(text, pos)
        pos = _skip(text, _skip(text, end) + 1)
        if name == key:
            return pos
        _, end = _DECODER.raw_decode(text, pos)
        pos = _skip(text, end)
        if text[pos] == ",":
            pos = _skip(text, pos + 1)
    raise ValueError("member not found")


def merge(raw, style, python, server):
    """Insert just one key. Preserve comments, BOM, line endings and all unrelated text."""
    text = (raw or b"{}").decode("utf-8-sig")
    masked, root = _parse(text)
    obj, start = root, _skip(masked, 0)
    path = (*keys(style, root), "google-flow")
    desired = entry(style, python, server)
    for depth, key in enumerate(path):
        if key not in obj:
            break
        if key == "google-flow":
            found = obj[key]
            if (not isinstance(found, dict) or found.get("disabled") or found.get("enabled") is False
                    or found.get("url") or found.get("serverUrl")
                    or found.get("type", "stdio") != desired.get("type", "stdio")
                    or found.get("command") != desired["command"] or found.get("args") != desired.get("args")):
                raise Problem("Registro google-flow diferente ou desativado. Mantive a configuração existente.")
            return None
        if not isinstance(obj[key], dict):
            raise ValueError("map required")
        start = _member(masked, start, key)
        obj = obj[key]

    value = desired
    for child in reversed(path[depth+1:]):
        value = {child: value}
    obj[key] = value
    nl = "\r\n" if "\r\n" in text else "\n"
    pad = "  " * (depth + 1)
    rendered = json.dumps(value, ensure_ascii=False, indent=2).replace("\n", nl + pad)
    insert = nl + pad + json.dumps(key) + ": " + rendered
    insert += "," if len(obj) > 1 else nl + pad[:-2]
    result = text[:start+1] + insert + text[start+1:]
    if _parse(result)[1] != root:
        raise ValueError("invalid merge")
    bom = b"\xef\xbb\xbf" if raw and raw.startswith(b"\xef\xbb\xbf") else b""
    return bom + result.encode("utf-8")
