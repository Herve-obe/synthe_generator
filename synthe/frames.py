"""Extraction KEY / FILL à partir de l'image programme (ARGB32 prémultipliée).

Rappel broadcast :
- FILL : l'image couleur. "Shaped" (prémultipliée) = déjà multipliée par l'alpha,
  bords propres sur un keyer réglé en "shaped / premultiplied". "Unshaped" = couleur
  pleine, à utiliser avec un keyer réglé en "unshaped / linear".
- KEY : l'alpha converti en luminance (blanc = opaque, noir = transparent).
Sur un mélangeur, le réglage du keyer DOIT correspondre au type de fill envoyé.
"""
from __future__ import annotations

from typing import Optional

import numpy as np
from PySide6.QtGui import QImage


def qimage_bgra(img: QImage) -> np.ndarray:
    """Copie d'une QImage 32 bits en ndarray (h, w, 4) ordre mémoire BGRA (little-endian)."""
    w, h = img.width(), img.height()
    bpl = img.bytesPerLine()
    buf = np.frombuffer(img.constBits(), dtype=np.uint8, count=bpl * h)
    return buf.reshape(h, bpl // 4, 4)[:, :w, :].copy()


class FrameSet:
    """Une image programme et ses déclinaisons, calculées à la demande puis mises en cache."""

    def __init__(self, program: QImage, serial: int, shaped_fill: bool = True):
        self.program = program          # ARGB32 prémultiplié
        self.serial = serial            # change quand le contenu change
        self.shaped_fill = shaped_fill
        self._premult: Optional[np.ndarray] = None
        self._straight: Optional[np.ndarray] = None
        self._fill: Optional[np.ndarray] = None
        self._key: Optional[np.ndarray] = None

    @property
    def width(self) -> int:
        return self.program.width()

    @property
    def height(self) -> int:
        return self.program.height()

    def premultiplied(self) -> np.ndarray:
        if self._premult is None:
            self._premult = qimage_bgra(self.program)
        return self._premult

    def straight_bgra(self) -> np.ndarray:
        """BGRA non prémultiplié (format attendu par NDI pour la vidéo avec alpha)."""
        if self._straight is None:
            img = self.program.convertToFormat(QImage.Format.Format_ARGB32)
            self._straight = qimage_bgra(img)
        return self._straight

    def premultiplied_over_black(self) -> np.ndarray:
        """Image composée sur fond noir, opaque (preview). Le prémultiplié EST la
        composition sur noir : il suffit de forcer l'alpha."""
        a = self.premultiplied().copy()
        a[..., 3] = 255
        return a

    def fill_bgra(self) -> np.ndarray:
        """FILL opaque (alpha forcé à 255)."""
        if self._fill is None:
            src = self.premultiplied() if self.shaped_fill else self.straight_bgra()
            fill = src.copy()
            fill[..., 3] = 255
            self._fill = fill
        return self._fill

    def key_bgra(self) -> np.ndarray:
        """KEY : alpha recopié sur R, G et B (niveaux de gris), alpha 255."""
        if self._key is None:
            a = self.premultiplied()[..., 3]
            key = np.empty(a.shape + (4,), dtype=np.uint8)
            key[..., 0] = a
            key[..., 1] = a
            key[..., 2] = a
            key[..., 3] = 255
            self._key = key
        return self._key


def bgra_to_qimage(arr: np.ndarray) -> QImage:
    """ndarray BGRA (h, w, 4) -> QImage RGB32 (copie)."""
    arr = np.ascontiguousarray(arr)
    h, w = arr.shape[:2]
    return QImage(arr.data, w, h, w * 4, QImage.Format.Format_RGB32).copy()
