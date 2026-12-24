"""Estilos de marca guardados neste computador. Valem no Flow e no Gemini. Sem rede e sem cota."""
from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path

import pastas

HEX = re.compile(r"#[0-9a-fA-F]{6}\b")
EXTS = {".png", ".jpg", ".jpeg", ".webp"}
MAX_REFS = 3


def _home() -> Path:
    return Path(os.environ.get("GOOGLE_FLOW_MCP_HOME", Path.home() / ".google-flow-mcp"))


def _file() -> Path:
    return _home() / "estilos.json"


def carregar() -> dict:
    try:
        data = json.loads(_file().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        raise ValueError("O arquivo de estilos não pôde ser lido. Nada foi alterado.") from None
    if not isinstance(data, dict):
        raise ValueError("O arquivo de estilos não pôde ser lido. Nada foi alterado.")
    return data


def _gravar(data: dict) -> None:
    path = _file()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


def chave(nome: str) -> str:
    key = pastas.slug((nome or "").lstrip("@"))
    if not key:
        raise ValueError("Informe o nome do estilo.")
    return key


def salvar(nome: str, cores=None, fontes=None, regras: str = "", referencias=None) -> dict:
    key = chave(nome)
    cores, fontes = list(cores or []), [f.strip() for f in fontes or [] if f.strip()]
    for cor in cores:
        if len(HEX.findall(cor)) != 1:
            raise ValueError(f"Cor inválida: {cor}. Use o código exato, como 'verde #00D395'.")
    refs = [Path(r).expanduser() for r in referencias or []]
    if len(refs) > MAX_REFS:
        raise ValueError(f"Use até {MAX_REFS} imagens de referência por estilo.")
    for r in refs:
        if not r.is_file() or r.suffix.lower() not in EXTS:
            raise ValueError(f"Referência não encontrada ou não é imagem: {r}")
    if not (cores or fontes or regras.strip() or refs):
        raise ValueError("Informe ao menos cores, fontes, regras ou referências.")
    data = carregar()
    pasta = _home() / "estilos" / key
    pasta.mkdir(parents=True, exist_ok=True)
    copias = []
    for r in refs:  # own copy: the style survives a moved or deleted original
        destino, n = pasta / r.name, 1
        while destino.exists() and destino.resolve() != r.resolve() and destino.read_bytes() != r.read_bytes():
            n += 1
            destino = pasta / f"{r.stem}-{n}{r.suffix}"
        if destino.resolve() != r.resolve():
            shutil.copy2(r, destino)
        copias.append(str(destino))
    data[key] = {"cores": cores, "fontes": fontes, "regras": " ".join(regras.split()), "referencias": copias}
    _gravar(data)
    return {"estilo": key, **data[key]}


def aplicar(prompt: str, nome: str, references: list[str] | None = None) -> tuple[str, list[str]]:
    """Return the prompt with the style written out and the references with the style images last."""
    refs = list(references or [])
    if not nome:
        return prompt, refs
    data, key = carregar(), chave(nome)
    if key not in data:
        raise ValueError(f"Estilo '{key}' não existe. Salvos: {', '.join(sorted(data)) or 'nenhum'}.")
    e = data[key]
    extra = [r for r in e["referencias"] if Path(r).is_file()]
    if len(extra) != len(e["referencias"]):
        raise ValueError(f"Uma imagem do estilo '{key}' sumiu. Salve o estilo de novo.")
    partes = []
    if e["cores"]:
        partes.append("Exact brand colours: " + ", ".join(e["cores"]) + ".")
    if e["fontes"] and not re.search(r"\bno text\b|sem texto", prompt, re.I):  # naming a font invites lettering
        partes.append("Typography for any text: " + ", ".join(e["fontes"]) + ".")
    if e["regras"]:
        partes.append("Brand rules: " + e["regras"].rstrip(".") + ".")
    if extra:
        partes.append(f"The last {len(extra)} attached image(s) show ONLY the visual style: copy palette, light and "
                      "finish, never their objects or text. Colours of a real product in a photo stay as photographed.")
    return prompt.rstrip() + " " + " ".join(partes), refs + extra


def register(mcp):
    @mcp.tool()
    def google_estilos(acao: str = "listar", nome: str = "", cores: list[str] | None = None,
                       fontes: list[str] | None = None, regras: str = "",
                       referencias: list[str] | None = None) -> dict:
        """Estilos de marca locais, usados em flow_generate_image e gemini_generate_image com estilo="nome".
        acao: listar, ver ou salvar. cores com código exato ("verde #00D395"), fontes, regras em uma frase e até
        3 imagens de referência, copiadas para a pasta do MCP. Salvar de novo substitui o estilo. Sem rede e sem cota.
        Só salve valores que a pessoa deu ou aprovou. Não cria o estilo dentro do site do Gemini."""
        try:
            if acao == "listar":
                return {"estilos": sorted(carregar())}
            if acao == "ver":
                data, key = carregar(), chave(nome)
                return {"estilo": key, **data[key]} if key in data else {"error": f"Estilo '{key}' não existe."}
            if acao == "salvar":
                return salvar(nome, cores, fontes, regras, referencias)
            return {"error": "acao deve ser listar, ver ou salvar."}
        except (ValueError, OSError) as e:
            return {"error": str(e)}
