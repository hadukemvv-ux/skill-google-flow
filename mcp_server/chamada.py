"""De quem é cada pedido, quando duas conversas usam o mesmo servidor.

O programa pode abrir um servidor só para todas as conversas. O projeto escolhido em pasta_projeto fica guardado nele, então a segunda conversa
trocava a pasta da primeira. Por isso cada ferramenta que grava ou gera aceita `projeto` e `peca`, e o projeto fica preso do começo ao fim da chamada.
"""
from __future__ import annotations

import functools
import inspect
import json
from contextlib import contextmanager

import erros
import mapa
import pastas

GRAVAM = {
    "flow_generate_image", "flow_generate_images", "flow_edit_image", "flow_zoom_out", "flow_ingredients_video", "flow_edit_video", "flow_fix_segment",
    "flow_extend_video", "flow_animate_image", "flow_frames_video", "flow_apply_video_notes", "flow_ampliar_video", "gemini_generate_video",
    "gemini_continuar", "gemini_generate_image", "muse_generate_video", "muse_generate_image", "gemini_tts", "video_compose", "video_frame",
    "guardar_audio", "vids_gerar_video", "vids_gerar_narracao", "vids_gerar_musica", "vids_gerar_imagem", "vids_exportar",
    "antigravity_generate_image", "legendas_da_voz", "flow_music_criar", "flow_music_baixar", "studio_prompt"}
USAM_O_MAPA = {"gemini_generate_video", "gemini_generate_image", "gemini_continuar", "vids_gerar_video", "vids_gerar_narracao", "vids_gerar_musica",
               "vids_gerar_imagem"}  # with organization on, the piece decides the conversation or the document
LEEM = {"gemini_recuperar", "flow_download_video"}  # accept the project, but a file already made knows its own


def _duvida(ferramenta: str, projeto: str, peca: str) -> str:
    if ferramenta not in GRAVAM:
        return ""
    if not projeto and len(nomes := pastas.escolhidos()) > 1:
        return ("Mais de um projeto em uso neste servidor: " + ", ".join(nomes) + ". Outra conversa pode ter trocado a pasta. "
                "Repita o pedido com projeto=\"...\" e a peça desta conversa. Nada enviado.")
    if not peca and ferramenta in USAM_O_MAPA and mapa.ligado() and len(pecas := mapa.pecas_escolhidas()) > 1:
        return ("Mais de uma peça em uso neste projeto: " + ", ".join(pecas) + ". Repita o pedido com peca=\"...\" desta conversa. Nada enviado.")
    return ""


@contextmanager
def _preso(projeto: str, peca: str):
    """The project of this call, whatever another conversation chooses meanwhile."""
    if projeto and not pastas.slug(projeto):
        raise ValueError("Nome de projeto vazio.")
    nome = pastas.slug(projeto) if projeto else pastas.project()
    with pastas.downloading(nome if nome != pastas.NO_PROJECT else None):
        if projeto:
            try:
                mapa.nomear_projeto(projeto)
            except Exception:
                pass  # the map is a helper
        with mapa.nesta_peca(peca):
            yield


def _recusa(f, msg: str):
    r = erros.explicar(msg, False)
    return [json.dumps(r, ensure_ascii=False)] if str(inspect.signature(f, eval_str=True).return_annotation).find("list") >= 0 else r


def preparar(f):
    """The function as it is registered: same name and text, plus `projeto` and `peca` where they matter."""
    nome = f.__name__
    if nome == "pasta_projeto":
        return f
    aceita = nome in GRAVAM or nome in LEEM

    def antes(k):
        """(projeto, peca, refusal)"""
        if not aceita:
            return "", "", None
        projeto, peca = " ".join((k.pop("projeto", "") or "").split()), " ".join((k.pop("peca", "") or "").split())
        msg = _duvida(nome, projeto, peca)
        if projeto and not pastas.slug(projeto) or peca and not pastas.slug(peca):
            msg = "Nome de projeto ou de peça vazio. Nada enviado."
        return projeto, peca, _recusa(f, msg) if msg else None

    if inspect.iscoroutinefunction(f):
        @functools.wraps(f)
        async def w(*a, **k):
            projeto, peca, recusa = antes(k)
            if recusa is not None:
                return recusa
            with _preso(projeto, peca):
                return await f(*a, **k)
    else:
        @functools.wraps(f)
        def w(*a, **k):
            projeto, peca, recusa = antes(k)
            if recusa is not None:
                return recusa
            with _preso(projeto, peca):
                return f(*a, **k)
    s = inspect.signature(f, eval_str=True)
    extra = [inspect.Parameter(p, inspect.Parameter.KEYWORD_ONLY, default="", annotation=str) for p in ("projeto", "peca")] if aceita else []
    w.__signature__ = s.replace(parameters=[*s.parameters.values(), *extra])
    w.__annotations__ = {p.name: p.annotation for p in w.__signature__.parameters.values() if p.annotation is not p.empty}
    if s.return_annotation is not s.empty:
        w.__annotations__["return"] = s.return_annotation
    del w.__wrapped__  # the signature above is the real one
    return w


def instalar(mcp) -> None:
    """Every tool registered from here on goes through preparar. The module keeps the plain function."""
    original = mcp.tool

    def tool(*a, **k):
        registrar = original(*a, **k)

        def marcar(f):
            registrar(preparar(f))
            return f
        return marcar
    mcp.tool = tool
