"""v1.2.6 : barre d'insertion du chutier, boutons de transport (ordre et noms), vignette des
vidéos et séquences qui commencent au noir."""
import time

import numpy as np
import pytest
from PySide6.QtCore import QPoint
from PySide6.QtGui import QImage

from synthe.media import StaticMediaResolver, first_visible_frame
from synthe.settings import ACTIONS, DEFAULT_STREAMDECK_KEYS, TRANSPORT, AppSettings
from synthe.ui.media_import import make_media_element

FPS, BLACK, FRAMES = 25, 30, 60     # 1,2 s de noir puis gris 200


@pytest.fixture(scope="module")
def black_start(tmp_path_factory):
    """MP4 qui commence par du noir."""
    import av
    path = tmp_path_factory.mktemp("noir") / "noir.mp4"
    with av.open(str(path), "w") as c:
        s = c.add_stream("mpeg4", rate=FPS)
        s.width, s.height, s.pix_fmt = 64, 48, "yuv420p"
        for i in range(FRAMES):
            img = np.full((48, 64, 3), 0 if i < BLACK else 200, np.uint8)
            for packet in s.encode(av.VideoFrame.from_ndarray(img, format="rgb24")):
                c.mux(packet)
        for packet in s.encode():
            c.mux(packet)
    return str(path)


@pytest.fixture(scope="module")
def clear_start(tmp_path_factory):
    """Séquence PNG qui commence transparente (animation d'apparition)."""
    from PIL import Image
    folder = tmp_path_factory.mktemp("seq")
    for i in range(20):
        a = np.zeros((36, 64, 4), np.uint8)
        if i >= 12:
            a[:] = (255, 255, 255, 255)
        Image.fromarray(a).save(folder / f"logo_{i:04d}.png")
    return str(folder / "logo_0000.png")


def red(img: QImage) -> int:
    return img.pixelColor(img.width() // 2, img.height() // 2).red()


def test_transport_order_and_names(win):
    names = ["PLAY", "OUT", "PAUSE", "PREVIOUS", "NEXT", "FOLDER PREV.", "FOLDER NEXT"]
    assert [ACTIONS[a] for a, _ in TRANSPORT] == names
    buttons = win.monitor.buttons
    assert [b.text().split("\n")[0] for b in buttons.values()] == names
    assert [b.x() for b in buttons.values()] == sorted(b.x() for b in buttons.values())   # dans cet ordre à l'écran
    assert [DEFAULT_STREAMDECK_KEYS[str(i)] for i in range(7)] == [a for a, _ in TRANSPORT]
    menu = next(a.menu() for a in win.menuBar().actions() if a.text().replace("&", "") == "Antenne")
    labels = [a.text() for a in menu.actions()]
    assert any(t.startswith("PREVIOUS") for t in labels) and not any("RETURN" in t for t in labels)


def test_return_becomes_previous():
    s = AppSettings(streamdeck_keys={"0": "play", "3": "return"})   # réglage enregistré avant 1.2.6
    assert s.streamdeck_keys == {"0": "play", "3": "previous"}


def test_streamdeck_labels_fit(monkeypatch):
    """Chaque libellé de transport tient dans une touche de 72 px (aucun texte coupé au bord)."""
    from PIL import ImageFont
    from StreamDeck.DeviceManager import DeviceManager
    from StreamDeck.ImageHelpers import PILHelper

    from synthe.control.http_api import CommandBridge
    from synthe.control.streamdeck_control import StreamDeckControl
    truetype = ImageFont.truetype
    for name in ("arial.ttf", "DejaVuSans-Bold.ttf"):     # Arial sous Windows, DejaVu sous Linux
        try:
            truetype(name, 14)
        except OSError:
            continue
        monkeypatch.setattr(ImageFont, "truetype", lambda _f, size, n=name: truetype(n, size))
        break
    else:
        pytest.skip("aucune police TrueType")
    monkeypatch.setattr(PILHelper, "to_native_key_format", lambda _deck, img: img)
    sd = StreamDeckControl(CommandBridge(), {}, 60)
    sd.deck = next(d for d in DeviceManager(transport="dummy").enumerate() if d.key_count() == 15)
    for action, _key in TRANSPORT:
        img = np.asarray(sd._key_image(ACTIONS[action], (0, 0, 0), "Intervenants"))
        assert img[:, :2].max() == 0 and img[:, -2:].max() == 0, action


def test_insertion_bar(win):
    bp = win.bin
    for _ in range(4):
        bp.add_title("lower")
    lst = bp.titles
    rect = [lst.visualItemRect(lst.item(i)) for i in range(lst.count())]
    across = lst._across()
    for i, r in enumerate(rect):
        before = QPoint(r.left() + 2, r.center().y()) if across else QPoint(r.center().x(), r.top() + 2)
        after = QPoint(r.right() - 2, r.center().y()) if across else QPoint(r.center().x(), r.bottom() - 2)
        assert lst.insert_index(before) == i            # première moitié : avant la vignette
        assert lst.insert_index(after) == i + 1         # seconde moitié : après
    assert lst.insert_index(QPoint(5, lst.viewport().height() + 500)) == lst.count()   # dans le vide : à la fin
    last = rect[-1]
    bar = lst._bar(lst.count(), last.center().y())      # en fin de dossier : barre collée à la dernière
    assert bar.intersects(last.adjusted(-3, -3, 3, 3))
    lst._show_insert((1, rect[1].center().y()))
    assert not lst.viewport().grab().isNull()           # dessin de la barre pendant le glisser
    lst._show_insert(None)


def test_first_visible_frame(black_start, clear_start):
    img = first_visible_frame("video", black_start, 0.0, FPS)
    assert red(img) > 150                                       # l'image après le noir
    assert first_visible_frame("video", black_start, 2.0, FPS) is not None   # IN après le noir
    seq = first_visible_frame("sequence", clear_start, 0.0, FPS)
    assert seq.pixelColor(10, 10).alpha() == 255                # l'image après la transparence
    assert first_visible_frame("sequence", clear_start, 0.0, 1) is None   # au-delà de 10 s : on abandonne


def test_all_black_has_no_poster(tmp_path):
    from PIL import Image
    for i in range(5):
        Image.new("RGB", (64, 36)).save(tmp_path / f"noir_{i:04d}.png")
    assert first_visible_frame("sequence", str(tmp_path / "noir_0000.png"), 0.0, FPS) is None


def test_thumbnail_shows_first_visible_frame(qapp, black_start):
    static = StaticMediaResolver()
    el = make_media_element(black_start, "video", 1920, 1080)
    seen = []
    static.posters.ready.connect(lambda: seen.append(True))
    first = static.poster(el, 0.0)                              # pendant la recherche : l'image au point IN
    assert first is None or red(first) < 30
    deadline = time.monotonic() + 5
    while not seen and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    assert seen
    assert red(static.poster(el, 0.0)) > 150
    static.invalidate()
    assert static.posters._found == {}
