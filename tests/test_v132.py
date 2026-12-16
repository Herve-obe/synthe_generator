"""v1.3.2 : icône et logo de TitroCast (fenêtres, exécutable, installeur, À propos, télécommande web)."""
import urllib.request
from pathlib import Path

from PySide6.QtGui import QIcon, QImage
from PySide6.QtWidgets import QMessageBox

from tests.test_control import free_port
from titrocast import ICON, LOGO
from titrocast.control.http_api import CommandBridge, HttpControl

ROOT = Path(__file__).parent.parent


def test_resources(qapp):
    sizes = {s.width() for s in QIcon(str(ICON)).availableSizes()}
    assert {16, 32, 48, 256} <= sizes                    # barre des tâches, explorateur, grandes icônes
    logo = QImage(str(LOGO))
    assert not logo.isNull() and logo.hasAlphaChannel()  # fond transparent
    assert logo.width() > 3 * logo.height()


def test_build_uses_icon():
    """Exécutable, ressources embarquées et installeur : la même icône partout."""
    workflow = (ROOT / ".github/workflows/build-windows.yml").read_text(encoding="utf-8")
    assert "--icon titrocast/resources/TitroCast.ico" in workflow
    assert '--add-data "titrocast/resources;titrocast/resources"' in workflow
    iss = (ROOT / "installer/TitroCast.iss").read_text(encoding="utf-8")
    assert "SetupIconFile=..\\titrocast\\resources\\TitroCast.ico" in iss
    assert "TitroCast.Projet\\DefaultIcon" in iss         # fichiers .titrocast avec l'icône


def test_remote_favicon(qapp):
    port = free_port()
    http = HttpControl(CommandBridge(), dict, "127.0.0.1", port)
    http.start()
    try:
        r = urllib.request.urlopen(f"http://127.0.0.1:{port}/favicon.ico", timeout=3)
        assert r.headers["Content-Type"].startswith("image/x-icon")
        assert r.read() == ICON.read_bytes()
    finally:
        http.close()


def test_about_shows_logo(win, monkeypatch):
    shown = []
    monkeypatch.setattr(QMessageBox, "exec", lambda box: shown.append(box.text()))
    win._about()
    assert "<img src='file://" in shown[0] and shown[0].count("logo.png") == 1
    assert "TitroCast 1." in shown[0]
