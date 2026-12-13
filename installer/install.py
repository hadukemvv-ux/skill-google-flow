"""Windows bootstrap for the bundled server. No access to credentials or browser profiles."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[1]
VERSION = json.loads((ROOT / "package.json").read_text("utf-8"))["version"]
HOME = Path.home()
BASE = HOME / ".google-flow-mcp"
ENV = BASE / "venv-npx"
PYTHON = ENV / "Scripts" / "python.exe"
SERVER = BASE / "mcp_server" / "server.py"
CODEX = Path(os.getenv("CODEX_HOME") or HOME / ".codex").resolve()
CLAUDE = Path(os.getenv("CLAUDE_CONFIG_DIR") or HOME / ".claude").resolve()
CONFIG = CODEX / "config.toml"
RECEIPT = BASE / "npx-files.json"


class Problem(Exception):
    pass


def read(path):
    return path.read_bytes() if path.exists() else None


def digest(data):
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def skill(agent):
    text = (ROOT / "skills/google-flow/SKILL.md").read_text("utf-8")
    for doc in ["APRENDIZADOS.md", "FINDINGS.md"]:
        text = text.replace("../../" + doc, "references/" + doc)
    if agent == "codex":
        text = re.sub(r"description:.*?\n---", """description: >
  Opera o MCP google-flow no Edge dedicado para Google Flow, Gemini e Muse. Use para
  gerar peças nessas plataformas quando selecionadas, controlar cotas, filas, custos,
  recuperar vídeos e dar continuidade à produção de propostas nesse fluxo.
---""", text, count=1, flags=re.S)
        text = re.sub(r"13\. \*\*Revisão do usuário.*?    Aplique com", """13. **Revisão do usuário** — abra a URL local devolvida por `review_open` no navegador e leia os comentários com `review_result`.
    Aplique com""", text, count=1, flags=re.S)
        text = re.sub(r"14\. \*\*Entregue os arquivos.*?## Qual ferramenta", """14. **Entrega no Codex** — use os arquivos retornados em `anexar.arquivos`. Apresente prévias e
    caminhos locais conforme o cliente. Para uma tarefa adiada, guarde o identificador e faça a
    coleta depois. Na divisão com o Claude, repasse a ordem dos arquivos e os tempos de corte.
    Mantenha a produção do cliente privada.

## Qual ferramenta""", text, count=1, flags=re.S)
    return text.encode("utf-8")


def payload(agents):
    files = {}
    for src in (ROOT / "mcp_server").iterdir():
        if src.suffix == ".py" or src.name in ("requirements.txt", "README.md", "review.html"):
            files[SERVER.parent / src.name] = src.read_bytes()
    for agent in agents:
        dest = (CODEX if agent == "codex" else CLAUDE) / "skills/google-flow"
        files[dest / "SKILL.md"] = skill(agent)
        for name in ["APRENDIZADOS.md", "FINDINGS.md"]:
            files[dest / "references" / name] = (ROOT / name).read_bytes()
    return files


def plan_files(agents):
    previous = read(RECEIPT)
    receipt = json.loads(previous or b"{}")
    hashes = dict(receipt.get("files", {}))
    changes = {}
    for path, new in payload(agents).items():
        old = read(path)
        if old is not None and digest(old) == digest(new):
            continue
        if (path == CLAUDE / "skills/google-flow/SKILL.md" and old is not None
                and digest(old) == digest((ROOT / "skills/google-flow/SKILL.md").read_bytes())):
            continue  # Preserve a manually maintained Claude skill.
        if old is not None and hashes.get(str(path)) != digest(old):
            raise Problem(f"Arquivo diferente preservado: {path}. Confira a alteração local antes de instalar.")
        changes[path] = (old, new)
        hashes[str(path)] = digest(new)
    if changes:
        content = json.dumps({"version": VERSION, "files": hashes}, indent=2).encode()
        changes[RECEIPT] = (previous, content)
    return changes


def codex_plan():
    original = read(CONFIG)
    raw = original or b""
    try:
        config = tomllib.loads(raw.decode("utf-8-sig"))
        entry = config.get("mcp_servers", {}).get("google-flow")
    except (ValueError, AttributeError):
        raise Problem("config.toml não pôde ser lido. Nada foi alterado.") from None
    if entry is not None:
        if (not isinstance(entry, dict) or not entry.get("enabled", True)
                or entry.get("args") not in ([str(SERVER)], ["-B", str(SERVER)])
                or not entry.get("command") or entry.get("tool_timeout_sec", 0) < 900):
            raise Problem("Registro google-flow diferente, desativado ou sem tool_timeout_sec = 900. "
                          "Preservei sua configuração do Codex. Confira a seção antes de continuar.")
        return None, entry["command"]
    addition = ('\n[mcp_servers.google-flow]\ncommand = ' + json.dumps(str(PYTHON), ensure_ascii=False)
                + '\nargs = ["-B", ' + json.dumps(str(SERVER), ensure_ascii=False)
                + ']\nstartup_timeout_sec = 60\ntool_timeout_sec = 900\n')
    final = raw + addition.encode()
    try:
        tomllib.loads(final.decode("utf-8-sig"))
    except ValueError:
        raise Problem("Não foi possível acrescentar o MCP com segurança ao config.toml.") from None
    return (original, final), str(PYTHON)


def run(args, timeout=60):
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout, env={**os.environ, "PYTHONUTF8": "1"})


