"""v1.3.4 : images des sorties recyclées d'une image à l'autre (plus de pages neuves à chaque image)."""
import gc

import numpy as np
import pytest

from tests.test_v123 import random_premultiplied, reference
from titrocast import frames
from titrocast.frames import FrameSet


@pytest.fixture
def recycler(monkeypatch):
    """Recyclage forcé même sur les petites images de test, dans un recycleur neuf."""
    fresh = frames._Recycler()
    monkeypatch.setattr(frames, "RECYCLE_FROM", 0)
    monkeypatch.setattr(frames, "_recycler", fresh)
    return fresh


def address(px: np.ndarray) -> int:
    return px.__array_interface__["data"][0]


@pytest.mark.parametrize("parallel", [False, True])
@pytest.mark.parametrize("shaped", [True, False])
def test_recycled_conversions_match_reference(qapp, recycler, monkeypatch, shaped, parallel):
    if parallel:
        monkeypatch.setattr(frames, "PARALLEL_FROM", 0)
    for seed in (1, 2, 3):   # trois images : les suivantes réutilisent les images des précédentes
        img = random_premultiplied(seed=seed)
        fs = FrameSet(img, seed, shaped)
        pre, straight, black, fill, key = reference(img, shaped)
        assert np.array_equal(fs.straight_bgra(), straight)
        assert np.array_equal(fs.premultiplied_over_black(), black)
        assert np.array_equal(fs.fill_bgra(), fill)
        assert np.array_equal(fs.key_bgra(), key)
        assert np.array_equal(fs.premultiplied(), pre)   # la source n'est jamais modifiée
        del fs
        gc.collect()
    assert recycler._free   # des images ont bien été rendues puis reprises


def test_image_reused_after_last_view(qapp, recycler):
    px = recycler.pixels(recycler.take(64, 36))
    first = address(px)
    view = px[10:20]
    del px
    assert not recycler._free          # une vue vit encore : l'image n'est pas rendue
    del view
    assert len(recycler._free) == 1
    assert address(recycler.pixels(recycler.take(64, 36))) == first


def test_keep_limit_and_size_change(qapp, recycler):
    held = [recycler.pixels(recycler.take(64, 36)) for _ in range(frames.RECYCLE_KEEP + 3)]
    del held
    assert len(recycler._free) == frames.RECYCLE_KEEP
    other = recycler.pixels(recycler.take(32, 18))
    assert not recycler._free          # changement de taille : les anciennes images sont libérées
    assert other.shape == (18, 32)


def test_small_images_not_recycled(qapp, monkeypatch):
    fresh = frames._Recycler()
    monkeypatch.setattr(frames, "_recycler", fresh)
    fs = FrameSet(random_premultiplied(), 1, False)
    fs.fill_bgra(), fs.key_bgra(), fs.straight_bgra()
    del fs
    assert fresh._size is None and not fresh._free


def test_recycled_outputs_writeable(qapp, recycler):
    fs = FrameSet(random_premultiplied(), 1, False)
    for px in (fs.straight_bgra(), fs.fill_bgra(), fs.key_bgra()):
        assert px.flags.writeable and px.flags.c_contiguous
