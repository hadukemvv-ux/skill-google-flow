"""Local checks for the Muse request text and the file delivery fields (no browser, no quota).

    python tests/test_muse.py
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mcp_server"))
from muse_driver import ugc_prompt  # noqa: E402
import server  # noqa: E402

SPEC = {"produto": "organizador giratório de acrílico", "pessoa": "só a mão de um adulto",
        "cena": "armário de cozinha", "acao": "gira o organizador devagar", "manter": "acrílico transparente"}


def test_keep_without_references():
    txt = ugc_prompt("", SPEC, "video", "9:16")
    assert "referências" not in txt, txt
    assert "Manter do começo ao fim: acrílico transparente" in txt


def test_keep_with_references():
    assert "Manter igual às referências: acrílico transparente" in ugc_prompt("", SPEC, "video", "9:16", True)


def test_default_script():
    txt = ugc_prompt("", SPEC, "video", "9:16")
    for label in ("Gancho (0-2 s)", "Problema (2-5 s)", "Solução (5-8 s)", "Fecho (8-10 s)"):
        assert label in txt, label
    assert "organizador giratório de acrílico" in txt.split("Solução")[1]
    assert "gira o organizador devagar" in txt.split("Solução")[1]
    assert "Sem fala, sem narração e sem texto" in txt
    sol = txt.split("Solução")[1].split("- Fecho")[0]
    assert "NO MESMO LUGAR da bagunça" in sol and "mesmo enquadramento" in sol and "zoom" in sol
    assert "Som ambiente claro e audível" in txt and "Sem fala e sem música" in txt
    assert "português do Brasil, escritos corretamente" in txt


def test_own_script_fields_win():
    txt = ugc_prompt("", {**SPEC, "gancho": "pote de cominho cai e espalha"}, "video", "9:16")
    assert "Gancho (0-2 s): pote de cominho cai e espalha" in txt
    assert "Problema (2-5 s): dura 3 segundos inteiros" in txt  # the rest still comes from the default


def test_script_off_and_with_speech():
    assert "Roteiro" not in ugc_prompt("", {**SPEC, "roteiro": "livre"}, "video", "9:16")
    txt = ugc_prompt("", {**SPEC, "fala": '"Olha que achado"'}, "video", "9:16")
    assert "Roteiro" in txt and "Sem fala" not in txt and "por baixo da fala" in txt


def test_image_has_no_script():
    txt = ugc_prompt("", SPEC, "image", "9:16")
    assert "Roteiro" not in txt and "escritos corretamente" in txt


FREE = ("Vídeo de celular de uma mão adulta mostrando um organizador giratório de acrílico cheio de "
        "temperos dentro de um armário de cozinha, luz natural, estilo achadinho da Shopee")


def test_free_text_gets_default_script():
    txt = ugc_prompt(FREE, None, "video", "9:16")
    assert "Problema (2-5 s)" in txt and "Sem fala, sem narração" in txt
    assert "o produto entra NO MESMO LUGAR" in txt  # no spec: generic product, no empty "()"
    assert "escritos corretamente" in txt


def test_free_text_script_off_or_own():
    for extra in (" Sem roteiro.", " roteiro: livre", " Gancho: pote cai no chão."):
        assert "Roteiro de venda" not in ugc_prompt(FREE + extra, None, "video", "9:16"), extra
    txt = ugc_prompt(FREE + ' Fala: "achei o organizador perfeito"', None, "video", "9:16")
    assert "Roteiro de venda" in txt and "Sem fala, sem narração" not in txt
    assert "Roteiro" not in ugc_prompt(FREE, None, "image", "9:16")


def test_delivery_fields():
    with tempfile.TemporaryDirectory() as d:
        mp4 = Path(d) / "x.mp4"
        mp4.write_bytes(b"\0" * 10)
        out = server._with_previews({"files": [str(mp4), str(Path(d) / "missing.mp4")]})
        data = json.loads(out[0])
        assert data["anexar"]["arquivos"] == [str(mp4.resolve())]
        link = out[1]
        assert link.type == "resource_link" and link.mime_type == "video/mp4" and link.size == 10
        assert link.uri.startswith("file:///")
    assert "anexar" not in json.loads(server._with_previews({"dry_run": True})[0])


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
