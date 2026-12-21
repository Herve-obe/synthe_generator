"""v1.2.7 : raccourcis F1 à F7 dans l'ordre des boutons, PREV. sur le Stream Deck, PAUSE ambre."""
import numpy as np
import pytest
from PySide6.QtGui import QKeySequence

from titrocast.settings import ACTIONS, DEFAULT_STREAMDECK_KEYS, TRANSPORT


@pytest.fixture
def deck(monkeypatch):
    """Stream Deck factice 15 touches ; les images des touches restent des images PIL."""
    from PIL import ImageFont
    from StreamDeck.DeviceManager import DeviceManager
    from StreamDeck.ImageHelpers import PILHelper

    from titrocast.control.http_api import CommandBridge
    from titrocast.control.streamdeck_control import StreamDeckControl, key_font
    key_font.cache_clear()                                 # polices remplacées ci-dessous : recharger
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
    sd = StreamDeckControl(CommandBridge(), DEFAULT_STREAMDECK_KEYS, 60)
    sd.deck = next(d for d in DeviceManager(transport="dummy").enumerate() if d.key_count() == 15)
    sd.shown = {}
    monkeypatch.setattr(sd.deck, "set_key_image", lambda key, img: sd.shown.__setitem__(key, img))
    yield sd
    key_font.cache_clear()


def test_shortcuts_follow_buttons(win):
    assert [k for _a, k in TRANSPORT] == [f"F{i}" for i in range(1, 8)]
    assert [b.text() for b in win.monitor.buttons.values()] == [f"{ACTIONS[a]}\n{k}" for a, k in TRANSPORT]
    menu = next(a.menu() for a in win.menuBar().actions() if a.text().replace("&", "") == "Antenne")
    keys = {a.text().split(" (")[0]: a.shortcut() for a in menu.actions() if a.text()}
    assert keys["OUT"] == QKeySequence("F2") and keys["FOLDER NEXT"] == QKeySequence("F7")
    assert keys["Tout effacer"] == QKeySequence("Shift+F2")      # Maj+OUT


def test_streamdeck_labels(deck):
    from titrocast.control.streamdeck_control import key_label
    assert [key_label(a) for a, _k in TRANSPORT] == ["PLAY", "OUT", "PAUSE", "PREV.", "NEXT", "FOLDER PREV.",
                                                     "FOLDER NEXT"]
    for action, _key in TRANSPORT:                               # aucun texte coupé au bord de la touche
        img = np.asarray(deck._key_image(key_label(action), (0, 0, 0), "Intervenants"))
        assert img[:, :2].max() == 0 and img[:, -2:].max() == 0, action


def test_streamdeck_pause_amber(deck):
    pause = next(i for i, (a, _k) in enumerate(TRANSPORT) if a == "pause")
    deck.update({"paused": False})
    deck._redraw()
    assert deck.shown[pause].getpixel((2, 2)) == (160, 116, 0)   # ambre, comme le bouton de la visu
    deck.update({"paused": True})
    deck._redraw()
    assert deck.shown[pause].getpixel((2, 2)) == (240, 150, 0)   # plus vif en pause, mention EN PAUSE
