"""Offline tests for the voice-over request. Nothing leaves the computer."""
from pathlib import Path
import sys
import unittest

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


if __name__ == "__main__":
    unittest.main()
