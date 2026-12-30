"""Captions and YouTube, with a fake Google. Nothing leaves the computer and nothing is published."""
import asyncio
import datetime
import io
import json
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
import celular
import consent
import erros
import legendas as L
import pastas
import tts
import youtube as Y

FALA = [["0.10s", "0.42s", "Hoje"], ["0.45s", "0.60s", "tem"], ["0.62s", "1.10s", "picanha."], ["2.30s", "2.70s", "Vem"], ["2.72s", "3.00s", "pra"], ["3.02s", "3.40s", "cá!"]]


def resposta(d):
    r = MagicMock(); r.__enter__.return_value.read.return_value = json.dumps(d).encode()
    return r


class Legendas(unittest.TestCase):
    def test_both_shapes_and_utf8_indexes(self):
        um = {"candidates": [{"content": {"parts": [{"audioTranscription": {"words": [{"word": w, "startOffset": a, "endOffset": b} for a, b, w in FALA]}}]}}]}
        texto = "Já é cá"
        dois = {"steps": [{"content": [{"type": "text", "text": texto, "annotations": [
            {"type": "word_info", "start_offset": "0.1s", "end_offset": "0.4s", "start_index": 0, "end_index": 3},
            {"type": "word_info", "start_offset": "1s", "end_offset": "1.4s", "start_index": 7, "end_index": 10}]}]}]}
        self.assertEqual([p[2] for p in L.palavras(um)], [w for _, _, w in FALA])
        self.assertEqual(L.palavras(dois), [[0.1, 0.4, "Já"], [1.0, 1.4, "cá"]])

    def test_blocks_and_srt(self):
        b = L.blocos([[0.1, 0.42, "Hoje"], [0.45, 0.6, "tem"], [0.62, 1.1, "picanha."], [2.3, 2.7, "Vem"], [2.72, 3.0, "pra"], [3.02, 3.4, "cá!"]])
        self.assertEqual([x["text"] for x in b], ["Hoje tem picanha.", "Vem pra cá!"])
        self.assertTrue(b[0]["end"] <= b[1]["start"])
        self.assertTrue(L.srt(b).startswith("1\n00:00:00,100 --> 00:00:01,250\nHoje tem picanha.\n\n2\n00:00:02,300"))
        import captions
        with tempfile.TemporaryDirectory() as d:  # video_compose takes them as they are
            captions.write_ass({"items": b}, 720, 1280, Path(d) / "a.ass")

    def test_second_form_only_after_a_malformed_refusal(self):
        erro = lambda c: urllib.error.HTTPError("u", c, "x", {}, io.BytesIO(b"nao"))  # noqa: E731
        bom = resposta({"words": [{"word": "Oi", "startOffset": "0s", "endOffset": "0.3s"}]})
        with patch.object(tts, "_key", return_value="segredo"), patch.object(L, "_som", return_value=b"som"):
            with patch.object(L.urllib.request, "urlopen", side_effect=[erro(400), bom]) as u:
                self.assertEqual(L.transcrever(Path("x")), [[0.0, 0.3, "Oi"]]); self.assertEqual(u.call_count, 2)
            with patch.object(L.urllib.request, "urlopen", side_effect=[erro(429)]) as u, self.assertRaisesRegex(L.LegendaErro, "429"):
                L.transcrever(Path("x"))
            with patch.object(L.urllib.request, "urlopen", return_value=resposta({"output_text": "conversa particular"})), self.assertRaises(L.LegendaErro) as e:
                L.transcrever(Path("x"))
        self.assertNotIn("particular", str(e.exception)); self.assertIn("output_text", str(e.exception))

    def test_local_is_the_reserve_and_vids_stays_local(self):
        with patch.object(L, "transcrever", side_effect=L.LegendaErro("cota")) as g, patch.object(L, "local", return_value=[[0, 1, "queijo"]]):
            self.assertEqual(L.ouvir(Path("x"))[0], [[0, 1, "queijo"]])
            tempos = []
            self.assertEqual(tts._extra_words(Path("x"), "queijo", tempos), []); self.assertEqual(tempos, [[0, "queijo"]])
            g.reset_mock(); tts._extra_words(Path("x"), "queijo", None, True); g.assert_not_called()

    def test_plan_warns_and_sends_nothing(self):
        with tempfile.TemporaryDirectory() as d, patch.object(L, "ouvir", side_effect=AssertionError):
            f = Path(d) / "a.wav"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=d=1", str(f)], check=True)
            r = asyncio.run(L.legendas_da_voz(str(f)))
            self.assertIn("melhorar os produtos", r["privacidade"]); self.assertEqual((r["envios"], r["duracao_s"]), (0, 1.0))
            self.assertGreater(len(L._som(f)), 500)
            with patch.object(L, "ouvir", return_value=([[0, .5, "Olá"], [.5, 1, "mundo."]], "Google")), patch.object(consent, "ask", AsyncMock()) as ask, \
                    patch.object(pastas, "out_dir", lambda *_: Path(d)):
                r = asyncio.run(L.legendas_da_voz(str(f), executar=True))
            self.assertEqual(ask.await_args.args[0], "API gemini_transcribe")
            self.assertIn("Olá mundo.", Path(r["files"][0]).read_text("utf-8-sig")); self.assertEqual(r["words"], [[0, "Olá"], [.5, "mundo."]])


