import numpy as np

from synthe.frames import FrameSet
from synthe.model import Element, Title
from synthe.renderer import render_title


def _px(img, x, y):
    c = img.pixelColor(x, y)
    return c.red(), c.green(), c.blue(), c.alpha()


def test_rect_alpha(qapp):
    t = Title(elements=[Element(type="rect", x=10, y=10, w=50, h=50, fill=[255, 0, 0, 128])])
    img = render_title(t, 100, 100)
    assert _px(img, 0, 0)[3] == 0
    r, g, b, a = _px(img, 30, 30)
    assert abs(a - 128) <= 1 and r >= 250 and g == 0


def test_key_fill_extraction(qapp):
    t = Title(elements=[Element(type="rect", x=0, y=0, w=50, h=100, fill=[200, 100, 50, 128])])
    img = render_title(t, 100, 100)
    fs = FrameSet(img, 1, shaped_fill=True)
    key = fs.key_bgra()
    assert key[50, 10, 0] == key[50, 10, 1] == key[50, 10, 2] == 128 and key[50, 10, 3] == 255
    assert key[50, 90, :3].tolist() == [0, 0, 0]
    fill = fs.fill_bgra()
    # shaped = prémultiplié : 200 * 128/255 ~ 100 (rouge en position 2 en BGRA)
    assert abs(int(fill[50, 10, 2]) - 100) <= 2 and fill[50, 10, 3] == 255
    unshaped = FrameSet(img, 1, shaped_fill=False).fill_bgra()
    assert abs(int(unshaped[50, 10, 2]) - 200) <= 3
    straight = fs.straight_bgra()
    assert straight[50, 10, 3] == 128 and abs(int(straight[50, 10, 2]) - 200) <= 3


def test_text_and_shapes_render(qapp):
    t = Title(elements=[
        Element(type="text", x=0, y=0, w=400, h=100, text="Bonjour", font_size=60),
        Element(type="ellipse", x=0, y=100, w=50, h=50, fill=[0, 255, 0, 255]),
        Element(type="line", x=0, y=180, w=300, h=0, stroke=[255, 255, 255, 255], stroke_width=4),
        Element(type="triangle", x=300, y=100, w=60, h=60),
    ])
    img = render_title(t, 400, 200)
    arr = FrameSet(img, 1).premultiplied()
    assert arr[0:100, :, 3].max() == 255        # texte présent
    assert arr[125, 25, 3] == 255               # cercle
    assert arr[180, 150, 3] == 255              # ligne
    assert arr[150, 330, 3] == 255              # triangle


def test_autofit_shrinks(qapp):
    from synthe.renderer import text_path
    el = Element(type="text", x=0, y=0, w=100, h=50, text="Un texte beaucoup trop long", font_size=40)
    assert text_path(el).boundingRect().width() <= 101
    el.autofit = False
    assert text_path(el).boundingRect().width() > 101
