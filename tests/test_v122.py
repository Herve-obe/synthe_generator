"""v1.2.2 : lecture des vidéos et séquences (points IN / OUT, fin de lecture)."""
import shutil
import time

import pytest

from titrocast.model import Element, Folder, Project, Title, Transition, media_end

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg requis")


def alpha(img, x=10, y=10):
    return img.pixelColor(x, y).alpha()


def wait_get(vs, t, timeout=3.0):
    """VideoSource.get avec le temps de décoder (le lecteur décode dans un thread)."""
    deadline = time.monotonic() + timeout
    img = None
    while time.monotonic() < deadline:
        img = vs.get(t, wait=0.2)
        if img is not None and (vs._frames and vs._frames[-1][0] >= t or vs._eof):
            return vs.get(t, wait=0.2)
    return img


def test_old_projects_keep_their_loop_setting():
    v_loop = Element.from_dict({"type": "video", "path": "a.mov", "loop": True})
    v_once = Element.from_dict({"type": "video", "path": "a.mov", "loop": False})
    assert media_end(v_loop) == "loop" and v_loop.loop
    assert media_end(v_once) == "hold" and not v_once.loop
    txt = Element.from_dict({"type": "text", "text": "x"})
    assert txt.end_action == ""                    # sans objet pour un texte
    v = Element.from_dict(Element(type="video", end_action="out", media_in=1, media_out=2).to_dict())
    assert (v.end_action, v.loop, v.media_in, v.media_out) == ("out", False, 1.0, 2.0)


def test_timecode():
    from titrocast.media import timecode
    assert timecode(0, 25) == "00:00:00:00"
    assert timecode(61.48, 25) == "00:01:01:12"
    assert timecode(3600 + 2.5, 50) == "01:00:02:25"


@needs_ffmpeg
def test_video_frame_at(media_dir):
    from titrocast.media import video_frame_at
    # alpha.mov : alpha = 120 x temps (s), 2 s à 25 i/s
    assert abs(alpha(video_frame_at(str(media_dir / "alpha.mov"), 1.0)) - 120) <= 6
    assert alpha(video_frame_at(str(media_dir / "alpha.mov"), 0.0)) <= 6


@needs_ffmpeg
def test_video_in_out_hold(media_dir):
    from titrocast.media import VideoSource
    vs = VideoSource(str(media_dir / "alpha.mov"), loop=False, start=1.0, end=1.5)
    try:
        assert abs(alpha(wait_get(vs, 0.0)) - 120) <= 6         # démarre au point IN
        assert not vs.finished(0.2)
        last = wait_get(vs, 1.2)                                 # au-delà du point OUT
        assert abs(alpha(last) - 1.46 * 120) <= 8                # dernière image tenue (1,46 s)
        assert vs.finished(1.2)
    finally:
        vs.close()


@needs_ffmpeg
def test_video_in_out_loop(media_dir):
    from titrocast.media import VideoSource
    vs = VideoSource(str(media_dir / "alpha.mov"), loop=True, start=1.0, end=1.5)
    try:
        # 0,6 s après le départ = 0,1 s après le retour au point IN
        assert abs(alpha(wait_get(vs, 0.6)) - 1.1 * 120) <= 8
        assert not vs.finished(5.0)
    finally:
        vs.close()


def test_sequence_in_out(media_dir):
    from titrocast.media import ImageSequenceSource
    seq = ImageSequenceSource(str(media_dir / "seq" / "anim_0000.tga"))
    # 10 images, alpha = 25 x index ; à 10 i/s, IN 0,2 s (image 2), OUT 0,6 s (image 6)
    assert seq.span(10, 0.2, 0.6) == (2, 4)
    assert alpha(seq.frame_at(0.0, 10, False, 0.2, 0.6), 1, 1) == 50
    assert alpha(seq.frame_at(1.0, 10, False, 0.2, 0.6), 1, 1) == 125      # tenue image 5
    assert alpha(seq.frame_at(0.5, 10, True, 0.2, 0.6), 1, 1) == 75        # boucle : image 3
    assert seq.finished(0.4, 10, 0.2, 0.6) and not seq.finished(0.3, 10, 0.2, 0.6)


