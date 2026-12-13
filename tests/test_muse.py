"""Local checks for the Muse request text and the file delivery fields (no browser, no quota).

    python tests/test_muse.py
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mcp_server"))
from muse_driver import FlowError, attachment_plan, part_times, ugc_prompt  # noqa: E402
import server  # noqa: E402

SPEC = {"produto": "organizador giratório de acrílico", "diferencial": "acha qualquer pote num giro", "pessoa": "só a mão de um adulto",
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
    assert "NO MESMO LUGAR do problema" in sol and "mesmo enquadramento" in sol and "zoom" in sol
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


def test_reference_roles_and_first_frame_order():
    files, lines = attachment_plan([{"arquivo": "p.png", "papel": "produto", "nota": "frente, lado e de cima"},
                                    {"file": "c.png", "role": "cenário"}, "x.png"], "start.png")
    assert files == ["start.png", "p.png", "c.png", "x.png"]
    assert lines[1].startswith("1. Primeiro quadro") and lines[2].startswith("2. Produto:")
    assert "(frente, lado e de cima)" in lines[2] and lines[3].startswith("3. Cenário:")
    assert lines[4] == "4. Referência"
    txt = ugc_prompt("", SPEC, "video", "9:16", attachments=lines, first_frame=True)
    assert "PRIMEIRO QUADRO exato" in txt and "Manter igual às referências" in txt
    assert "Câmera: celular parado no enquadramento da imagem inicial" in txt
    assert "em close" not in txt.split("Gancho")[1].split("- Problema")[0]  # hook stays in the given framing
    assert attachment_plan(None, None) == ([], [])


def test_bad_role_and_first_frame_on_image():
    for bad in ([{"arquivo": "a.png", "papel": "logo"}], [{"papel": "produto"}]):
        try:
            attachment_plan(bad)
            raise AssertionError(bad)
        except FlowError:
            pass
    try:
        ugc_prompt("", SPEC, "image", "9:16", first_frame=True)
        raise AssertionError("image with first frame")
    except FlowError:
        pass


def test_partial_script():
    assert part_times(["gancho", "problema"]) == {"gancho": (0.0, 4.0), "problema": (4.0, 10)}
    assert part_times(["solucao", "fecho"]) == {"solucao": (0.0, 6.0), "fecho": (6.0, 10)}
    one = ugc_prompt("", {**SPEC, "partes": ["gancho", "problema"]}, "video", "9:16")
    assert "Gancho (0-4 s)" in one and "Problema (4-10 s): dura 6 segundos" in one
    assert "Solução" not in one and "Fecho" not in one
    assert "termine no meio da história" in one and "continua um anterior" not in one
    two = ugc_prompt("", {**SPEC, "partes": "solução, fecho"}, "video", "9:16")
    assert "Solução (0-6 s)" in two and "Fecho (6-10 s)" in two and "Gancho" not in two
    assert "continua um anterior" in two and "termine no meio" not in two
    full = ugc_prompt("", SPEC, "video", "9:16")
    assert "continua um anterior" not in full and "termine no meio" not in full
    try:
        ugc_prompt("", {**SPEC, "partes": ["meio"]}, "video", "9:16")
        raise AssertionError("unknown part")
    except FlowError:
        pass


def test_server_request_and_files():
    with tempfile.TemporaryDirectory() as d:
        start = Path(d) / "start.png"
        start.write_bytes(b"x")
        final, files, err = server._ugc("", SPEC, "video", "9:16",
                                        [{"arquivo": "p.png", "papel": "produto"}], str(start))
        assert err is None and files == [str(start), "p.png"] and "PRIMEIRO QUADRO" in final
        _, _, err = server._ugc("", SPEC, "video", "9:16", None, str(Path(d) / "missing.png"))
        assert err and "imagem_inicial" in err[0]
    assert server._ref_files([{"arquivo": "p.png", "papel": "produto"}, "c.png"], "s.png") == ["s.png", "p.png", "c.png"]
    assert server._ref_files(None) is None


def test_spec_requires_selling_point_and_sets_goal():
    spec = {k: v for k, v in SPEC.items() if k != "diferencial"}
    try:
        ugc_prompt("", spec, "video", "9:16")
        raise AssertionError("sem diferencial devia recusar")
    except Exception as e:
        assert "diferencial" in str(e)
    final = ugc_prompt("", SPEC, "video", "9:16")
    assert "Objetivo:" in final and "acha qualquer pote num giro" in final and "Luz:" in final


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
