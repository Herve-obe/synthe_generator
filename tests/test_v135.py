"""v1.3.5 (retours d'exploitation) : réglages appliqués sans couper les sorties inchangées, NDI ouvert
sans bloquer l'interface, Stream Deck détecté et repris automatiquement, découpe IN / OUT repliée."""
import threading
import time

import pytest

from tests.test_control import free_port
from tests.test_v124 import Clock, Factory, FakeOutput, logs, make  # noqa: F401  (logs : fixture)
from titrocast.outputs.supervisor import RETRY_FIRST, Slot


def wait_for(cond, timeout=3.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline and not cond():
        time.sleep(0.01)
    return cond()


# ------------------------------------------------------------------ superviseur
def test_unchanged_outputs_stay_open(qapp):
    po, sup = make()
    screen, ndi, sdi = Factory(), Factory(), Factory()
    sup.configure([Slot("Écran FILL", screen, spec=("DP-1",)), Slot("NDI", ndi, spec=("TC", "alpha")),
                   Slot("SDI", sdi, spec=("keyer",))])
    first_screen = screen.made[0]
    ndi2 = Factory()
    sup.configure([Slot("Écran FILL", screen, spec=("DP-1",)), Slot("NDI", ndi2, spec=("TC", "both"))])
    assert len(screen.made) == 1 and not first_screen.closed          # écran jamais coupé
    assert ndi.made[0].closed and sdi.made[0].closed                  # NDI modifié, SDI retiré
    assert po.sinks == [first_screen, ndi2.made[0]]


def test_relaunch_retries_only_faulty_outputs(qapp):
    clock = Clock()
    po, sup = make(clock)
    good, bad = Factory(), Factory(broken=True)
    slots = [Slot("NDI", good, spec=("TC",)), Slot("SDI", bad, spec=("keyer",))]
    sup.configure(slots)
    bad.broken = False
    sup.retry_now()                                                   # Sorties > Relancer les sorties
    sup.configure([Slot("NDI", good, spec=("TC",)), Slot("SDI", bad, spec=("keyer",))])
    sup.check()
    assert len(good.made) == 1 and not good.made[0].closed and po.sinks == [good.made[0], bad.made[0]]
    assert clock.t < RETRY_FIRST                                      # essai immédiat, sans attendre


def test_async_open_failure_logged_once(qapp, logs):  # noqa: F811
    clock = Clock()
    po, sup = make(clock)
    f = Factory()
    sup.configure([Slot("NDI", f)])
    for _ in range(4):                                                # échec découvert après l'ouverture
        f.made[-1].error = "NDI indisponible (runtime absent) : réinstaller TitroCast"
        sup.check()
        clock.t = sup.slots[0].retry_at
        sup.check()
    text = logs()
    assert text.count("runtime absent") == 1 and "en panne" not in text and "rétablie" not in text


# ------------------------------------------------------------------ NDI
def test_ndi_opens_without_blocking(qapp, monkeypatch):
    from titrocast.outputs import ndi_output
    release = threading.Event()

    def slow_missing_runtime():                                       # chargement du runtime : long
        release.wait(5)
        return "runtime absent"
    monkeypatch.setattr(ndi_output, "ndi_error", slow_missing_runtime)
    start = time.perf_counter()
    out = ndi_output.NdiOutput("TC", "alpha", 320, 180, 25)
    assert time.perf_counter() - start < 0.1                          # l'interface n'attend pas
    assert "ouverture en cours" in out.describe() and out.fault() == ""
    release.set()
    assert not out.ready(5)
    assert out.fault() == "NDI indisponible (runtime absent) : réinstaller TitroCast"
    out.close()


# ------------------------------------------------------------------ fenêtre principale
class FakeScreen(FakeOutput):
    """Sortie écran sans écran réel (plateforme de test sans nom d'écran)."""

    def __init__(self, _kind, _name):
        super().__init__()


def test_settings_change_keeps_screen_and_http(win, monkeypatch):
    from titrocast.ui import main_window
    monkeypatch.setattr(main_window, "ScreenOutput", FakeScreen)
    win.settings.screen_fill = "HDMI-1"
    win.settings.http_enabled, win.settings.http_port = True, free_port()
    win.apply_outputs()
    win.apply_controls()
    screen, http = win.playout.sinks[0], win.http
    win.settings.ndi_name = "Autre nom"                               # réglage d'une autre sortie
    win.settings.streamdeck_brightness = 30
    win.apply_outputs()
    win.apply_controls()
    assert win.playout.sinks[0] is screen and not screen.closed and win.http is http
    win.retry_outputs()
    assert win.playout.sinks[0] is screen
    win.settings.screen_fill = ""
    win.apply_outputs()
    assert screen.closed and screen not in win.playout.sinks


def test_visu_follows_settings_changes(win):
    """Retour du 21/12 : la visu FILL / KEY doit suivre l'antenne après toute modification des sorties."""
    from PySide6.QtTest import QTest

    def visu_updates():
        before = win.monitor._serial
        win.playout.mark_dirty()
        QTest.qWait(300)
        return win.monitor._serial != before
    win.playout.start()
    assert visu_updates()
    for name, value in (("ndi_enabled", True), ("ndi_mode", "both"), ("pvw_ndi", True), ("ndi_enabled", False),
                        ("pvw_ndi", False), ("shaped_fill", False)):
        setattr(win.settings, name, value)
        win.apply_outputs()
        win.apply_controls()
        assert visu_updates(), name
    p = win.doc.project
    p.width, p.height, p.fps = 3840, 2160, 50
    win.playout.start()
    win.apply_outputs()
    assert visu_updates()


# ------------------------------------------------------------------ Stream Deck
class FakeManager:
    """Remplace DeviceManager : les Stream Deck « branchés » sont ceux de la liste plugged."""
    plugged: list = []

    def enumerate(self):
        return list(self.plugged)


@pytest.fixture
def fake_usb(monkeypatch):
    import StreamDeck.DeviceManager as dm
    from StreamDeck.ImageHelpers import PILHelper

    from titrocast.control import streamdeck_control
    deck = next(d for d in dm.DeviceManager(transport="dummy").enumerate() if d.key_count() == 15)
    monkeypatch.setattr(dm, "DeviceManager", FakeManager)
    monkeypatch.setattr(streamdeck_control, "SCAN_PERIOD", 0.05)
    monkeypatch.setattr(PILHelper, "to_native_key_format", lambda _deck, img: img)
    FakeManager.plugged = []
    deck.drawn = []
    deck.plugged = True
    monkeypatch.setattr(deck, "set_key_image", lambda key, img: deck.drawn.append(key))
    monkeypatch.setattr(deck, "connected", lambda: deck.plugged)
    return deck


def test_streamdeck_plugged_later_then_replugged(qapp, fake_usb, logs):  # noqa: F811
    from titrocast.control.http_api import CommandBridge
    from titrocast.control.streamdeck_control import StreamDeckControl
    from titrocast.settings import DEFAULT_STREAMDECK_KEYS
    sd = StreamDeckControl(CommandBridge(), DEFAULT_STREAMDECK_KEYS, 60)
    sd.start()
    try:
        assert wait_for(lambda: "aucun Stream Deck" in sd.state)
        FakeManager.plugged = [fake_usb]                              # premier branchement
        assert wait_for(lambda: sd.deck is fake_usb)
        assert wait_for(lambda: len(fake_usb.drawn) == fake_usb.key_count())
        fake_usb.drawn.clear()
        sd.update({"on_air": False})
        time.sleep(0.2)
        assert fake_usb.drawn == []                                   # rien n'a changé : rien redessiné
        sd.update({"on_air": True})
        assert wait_for(lambda: fake_usb.drawn == [0])                # seule la touche PLAY passe au rouge
        fake_usb.plugged, FakeManager.plugged = False, []             # débranché
        assert wait_for(lambda: sd.deck is None and "débranché" in sd.state)
        fake_usb.plugged, FakeManager.plugged = True, [fake_usb]      # rebranché
        assert wait_for(lambda: sd.deck is fake_usb)
    finally:
        sd.close()
    text = logs()
    assert text.count("connecté : ") == 2 and "débranché : le rebrancher" in text


# ------------------------------------------------------------------ lecteur vidéo allégé
def test_trim_section_folded(win, media_dir):
    from PySide6.QtWidgets import QPushButton, QToolButton

    from titrocast.ui.media_import import make_media_element
    win.bin.add_title("empty")
    el = make_media_element(str(media_dir / "logo.png"), "image", 1920, 1080)
    el.type, el.path = "sequence", str(media_dir / "seq" / "anim_0000.tga")
    win.doc.add_element(el)
    win.doc.select(el.id)
    panel = win.element_panel
    fold = next(b for b in panel.findChildren(QToolButton) if b.text().startswith("Découpe IN / OUT"))
    buttons = {b.text(): b for b in panel.findChildren(QPushButton)}
    assert fold.text() == "Découpe IN / OUT : fichier entier" and not fold.isChecked()
    assert buttons["Lecture"].isVisible() and not buttons["Marquer IN"].isVisible()
    fold.click()
    assert buttons["Marquer IN"].isVisible()
    el.media_in = 0.2
    panel.sync()
    assert fold.text().startswith("Découpe IN / OUT : 00:00:00:05 à ")
    win.doc.select(None)
    win.doc.select(el.id)                                             # dépliée : le reste pour la session
    assert next(b for b in panel.findChildren(QToolButton) if b.text().startswith("Découpe")).isChecked()
