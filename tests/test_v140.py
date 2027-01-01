"""v1.4.0 : touches Stream Deck configurables par modèle, touches DOSSIER et TITRE (accès direct,
nom de touche enregistré avec le projet), pages, molettes du Stream Deck + et + XL."""
import numpy as np
import pytest

from tests.test_playout import make_project
from titrocast.model import Title
from titrocast.playout import Playout
from titrocast.settings import DECK_MODELS, TRANSPORT, AppSettings, default_layout


@pytest.fixture
def control(monkeypatch):
    """StreamDeckControl branché sur un Stream Deck factice choisi par son nombre de touches ;
    les commandes envoyées sont relevées dans control.sent."""
    from StreamDeck.DeviceManager import DeviceManager

    from titrocast.control.http_api import CommandBridge
    from titrocast.control.streamdeck_control import StreamDeckControl

    def make(keys=15, layout_for=default_layout):
        bridge = CommandBridge()
        sd = StreamDeckControl(bridge, layout_for, 60)
        sd.sent = []
        bridge.command.connect(lambda action, kw: sd.sent.append((action, kw)))
        sd._use(next(d for d in DeviceManager(transport="dummy").enumerate() if d.key_count() == keys))
        return sd
    return make


# ------------------------------------------------------------------ dispositions
@pytest.mark.parametrize(("rows", "cols"), [(r, c) for _n, r, c in DECK_MODELS])
def test_default_layouts(rows, cols):
    layout = default_layout(rows, cols)
    roles = [layout.get(str(i), "none") for i in range(rows * cols)]
    functions = [a for a, _k in TRANSPORT][:cols]
    assert roles[:len(functions)] == functions                    # ligne des fonctions essentielles
    if rows >= 3:
        assert roles[cols:2 * cols] == ["folder_key"] * cols      # une ligne de dossiers
    assert roles[-cols:] == ["title_key"] * cols                  # titres du dossier en cours


def test_layout_saved_per_key_count(tmp_path, monkeypatch):
    monkeypatch.setenv("TITROCAST_CONFIG_DIR", str(tmp_path))
    s = AppSettings()
    assert s.deck_layout(3, 5) == default_layout(3, 5)
    s.streamdeck_layouts = {"15": {"0": "out"}}
    s.save()
    s = AppSettings.load()
    assert s.deck_layout(3, 5) == {"0": "out"} and s.deck_layout(4, 8) == default_layout(4, 8)


# ------------------------------------------------------------------ nom de touche (projet)
def test_deck_label_saved_with_project(tmp_path):
    t = Title(name="Jean Dupont, directeur")
    assert t.deck_name() == "Jean Dupont, directeur"
    t.deck_label = "DUPONT"
    assert Title.from_dict(t.to_dict()).deck_name() == "DUPONT"
    p = make_project()
    p.folders[0].titles[0].deck_label = "OUVERTURE"
    path = str(tmp_path / "p.tcast")
    p.save(path)
    from titrocast.model import Project
    assert Project.load(path).folders[0].titles[0].deck_label == "OUVERTURE"


def test_title_panel_edits_deck_label(win):
    win.bin.add_title("empty")
    panel = win.title_panel
    panel.deck.setText("  INVITÉ  ")
    panel.deck.editingFinished.emit()
    t = win.doc.current_title()
    assert t.deck_label == "INVITÉ" and win.doc.modified
    assert [t.id, "INVITÉ"] in win.playout.status["titles"]      # touches du Stream Deck à jour


# ------------------------------------------------------------------ accès direct au titre
def test_take_id_goes_on_air_once(qapp):
    po = Playout(make_project(), AppSettings())
    a3 = po.project.folders[0].titles[2]                          # transition d'entrée : fondu 4 images
    assert po.execute("take", id=a3.id)
    first = po.program
    assert first.title is a3 and first.phase == "in"              # avec sa transition d'entrée
    assert po.execute("take", id=a3.id)
    assert po.program is first                                    # déjà à l'antenne : rien
    b1 = po.project.folders[1].titles[0]
    po.execute("take", id=b1.id)
    assert po.program.title is b1 and po.status["folder_index"] == 1
    assert po.status["titles"] == [[b1.id, "B1"]] and po.status["folders"] == ["A", "B"]
    assert not po.execute("take", id="inconnu")


def test_cue_navigation_never_takes(qapp):
    po = Playout(make_project(), AppSettings(navigate_takes=True))
    po.play()
    on_air = po.program
    po.execute("cue_next")
    assert po.cue_index == 1 and po.program is on_air             # molette : attente seulement
    po.execute("cue_previous")
    assert po.cue_index == 0


def test_remote_take_command(win):
    import json
    import urllib.request

    from PySide6.QtTest import QTest

    from tests.test_control import free_port
    from titrocast.control.http_api import HttpControl
    win.bin.add_title("empty")
    title = win.doc.current_title()
    title_id = title.id
    port = free_port()
    http = HttpControl(win.bridge, lambda: win.playout.status, "127.0.0.1", port)
    http.start()
    try:
        base = f"http://127.0.0.1:{port}/api"
        titles = json.loads(urllib.request.urlopen(f"{base}/status", timeout=3).read())["titles"]
        assert [title_id, title.name] in titles                       # identifiants pour Companion
        urllib.request.urlopen(f"{base}/take?id={title_id}", timeout=3)
        for _ in range(300):                                          # commande relayée au fil de l'interface
            if win.playout.program_title_id() == title_id:
                break
            QTest.qWait(10)
        assert win.playout.program_title_id() == title_id
    finally:
        http.close()


