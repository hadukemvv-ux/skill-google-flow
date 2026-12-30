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


sys.path.insert(0, str(ROOT / "installer"))
from clients import Client, Problem, catalog, choose, merge, snippet  # noqa: E402


def clients():
    return catalog(HOME, CODEX, CLAUDE, BASE)


def read(path):
    return path.read_bytes() if path.exists() else None


def digest(data):
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def skill(agent):
    text = (ROOT / "skills/google-flow/SKILL.md").read_text("utf-8")
    for doc in ["APRENDIZADOS.md", "FINDINGS.md"]:
        text = text.replace("../../" + doc, "references/" + doc)
    text = text.replace("../../docs/FERRAMENTAS.md", "references/FERRAMENTAS.md")
    if agent == "codex":
        text = re.sub(r"description:.*?\n---", """description: >
  Instala e atualiza o Google Flow MCP. Opera o MCP google-flow no Edge dedicado para Google Flow, AI Studio Playground, Gemini, Google Vids, Muse, Pomelli, Stitch, NotebookLM e Flow Music. Use para
  gerar peças nessas plataformas quando selecionadas, controlar cotas, filas, custos,
  recuperar vídeos e dar continuidade à produção de propostas nesse fluxo.
---""", text, count=1, flags=re.S)
        text = re.sub(r"13\. \*\*Revisão do usuário.*?    Aplique com", """13. **Revisão do usuário** — abra a URL local devolvida por `review_open` no navegador e leia os comentários com `review_result`.
    Aplique com""", text, count=1, flags=re.S)
        text = re.sub(r"14\. \*\*Entregue os arquivos.*?## Opções por serviço", """14. **Entrega no Codex** — use os arquivos retornados em `anexar.arquivos`. Apresente prévias e
    caminhos locais conforme o cliente. Para uma tarefa adiada, guarde o identificador e faça a
    coleta depois. Na divisão com o Claude, repasse a ordem dos arquivos e os tempos de corte.
    Mantenha a produção do cliente privada.

## Opções por serviço""", text, count=1, flags=re.S)
    elif agent != "claude":
        text = re.sub(r"13\. \*\*Revisão do usuário.*?## Opções por serviço", """13. Para revisão, abra a URL local devolvida por `review_open` e leia os comentários com `review_result`.
14. Mostre os arquivos de `anexar.arquivos` com os recursos do cliente ou forneça os caminhos locais.
    Se o vídeo estiver pendente, guarde o identificador e faça a coleta antes da entrega.

## Opções por serviço""", text, count=1, flags=re.S)
    return text.encode("utf-8")


def document(name, data):
    """Links that work next to the installed skill. Other files are copied as they are."""
    if name in ("APRENDIZADOS.md", "FINDINGS.md"):
        return data.replace(b"](skills/google-flow/SKILL.md)", b"](../SKILL.md)")
    if name == "FERRAMENTAS.md":
        return data.replace(b"../skills/google-flow/references/", b"")
    return data


def published(path, data):
    """An untouched copy of a version already released. Older installs left some of them out of the receipt."""
    known = json.loads((ROOT / "installer/publicados.json").read_text("utf-8"))
    return digest(data) in known.get(path.name, ())


def payload(agents, registry=None):
    registry = registry or clients()
    files = {}
    for src in (ROOT / "mcp_server").iterdir():
        if src.suffix == ".py" or src.name in ("requirements.txt", "README.md", "review.html"):
            files[SERVER.parent / src.name] = src.read_bytes()
    for agent in agents:
        skills = registry[agent].skills
        if skills is None:
            continue
        dest = skills / "google-flow"
        files[dest / "SKILL.md"] = skill(agent)
        for name in ("ESTUDIOS.md", "LABS-CLI.md", "LIMITES.md", "VIDS.md", "CENTRAL.md", "EXEMPLOS.md", "ERROS.md", "MUSE.md", "PRODUTO.md", "PLANO.md", "ESCOLHA.md", "ORGANIZACAO.md", "YOUTUBE.md", "MANUTENCAO.md", "PRODUCAO.md"):
            files[dest / "references" / name] = (ROOT / "skills/google-flow/references" / name).read_bytes()
        for name in ["APRENDIZADOS.md", "FINDINGS.md"]:
            files[dest / "references" / name] = document(name, (ROOT / name).read_bytes())
        files[dest / "references" / "FERRAMENTAS.md"] = document("FERRAMENTAS.md", (ROOT / "docs/FERRAMENTAS.md").read_bytes())
    return files


def absorbed(old, new, known):
    """The only local change is a whole section that the new version already brings, word for word."""
    old, new = (x.replace(b"\r\n", b"\n").decode("utf-8", "replace") for x in (old, new))
    for section in re.findall(r"(?ms)^## .*?(?=^## |\Z)", old):
        if section.strip() in new:
            rest = old.replace(section, "", 1)
            if known in (digest(rest.encode()), digest((rest.rstrip("\n") + "\n").encode())):
                return True
    return False


