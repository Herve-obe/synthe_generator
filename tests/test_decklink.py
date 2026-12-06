"""Sortie SDI DeckLink : logique de planification testée sur cartes simulées."""
import time

import numpy as np
import pytest

from synthe.frames import FrameSet
from synthe.outputs.decklink_output import (DeckLinkOutput, DeviceInfo, SimulatedDeckLinkApi,
                                            auto_mode, compatible_modes, fourcc, time_base)
from synthe.renderer import new_canvas


def frameset(qapp, alpha, serial=1, shaped=True):
    from PySide6.QtGui import QColor
    img = new_canvas(64, 36)
    img.fill(QColor(255, 0, 0, alpha))
    return FrameSet(img, serial, shaped)


def wait_for(cond, timeout=2.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.01)
    return False


def test_modes_and_timebase():
    assert fourcc("Hi50") == 0x48693530
    assert compatible_modes(1920, 1080, 25) == ["Hi50", "Hp25"]
    assert auto_mode(1920, 1080, 25) == "Hi50"
    assert auto_mode(1920, 1080, 50) == "Hp50"
    assert auto_mode(1280, 720, 59.94) == "hp59"
    assert auto_mode(1080, 1920, 25) is None          # vertical : pas de mode SDI
    assert time_base(25) == (1, 25)
    assert time_base(29.97) == (1001, 30000)


def test_rejects_incompatible_format():
    api = SimulatedDeckLinkApi()
    with pytest.raises(RuntimeError, match="aucun mode SDI"):
        DeckLinkOutput("keyer", "", "", "auto", 1080, 1920, 25, api=api)
    with pytest.raises(RuntimeError, match="ne correspond pas"):
        DeckLinkOutput("keyer", "", "", "Hp50", 1920, 1080, 25, api=api)


@pytest.fixture
def hd_api(monkeypatch):
    # les images de test font 64x36 : on déclare ce format comme mode SDI simulé
    import synthe.outputs.decklink_output as dl
    monkeypatch.setattr(dl, "VIDEO_MODES", dl.VIDEO_MODES + [("test", "test 36p25", 64, 36, 25.0, False)])
    monkeypatch.setitem(dl.MODE_LABELS, "test", "test 36p25")
    return SimulatedDeckLinkApi()


def test_keyer_output(qapp, hd_api):
    out = DeckLinkOutput("keyer", "DeckLink simulée (1)", "", "test", 64, 36, 25, api=hd_api)
    try:
        dev = hd_api.opened[0]
        assert dev.mode == "test" and dev.keyer_on
        out.push(frameset(qapp, 128))
        assert wait_for(lambda: any(f[0, 0, 3] == 128 for f in dev.shown))
        frame = [f for f in dev.shown if f[0, 0, 3] == 128][-1]
        # shaped : rouge prémultiplié par l'alpha (BGRA : R en position 2)
        assert abs(int(frame[0, 0, 2]) - 128) <= 1 and frame[0, 0, 0] == 0
        assert out.sent >= 4
        assert "keyer externe" in out.outputs_text()
    finally:
        out.close()
    assert dev.closed


def test_keyer_unshaped(qapp, hd_api):
    out = DeckLinkOutput("keyer", "", "", "test", 64, 36, 25, api=hd_api)
    try:
        dev = hd_api.opened[0]
        out.push(frameset(qapp, 128, shaped=False))
        assert wait_for(lambda: any(f[0, 0, 3] == 128 for f in dev.shown))
        frame = [f for f in dev.shown if f[0, 0, 3] == 128][-1]
        assert frame[0, 0, 2] == 255                   # unshaped : couleur pleine
    finally:
        out.close()


def test_keyer_refused_without_external_keying(hd_api):
    with pytest.raises(RuntimeError, match="keyer externe"):
        DeckLinkOutput("keyer", "DeckLink simulée (2)", "", "test", 64, 36, 25, api=hd_api)


def test_two_outputs_fill_and_key(qapp, hd_api):
    out = DeckLinkOutput("two", "DeckLink simulée (1)", "DeckLink simulée (2)", "test", 64, 36, 25,
                         api=hd_api)
    try:
        fill_dev, key_dev = hd_api.opened
        assert not fill_dev.keyer_on and not key_dev.keyer_on
        out.push(frameset(qapp, 200))
        assert wait_for(lambda: any(f[0, 0, 0] == 200 for f in key_dev.shown))
        key = [f for f in key_dev.shown if f[0, 0, 0] == 200][-1]
        assert tuple(key[0, 0]) == (200, 200, 200, 255)          # KEY = alpha en gris
        assert wait_for(lambda: any(f[0, 0, 2] > 0 for f in fill_dev.shown))
        fill = [f for f in fill_dev.shown if f[0, 0, 2] > 0][-1]
        assert fill[0, 0, 3] == 255                                # FILL opaque
        # mêmes horodatages sur les deux sorties
        assert [t for t, _ in fill_dev.queue] == [t for t, _ in key_dev.queue]
    finally:
        out.close()


def test_two_outputs_must_differ(hd_api):
    with pytest.raises(RuntimeError, match="différentes"):
        DeckLinkOutput("two", "DeckLink simulée (1)", "DeckLink simulée (1)", "test", 64, 36, 25,
                       api=hd_api)


def test_no_card():
    api = SimulatedDeckLinkApi(devices=[DeviceInfo(0, "x", "x", True, True)][:0])
    with pytest.raises(RuntimeError, match="aucune carte"):
        DeckLinkOutput("keyer", "", "", "auto", 1920, 1080, 25, api=api)


def test_frame_reused_while_content_static(qapp, hd_api):
    created = []
    out = DeckLinkOutput("keyer", "", "", "test", 64, 36, 25, api=hd_api)
    try:
        dev = hd_api.opened[0]
        orig = dev.create_frame
        dev.create_frame = lambda a: created.append(1) or orig(a)
        out.push(frameset(qapp, 50, serial=7))
        time.sleep(0.4)                           # ~10 images planifiées
        assert out.sent >= 10
        assert len(created) == 1                  # une seule copie pour un contenu inchangé
    finally:
        out.close()


def test_underrun_resyncs(qapp, hd_api):
    out = DeckLinkOutput("keyer", "", "", "test", 64, 36, 25, api=hd_api)
    try:
        dev = hd_api.opened[0]
        service = out._service
        out._service = lambda: None               # on gèle le thread de service
        time.sleep(0.3)                           # la carte simulée vide sa file
        assert dev.buffered() == 0
        service()
        assert out.late == 1 and dev.buffered() == out.PREROLL
        assert dev.queue[0][0] > dev.stream_time(25) - 1   # recalé dans le futur
    finally:
        out.close()
