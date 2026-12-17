"""Extraction KEY / FILL à partir de l'image programme (ARGB32 prémultipliée).

Rappel broadcast :
- FILL : l'image couleur. "Shaped" (prémultipliée) = déjà multipliée par l'alpha,
  bords propres sur un keyer réglé en "shaped / premultiplied". "Unshaped" = couleur
  pleine, à utiliser avec un keyer réglé en "unshaped / linear".
- KEY : l'alpha converti en luminance (blanc = opaque, noir = transparent).
Sur un mélangeur, le réglage du keyer DOIT correspondre au type de fill envoyé.

Performance : chaque pixel est traité comme un entier 32 bits (0xAARRGGBB), sans copie
de l'image source ; en UHD le travail est réparti par bandes sur plusieurs cœurs
(numpy libère le GIL). Chaque déclinaison n'est calculée que si une sortie la demande.
Les images des déclinaisons sont recyclées d'une image de sortie à l'autre : sans cela,
Windows et macOS fournissent à chaque image des pages mémoire neuves, remises à zéro
(8 Mo par déclinaison en 1080p, 33 Mo en 2160p), plus coûteuses que le calcul lui-même.
"""
from __future__ import annotations

import os
import threading
import weakref
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PySide6.QtGui import QImage

OPAQUE = np.uint32(0xFF000000)
GREY = np.uint32(0x010101)          # recopie d'un octet sur B, G et R
BUDGET_MS = {1080: 8.0, 2160: 20.0}   # charte : préparation des sorties par image, à 25 i/s
PARALLEL_FROM = 4_000_000           # pixels : au-delà (UHD), calcul réparti sur les cœurs
RECYCLE_FROM = 262_144              # pixels (1 Mio) : en dessous (vignettes), allocation ordinaire
RECYCLE_KEEP = 6                    # images libres gardées : FILL, KEY et NDI alpha de deux images
PREMULTIPLIED, STRAIGHT = QImage.Format.Format_ARGB32_Premultiplied, QImage.Format.Format_ARGB32
_WORKERS = max(1, min(4, os.cpu_count() or 1))
_pool = ThreadPoolExecutor(_WORKERS, thread_name_prefix="frames") if _WORKERS > 1 else None


class _ImageBuffer:
    """Tampon d'une QImage pour numpy : la mémoire de QImage.bits() ne retient pas l'image,
    ce porteur la garde vivante tant qu'un tableau ou une vue l'utilise (PEP 688)."""
    __slots__ = ("image", "__weakref__")

    def __init__(self, image: QImage):
        self.image = image

    def __buffer__(self, _flags):
        return self.image.bits()


def _pixels(img: QImage) -> np.ndarray:
    """Vue (h, w) uint32 sur les pixels d'une QImage 32 bits, sans copie.
    Une image 32 bits n'a pas de remplissage de ligne (bytesPerLine = 4 x largeur)."""
    return np.frombuffer(_ImageBuffer(img), dtype=np.uint32).reshape(img.height(), img.width())


class _Recycler:
    """Images 32 bits d'une seule taille (celle du projet), rendues au recyclage quand plus aucune
    vue ne les utilise. Un changement de taille libère celles de l'ancienne. Verrou réentrant :
    le ramasse-miettes peut rendre une image pendant take(), dans le même fil."""

    def __init__(self):
        self._lock = threading.RLock()
        self._size: tuple[int, int] | None = None
        self._free: list[QImage] = []

    def take(self, w: int, h: int) -> QImage:
        with self._lock:
            if (w, h) != self._size:
                self._size, self._free = (w, h), []
            return self._free.pop() if self._free else QImage(w, h, PREMULTIPLIED)

    def pixels(self, image: QImage) -> np.ndarray:
        """Vue uint32 sur une image prise au recyclage ; l'image y retourne avec la dernière vue."""
        holder = _ImageBuffer(image)
        weakref.finalize(holder, self._give_back, image)
        return np.frombuffer(holder, dtype=np.uint32).reshape(image.height(), image.width())

    def _give_back(self, image: QImage):
        with self._lock:
            if (image.width(), image.height()) == self._size and len(self._free) < RECYCLE_KEEP:
                self._free.append(image)


_recycler = _Recycler()


def _bgra(px: np.ndarray) -> np.ndarray:
    """Vue (h, w, 4) uint8 dans l'ordre mémoire BGRA (little-endian) d'un tableau uint32."""
    return px.view(np.uint8).reshape(px.shape + (4,))


