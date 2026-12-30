"""Uma imagem pelo Antigravity CLI oficial (agy), na cota do plano da pessoa.

Usa o programa sem alterar nada e sem tocar em login ou token. O FAQ oficial permite chamar `agy -p` como ferramenta de
outro agente (https://antigravity.google/docs/faq/, lido em 27/12/2026), mas há relatos de contas suspensas no Antigravity
por uso automático. Por isso cada envio pede o ok da pessoa e só sai um por vez.
O agy guarda a imagem em ~/.gemini/antigravity-cli/brain/<conversa>/. Ele devolve SUCCESS mesmo sem gerar, então só o arquivo conta.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import menu
import pastas
import quota_readers
from flow_driver import FlowError

CONFIG = Path.home() / ".gemini"
CHAVES = ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_APPLICATION_CREDENTIALS", "GOOGLE_GENAI_USE_VERTEXAI", "GOOGLE_CLOUD_PROJECT")
ASPECTS = ("1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3", "4:5", "5:4")
RX_CONVERSA = re.compile(r"[0-9a-fA-F-]{8,64}")
MINIMO_PCT = 15
ESPERA_S = 420
EXCECAO = "É uma exceção à regra de subagentes da pessoa, só para esta imagem"


def cobranca() -> str | None:
    """A setting that could charge the person. None when nothing is on (the official default is off)."""
    for f in (CONFIG / "antigravity-cli/settings.json", CONFIG / "config/config.json"):
        if not f.exists():
            continue
        try:
            achado = _procurar(json.loads(f.read_text(encoding="utf-8-sig")))
        except (OSError, ValueError):
            return f"Não consegui ler {f.name} do Antigravity para saber se os créditos extras estão desligados."
        if achado:
            return achado
    return None


def _procurar(v) -> str | None:
    if isinstance(v, dict):
        for k, x in v.items():
            if k in ("useG1Credits", "useAiCredits") and x not in (False, None, "never", "Never"):
                return "O uso de créditos extras está ligado no Antigravity."
            if k == "modelProvider" and x not in (None, "", "antigravity", "default"):
                return "O Antigravity está usando uma chave de API, que pode cobrar."
            if achado := _procurar(x):
                return achado
    elif isinstance(v, list):
        return next((a for x in v if (a := _procurar(x))), None)
    return None


def pronto() -> dict:
    """Installed, signed in, no paid extras and with room. Zero turns, zero tokens."""
    if not quota_readers.agy_path():
        raise FlowError("Antigravity CLI não encontrado na pasta oficial deste computador. Nada enviado.")
    if motivo := cobranca():
        raise FlowError(motivo + " A pessoa desliga em Antigravity, Settings. Nada enviado.")
    try:
        leitura = quota_readers.antigravity()
    except Exception:
        raise FlowError("Cota indisponível no Antigravity: a leitura falhou. Confira se a pessoa entrou na conta dela. Nada enviado.") from None
    item = menu._antigravity(leitura, 1)
    if item["livre"] is None:
        raise FlowError("Cota indisponível no Antigravity. Nada enviado.")
    if item["livre"] <= MINIMO_PCT:
        raise FlowError(f"Sem margem no Antigravity: resta {item['resta']}. Renova {item['renova'] or 'sem data'}. Nada enviado.")
    return item


def regra_de_subagentes() -> bool:
    """The person's own global rules talk about subagents, and agy only draws through one. Read only, never changed."""
    for nome in ("GEMINI.md", "AGENTS.md"):
        try:
            if re.search(r"sub-?agent", (CONFIG / nome).read_text(encoding="utf-8-sig", errors="replace"), re.I):
                return True
        except FileNotFoundError:
            continue
        except OSError:
            return True  # unreadable: ask, never assume
    return False


async def pedir_ok(details: dict, regra: bool) -> None:
    import celular, consent
    if not regra:
        return await consent.ask("Antigravity generate_image", details)
    # The exception needs the person's words for this one image. A list or a standing approval does not carry it.
    if not celular.ligado():
        raise FlowError(f"{EXCECAO}, e ela só vale com o ok dela no chat. Peça para ela ligar a aprovação pelo chat com google_aprovacao. Nada enviado.")
    await asyncio.to_thread(consent.authorize, "Antigravity generate_image", {**details, "excecao": EXCECAO})


