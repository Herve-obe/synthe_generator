"""Ingest des médias : PNG/TGA avec alpha, séquences d'images TGA, vidéos MOV avec alpha.

- Images fixes : Pillow (gère tous les TGA : RLE, origine haut/bas, 16/24/32 bits)
  avec repli sur QImage.
- Séquences : détection automatique des fichiers numérotés, cache LRU + préchargement
  dans un pool de threads.
- Vidéos : décodage PyAV (FFmpeg) dans un thread dédié, conversion RGBA pour
  conserver la couche alpha (ProRes 4444, QuickTime Animation, PNG, HAP Alpha selon build).
"""
from __future__ import annotations

import os
import re
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List, Optional

import numpy as np
from PySide6.QtGui import QImage

from .model import media_end

IMAGE_EXT = {".png", ".tga", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}
VIDEO_EXT = {".mov", ".mp4", ".mkv", ".avi", ".webm", ".mxf", ".m4v"}

_SEQ_RE = re.compile(r"^(.*?)(\d+)(\.[A-Za-z0-9]+)$")


# ------------------------------------------------------------------ conversions
def rgba_array_to_qimage(arr: np.ndarray) -> QImage:
    """ndarray (h, w, 4) RGBA non prémultiplié -> QImage ARGB32 prémultiplié."""
    arr = np.ascontiguousarray(arr)
    h, w = arr.shape[:2]
    img = QImage(arr.data, w, h, w * 4, QImage.Format.Format_RGBA8888)
    # convertToFormat copie les données : l'image ne dépend plus du tableau numpy
    return img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)


def load_image(path: str) -> QImage:
    """Charge une image (alpha conservé) en ARGB32 prémultiplié."""
    try:
        from PIL import Image
        with Image.open(path) as im:
            im = im.convert("RGBA")
            arr = np.asarray(im)
        return rgba_array_to_qimage(arr)
    except Exception:
        img = QImage(path)
        if img.isNull():
            raise IOError(f"Image illisible : {path}")
        return img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)


# ------------------------------------------------------------------- séquences
def find_sequence(path: str) -> List[str]:
    """Retourne la liste triée des fichiers d'une séquence d'images.

    `path` peut être un dossier (toutes les images numérotées du dossier, groupe
    le plus long) ou n'importe quel fichier de la séquence (ex. logo_0001.tga).
    """
    if not path:
        return []
    if os.path.isdir(path):
        groups: Dict[tuple, list] = {}
        for name in os.listdir(path):
            m = _SEQ_RE.match(name)
            if m and os.path.splitext(name)[1].lower() in IMAGE_EXT:
                key = (m.group(1), m.group(3).lower())
                groups.setdefault(key, []).append((int(m.group(2)), name))
        if not groups:
            return []
        best = max(groups.values(), key=len)
        return [os.path.join(path, n) for _, n in sorted(best)]
    directory, name = os.path.split(path)
    m = _SEQ_RE.match(name)
    if not m:
        return [path] if os.path.exists(path) else []
    prefix, ext = m.group(1), m.group(3).lower()
    frames = []
    for other in os.listdir(directory or "."):
        mo = _SEQ_RE.match(other)
        if mo and mo.group(1) == prefix and mo.group(3).lower() == ext:
            frames.append((int(mo.group(2)), other))
    return [os.path.join(directory, n) for _, n in sorted(frames)]


