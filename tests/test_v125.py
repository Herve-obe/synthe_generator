"""v1.2.5 : retours du protocole de test (chutier, tracé avec Maj, séquences, menu Paramètres,
barre de lecture sur MP4, décompte du média à l'antenne)."""
import time

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication

from synthe.media import FrameSeeker
from synthe.model import Folder, Project, Title, Transition, media_end
from synthe.playout import Playout
from synthe.settings import AppSettings
from synthe.ui.media_import import make_media_element

FPS, GOP, FRAMES = 25, 100, 200     # image clé toutes les 4 s, 8 s de vidéo


@pytest.fixture(scope="module")
def long_gop(tmp_path_factory):
    """MP4 MPEG-4 à images clés espacées ; l'image n a le niveau de gris n (repère de position)."""
    import av
    import numpy as np
    path = tmp_path_factory.mktemp("gop") / "gop.mp4"
    with av.open(str(path), "w") as c:
        s = c.add_stream("mpeg4", rate=FPS)
        s.width, s.height, s.pix_fmt, s.gop_size = 64, 48, "yuv420p", GOP
        s.codec_context.qmax = 2                      # qualité fixe : niveaux de gris fidèles
        for i in range(FRAMES):
            img = np.full((48, 64, 3), i, np.uint8)
            for packet in s.encode(av.VideoFrame.from_ndarray(img, format="rgb24")):
                c.mux(packet)
        for packet in s.encode():
            c.mux(packet)
    return str(path)


def level(img):
    return img.pixelColor(32, 24).red()


def shown_at(seeker, path, t, timeout=5.0):
    """Attend que l'image au temps t soit décodée (sans bloquer le fil de décodage)."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        img = seeker.frame(path, t)
        if img is not None and abs(level(img) - round(t * FPS)) <= 3:
            return img
        time.sleep(0.01)
    raise AssertionError(f"image à {t} s non décodée")


def test_titles_reorder_by_drop(win):
    bp = win.bin
    for _ in range(3):
        bp.add_title("lower")
    names = [t.name for t in bp.current_folder().titles]
    lst = bp.titles
    tops = [lst.visualItemRect(lst.item(i)).top() for i in range(lst.count())]
    assert tops == sorted(tops)                                   # grille dans l'ordre du dossier
    assert lst.drop_row(lst.visualItemRect(lst.item(2)).center()) == 2   # sur une vignette : sa place
    assert lst.drop_row(QPoint(5, lst.viewport().height() + 500)) == lst.count() - 1  # dans le vide : la fin
    lst.setCurrentRow(0)
    win.doc.set_modified(False)
    bp.move_title(0, 2)
    assert [t.name for t in bp.current_folder().titles] == names[1:3] + [names[0]] + names[3:]
    assert win.doc.modified
    assert lst.currentItem().text() == names[0]                   # la vignette glissée reste choisie
    after = [lst.visualItemRect(lst.item(i)).top() for i in range(lst.count())]
    assert [a - after[0] for a in after] == [t - tops[0] for t in tops]    # grille intacte (au défilement près)


def test_shift_draw_follows_direction(win):
    cv = win.canvas
    cv.set_tool("ellipse")
    p0 = QPoint(cv.width() // 2, cv.height() // 2)
    start = cv.to_scene(QPointF(p0))
    cv.mousePressEvent(QMouseEvent(QEvent.Type.MouseButtonPress, QPointF(p0), QPointF(p0), Qt.MouseButton.LeftButton,
                                   Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier))
    end = QPointF(p0 - QPoint(150, 60))                           # vers le haut et la gauche
    cv.mouseMoveEvent(QMouseEvent(QEvent.Type.MouseMove, end, end, Qt.MouseButton.NoButton,
                                  Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier))
    el = win.doc.selected()
    assert el.w == el.h                                           # cercle
    assert abs(el.x + el.w - start.x()) <= 1 and abs(el.y + el.h - start.y()) <= 1   # côté du tracé


def test_imported_sequence_holds(media_dir):
    el = make_media_element(str(media_dir / "seq" / "anim_0000.tga"), "sequence", 1920, 1080)
    assert media_end(el) == "hold" and not el.loop


def test_settings_in_file_menu(win):
    menus = {a.text().replace("&", ""): a.menu() for a in win.menuBar().actions()}
    found = [next(a for a in menus[m].actions() if a.text() == "Paramètres...") for m in ("Fichier", "Sorties")]
    assert found[0] is found[1] and found[0].shortcut().toString() == "Ctrl+,"


def test_frame_seeker_is_exact_and_never_blocks(qapp, long_gop):
    seeker = FrameSeeker()
    ready = []
    seeker.ready.connect(lambda: ready.append(1))
    t0 = time.perf_counter()
    assert seeker.frame(long_gop, 0.0) is None                    # rien d'attendu : la demande part
    assert time.perf_counter() - t0 < 0.05
    shown_at(seeker, long_gop, 0.0)
    for t in (6.0, 2.0, 3.0, 7.8, 0.4):                           # au-delà d'une image clé, retour, avance
        shown_at(seeker, long_gop, t)
    qapp.processEvents()
    assert ready


def test_key_before(long_gop):
    import av
    with av.open(long_gop) as c:
        s = c.streams.video[0]
        keys = [f.pts for f in c.decode(s) if f.key_frame]        # images clés réelles (décodage complet)
        for t in (3.0, 6.0, 7.9):
            target = round(t / float(s.time_base))
            assert FrameSeeker._key_before(c, s, target) == max(k for k in keys if k <= target)


def test_scrub_through_editor(win, long_gop):
    el = make_media_element(long_gop, "video", 1920, 1080)
    win.doc.add_element(el)
    win.static.scrub[el.id] = 6.0
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline and abs(level(win.static(el, 0)) - 150) > 3:
        QApplication.processEvents()
        time.sleep(0.01)
    assert abs(level(win.static(el, 0)) - 150) <= 3


def test_media_countdown(qapp, long_gop):
    el = make_media_element(long_gop, "video", 64, 48)
    el.name, el.media_in, el.media_out = "CLIP", 2.0, 6.0         # 4 s jouées
    t = Title(name="Clip", elements=[el])
    t.transition_in = Transition("cut", 0)
    p = Project(width=64, height=48, fps=FPS)
    p.folders = [Folder(name="F", titles=[t])]
    po = Playout(p, AppSettings())
    assert po.media_countdown() == ""                             # rien à l'antenne
    po.play()
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline and not po.media_countdown():
        po.tick_render()
        time.sleep(0.01)
    for _ in range(25):
        po._advance()
    assert po.media_countdown() == "CLIP -00:00:03:00"
    el.end_action, el.loop = "loop", True
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline and not po.media_countdown():
        po.tick_render()
        time.sleep(0.01)
    assert po.media_countdown() == "CLIP -00:00:03:00 (boucle)"
    po.out()
    for _ in range(2):
        po._advance()
    assert po.media_countdown() == ""
    po.clear()
