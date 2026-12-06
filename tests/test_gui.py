"""Scénario d'interface : création à la souris, couleur, annuler, médias, antenne, saisie live."""
import shutil

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLineEdit


@pytest.fixture
def win(qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    from synthe.settings import AppSettings
    from synthe.ui.main_window import MainWindow
    w = MainWindow(AppSettings(streamdeck_enabled=False, http_enabled=False, last_project=""))
    w.resize(1600, 950)
    w.show()
    QTest.qWait(100)
    yield w
    w.doc.set_modified(False)
    w.close()


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg requis")
def test_full_scenario(win, media_dir):
    from synthe.ui.media_import import make_media_element
    from synthe.ui.widgets import ColorEditor
    doc, cv = win.doc, win.canvas
    win.bin.add_title("empty")
    title = doc.current_title()
    assert title is not None and win.playout.status["cued_id"] == title.id
    # rectangle dessiné à la souris
    cv.set_tool("rect")
    f = cv.frame_rect()
    p1 = QPoint(int(f.x() + f.width() * 0.1), int(f.y() + f.height() * 0.1))
    p2 = QPoint(int(f.x() + f.width() * 0.4), int(f.y() + f.height() * 0.3))
    QTest.mousePress(cv, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, p1)
    QTest.mouseMove(cv, p2)
    QTest.mouseRelease(cv, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, p2)
    rect = doc.selected()
    assert rect.type == "rect" and 500 < rect.w < 650 and cv.tool == "select"
    # couleur RGB + transparence depuis le panneau
    ce = win.element_panel.findChildren(ColorEditor)[0]
    ce.spins[0].setValue(10)
    ce.alpha_spin.setValue(50)
    assert rect.fill[0] == 10 and rect.fill[3] == 128
    doc.undo()
    assert title.elements[0].fill == [0, 90, 180, 230]
    doc.redo()
    # médias + texte
    for path, kind in ((media_dir / "alpha.mov", "video"), (media_dir / "seq" / "anim_0000.tga", "sequence"),
                       (media_dir / "logo.png", "image")):
        doc.add_element(make_media_element(str(path), kind, 1920, 1080))
    cv.set_tool("text")
    QTest.mouseClick(cv, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     QPoint(int(f.x() + f.width() * 0.1), int(f.y() + f.height() * 0.8)))
    assert doc.selected().type == "text"
    # PLAY puis saisie live
    win.playout.execute("play")
    QTest.qWait(300)
    assert win.playout.on_air() and win.playout.program_title() is title
    le = [x for x in win.live.findChildren(QLineEdit) if x.text() == "Texte"][0]
    QTest.keyClicks(le, " live")
    assert title.text_elements()[0].text == "Texte live"
    QTest.qWait(100)
    assert win.monitor.key.image is not None and win.monitor.fill.image is not None
    win.playout.execute("out")
    QTest.qWait(600)
    assert not win.playout.on_air()


def test_v12_interface(win, tmp_path):
    """Outils Minuteur et QR code, panneaux, mire, minuteur au clavier, import tableau,
    paramètres PVW, sauvegarde de secours."""
    from synthe.autosave import AutoSaver
    from synthe.ui.data_import import DataImportDialog
    from synthe.ui.settings_dialog import SettingsDialog
    doc, cv = win.doc, win.canvas
    win.bin.add_title("empty")
    title = doc.current_title()
    f = cv.frame_rect()
    for tool, frac in (("timer", 0.2), ("qrcode", 0.6)):
        win.tool_actions[tool].trigger()
        QTest.mouseClick(cv, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                         QPoint(int(f.x() + f.width() * frac), int(f.y() + f.height() * 0.3)))
        assert doc.selected().type == tool and cv.tool == "select"
        QTest.qWait(50)
    timer, qr = title.elements[-2], title.elements[-1]
    assert timer.type == "timer" and qr.type == "qrcode" and qr.w == 300
    # panneau QR : modification du contenu
    from PySide6.QtWidgets import QPlainTextEdit
    te = win.element_panel.findChildren(QPlainTextEdit)[0]
    te.setPlainText("https://example.org/sondage")
    assert qr.text == "https://example.org/sondage"
    doc.select(timer.id)
    assert any(b.title() == "Minuteur" for b in win.element_panel.findChildren(
        __import__("PySide6.QtWidgets", fromlist=["QGroupBox"]).QGroupBox))
    # antenne + minuteur A au clavier (F9)
    timer.timer_channel = "A"
    win.playout.timers.get("A").reset()
    win.playout.timers.get("A").running = False
    win.playout.execute("play")
    QTest.keyClick(win, Qt.Key.Key_F9)
    QTest.qWait(50)
    assert win.playout.timers.get("A").running
    QTest.keyClick(win, Qt.Key.Key_F9, Qt.KeyboardModifier.ShiftModifier)
    win.playout.timer_command("pause", "A")
    # mire depuis le menu
    win.pattern_actions["key_ramp"].trigger()
    QTest.qWait(150)
    assert win.playout.pattern == "key_ramp" and "MIRE" in win.monitor.lbl_state.text()
    win.pattern_actions[None].trigger()
    assert win.playout.pattern is None
    # import d'un tableau à partir du bandeau de démonstration
    csv = tmp_path / "plateau.csv"
    csv.write_text("NOM;FONCTION\nAnne;Régie\nBruno;Son\n", encoding="utf-8")
    tpl = next(t for t in win.doc.project.all_titles() if t.find_by_name("FONCTION"))
    dlg = DataImportDialog(win, win.doc.project, tpl.id)
    dlg.path.setText(str(csv))
    dlg._load()
    assert dlg.headers == ["NOM", "FONCTION"] and len(dlg.mapping()) == 2
    dlg._accept()
    assert [t.name for t in dlg.folder.titles] == ["Anne", "Bruno"]
    dlg.close()
    # paramètres : onglet PVW présent, application sans erreur
    sd = SettingsDialog(win, win.settings, win.doc.project)
    tabs = sd.findChildren(__import__("PySide6.QtWidgets", fromlist=["QTabWidget"]).QTabWidget)[0]
    assert "Preview (PVW)" in [tabs.tabText(i) for i in range(tabs.count())]
    sd.autosave.setValue(30)
    sd.apply()
    assert win.settings.autosave_interval == 30
    sd.close()
    # sauvegarde de secours
    win.autosaver = AutoSaver(str(tmp_path / "cfg"))
    win._autosave_dirty = True
    assert win.autosave()
    assert (tmp_path / "cfg" / "autosave" / "recovery.synthe").exists()
    assert not win.autosave()                     # rien de nouveau : pas de réécriture