def claude_plan():
    cli = shutil.which("claude")
    if not cli:
        raise Problem("Claude Code não encontrado no PATH. Instale-o ou escolha --agent codex.")
    result = run([cli, "mcp", "get", "google-flow"])
    if result.returncode:
        if not re.search(r"no mcp server (found|named)", result.stdout + result.stderr, re.I):
            raise Problem("Não consegui verificar o MCP no Claude Code. Confira 'claude mcp get google-flow'.")
        return cli
    if str(SERVER).casefold() not in result.stdout.casefold() or "user config" not in result.stdout.lower():
        raise Problem("Outro MCP google-flow está registrado no Claude Code. Preservei o registro.")
    return None


def verify(python, server):
    cmd = [python, "-B", str(ROOT / "installer/probe.py"), str(server)]
    res = run(cmd)
    if res.returncode or not res.stdout.strip().isdigit():
        raise Problem("Falha no teste MCP. Confira o Python e as dependências da instalação.")
    print(f"MCP respondeu com {res.stdout.strip()} ferramentas.")


def prepare_python():
    if not PYTHON.exists():
        print("Criando ambiente Python exclusivo para o MCP...", flush=True)
        subprocess.run([sys.executable, "-I", "-m", "venv", str(ENV)], check=True)
    requirements = ROOT / "mcp_server/requirements.txt"
    stamp = ENV / "flow-deps.sha256"
    key = digest(requirements.read_bytes()).encode()
    if read(stamp) != key:
        print("Instalando MCP, Playwright e Pillow no ambiente isolado...", flush=True)
        subprocess.run([str(PYTHON), "-I", "-m", "pip", "--disable-pip-version-check", "--no-cache-dir",
                        "install", "--quiet", "--no-input", "--only-binary=:all:",
                        "-r", str(requirements)], check=True)
        verify(str(PYTHON), ROOT / "mcp_server/server.py")
        stamp.write_bytes(key)


def replace(path, old, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(data)
    try:
        if read(path) != old:
            raise Problem(f"Arquivo alterado por outra sessão. Parei em {path}.")
        if old is None:
            tmp.rename(path)  # Windows refuses to overwrite a file created after the check.
        else:
            os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


@contextmanager
def transaction(changes):
    applied = []
    try:
        for path, (old, new) in changes.items():
            replace(path, old, new)
            applied.append(path)
        yield
    except BaseException:
        for path in reversed(applied):
            old, new = changes[path]
            if read(path) != new:
                continue
            if old is None:
                path.unlink()
            else:
                replace(path, new, old)
        raise


def prerequisites():
    dirs = [os.environ.get(k) for k in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
    edge = any(Path(d, "Microsoft/Edge/Application/msedge.exe").is_file() for d in dirs if d)
    if not edge:
        raise Problem("Instale o Microsoft Edge no Windows antes de continuar.")
    if not all(shutil.which(cmd) for cmd in ("ffmpeg", "ffprobe")):
        print("Aviso: para edição de vídeo, instale FFmpeg e FFprobe. Exemplo: winget install -e --id Gyan.FFmpeg")


def main():
    p = argparse.ArgumentParser(prog="google-flow-mcp", allow_abbrev=False)
    p.add_argument("action", choices=["install", "doctor"])
    p.add_argument("--agent", choices=["codex", "claude", "both"], default="codex")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--fonts", action="store_true")
    args = p.parse_args()
    agents = ["codex", "claude"] if args.agent == "both" else [args.agent]
    doctor = args.action == "doctor"
    if doctor and (args.fonts or args.dry_run):
        p.error("doctor aceita apenas --agent")
    print(f"Google Flow MCP {VERSION} • Windows • {', '.join(agents)}", flush=True)
    prerequisites()
    changes = plan_files(agents)
    config, interpreter = codex_plan() if "codex" in agents else (None, str(PYTHON))
    if config:
        changes[CONFIG] = config
    if args.dry_run:
        print(f"Simulação: {len(changes)} arquivo(s) a gravar. Servidor em {SERVER}.")
        if "claude" in agents:
            print("O registro do Claude Code será verificado durante a instalação.")
        return
    register = claude_plan() if "claude" in agents else None
    if doctor and (config or register or not SERVER.exists()
                   or any(not f.is_file() for f in payload(agents))):
        raise Problem("Instalação incompleta. Rode install com o mesmo --agent.")
    if doctor:
        if changes:
            print("Há uma versão diferente da distribuída neste pacote.")
        verify(interpreter, SERVER)
        print("Arquivos e registro local conferidos. Login e créditos não foram consultados.")
        return
    if Path(interpreter) == PYTHON or register:
        prepare_python()
    with transaction(changes):
        verify(interpreter, SERVER)
        if register:
            result = run([register, "mcp", "add", "--scope", "user", "google-flow", "--",
                          str(PYTHON), "-B", str(SERVER)])
            if result.returncode:
                raise Problem("O Claude Code não aceitou o registro. Confira 'claude mcp get google-flow'.")
    if args.fonts:
        subprocess.run([interpreter, "-B", str(SERVER.parent / "fonts.py")], check=True)
    print("Instalação concluída." if changes or register else "Instalação já atualizada.")
    print("Abra uma nova sessão no agente. Peça 'use google-flow e faça login no Flow'.")
    print("Entre pessoalmente no Edge que abrir. Para o Muse, peça o login no Muse.")


if __name__ == "__main__":
    if not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    try:
        main()
    except Problem as exc:
        sys.exit(f"Google Flow MCP: {exc}")
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(f"Instalação interrompida ({type(exc).__name__}). Confira o PATH, a rede e as permissões.")
