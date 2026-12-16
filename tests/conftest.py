import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# réglages, journaux et sauvegardes de secours des tests : jamais dans le profil réel
os.environ["TITROCAST_CONFIG_DIR"] = tempfile.mkdtemp(prefix="titrocast-tests-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import QApplication  # noqa: E402


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


@pytest.fixture
def win(qapp, tmp_path, monkeypatch):
    """Fenêtre principale, sans Stream Deck ni API HTTP, réglages dans un dossier temporaire."""
    from PySide6.QtTest import QTest

    from titrocast.settings import AppSettings
    from titrocast.ui.main_window import MainWindow
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    w = MainWindow(AppSettings(streamdeck_enabled=False, http_enabled=False, last_project=""))
    w.resize(1600, 950)
    w.show()
    QTest.qWait(100)
    yield w
    w.doc.set_modified(False)
    w.close()


@pytest.fixture(scope="session")
def media_dir(tmp_path_factory):
    """Génère des médias de test : PNG alpha, séquence TGA (RLE), MOV ProRes 4444 alpha."""
    from PIL import Image
    d = tmp_path_factory.mktemp("media")
    # PNG 200x100 : moitié gauche rouge opaque, moitié droite transparente
    arr = np.zeros((100, 200, 4), np.uint8)
    arr[:, :100] = (255, 0, 0, 255)
    Image.fromarray(arr, "RGBA").save(d / "logo.png")
    # séquence TGA 10 images (RLE), alpha = 25 * index
    seq = d / "seq"
    seq.mkdir()
    for i in range(10):
        a = np.zeros((64, 64, 4), np.uint8)
        a[..., 1] = 255
        a[..., 3] = 25 * i
        Image.fromarray(a, "RGBA").save(seq / f"anim_{i:04d}.tga", compression="tga_rle")
    # MOV ProRes 4444 avec alpha via ffmpeg (alpha croissant)
    mov = d / "alpha.mov"
    if shutil.which("ffmpeg"):
        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi",
            "-i", "color=c=blue:s=320x180:r=25:d=2,format=rgba,geq=r='0':g='0':b='255':a='min(255,T*120)'",
            "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", str(mov)],
            check=True)
    return d


@pytest.fixture(scope="session")
def long_gop(tmp_path_factory):
    """MP4 MPEG-4, 64 x 48, 25 i/s, 8 s, image clé toutes les 4 s ; l'image n a le niveau de gris n
    (repère de position)."""
    import av
    path = tmp_path_factory.mktemp("gop") / "gop.mp4"
    with av.open(str(path), "w") as c:
        s = c.add_stream("mpeg4", rate=25)
        s.width, s.height, s.pix_fmt, s.gop_size = 64, 48, "yuv420p", 100
        s.codec_context.qmax = 2                      # qualité fixe : niveaux de gris fidèles
        for i in range(200):
            img = np.full((48, 64, 3), i, np.uint8)
            for packet in s.encode(av.VideoFrame.from_ndarray(img, format="rgb24")):
                c.mux(packet)
        for packet in s.encode():
            c.mux(packet)
    return str(path)