def plan_files(agents, registry=None):
    previous = read(RECEIPT)
    receipt = json.loads(previous or b"{}")
    hashes = dict(receipt.get("files", {}))
    changes = {}
    for path, new in payload(agents, registry).items():
        old = read(path)
        if old is not None and digest(old) == digest(new):
            hashes[str(path)] = digest(new)  # keep it on record, or the next update takes it for a local edit
            continue
        if (path == CLAUDE / "skills/google-flow/SKILL.md" and old is not None
                and digest(old) == digest((ROOT / "skills/google-flow/SKILL.md").read_bytes())):
            continue  # Preserve a manually maintained Claude skill.
        known = hashes.get(str(path))
        if old is not None and known != digest(old) and not absorbed(old, new, known) and not published(path, old):
            raise Problem(f"Arquivo diferente preservado: {path}. Confira a alteração local antes de instalar.")
        changes[path] = (old, new)
        hashes[str(path)] = digest(new)
    if changes or hashes != receipt.get("files", {}):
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
                or not isinstance(entry.get("command"), str) or not entry["command"]
                or not isinstance(entry.get("tool_timeout_sec", 0), (int, float))
                or entry.get("tool_timeout_sec", 0) < 900):
            raise Problem("Registro google-flow diferente, desativado ou sem tool_timeout_sec = 900. "
                          "Preservei sua configuração do Codex. Confira a seção antes de continuar.")
        exe = entry["command"]
        if Path(exe) not in (PYTHON, Path(sys.executable)) and exe not in ("python", "python.exe", "python3"):
            raise Problem("O Codex usa outro interpretador. Mantive o comando existente.")
        return None, exe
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
        print("Instalando MCP, Playwright, Pillow e Qt no ambiente isolado...", flush=True)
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


def json_plan(client):
    path = client.config
    try:
        old = read(path)
        result = merge(old, client.style, PYTHON, SERVER)
    except (ValueError, UnicodeError, RecursionError):
        raise Problem(f"JSON/JSONC inválido ou ambíguo em {path}. Arquivo preservado.") from None
    except Problem as exc:
        raise Problem(f"{path}: {exc}") from None
    return (old, result) if result is not None else None


def parse_args(registry):
    p = argparse.ArgumentParser(prog="google-flow-mcp", allow_abbrev=False)
    p.add_argument("action", choices=["install", "doctor", "detect", "config", "serve", "panel"])
    p.add_argument("--agent", choices=["auto", "both", *registry], action="append")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--fonts", action="store_true")
    p.add_argument("--shortcut",choices=("ask","no"))
    p.add_argument("--aprovar", choices=("chat", "janela"))
    p.add_argument("--config", type=Path)
    p.add_argument("--format", choices=["mcpServers", "servers", "opencode", "copilot"])
    args = p.parse_args()
    if args.action != "install" and (args.fonts or args.dry_run or args.shortcut or args.aprovar):
        p.error("--fonts, --shortcut, --aprovar e --dry-run só se aplicam à instalação")
    if args.action not in ("install", "doctor") and (args.agent or args.config):
        p.error("--agent e --config são opções de install e doctor")
    if args.format and not (args.config or args.action == "config"):
        p.error("--format requer config ou --config")
    if args.config:
        if args.agent or args.config.suffix.lower() not in (".json", ".jsonc"):
            p.error("use --config com um arquivo .json ou .jsonc, sem --agent")
        path = args.config.expanduser().resolve()
        if path == BASE or BASE in path.parents:
            p.error("escolha o arquivo do cliente, fora da pasta interna do servidor")
        registry["generic"] = Client(path, BASE / "skills", args.format or "mcpServers")
        args.agent = ["generic"]
    return args


def show_config(style):
    print(json.dumps(snippet(style or "mcpServers", PYTHON, SERVER), ensure_ascii=False, indent=2))