@needs_ffmpeg
def test_hide_and_auto_out(qapp, media_dir):
    from titrocast.media import LiveMediaResolver, StaticMediaResolver
    from titrocast.playout import Playout
    from titrocast.settings import AppSettings
    path = str(media_dir / "alpha.mov")
    # disparition : plus d'image une fois le point OUT dépassé
    res = LiveMediaResolver(StaticMediaResolver())
    hide = Element(type="video", path=path, end_action="hide", media_in=1.5, w=320, h=180)
    try:
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline and res(hide, 0.0) is None:   # première image, sans attente
            time.sleep(0.01)
        assert res(hide, 0.0) is not None
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline and not res.finished(hide, 1.0):
            res(hide, 1.0)
            time.sleep(0.05)
        assert res(hide, 1.0) is None
    finally:
        res.close()
    # sortie automatique du titre à la fin du média
    p = Project(width=320, height=180, fps=25)
    t = Title(name="Clip", elements=[Element(type="video", name="CLIP", path=path, end_action="out",
                                             media_in=1.6, w=320, h=180)])
    t.transition_in = Transition("cut", 0)
    t.transition_out = Transition("cut", 0)
    p.folders = [Folder(name="F", titles=[t])]
    po = Playout(p, AppSettings())
    po.play()
    assert po.on_air()
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline and po.on_air():
        po.tick_render()
        po._advance()
        time.sleep(0.02)
    assert not po.on_air()
    po.clear()


@needs_ffmpeg
def test_playback_bar(qapp, media_dir, tmp_path, monkeypatch):
    """Barre de lecture des propriétés : défilement, marquage IN / OUT, fin de lecture."""
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QComboBox, QPushButton, QSlider

    from titrocast.settings import AppSettings
    from titrocast.ui.main_window import MainWindow
    from titrocast.ui.media_import import make_media_element
    w = MainWindow(AppSettings(streamdeck_enabled=False, http_enabled=False, last_project=""))
    try:
        w.show()
        w.bin.add_title("empty")
        el = make_media_element(str(media_dir / "alpha.mov"), "video", 1920, 1080)
        assert media_end(el) == "hold"                          # import : lecture unique
        w.doc.add_element(el)
        w.doc.select(el.id)
        QTest.qWait(50)
        panel = w.element_panel
        slider = [s for s in panel.findChildren(QSlider) if s.toolTip().startswith("Barre de lecture")][0]
        buttons = {b.text(): b for b in panel.findChildren(QPushButton)}
        slider.setValue(800)                                    # curseur à 0,8 s
        assert abs(w.static.scrub[el.id] - 0.8) < 1e-6
        deadline = time.monotonic() + 5                         # image décodée hors de l'interface
        while time.monotonic() < deadline and abs(alpha(w.static(el, 0)) - 96) > 6:
            time.sleep(0.01)
        assert abs(alpha(w.static(el, 0)) - 96) <= 6            # image affichée = 0,8 s
        buttons["Marquer IN"].click()
        slider.setValue(1600)
        buttons["Marquer OUT"].click()
        assert (round(el.media_in, 3), round(el.media_out, 3)) == (0.8, 1.6)
        combo = [c for c in panel.findChildren(QComboBox)
                 if c.findData("out") >= 0][0]
        combo.setCurrentIndex(combo.findData("loop"))
        assert media_end(el) == "loop" and el.loop
        # lecture d'essai : le curseur avance depuis le point IN
        buttons["Aller à IN"].click()
        buttons["Lecture"].click()
        QTest.qWait(300)
        assert slider.value() > 800
        buttons["Lecture"].click()
        buttons["Effacer"].click()
        assert (el.media_in, el.media_out) == (0.0, 0.0)
        w.doc.select(None)                                      # changement de sélection
        assert el.id not in w.static.scrub
    finally:
        w.doc.set_modified(False)
        w.close()