class ImageSequenceSource:
    """Séquence d'images indexée, avec cache LRU et préchargement asynchrone."""

    _pool = ThreadPoolExecutor(max_workers=max(2, (os.cpu_count() or 4) // 2))

    def __init__(self, path: str, cache_frames: int = 96):
        self.path = path
        self.frames = find_sequence(path)
        self.cache_frames = cache_frames
        self._cache: "OrderedDict[int, QImage]" = OrderedDict()
        self._pending: Dict[int, object] = {}
        self._lock = threading.Lock()

    @property
    def frame_count(self) -> int:
        return len(self.frames)

    def _load(self, idx: int) -> QImage:
        img = load_image(self.frames[idx])
        with self._lock:
            self._cache[idx] = img
            self._cache.move_to_end(idx)
            while len(self._cache) > self.cache_frames:
                self._cache.popitem(last=False)
            self._pending.pop(idx, None)
        return img

    def frame(self, idx: int, prefetch: int = 8) -> Optional[QImage]:
        n = self.frame_count
        if n == 0:
            return None
        idx = max(0, min(n - 1, idx))
        with self._lock:
            img = self._cache.get(idx)
            if img is not None:
                self._cache.move_to_end(idx)
            fut = self._pending.get(idx)
        if img is None:
            img = fut.result() if fut is not None else self._load(idx)
        # préchargement des images suivantes (avec bouclage)
        for k in range(1, prefetch + 1):
            j = (idx + k) % n
            with self._lock:
                if j in self._cache or j in self._pending:
                    continue
                self._pending[j] = self._pool.submit(self._load, j)
        return img

    def span(self, fps: float, start: float = 0.0, end: float = 0.0):
        """(première image, nombre d'images) entre les points IN et OUT (secondes)."""
        n = self.frame_count
        i0 = max(0, min(n - 1, int(round(start * fps)))) if n else 0
        i1 = min(n, int(round(end * fps))) if end > 0 else n
        return i0, max(1, i1 - i0)

    def frame_at(self, t: float, fps: float, loop: bool,
                 start: float = 0.0, end: float = 0.0) -> Optional[QImage]:
        if self.frame_count == 0:
            return None
        i0, length = self.span(fps, start, end)
        idx = int(t * fps + 1e-6)
        idx = idx % length if loop else min(idx, length - 1)
        return self.frame(i0 + idx)

    def finished(self, t: float, fps: float, start: float = 0.0, end: float = 0.0) -> bool:
        """Vrai quand la lecture (sans boucle) a dépassé la dernière image."""
        _, length = self.span(fps, start, end)
        return self.frame_count > 0 and int(t * fps + 1e-6) >= length


# ---------------------------------------------------------------------- vidéo
def probe_video(path: str) -> dict:
    import av
    with av.open(path) as c:
        s = c.streams.video[0]
        rate = float(s.average_rate) if s.average_rate else 25.0
        dur = float(s.duration * s.time_base) if s.duration else (
            c.duration / 1e6 if c.duration else 0.0)
        return {"width": s.codec_context.width, "height": s.codec_context.height,
                "fps": rate, "duration": dur, "codec": s.codec_context.name,
                "pix_fmt": s.codec_context.pix_fmt}


def timecode(seconds: float, fps: float = 25.0) -> str:
    """hh:mm:ss:ii (ii = image dans la seconde) à la cadence du média."""
    base = max(1, int(round(fps)))
    n = int(round(max(0.0, seconds) * fps))
    sec, fr = divmod(n, base)
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}:{fr:02d}"


def video_frame_at(path: str, t: float) -> Optional[QImage]:
    """Image affichée au temps t (s depuis le début du fichier) : recherche de l'image clé
    précédente puis décodage jusqu'à t. Rapide pour les codecs intra (ProRes, Animation)."""
    import av
    with av.open(path) as c:
        s = c.streams.video[0]
        tb = float(s.time_base) if s.time_base else 1 / 25
        start = float(s.start_time * s.time_base) if s.start_time else 0.0
        half = 0.5 / float(s.average_rate or 25)
        if t > 0:
            c.seek(int((t + start) / tb), stream=s)
        last = None
        for frame in c.decode(s):
            ft = (frame.pts if frame.pts is not None else 0) * tb - start
            if ft > t + half and last is not None:
                break
            last = frame
            if abs(ft - t) <= half:
                break
        return rgba_array_to_qimage(last.to_ndarray(format="rgba")) if last is not None else None


def video_first_frame(path: str) -> Optional[QImage]:
    import av
    with av.open(path) as c:
        for frame in c.decode(video=0):
            return rgba_array_to_qimage(frame.to_ndarray(format="rgba"))
    return None


class VideoSource:
    """Lecteur vidéo à décodage anticipé (thread) indexé sur le temps.

    get(t) renvoie l'image correspondant au temps t (secondes depuis le départ).
    Si t revient en arrière (re-prise d'antenne), le lecteur se repositionne au début.
    start / end : points IN et OUT dans le fichier (s) ; end = 0 : jusqu'à la fin.
    Sans boucle, la dernière image est tenue une fois le point OUT atteint.
    """

    AHEAD = 0.5  # secondes décodées à l'avance

    def __init__(self, path: str, loop: bool = True, start: float = 0.0, end: float = 0.0):
        import av  # noqa: F401 (vérifie la présence de PyAV)
        self.path = path
        self.loop = loop
        self.start = max(0.0, start)
        self.end = end if end > self.start else 0.0
        self.frame_dur = 1 / 25
        self._frames: List[tuple] = []  # (temps, QImage)
        self._cond = threading.Condition()
        self._want_t = 0.0
        self._reset = False
        self._running = True
        self._eof = False
        self.error: Optional[str] = None
        self._thread = threading.Thread(target=self._run, daemon=True,
                                        name=f"video:{os.path.basename(path)}")
        self._thread.start()

    def close(self):
        with self._cond:
            self._running = False
            self._cond.notify_all()

    def _run(self):
        import av
        try:
            container = av.open(self.path)
            stream = container.streams.video[0]
            stream.thread_type = "AUTO"
            tb = float(stream.time_base) if stream.time_base else 1 / 25
            start = float(stream.start_time * stream.time_base) if stream.start_time else 0.0
        except Exception as exc:  # fichier absent / codec inconnu
            self.error = str(exc)
            return
        loop_offset = 0.0
        last_t = 0.0
        frame_dur = self.frame_dur = 1.0 / float(stream.average_rate or 25)

        def from_in():
            """Décodeur repositionné sur le point IN."""
            if self.start > 0:
                container.seek(int((self.start + start) / tb), stream=stream)
            else:
                container.seek(0, stream=stream)
            return container.decode(stream)

        decoder = from_in()
        while True:
            with self._cond:
                while self._running and not self._reset and (
                        self._eof or (self._frames and
                                      self._frames[-1][0] > self._want_t + self.AHEAD)):
                    self._cond.wait(0.05)
                if not self._running:
                    break
                if self._reset:
                    self._reset = False
                    self._eof = False
                    self._frames.clear()
                    loop_offset = 0.0
                    decoder = from_in()
            try:
                frame = next(decoder)
                file_t = (frame.pts if frame.pts is not None else 0) * tb - start
                if file_t < self.start - frame_dur / 2:
                    continue                     # avant le point IN (après recherche d'image clé)
                if self.end and file_t >= self.end - frame_dur / 2:
                    raise StopIteration          # point OUT atteint
            except StopIteration:
                if self.loop:
                    loop_offset = last_t + frame_dur
                    decoder = from_in()
                    continue
                with self._cond:
                    self._eof = True
                continue
            except Exception as exc:
                self.error = str(exc)
                with self._cond:
                    self._eof = True
                continue
            t = file_t - self.start + loop_offset
            last_t = t
            img = rgba_array_to_qimage(frame.to_ndarray(format="rgba"))
            with self._cond:
                self._frames.append((t, img))
                # on garde une petite marge derrière le temps demandé
                while len(self._frames) > 2 and self._frames[1][0] <= self._want_t - 0.2:
                    self._frames.pop(0)
                self._cond.notify_all()
        container.close()

    def finished(self, t: float) -> bool:
        """Vrai quand la lecture sans boucle a dépassé la dernière image (point OUT)."""
        with self._cond:
            return (not self.loop and self._eof and bool(self._frames)
                    and t >= self._frames[-1][0] + self.frame_dur - 1e-6)

    def get(self, t: float, wait: float = 0.08) -> Optional[QImage]:
        deadline = time.monotonic() + wait
        with self._cond:
            if self._frames and t < self._frames[0][0] - 1e-3:
                self._reset = True  # retour au début
            self._want_t = t
            self._cond.notify_all()
            while True:
                best = None
                for ft, img in self._frames:
                    if ft <= t + 1e-4:
                        best = img
                    else:
                        break
                ready = self._frames and (self._frames[-1][0] >= t or self._eof)
                if (best is not None and ready) or self.error:
                    return best
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return best if best is not None else (
                        self._frames[0][1] if self._frames else None)
                self._cond.wait(remaining)


# --------------------------------------------------------- résolveurs de média
class StaticMediaResolver:
    """Pour l'éditeur et les vignettes : image fixe / première image (mise en cache)."""

    SCRUB_CACHE = 8   # images de défilement gardées (1080p RGBA : environ 8 Mo chacune)

    def __init__(self):
        self._cache: Dict[tuple, Optional[QImage]] = {}
        self._seq: Dict[str, ImageSequenceSource] = {}
        # position de défilement affichée dans l'éditeur, par id d'élément (non enregistrée)
        self.scrub: Dict[str, float] = {}
        self._scrub_cache: "OrderedDict[tuple, Optional[QImage]]" = OrderedDict()

    def _key(self, el):
        try:
            mtime = os.path.getmtime(el.path)
        except OSError:
            mtime = 0
        return (el.type, el.path, mtime)

    def __call__(self, el, t: float) -> Optional[QImage]:
        if not el.path:
            return None
        if el.type == "sequence":
            seq = self._seq.get(el.path)
            if seq is None:
                seq = self._seq[el.path] = ImageSequenceSource(el.path, cache_frames=24)
            if t > 0:
                return seq.frame_at(t, el.fps, el.loop, el.media_in, el.media_out)
            pos = self.scrub.get(el.id, el.media_in)
            return seq.frame(int(round(pos * el.fps)), prefetch=0)
        if el.type == "video":
            # éditeur et vignettes : image au point IN, ou à la position de défilement
            pos = self.scrub.get(el.id)
            if pos is not None and abs(pos - el.media_in) > 1e-4:
                key = self._key(el) + (round(pos, 3),)
                if key not in self._scrub_cache:
                    try:
                        self._scrub_cache[key] = video_frame_at(el.path, pos)
                    except Exception:
                        self._scrub_cache[key] = None
                    while len(self._scrub_cache) > self.SCRUB_CACHE:
                        self._scrub_cache.popitem(last=False)
                return self._scrub_cache[key]
        key = self._key(el) + ((round(el.media_in, 3),) if el.type == "video" else ())
        if key not in self._cache:
            try:
                if el.type == "image":
                    self._cache[key] = load_image(el.path)
                elif el.type == "video":
                    self._cache[key] = (video_frame_at(el.path, el.media_in) if el.media_in > 0
                                        else video_first_frame(el.path))
                else:
                    self._cache[key] = None
            except Exception:
                self._cache[key] = None
        return self._cache[key]

    def invalidate(self, path: Optional[str] = None):
        if path is None:
            self._cache.clear()
            self._seq.clear()
        else:
            self._cache = {k: v for k, v in self._cache.items() if k[1] != path}
            self._seq.pop(path, None)
        self._scrub_cache.clear()


def _end(el) -> float:
    """Point OUT effectif tel que VideoSource le retient (0 si absent ou avant IN)."""
    return el.media_out if el.media_out > max(0.0, el.media_in) else 0.0


class LiveMediaResolver:
    """Pour l'antenne : lecture temps réel des vidéos et séquences."""

    def __init__(self, static: StaticMediaResolver):
        self.static = static
        self._videos: Dict[tuple, VideoSource] = {}
        self._seqs: Dict[str, ImageSequenceSource] = {}

    def __call__(self, el, t: float) -> Optional[QImage]:
        if not el.path:
            return None
        action = media_end(el)
        loop = action == "loop"
        if el.type == "video":
            key = (el.id, el.path)
            vs = self._videos.get(key)
            if vs is None or (vs.loop, vs.start, vs.end) != (loop, el.media_in, _end(el)):
                if vs:
                    vs.close()
                try:
                    vs = self._videos[key] = VideoSource(el.path, loop, el.media_in, el.media_out)
                except Exception:
                    return None
            if action == "hide" and vs.finished(t):
                return None
            return vs.get(t)
        if el.type == "sequence":
            seq = self._seqs.get(el.path)
            if seq is None:
                seq = self._seqs[el.path] = ImageSequenceSource(el.path)
            if action == "hide" and seq.finished(t, el.fps, el.media_in, el.media_out):
                return None
            return seq.frame_at(t, el.fps, loop, el.media_in, el.media_out)
        return self.static(el, t)

    def finished(self, el, t: float) -> bool:
        """Le média animé a-t-il fini sa lecture (point OUT dépassé, sans boucle) ?"""
        if media_end(el) == "loop":
            return False
        if el.type == "video":
            vs = self._videos.get((el.id, el.path))
            return vs is not None and vs.finished(t)
        if el.type == "sequence":
            seq = self._seqs.get(el.path)
            return seq is not None and seq.finished(t, el.fps, el.media_in, el.media_out)
        return False

    def close(self):
        for vs in self._videos.values():
            vs.close()
        self._videos.clear()
        self._seqs.clear()