def main():
    registry = clients()
    args = parse_args(registry)
    if args.action == "config":
        show_config(args.format)
        return
    if args.action == "panel":
        app=SERVER.parent/"control_center.py"
        if not app.is_file():
            raise Problem("Execute install antes de abrir a central.")
        exe=PYTHON if PYTHON.is_file() else Path(sys.executable)
        window=exe.with_name("pythonw.exe")
        subprocess.Popen([str(window if window.is_file() else exe), "-B",str(app)],
                         stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                         creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        print("Central iniciada.")
        return
    if args.action == "serve":
        if not PYTHON.is_file() or not SERVER.is_file():
            raise Problem("Instale antes com npx @hadukem/google-flow-mcp install --agent generic")
        # stdout is reserved exclusively for protocol messages.
        sys.exit(subprocess.call([str(PYTHON), "-B", str(SERVER)]))
    agents = choose(registry, args.agent)
    if args.action == "detect":
        for name in agents:
            client = registry[name]
            print(f"{name}: {client.config or ('claude mcp' if name == 'claude' else 'configuração manual')}")
        return

    auto = not args.agent or args.agent == ["auto"]
    doctor = args.action == "doctor"
    print(f"Google Flow MCP {VERSION} • Windows • {', '.join(agents)}", flush=True)
    if not args.dry_run:
        prerequisites()
    registrations = {}
    active, skipped, interpreters = [], [], set()
    register = None
    # A modified shared server blocks the whole operation. Client conflicts are local.
    plan_files([], registry)
    for name in agents:
        client = registry[name]
        config, exe, cli = None, str(PYTHON), None
        try:
            plan_files([name], registry)
            if name == "codex":
                config, exe = codex_plan()
            elif name == "claude":
                if not args.dry_run:
                    cli = claude_plan()
            elif client.config:
                config = json_plan(client)
            if config:
                if client.config in registrations:
                    raise Problem("Dois destinos usam o mesmo arquivo. Selecione um agente.")
                registrations[client.config] = config
            if doctor and (config or cli):
                raise Problem("Registro ausente. Execute install para configurar.")
        except (Problem, OSError, subprocess.TimeoutExpired) as exc:
            if not auto or isinstance(exc, OSError) and not isinstance(exc, PermissionError):
                raise
            skipped.append(name)
            detail = str(exc) if isinstance(exc, Problem) else "não consegui consultar este cliente"
            print(f"Ignorado ({name}): {detail}", file=sys.stderr)
            continue
        if cli:
            register = cli
        active.append(name)
        interpreters.add(exe)
        label = client.config or ("CLI do Claude Code" if name == "claude" else "registro manual")
        print(f"  {name}: {label}")
    if not active:
        raise Problem("Nenhum cliente pôde ser configurado. Use --agent generic para obter o JSON.")
    changes = plan_files(active, registry)
    if set(changes).intersection(registrations):
        raise Problem("O destino da configuração conflita com os arquivos do instalador.")
    changes.update(registrations)
    if args.dry_run:
        print(f"Simulação: {len(changes)} arquivo(s) a gravar. Servidor em {SERVER}.")
        if "claude" in active:
            print("O registro do Claude Code será verificado durante a instalação.")
        return
    if doctor:
        if changes or skipped:
            raise Problem("Há arquivos pendentes ou registros incompatíveis. Confira os destinos acima.")
        for exe in sorted(interpreters):
            verify(exe, SERVER)
        print("Arquivos e registro local conferidos. Login e créditos não foram consultados.")
        return

    if str(PYTHON) in interpreters:
        prepare_python()
    with transaction(changes):
        for exe in sorted(interpreters):
            verify(exe, SERVER)
        if register:
            result = run([register, "mcp", "add", "--scope", "user", "google-flow", "--",
                          str(PYTHON), "-B", str(SERVER)])
            if result.returncode:
                raise Problem("O Claude Code não aceitou o registro. Confira 'claude mcp get google-flow'.")
    # The question opens a window and waits. Nobody may be at the computer when an agent runs this from the phone.
    if args.shortcut == "ask" or (args.shortcut is None and sys.stdin is not None and sys.stdin.isatty()):
        try:
            subprocess.run([sorted(interpreters)[0], "-B", str(SERVER.parent / "control_ui.py"),
                            "--shortcut", args.shortcut or "ask"], check=True)
        except (OSError, subprocess.SubprocessError):
            print("Atalho indisponível. A instalação foi preservada. Confira o PySide6 e tente install --shortcut ask.", file=sys.stderr)
    if args.aprovar:
        subprocess.run([sorted(interpreters)[0], "-B", str(SERVER.parent / "celular.py"), "--aprovar", args.aprovar],
                       check=True, stdout=subprocess.DEVNULL)
        print("Aprovação pelo chat ligada." if args.aprovar == "chat" else "Aprovação pela janela no computador.")
    if args.fonts:
        subprocess.run([sorted(interpreters)[0], "-B", str(SERVER.parent / "fonts.py")], check=True)
    if skipped:
        print("Instalação parcial. Confira os clientes ignorados: " + ", ".join(skipped))
    else:
        print("Instalação concluída." if changes or register else "Instalação já atualizada.")
    if "generic" in active and not args.config:
        print("Adicione este servidor ao seu cliente MCP local (stdio).")
        show_config(args.format)
    print("Sem atalho, use panel ou peça à LLM 'Abra a central do Google Flow'.")
    print("Gostou? Dê uma estrela em https://github.com/hadukemvv-ux/skill-google-flow")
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
