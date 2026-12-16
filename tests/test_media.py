import shutil

import pytest

from titrocast.media import ImageSequenceSource, VideoSource, find_sequence, load_image, probe_video
from titrocast.model import Title
from titrocast.renderer import render_title
from titrocast.ui.media_import import make_media_element


def test_png_alpha(qapp, media_dir):
    img = load_image(str(media_dir / "logo.png"))
    assert img.pixelColor(10, 10).alpha() == 255
    assert img.pixelColor(150, 10).alpha() == 0


def test_tga_sequence(qapp, media_dir):
    frames = find_sequence(str(media_dir / "seq" / "anim_0003.tga"))
    assert len(frames) == 10 and frames[0].endswith("anim_0000.tga")
    assert find_sequence(str(media_dir / "seq")) == frames
    src = ImageSequenceSource(frames[0])
    assert src.frame(4).pixelColor(5, 5).alpha() == 100
    # temps -> image : 25 i/s, t = 0.2 s -> image 5 ; bouclage
    assert src.frame_at(0.2, 25, True).pixelColor(5, 5).alpha() == 125
    assert src.frame_at(0.44, 25, True).pixelColor(5, 5).alpha() == 25   # image 11 -> 1
    assert src.frame_at(10, 25, False).pixelColor(5, 5).alpha() == 225   # tenue sur la dernière


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg requis pour générer le MOV")
def test_mov_alpha(qapp, media_dir):
    path = str(media_dir / "alpha.mov")
    info = probe_video(path)
    assert info["width"] == 320 and info["pix_fmt"].startswith("yuva")
    vs = VideoSource(path, loop=False)
    try:
        a0 = vs.get(0.0, wait=2).pixelColor(10, 10).alpha()
        a1 = vs.get(1.0, wait=2).pixelColor(10, 10).alpha()
        assert a0 < 30 and a1 > 100, (a0, a1)
        c = vs.get(1.0).pixelColor(10, 10)
        assert c.blue() > c.red()
        # retour au début (re-prise d'antenne)
        assert vs.get(0.0, wait=2).pixelColor(10, 10).alpha() < 30
    finally:
        vs.close()


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg requis")
def test_import_elements_render(qapp, media_dir):
    from titrocast.media import StaticMediaResolver
    res = StaticMediaResolver()
    els = [make_media_element(str(media_dir / "logo.png"), "image", 1920, 1080),
           make_media_element(str(media_dir / "seq" / "anim_0009.tga"), "sequence", 1920, 1080),
           make_media_element(str(media_dir / "alpha.mov"), "video", 1920, 1080)]
    assert els[0].w == 200 and els[1].name.endswith("(10 img)")
    img = render_title(Title(elements=els[:1]), 1920, 1080, 0, res)
    assert img.pixelColor(int(els[0].x) + 10, int(els[0].y) + 10).alpha() == 255