class Google:
    """YouTube's side of the resumable upload. quedas: chunk numbers whose answer is lost after the bytes arrived."""
    def __init__(self, quedas=(), recusa=None):
        self.recebido, self.videos, self.quedas, self.recusa, self.n, self.corpo, self.urls = b"", 0, set(quedas), recusa, 0, None, []

    def __call__(self, metodo, url, dados=None, cab=None, espera=60):
        self.urls.append(url)
        if "channels?" in url:
            return 200, {}, json.dumps({"items": [{"id": "c", "snippet": {"title": "Canal de Teste"}}]}).encode()
        if "videos?" in url:
            if self.recusa:
                return self.recusa, {}, json.dumps({"error": {"code": self.recusa, "message": "x", "errors": [{"reason": "quotaExceeded"}]}}).encode()
            self.corpo, self.total = json.loads(dados), int(cab["X-Upload-Content-Length"])
            return 200, {"Location": "https://up.example/SEGREDO"}, b""
        if "thumbnails" in url:
            return 200, {}, b"{}"
        faixa = cab["Content-Range"]
        if not faixa.startswith("bytes */"):
            self.n += 1
            assert int(faixa.split()[1].split("-")[0]) == len(self.recebido), faixa
            self.recebido += dados
            if self.n in self.quedas:
                raise ConnectionResetError
        if len(self.recebido) == self.total:
            self.videos += 1 if self.videos == 0 else 0
            return 201, {}, json.dumps({"id": "vid123", "status": {"privacyStatus": self.corpo["status"]["privacyStatus"]}}).encode()
        return 308, ({"Range": f"bytes=0-{len(self.recebido) - 1}"} if self.recebido else {}), b""


SIM = dict(para_criancas=False, conteudo_ia=True, publicidade=False)


