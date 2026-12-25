"""Prompt refiner: every command says what it is for and covers camera, light, pace and sound."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
import prompt_refiner as r  # noqa: E402

IMAGE = {"purpose": "hero photo for a delivery menu: the pizza must look hot and read at thumbnail size",
         "style": "professional food photography", "subject": "a whole calabresa pizza",
         "setting": "rustic wooden board on a dark table", "composition": "top view, centred, 9:16",
         "camera": "50mm at 60 cm, f/4, the whole pizza sharp", "lighting": "warm window light from the left"}
VIDEO = {"purpose": "Reels opening that makes the viewer crave the pizza in 2 s",
         "motion": "a slice is lifted slowly", "physics": "cheese stretches in long strands and sags",
         "camera_move": "static, no pan", "pace": "0-2 s still, 2-6 s slow lift, 6-8 s hold",
         "sound": "no music, soft sizzle when the cheese stretches"}


def _fails(fn, word):
    try:
        fn()
    except ValueError as e:
        assert word in str(e), str(e)
        return
    raise AssertionError(f"devia recusar sem {word}")


def test_image_needs_purpose_and_camera():
    for field in ("purpose", "camera"):
        _fails(lambda: r.build({k: v for k, v in IMAGE.items() if k != field}, "image"), field)
    out = r.build(IMAGE, "image")
    assert out.startswith("professional food photography of a whole calabresa pizza.")
    assert "Purpose: hero photo" in out and "Camera: 50mm" in out


def test_video_needs_purpose_and_pace_and_scene_without_photo():
    for field in ("purpose", "pace"):
        _fails(lambda: r.build({k: v for k, v in VIDEO.items() if k != field}, "video", anchored=True), field)
    out = r.build(VIDEO, "video", anchored=True)
    assert "Goal of this clip: Reels opening" in out and "Pacing: 0-2 s" in out
    _fails(lambda: r.build(VIDEO, "video"), "setting")  # no photo: scene and light are required
    full = r.build({**VIDEO, "setting": "pizzeria counter at night", "lighting": "warm pendant light"}, "video")
    assert "Setting: pizzeria counter" in full and "Lighting: warm pendant" in full


def test_photo_video_refuses_describing_the_scene():
    _fails(lambda: r.build({**VIDEO, "setting": "a kitchen"}, "video", anchored=True), "setting")


def test_edit_needs_what_to_keep():
    _fails(lambda: r.build({"change": "make the light warmer and golden"}, "edit"), "keep")
    assert r.check("make the light warmer and golden, keep the pizza and the framing", "edit") == []


def test_free_text_needs_camera_and_pace():
    assert "camera" in r.check("professional food photography of a pizza on a wooden table, top view, "
                               "centred, warm light from the left, rustic mood, dark background, "
                               "steam rising, delivery menu photo, appetizing and bright, natural colours", "image")
    assert "pace" in r.check("the slice lifts and the cheese stretches and drips, static camera, "
                             "soft sizzle sound, no music, the pizza stays the same, warm and appetizing", "video")


def test_free_text_needs_purpose():
    raw = "Faça uma imagem de gato na praia olhando o pôr do sol"
    assert "purpose" in r.check(raw, "image")
    ok = ("Cinematic realistic photo for a phone wallpaper: the viewer should feel calm. An orange cat "
          "sits on a sandy beach at sunset, wide shot, cat small on the left third, 24mm lens at 4 m, "
          "f/8, warm 2500K backlight from the low sun, golden rim light, pink sky, gentle waves")
    assert "purpose" not in r.check(ok, "image"), r.check(ok, "image")



def test_setting_is_recognised_outdoors():
    text = ("Candid smartphone photo. Setting: beach in northeastern Brazil, pale sand. Subject: a wooden raft 30 metres ahead. "
            "Composition: eye level, wide shot. Camera: 28 mm lens. Natural light from the left, 5000 K. "
            "Purpose: opening picture of a story, the viewer should feel a happy day. No text.")
    assert "setting" not in r.check(text, "image")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
