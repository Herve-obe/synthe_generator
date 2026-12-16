"""v1.2.8 : chaque média commence par l'image de son point IN, sans figer l'antenne ;
préchargement des vidéos du prochain titre."""
import time

from titrocast.model import Folder, Project, Title, Transition
from titrocast.playout import Playout
from titrocast.settings import AppSettings
from titrocast.ui.media_import import make_media_element

FPS = 25


def level(fs):
    return fs.program.pixelColor(32, 24).red()


def make_playout(path, media_in=2.0, titles=1):
    """Projet 64 x 48 : `titles` titres, chacun avec la vidéo long_gop à partir de media_in."""
    p = Project(width=64, height=48, fps=FPS)
    ts = []
    for i in range(titles):
        el = make_media_element(path, "video", 64, 48)
        el.media_in = media_in
        t = Title(name=f"Clip {i}", elements=[el])
        t.transition_in = Transition("cut", 0)
        ts.append(t)
    p.folders = [Folder(name="F", titles=ts)]
    return Playout(p, AppSettings())


def wait(cond, timeout=5.0):
    deadline = time.monotonic() + timeout
    while not cond():
        assert time.monotonic() < deadline, "délai dépassé"
        time.sleep(0.01)


def test_prerolled_take_starts_at_in_point(qapp, long_gop):
    po = make_playout(long_gop)
    po.cue(0, 0)                                          # mise en attente : décodage du point IN
    title_id, resolver = po._preroll
    vs = next(iter(resolver._videos.values()))
    wait(lambda: vs.ready)
    time.sleep(0.2)
    assert len(vs._frames) <= 2                           # préchargement : quelques images, pas 0,5 s
    po.play()
    assert po.program.resolver is resolver and po._preroll is None   # repris par l'antenne
    shown = []
    for _ in range(4):                                    # cadence de l'antenne : avancer puis rendre
        po._advance()
        shown.append(level(po.tick_render()))
        time.sleep(0.04)
    assert abs(shown[0] - 50) <= 2                        # première image = point IN (2 s = image 50)
    assert all(abs(shown[i + 1] - shown[i] - 1) <= 2 for i in range(3))   # puis image par image
    po.clear()


def test_cold_take_never_blocks(qapp, long_gop):
    po = make_playout(long_gop, media_in=6.0)             # IN loin de l'image clé, rien de préchargé
    po.play()
    first = None
    deadline = time.monotonic() + 5
    while first is None:
        assert time.monotonic() < deadline
        po._advance()
        start = time.perf_counter()
        fs = po.tick_render()
        assert time.perf_counter() - start < 0.03          # jamais d'attente du décodeur à l'antenne
        if po.program.shown:
            first = level(fs)
        else:
            assert po.program.media_frame == 0             # horloge du média tenue au point IN
        time.sleep(0.01)
    assert abs(first - 150) <= 2                           # 6 s = image 150
    po.clear()


def test_preroll_follows_next_take(qapp, long_gop):
    po = make_playout(long_gop, titles=3)
    t0, t1, t2 = po.project.folders[0].titles
    po.cue(0, 1)
    assert po._preroll[0] == t1.id
    po.play()                                             # mode PowerPoint : NEXT prendra le titre 3
    assert po._preroll[0] == t2.id
    po.settings.navigate_takes = False
    po.cue(0, 1)                                          # titre en attente déjà à l'antenne
    assert po._preroll is None
    t0.elements.clear()
    po.cue(0, 0)                                          # titre sans vidéo : rien à précharger
    assert po._preroll is None
    po.clear()