class Publicar(unittest.TestCase):
    def setUp(self):
        self.d = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(Y, "HOME", self.d)); self.enterContext(patch.object(Y, "PARTE", 1000)); self.enterContext(patch.object(Y.time, "sleep"))
        self.enterContext(patch.object(consent, "DB", self.d / "c.db")); self.enterContext(patch.dict(pastas._current, {"name": "teste"}))
        Y._gravar(Y.LOGIN, {"refresh_token": "r", "access_token": "a", "ate": 9e12})
        self.f = self.d / "v.mp4"; self.f.write_bytes(bytes(range(256)) * 14)

    def pede(self, google, **k):
        with patch.object(Y, "_http", google):
            return asyncio.run(Y.youtube_publicar(**{"file": str(self.f), "titulo": "Meu vídeo", **SIM, **k}))

    def test_private_by_default_and_plan_sends_nothing(self):
        g = Google(); r = self.pede(g)
        self.assertEqual((r["canal"], r["visibilidade"], r["envios"], g.corpo), ("Canal de Teste", "privado", 0, None))

    def test_only_the_person_answers_three_questions(self):
        with self.assertRaisesRegex(ValueError, "para_criancas, conteudo_ia, publicidade"):
            self.pede(Google(), para_criancas=None, conteudo_ia=None, publicidade=None)

    def test_drops_go_on_without_a_second_video(self):
        g = Google(quedas=(1, 4))
        with patch.object(consent, "ask", AsyncMock()):
            r = self.pede(g, executar=True, capa="")
        self.assertEqual((g.recebido, g.videos, r["video_id"], r["ficou"]), (self.f.read_bytes(), 1, "vid123", "privado"))
        self.assertEqual(g.corpo["status"]["privacyStatus"], "private"); self.assertNotIn("SEGREDO", json.dumps(r))
        with self.assertRaisesRegex(ValueError, "já foi enviado"):
            self.pede(Google(), executar=True)

    def test_unknown_end_blocks_a_repeat_and_refusal_does_not(self):
        g = Google(quedas=range(1, 99)); normal = g.__call__
        def morto(m, u, d=None, c=None, e=60):
            if u.startswith("https://up"): raise ConnectionResetError
            return normal(m, u, d, c, e)
        with patch.object(consent, "ask", AsyncMock()):
            with self.assertRaises(ValueError) as e: self.pede(morto, executar=True)
            self.assertEqual(erros.explicar(str(e.exception))["enviado"], "incerto"); self.assertNotIn("SEGREDO", str(e.exception))
            with self.assertRaisesRegex(ValueError, "antes de repetir"): self.pede(Google(), executar=True)
            self.f.write_bytes(b"outro" * 500)
            with self.assertRaisesRegex(ValueError, "quotaExceeded.*Nada enviado"): self.pede(Google(recusa=403), executar=True)
            self.assertEqual(self.pede(Google(), executar=True)["video_id"], "vid123")

    def test_upload_that_never_moves_stops(self):
        g = Google(); normal = g.__call__
        def parado(m, u, d=None, c=None, e=60):
            return (308, {}, b"") if u.startswith("https://up") else normal(m, u, d, c, e)
        with patch.object(consent, "ask", AsyncMock()), self.assertRaisesRegex(ValueError, "não confirmei o fim"): self.pede(parado, executar=True)

    def test_every_publication_has_its_own_ok(self):
        celular.ligar()
        g = Google()
        with self.assertRaises(ValueError) as e: self.pede(g, executar=True, visibilidade="publico")
        self.assertIn("Canal de Teste", str(e.exception)); self.assertIn("publico", str(e.exception)); self.assertIsNone(g.corpo)
        import re
        celular.liberar(re.search(r"Código (\d+)", str(e.exception))[1], "pode publicar")
        with self.assertRaisesRegex(ValueError, "Falta o ok"): self.pede(g, executar=True, visibilidade="publico", titulo="Outro título")
        velho = self.f.read_bytes(); self.f.write_bytes(b"trocado" * 500)
        with self.assertRaisesRegex(ValueError, "Falta o ok"): self.pede(g, executar=True, visibilidade="publico")
        self.f.write_bytes(velho)
        self.assertEqual(self.pede(g, executar=True, visibilidade="publico")["envios"], 1)
        self.f.write_bytes(b"segundo" * 500)
        with self.assertRaisesRegex(ValueError, "Falta o ok"): self.pede(Google(), executar=True, visibilidade="publico")

    def test_window_mode_has_no_continuous_approval(self):
        visto = {}
        def janela(*a, **k):
            visto.update(json.loads(k["input"])); return subprocess.CompletedProcess(a, 0, "", "")
        with patch.object(consent.subprocess, "run", janela), patch.object(consent, "approval_key", side_effect=AssertionError), self.assertRaises(ValueError):
            consent.authorize("YouTube publicar", {"canal": "x"}, project="teste")
        self.assertEqual(visto["details"], {"canal": "x"})

    def test_schedule(self):
        quando = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=1)).isoformat(timespec="minutes")
        with self.assertRaisesRegex(ValueError, "visibilidade=publico"): self.pede(Google(), publicar_em=quando)
        with self.assertRaisesRegex(ValueError, "fuso"): self.pede(Google(), publicar_em="2099-01-01T10:00", visibilidade="publico")
        _, corpo = Y._conferir(str(self.f), "t", "", "publico", quando, False, False, False, [], "")
        self.assertEqual(corpo["status"]["privacyStatus"], "private"); self.assertTrue(corpo["status"]["publishAt"].endswith("Z"))


class Login(unittest.TestCase):
    def test_phone_login(self):
        with tempfile.TemporaryDirectory() as d, patch.object(Y, "HOME", Path(d)), patch.object(Y.time, "sleep"):
            self.assertFalse(Y.youtube_conectar()["conectado"])
            with self.assertRaisesRegex(ValueError, "YOUTUBE.md"): Y.youtube_conectar("iniciar")
            Y._gravar(Y.CLIENTE, {"installed": {"client_id": "i", "client_secret": "SEGREDO"}})
            falas = [(200, {"device_code": "APARELHO", "user_code": "ABCD-EFGH", "verification_url": "https://www.google.com/device", "expires_in": 1800, "interval": 5}),
                     (428, {"error": "authorization_pending"}), (200, {"access_token": "ACESSO", "refresh_token": "LOGIN", "expires_in": 3600, "scope": Y.ESCOPO})]
            with patch.object(Y, "_formulario", side_effect=falas), patch.object(Y, "canal", return_value={"nome": "Canal"}):
                um = Y.youtube_conectar("iniciar"); dois = Y.youtube_conectar("concluir")
            self.assertEqual((um["codigo"], dois["canal"]), ("ABCD-EFGH", "Canal"))
            for segredo in ("APARELHO", "SEGREDO", "ACESSO", "LOGIN"): self.assertNotIn(segredo, json.dumps([um, dois]))
            with patch.object(Y, "_formulario", return_value=(200, {})): Y.youtube_conectar("desligar")
            self.assertFalse((Path(d) / Y.LOGIN).exists())


if __name__ == "__main__":
    unittest.main()
