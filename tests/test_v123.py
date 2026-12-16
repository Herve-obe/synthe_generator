"""v1.2.3 : préparation des sorties optimisée, indicateur de charge, chargement à l'usage."""
import os
import subprocess
import sys
import threading
import time

import numpy as np
import pytest
from PySide6.QtGui import QImage

from titrocast import frames
from titrocast.frames import FrameSet


def random_premultiplied(w=64, h=36, seed=1) -> QImage:
    """Image ARGB32 prémultipliée aléatoire mais valide (chaque composante <= alpha)."""
    rng = np.random.default_rng(seed)
    a = rng.integers(0, 256, (h, w), dtype=np.uint16)
    a[:, :4] = 0
    a[:, 4:8] = 255
    rgb = (rng.integers(0, 256, (h, w, 3), dtype=np.uint16) * a[..., None] // 255)
    arr = np.dstack([rgb[..., 2], rgb[..., 1], rgb[..., 0], a]).astype(np.uint8)  # B, G, R, A
    return QImage(arr.tobytes(), w, h, w * 4, QImage.Format.Format_ARGB32_Premultiplied).copy()


def reference(img: QImage, shaped: bool):
    """Calcul de référence, volontairement naïf (version 1.2.2)."""
    def grab(im):
        return np.frombuffer(im.constBits(), np.uint8, im.sizeInBytes()).reshape(im.height(), im.width(), 4).copy()
    pre = grab(img)
    straight = grab(img.convertToFormat(QImage.Format.Format_ARGB32))
    black = pre.copy()
    black[..., 3] = 255
    fill = black if shaped else straight.copy()
    fill[..., 3] = 255
    key = np.repeat(pre[..., 3:4], 4, axis=2)
    key[..., 3] = 255
    return pre, straight, black, fill, key


@pytest.mark.parametrize("parallel", [False, True])
@pytest.mark.parametrize("shaped", [True, False])
def test_conversions_match_reference(qapp, monkeypatch, shaped, parallel):
    if parallel:   # force le découpage en bandes même sur une petite image
        monkeypatch.setattr(frames, "PARALLEL_FROM", 0)
    img = random_premultiplied()
    fs = FrameSet(img, 1, shaped)
    pre, straight, black, fill, key = reference(img, shaped)
    assert np.array_equal(fs.premultiplied(), pre)
    assert np.array_equal(fs.straight_bgra(), straight)
    assert np.array_equal(fs.premultiplied_over_black(), black)
    assert np.array_equal(fs.fill_bgra(), fill)
    assert np.array_equal(fs.key_bgra(), key)
    assert fs.key_bgra().shape == (36, 64, 4) and fs.key_bgra().dtype == np.uint8


def test_computed_once_and_shared(qapp):
    fs = FrameSet(random_premultiplied(), 1, True)
    # shaped : le FILL est exactement l'image composée sur noir, sans second calcul
    assert np.shares_memory(fs.fill_bgra(), fs.premultiplied_over_black())
    assert np.shares_memory(fs.key_bgra(), fs.key_bgra())
    assert np.shares_memory(fs.premultiplied(), np.frombuffer(fs.program.constBits(), np.uint8))
    # NDI (cyndilib) exige des tableaux inscriptibles
    assert fs.straight_bgra().flags.writeable and fs.key_bgra().flags.writeable


def test_threads_share_one_result(qapp, monkeypatch):
    """Plusieurs sorties (fils NDI, DeckLink) demandent la même déclinaison en même temps."""
    calls = []
    real = frames._key
    monkeypatch.setattr(frames, "_key", lambda s, o: (calls.append(1), real(s, o)))
    fs = FrameSet(random_premultiplied(320, 180), 1)
    results, start = [], threading.Barrier(6)

    def worker():
        start.wait()
        results.append(fs.key_bgra())

    threads = [threading.Thread(target=worker) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(5)
    assert len(results) == 6 and len(calls) == 1
    assert all(r is results[0] or np.shares_memory(r, results[0]) for r in results)


def test_load_and_skipped_frames(qapp):
    from titrocast.model import demo_project
    from titrocast.playout import Playout
    from titrocast.settings import AppSettings
    po = Playout(demo_project(), AppSettings())
    po._clock.start()
    time.sleep(0.3)                           # 7 images dues à 25 i/s : au-delà de 5, on saute
    po._on_timer()
    load, skipped = po.take_load()
    assert load > 0 and skipped >= 5
    assert po.take_load() == (0.0, 0)        # remis à zéro à chaque lecture


def test_load_indicator(win):
    win._show_load(0.25, 0)
    assert win.load_lbl.text() == "Charge 25 %" and "#3a8a3a" in win.load_lbl.styleSheet()
    win._show_load(0.9, 0)
    assert "#c77800" in win.load_lbl.styleSheet()
    win._show_load(0.5, 3)
    assert "3 image(s) sautée(s)" in win.load_lbl.text() and "#c4161c" in win.load_lbl.styleSheet()
    assert "désactiver les sorties" in win.load_lbl.toolTip()


def test_heavy_modules_load_on_demand():
    """Démarrage léger : NDI, Stream Deck, vidéo, DeckLink COM et Excel ne sont pas chargés."""
    code = ("import sys\nfrom PySide6.QtWidgets import QApplication\napp = QApplication([])\n"
            "import titrocast.ui.main_window\n"
            "print(sorted(m for m in ('cyndilib', 'StreamDeck', 'PIL', 'av', 'comtypes', 'openpyxl')"
            " if m in sys.modules))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True,
                         cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})
    assert out.stdout.strip() == "[]", out.stdout + out.stderr
    from titrocast.outputs.ndi_output import ndi_error
    assert isinstance(ndi_error(), str)     # chargé à la demande, résultat mis en cache


def test_views_keep_their_image_alive(qapp):
    """Une sortie peut garder un tableau plus longtemps que le FrameSet : aucune mémoire libérée."""
    import gc
    key = FrameSet(random_premultiplied(), 1).key_bgra()
    straight = FrameSet(random_premultiplied(), 1).straight_bgra()
    gc.collect()
    junk = [random_premultiplied(seed=i) for i in range(20)]   # réutiliserait la mémoire libérée
    assert junk and key[0, 0, 0] == 0 and key[0, 5, 0] == 255 and straight[0, 5, 3] == 255