def _opaque(src, out):
    np.bitwise_or(src, OPAQUE, out=out)


def _key(src, out):
    np.right_shift(src, 24, out=out)
    np.multiply(out, GREY, out=out)
    np.bitwise_or(out, OPAQUE, out=out)


def _run(fn, src: np.ndarray, out: np.ndarray):
    """fn(src, out) sur toute l'image, par bandes en parallèle si elle est grande."""
    if _pool is None or src.size < PARALLEL_FROM:
        fn(src, out)
    else:
        step = -(-src.shape[0] // _WORKERS)
        list(_pool.map(lambda y: fn(src[y:y + step], out[y:y + step]), range(0, src.shape[0], step)))


def _copy(src, out):
    np.copyto(out, src)


def _apply(fn, src: np.ndarray) -> np.ndarray:
    """Nouvelle déclinaison out = fn(src), dans une image recyclée si elle est grande."""
    if src.size < RECYCLE_FROM:
        out = np.empty_like(src)
    else:
        out = _recycler.pixels(_recycler.take(src.shape[1], src.shape[0]))
    _run(fn, src, out)
    return out


def _unpremultiply(src: np.ndarray, program: QImage) -> np.ndarray:
    """Pixels non prémultipliés, convertis par Qt (arrondis de référence) dans une image recyclée
    si elle est grande : copie du programme, puis conversion sur place (même taille de pixel)."""
    if src.size < RECYCLE_FROM:
        return _pixels(program.convertToFormat(STRAIGHT))
    image = _recycler.take(program.width(), program.height())
    image.reinterpretAsFormat(PREMULTIPLIED)
    _run(_copy, src, _pixels(image))
    image.convertTo(STRAIGHT)
    return _recycler.pixels(image)


class FrameSet:
    """Une image programme et ses déclinaisons, calculées à la demande puis mises en cache.
    Partagé entre les fils des sorties : le verrou évite de calculer deux fois la même chose."""

    def __init__(self, program: QImage, serial: int, shaped_fill: bool = True):
        self.program = program          # ARGB32 prémultiplié, jamais modifié ensuite
        self.serial = serial            # change quand le contenu change
        self.shaped_fill = shaped_fill
        self._lock = threading.RLock()   # réentrant : une déclinaison en appelle une autre
        self._cache: dict[str, np.ndarray] = {}

    @property
    def width(self) -> int:
        return self.program.width()

    @property
    def height(self) -> int:
        return self.program.height()

    def _get(self, name: str, make) -> np.ndarray:
        with self._lock:
            arr = self._cache.get(name)
            if arr is None:
                arr = self._cache[name] = make()
            return arr

    def _premult_px(self) -> np.ndarray:
        return self._get("premult", lambda: _pixels(self.program))

    def _straight_px(self) -> np.ndarray:
        return self._get("straight", lambda: _unpremultiply(self._premult_px(), self.program))

    def premultiplied(self) -> np.ndarray:
        """BGRA prémultiplié (vue directe sur l'image programme)."""
        return _bgra(self._premult_px())

    def straight_bgra(self) -> np.ndarray:
        """BGRA non prémultiplié (format attendu par NDI pour la vidéo avec alpha)."""
        return _bgra(self._straight_px())

    def premultiplied_over_black(self) -> np.ndarray:
        """Image composée sur fond noir, opaque (preview). Le prémultiplié EST la
        composition sur noir : il suffit de forcer l'alpha."""
        return _bgra(self._get("black", lambda: _apply(_opaque, self._premult_px())))

    def fill_bgra(self) -> np.ndarray:
        """FILL opaque : shaped = composé sur noir, unshaped = couleur pleine."""
        if self.shaped_fill:
            return self.premultiplied_over_black()
        return _bgra(self._get("fill", lambda: _apply(_opaque, self._straight_px())))

    def key_bgra(self) -> np.ndarray:
        """KEY : alpha recopié sur R, G et B (niveaux de gris), alpha 255."""
        return _bgra(self._get("key", lambda: _apply(_key, self._premult_px())))


def bgra_to_qimage(arr: np.ndarray) -> QImage:
    """ndarray BGRA (h, w, 4) -> QImage RGB32 (copie)."""
    arr = np.ascontiguousarray(arr)
    h, w = arr.shape[:2]
    return QImage(arr.data, w, h, w * 4, QImage.Format.Format_RGB32).copy()
