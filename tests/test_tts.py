"""Offline tests for the voice-over request. Nothing leaves the computer."""
from pathlib import Path
import base64
import io
import json
import sys
import tempfile
import unittest
import urllib.error
from unittest.mock import MagicMock, patch
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
import tts


class Parts(unittest.TestCase):
    def test_style_never_goes_in_the_spoken_text(self):
        p = tts._parts("[whispers] Feito na hora... [excited] com queijo [laughs] demais", "warm")
        self.assertEqual([x["text"].strip() for x in p], ["Feito na hora...", "com queijo <laugh> demais"])
        self.assertEqual([x["speech_metadata"]["style"] for x in p], ["whispers, warm", "excited, warm"])

    def test_plain_text_has_no_metadata(self):
        self.assertEqual(tts._parts("Oi, tudo bem?"), [{"text": "Oi, tudo bem?\n"}])

    def test_dialogue_names_the_speaker(self):
        p = tts._parts("Ana: [sad] Acabou?\nBeto: Ainda não.", speakers={"Ana": "Kore", "Beto": "Puck"})
        self.assertEqual([x["speech_metadata"].get("speaker") for x in p], ["Ana", "Beto"])
        self.assertEqual([x["text"].strip() for x in p], ["Acabou?", "Ainda não."])


def _wav(segundos=1):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(b"\1\0" * 24000 * segundos)
    return b.getvalue()


class Pedido(unittest.TestCase):
    def setUp(self):
        casa = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(tts.pastas, "out_dir", lambda *_: casa)); self.enterContext(patch.object(tts, "_key", lambda: "x"))

    def resposta(self, dados):
        r = MagicMock(); r.read.return_value = json.dumps({"candidates": [{"content": {"parts": [{"inlineData": {"mimeType": "audio/wav", "data": base64.b64encode(dados).decode()}}]}}]}).encode()
        c = MagicMock(); c.__enter__.return_value = r
        return c

    def recusa(self, codigo):
        return urllib.error.HTTPError("u", codigo, "x", {}, io.BytesIO(b"quota"))

    def test_the_file_arrives_whole_without_its_header_becoming_sound(self):
        with patch("urllib.request.urlopen", return_value=self.resposta(_wav())):
            r = tts._speak_once(b"{}", None, "oi", "voz", None, "Kore")
        self.assertEqual(Path(r["files"][0]).read_bytes(), _wav()); self.assertEqual((r["seconds"], r["model"]), (1.0, tts.MODELS[0]))

    def test_the_content_label_after_raw_sound_is_not_sound(self):
        """30/12/2026: the last 0,17 s of three voices were Google's C2PA/SynthID label, heard as noise."""
        som, dados = b"\1\0" * 24000, b"\0" * 20 + b"jumbc2pa.SynthID" + b"\x7f" * 8000
        caixa = (len(dados) + 4).to_bytes(4, "big") + b"jumb" + dados
        for nome, fim in (("bloco", b"C2PA" + len(dados).to_bytes(4, "little") + dados), ("dois blocos", b"LIST\4\0\0\0INFOC2PA" + len(dados).to_bytes(4, "little") + dados), ("caixa solta", caixa)):
            self.assertEqual(tts._so_som(som + fim), som, nome)
        for puro in (som, som + b"LIST" + b"\5\0" * 900, som + b"C2PA" + b"\xff\xff\xff\x7f" + b"\1\0" * 99):  # by chance the letters show up in the sound: kept
            self.assertEqual(tts._so_som(puro), puro)
        with patch("urllib.request.urlopen", return_value=self.resposta(som + caixa)):
            r = tts._speak_once(b"{}", None, "oi", "voz", None, "Kore")
        with wave.open(r["files"][0]) as w: self.assertEqual((w.getnframes(), r["seconds"]), (24000, 1.0))

    def test_says_why_the_words_were_not_checked(self):
        import legendas
        with patch("urllib.request.urlopen", return_value=self.resposta(_wav())), patch.object(legendas, "ouvir", return_value=(None, "O Google recusou a transcrição: HTTP 403")):
            r = tts.speak("oi")
        self.assertEqual((r["check"], r["check_motivo"]), ("sem verificação", "O Google recusou a transcrição: HTTP 403"))

    def test_the_reserve_enters_when_the_quota_is_over_and_only_then(self):
        with patch("urllib.request.urlopen", side_effect=[self.recusa(429), self.resposta(_wav())]) as pede:
            self.assertEqual(tts._speak_once(b"{}", None, "oi", "voz", None, "Kore")["model"], "gemini-3.8-flash-lite-tts"); self.assertEqual(pede.call_count, 2)
        with patch("urllib.request.urlopen", side_effect=[self.recusa(500), self.resposta(_wav())]) as pede:  # it may have been made: no second request
            with self.assertRaises(tts.TTSError): tts._speak_once(b"{}", None, "oi", "voz", None, "Kore")
            self.assertEqual(pede.call_count, 1)

    def test_up_to_two_people(self):
        with self.assertRaisesRegex(tts.TTSError, "até 2"): tts.speak("a", speakers={"A": "Kore", "B": "Puck", "C": "Leda"})


if __name__ == "__main__":
    unittest.main()
