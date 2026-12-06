"""Sorties écran plein écran KEY et FILL.

Chaque sortie est une fenêtre sans bordure, plein écran, sur l'écran choisi
(sortie GPU HDMI/DP -> convertisseur HDMI/SDI -> entrées key et fill du mélangeur).
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QPainter
from PySide6.QtWidgets import QWidget

from ..frames import bgra_to_qimage


def screen_label(screen) -> str:
    g = screen.geometry()
    return f"{screen.name()} ({g.width()}x{g.height()} @ {g.x()},{g.y()})"


def find_screen(name: str):
    for s in QGuiApplication.screens():
        if s.name() == name:
            return s
    return None


class ScreenOutput(QWidget):
    def __init__(self, kind: str, screen_name: str):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
                         | Qt.WindowType.WindowStaysOnTopHint)
        assert kind in ("fill", "key", "pvw")
        self.kind = kind
        self.screen_name = screen_name
        self.setWindowTitle(f"Sortie {kind.upper()}")
        self.setCursor(Qt.CursorShape.BlankCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)
        self._image = None
        self._serial = -1
        screen = find_screen(screen_name)
        if screen is None:
            raise RuntimeError(f"Écran introuvable : {screen_name}")
        self.setGeometry(screen.geometry())
        self.show()
        if self.windowHandle():
            self.windowHandle().setScreen(screen)
        self.setGeometry(screen.geometry())

    def __repr__(self):
        return f"Écran {self.kind.upper()} ({self.screen_name})"

    def push(self, frameset):
        if frameset.serial == self._serial:
            return
        self._serial = frameset.serial
        if self.kind == "pvw":
            arr = frameset.premultiplied_over_black()   # preview : titre sur fond noir
        else:
            arr = frameset.fill_bgra() if self.kind == "fill" else frameset.key_bgra()
        self._image = bgra_to_qimage(arr)
        self.update()

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.fillRect(self.rect(), Qt.GlobalColor.black)
        if self._image is not None:
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            p.drawImage(self.rect(), self._image)
        p.end()