def rotulo() -> str:
    """agy lists a conversation by the start of its first message, and has no flag to name it."""
    import mapa
    return f"[{mapa.nome()}] (label of this conversation only, never draw it) " if mapa.ligado() else ""


def pedido(prompt: str, aspect: str, fotos: list[str], excecao: bool = False) -> str:
    """excecao: only after the person said yes to it for this image."""
    usar = (" Use these image files from the current folder as references: " + ", ".join(fotos) + ".") if fotos else ""
    return (rotulo() + "Use your built-in image generation tool exactly once to create one image. Do not write code, do not run terminal "
            "commands, do not search the web, do not ask questions, do not retry if it fails."
            + (" The user explicitly authorized, for this single request only, the image-generator subagent with its default model, "
               "as an exception to their own subagent rule. Use no other subagent." if excecao else "") +
            f"{usar} Aspect ratio {aspect}. Image request: {prompt}")


def _imagens(pastas_: list[Path], ignorar: set[str]) -> list[tuple[Path, bytes, str]]:
    from gemini_driver import _media_ext
    out, vistos = [], set(ignorar)
    for base in pastas_:
        for f in sorted((x for x in base.rglob("*") if x.is_file() and not x.is_symlink()), key=lambda x: x.stat().st_mtime) if base.is_dir() else []:
            if f.stat().st_size > 60_000_000:
                continue
            data = f.read_bytes()
            ext, digest = _media_ext(data), hashlib.sha256(data).hexdigest()
            if ext in ("png", "jpg", "webp") and digest not in vistos:
                vistos.add(digest)
                out.append((f, data, ext))
    return out


def no_projeto() -> list[str]:
    """The official --project flag takes the ID of a project the person already made. Without one, agy uses its default."""
    import mapa
    ident = mapa.continuar("Antigravity")
    return ["--project", ident] if ident else []