# ------------------------------------------------------------------ touches DOSSIER et TITRE
def test_title_and_folder_keys(control, qapp):
    po = Playout(make_project(), AppSettings())
    sd = control(15)                                              # MK.2 : fonctions, dossiers, titres
    a = [t.id for t in po.project.folders[0].titles]
    po.execute("take", id=a[0])
    po.cue(0, 1)
    sd.update(po.status)
    names = [sd._resolve(k)[0] for k in range(10, 15)]
    assert names[:3] == [("A1", (220, 30, 30), ""), ("A2", (30, 190, 80), ""), ("A3", (40, 40, 40), "")]
    assert names[3:] == [None, None]                              # pas de titre : touche vide
    sd._on_key(None, 12, True)
    assert sd.sent == [("take", {"id": a[2]})]
    assert sd._resolve(5)[0][0] == "A" and sd._resolve(6)[0][0] == "B" and sd._resolve(7)[0] is None
    sd._on_key(None, 6, True)
    sd._on_key(None, 5, True)                                     # dossier en cours : attente gardée
    sd._on_key(None, 0, True)
    sd._on_key(None, 0, False)                                    # relâchement : rien
    assert sd.sent[1:] == [("cue", {"folder": 1, "title": 0}), ("cue", {"folder": 0, "title": 1}), ("play", {})]


def test_more_titles_than_keys_pages(control, qapp):
    p = make_project()
    p.folders[0].titles = [Title(name=f"T{i}") for i in range(12)]
    po = Playout(p, AppSettings())
    sd = control(15)                                              # 5 touches TITRE : 4 titres par page
    sd.update(po.status)
    labels = [sd._resolve(k)[0][0] for k in range(10, 15)]
    assert labels == ["T0", "T1", "T2", "T3", "AUTRES TITRES"]
    assert sd._resolve(14)[0][2] == "page 1/3"
    sd._on_key(None, 14, True)
    assert sd.sent[-1] == ("cue", {"folder": 0, "title": 4})      # page suivante : attente au 1er titre
    po.cue(0, 9)
    sd.update(po.status)                                         # la page suit le titre en attente
    assert [sd._resolve(k)[0][0] for k in range(10, 14)] == ["T8", "T9", "T10", "T11"]
    sd._on_key(None, 14, True)
    assert sd.sent[-1] == ("cue", {"folder": 0, "title": 0})      # dernière page : retour au début


def test_layout_follows_plugged_model(control):
    sd = control(32)                                              # XL : disposition 32 touches
    assert sd.key_map == {int(k): a for k, a in default_layout(4, 8).items()}
    custom = control(15, lambda rows, cols: {"0": "title_key", "1": "out"})
    assert custom.key_map == {0: "title_key", 1: "out"} and custom._groups["title_key"] == [0]


def test_dials(control):
    from StreamDeck.Devices.StreamDeck import DialEventType
    sd = control(8)                                               # Neo ou + : molettes gérées si présentes
    for dial, event, value in ((0, DialEventType.TURN, 2), (0, DialEventType.TURN, -1),
                               (1, DialEventType.TURN, 1), (1, DialEventType.TURN, -3),
                               (0, DialEventType.PUSH, True), (0, DialEventType.PUSH, False),
                               (1, DialEventType.PUSH, True), (3, DialEventType.TURN, 1)):
        sd._on_dial(None, dial, event, value)
    assert [a for a, _kw in sd.sent] == ["folder_next", "folder_previous", "cue_next", "cue_previous",
                                         "out", "play"]


@pytest.mark.parametrize("keys", [15, 8, 36])
def test_long_title_fits_key(control, monkeypatch, keys):
    from StreamDeck.ImageHelpers import PILHelper

    from titrocast.control.streamdeck_control import key_font
    monkeypatch.setattr(PILHelper, "to_native_key_format", lambda _deck, img: img)
    key_font.cache_clear()
    sd = control(keys)
    for label in ("Jean-Philippe de la Fontaine, directeur général", "AUTRES DOSSIERS", "A"):
        img = np.asarray(sd._key_image(label, (0, 0, 0), "page 2/3" if "AUTRES" in label else ""))
        assert img[:, :2].max() == 0 and img[:, -2:].max() == 0, label   # rien ne touche le bord
        assert img.max() > 0
    key_font.cache_clear()


# ------------------------------------------------------------------ paramètres
def test_settings_grid_per_model(qapp, win):
    from PySide6.QtWidgets import QPushButton

    from titrocast.ui.settings_dialog import SettingsDialog
    s = AppSettings(streamdeck_enabled=False, http_enabled=False)
    dlg = SettingsDialog(win, s, win.doc.project, deck_keys=32)
    assert dlg.sd_model.currentData() == (4, 8) and len(dlg.sd_keys) == 32   # modèle branché en premier
    dlg.sd_model.setCurrentIndex(0)                               # MK.2
    assert len(dlg.sd_keys) == 15
    dlg.sd_keys[14].setCurrentIndex(dlg.sd_keys[14].findData("out"))
    dlg.sd_model.setCurrentIndex(2)                               # + : 8 touches, puis retour
    dlg.sd_model.setCurrentIndex(0)
    assert dlg.sd_keys[14].currentData() == "out"                 # modification gardée
    dlg.apply()
    assert s.streamdeck_layouts == {"15": {**default_layout(3, 5), "14": "out"}}
    next(b for b in dlg.findChildren(QPushButton) if b.text() == "Disposition par défaut").click()
    dlg.apply()
    assert s.streamdeck_layouts == {}                             # identique au défaut : rien d'enregistré