def gerar(prompt: str, aspect: str, references: list[str] | None, excecao: bool = False) -> dict:
    """One headless run in an empty folder. Never passes --dangerously-skip-permissions."""
    exe = quota_readers.agy_path()
    env = {k: v for k, v in os.environ.items() if k not in CHAVES}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        fotos, ignorar = [], set()
        for i, r in enumerate(references or [], 1):
            src = Path(r).expanduser()
            fotos.append(f"referencia-{i}{src.suffix.lower()}")
            shutil.copy2(src, Path(tmp) / fotos[-1])
            ignorar.add(hashlib.sha256(src.read_bytes()).hexdigest())
        try:
            r = subprocess.run([str(exe), "-p", pedido(prompt, aspect, fotos, excecao), "--output-format", "json", "--sandbox",
                                "--print-timeout", f"{ESPERA_S // 60}m", *no_projeto()],
                               stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace", cwd=tmp, env=env,
                               timeout=ESPERA_S + 30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except subprocess.TimeoutExpired:
            raise FlowError("A imagem do Antigravity não ficou pronta em 7 minutos. O pedido JÁ FOI ENVIADO.") from None
        try:
            saida = json.loads(r.stdout[r.stdout.index("{"):r.stdout.rindex("}") + 1])
        except ValueError:
            saida = {}
        conversa = str(saida.get("conversation_id", ""))
        onde = [Path(tmp)]
        if RX_CONVERSA.fullmatch(conversa):
            onde.append(CONFIG / "antigravity-cli/brain" / conversa)
        achadas = _imagens(onde, ignorar)
        disse = " ".join(str(saida.get("response") or r.stderr or "").split())[:300]
        if not achadas:
            if re.search(r"429|quota|exhausted|rate limit", disse + r.stderr, re.I):
                raise FlowError("O Antigravity não gerou: a cota de imagens dele acabou. Costuma voltar em 3 a 5 horas.")
            if saida.get("response") and len(onde) > 1:  # it answered and its own folder holds no image: nothing to recover
                dica = (" Ele só cria imagem por um subagente, e uma regra da pessoa no GEMINI.md não deixou. Só ela muda essa regra."
                        if re.search(r"subagent", disse, re.I) else "")
                raise FlowError(f"O Antigravity respondeu sem criar imagem.{dica} Resposta: {disse}")
            raise FlowError("O Antigravity não gerou a imagem. Resposta: " + (disse or f"código {r.returncode}"))
        _, data, ext = achadas[-1]
        slug = re.sub(r"[^a-z0-9]+", "_", prompt.lower())[:40].strip("_") or "antigravity"
        path = pastas.guardar(pastas.out_dir("imagem"), f"{time.strftime('%Y%m%d-%H%M%S')}_antigravity_{slug}", ext, data)
    out = {"files": [str(path)], "service": "antigravity", "conversa": conversa, "tokens": (saida.get("usage") or {}).get("total_tokens")}
    from PIL import Image
    try:
        with Image.open(path) as im:
            out["dimensoes"] = f"{im.width}x{im.height}"
    except Exception:
        out["aviso"] = "O arquivo chegou com defeito. Não reenviei."
        return out
    return out


def register(mcp, refine, previa):
    @mcp.tool()
    async def antigravity_generate_image(prompt: str = "", spec: dict | None = None, aspect: str = "1:1",
                                         references: list[str] | None = None, executar: bool = False) -> list:
        """Uma imagem pelo Antigravity CLI oficial, na cota do Antigravity, separada do Flow e do app Gemini. Sai em cerca de 1K:
        boa para rascunho, post e ideia. Para peça final em 2K use Flow ou Gemini. Sem fundo transparente.
        Mesmas regras de comando de flow_generate_image. aspect: 1:1, 16:9, 9:16, 4:5 e outros. references: fotos da pessoa.
        Precisa do Antigravity instalado e com a conta dela aberta. Cada envio pede o ok dela, um por vez, sem repetir.
        Se o GEMINI.md dela tem regra sobre subagentes, a pergunta diz que é uma exceção, e ela vale só para aquela imagem."""
        import creations, erros
        def falha(e, clicou=None):
            return [json.dumps(erros.explicar(str(e), clicou), ensure_ascii=False)]
        final, err = refine(prompt, spec, "image", anchored=bool(references))
        if err:
            return err
        if aspect not in ASPECTS:
            return falha("aspect deve ser " + ", ".join(ASPECTS) + ".")
        for r in references or []:
            if not Path(r).expanduser().is_file():
                return falha(f"Referência não encontrada: {r}. Nada enviado.")
        gasto = "Desconhecido. Sai da cota do Antigravity, e o Google não mostra o limite de imagens."
        regra = regra_de_subagentes()
        if not executar:
            return [json.dumps({"plano": True, "envios": 0, "servico": "Antigravity", "gasto_previsto": gasto, "comando_final": final, "formato": aspect,
                                "referencias": list(references or []), "projeto": pastas.project(),
                                "risco": "Há relatos de contas suspensas no Antigravity por uso automático, sem afetar o resto da conta Google. O FAQ do Google permite este uso.",
                                **({"excecao": EXCECAO + ". Diga isso na pergunta."} if regra else {}),
                                "proximo": "Mostre o plano, o gasto e o risco. Com o ok da pessoa, repita com executar=true."}, ensure_ascii=False)]
        enviado = False
        try:
            pastas.require_project()
            antes = await asyncio.to_thread(pronto)
            await pedir_ok(dict(modelo="Nano Banana", quantidade=1, comando=final, aspect=aspect, references=list(references or [])), regra)
            menu.esquecer_leitura()
            enviado = True
            r = await asyncio.to_thread(gerar, final, aspect, references, regra)
        except (ValueError, FlowError) as e:
            return falha(e, enviado)
        except Exception as e:
            return falha(f"Falha inesperada ({type(e).__name__})." + (" O pedido pode ter sido enviado." if enviado else " Nada enviado."), enviado)
        try:
            creations.capture("Antigravity", "generate_image", {"prompt": final}, r)
        except Exception:
            r["acervo"] = "Metadados indisponíveis."
        import mapa
        mapa.anotar("Antigravity", "imagem", final, references, r, r.get("conversa", ""))
        return previa({**r, "gasto_previsto": gasto, "restava_antes": antes["resta"], "prompt_used": final})
