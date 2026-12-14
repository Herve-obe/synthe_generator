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

import numpy as np
from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QImage

from .model import media_end

IMAGE_EXT = {".png", ".tga", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}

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
    except Exception as exc:
        img = QImage(path)
        if img.isNull():
            raise OSError(f"Image illisible : {path} : la réexporter en PNG ou en TGA") from exc
        return img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)


# ------------------------------------------------------------------- séquences
def find_sequence(path: str) -> list[str]:
    """Retourne la liste triée des fichiers d'une séquence d'images.

    `path` peut être un dossier (toutes les images numérotées du dossier, groupe
    le plus long) ou n'importe quel fichier de la séquence (ex. logo_0001.tga).
    """
    if not path:
        return []
    if os.path.isdir(path):
        groups: dict[tuple, list] = {}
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
        self._cache: OrderedDict[int, QImage] = OrderedDict()
        self._pending: dict[int, object] = {}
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

    def frame(self, idx: int, prefetch: int = 8) -> QImage | None:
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
                 start: float = 0.0, end: float = 0.0) -> QImage | None:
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


def video_frame_at(path: str, t: float) -> QImage | None:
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


def video_first_frame(path: str) -> QImage | None:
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
    Jusqu'au premier get(), seules les premières images sont décodées (préchargement du titre
    en attente : l'image du point IN est prête au PLAY, deux images seulement en mémoire).
    """

    AHEAD = 0.5  # secondes décodées à l'avance pendant la lecture

    def __init__(self, path: str, loop: bool = True, start: float = 0.0, end: float = 0.0):
        import av  # noqa: F401 (vérifie la présence de PyAV)
        self.path = path
        self.loop = loop
        self.start = max(0.0, start)
        self.end = end if end > self.start else 0.0
        self.frame_dur = 1 / 25
        self.length = 0.0               # durée jouée de IN à OUT (s), connue à l'ouverture du fichier
        self._frames: list[tuple] = []  # (temps, QImage)
        self._cond = threading.Condition()
        self._want_t = 0.0
        self._ahead = 0.0               # AHEAD dès le premier get()
        self._reset = False
        self._running = True
        self._eof = False
        self.error: str | None = None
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
        file_len = float(stream.duration * tb) if stream.duration else (container.duration or 0) / 1e6
        self.length = max(0.0, (self.end or file_len) - self.start)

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
                                      self._frames[-1][0] > self._want_t + self._ahead)):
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

    @property
    def ready(self) -> bool:
        """Image du point IN décodée (ou fichier illisible : rien ne viendra)."""
        return bool(self._frames) or self._eof or self.error is not None

    def finished(self, t: float) -> bool:
        """Vrai quand la lecture sans boucle a dépassé la dernière image (point OUT)."""
        with self._cond:
            return (not self.loop and self._eof and bool(self._frames)
                    and t >= self._frames[-1][0] + self.frame_dur - 1e-6)

    def get(self, t: float, wait: float = 0.08) -> QImage | None:
        deadline = time.monotonic() + wait
        with self._cond:
            if self._frames and t < self._frames[0][0] - 1e-3:
                self._reset = True  # retour au début
            self._want_t = t
            self._ahead = self.AHEAD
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


class FrameSeeker(QObject):
    """Images d'une vidéo pour l'éditeur (barre de lecture, lecture d'essai), décodées hors de
    l'interface : l'interface ne se fige jamais, même sur un MP4 aux images clés espacées.

    Seule la dernière demande compte. Le décodage avance depuis l'image courante tant que l'image
    clé de la cible n'est pas plus loin (lue sans décodage sur un second accès au fichier), sinon
    il repart de cette image clé. Le fichier est refermé après IDLE secondes sans demande.
    """

    ready = Signal()   # nouvelle image disponible (émis depuis le fil de décodage)
    IDLE = 2.0         # s sans demande : fichier refermé (il reste renommable sous Windows)

    def __init__(self):
        super().__init__()
        self._cond = threading.Condition()
        self._target: tuple[str, float] | None = None   # dernière demande reçue
        self._want: tuple[str, float] | None = None     # demande pas encore prise par le fil
        self._shown: tuple[str, float, QImage] | None = None   # dernière image décodée
        self._thread: threading.Thread | None = None

    def frame(self, path: str, t: float) -> QImage | None:
        """Demande l'image au temps t ; renvoie sans attendre la dernière image décodée de ce fichier."""
        with self._cond:
            if (path, t) != self._target:       # chaque rafraîchissement redemande la même image
                self._target = self._want = (path, t)
                if self._thread is None:
                    self._thread = threading.Thread(target=self._run, daemon=True, name="video:barre")
                    self._thread.start()
                self._cond.notify()
            shown = self._shown
        return shown[2] if shown is not None and shown[0] == path else None

    def clear(self):
        with self._cond:
            self._target = self._shown = None

    def _run(self):
        import av
        path, files, frames, pos = None, (), None, 0.0
        while True:
            with self._cond:
                if self._want is None and not self._cond.wait(self.IDLE if files else None):
                    for f in files:
                        f.close()
                    path, files, frames = None, (), None
                if self._want is None:
                    continue
                want, t = self._want
                self._want = None
            try:
                if want != path:
                    for f in files:
                        f.close()
                    path, files, frames = None, (), None
                    files = (av.open(want), av.open(want))     # décodage, lecture des images clés
                    stream, keys = files[0].streams.video[0], files[1].streams.video[0]
                    stream.thread_type = "AUTO"
                    tb = float(stream.time_base) if stream.time_base else 1 / 25
                    start = float(stream.start_time * stream.time_base) if stream.start_time else 0.0
                    half = 0.5 / float(stream.average_rate or 25)
                    path = want
                target = int((t + start) / tb) if t > 0 else 0
                ahead = frames is not None and t >= pos - half
                if not ahead or self._key_before(files[1], keys, target) * tb - start > pos + half:
                    files[0].seek(target, stream=stream)
                    frames = files[0].decode(stream)
                elif abs(t - pos) <= half:
                    continue                        # image déjà affichée
                last = None
                for last in frames:
                    pos = (last.pts or 0) * tb - start
                    if pos >= t - half or self._want is not None:
                        break                       # image atteinte, ou nouvelle demande à servir
                else:
                    frames = None                   # fin du fichier : prochaine demande par recherche
                if last is not None:
                    img = rgba_array_to_qimage(last.to_ndarray(format="rgba"))
                    with self._cond:
                        self._shown = (path, pos, img)
                    self.ready.emit()
            except Exception:  # fichier illisible : l'éditeur garde l'image au point IN
                path, frames = None, None

    @staticmethod
    def _key_before(container, stream, target: int) -> int:
        """Horodatage de l'image clé qui précède target (lecture d'un paquet, sans décodage)."""
        container.seek(target, stream=stream)
        for packet in container.demux(stream):
            if packet.pts is not None:
                return packet.pts
        return target


# ------------------------------------------------- vignettes : première image visible
POSTER_SCAN = 10.0   # s explorées après le point IN pour trouver une image ni noire ni transparente


def _visible(rgba: np.ndarray) -> bool:
    """Plus de 1 % des points dépassent 10 % de niveau (couleur pondérée par l'alpha)."""
    level = rgba[..., :3].max(axis=-1).astype(np.uint16) * rgba[..., 3] // 255
    return bool((level > 25).mean() > 0.01)


def first_visible_frame(kind: str, path: str, start: float, fps: float) -> QImage | None:
    """Première image visible d'une vidéo ou d'une séquence à partir de start (s), ou None."""
    if kind == "sequence":
        from PIL import Image
        i0 = int(round(start * fps))
        for f in find_sequence(path)[i0:i0 + int(POSTER_SCAN * fps)]:
            with Image.open(f) as im:
                if _visible(np.asarray(im.convert("RGBA").resize((64, 36)))):
                    return load_image(f)
        return None
    import av
    with av.open(path) as c:
        s = c.streams.video[0]
        s.thread_type = "AUTO"
        tb = float(s.time_base) if s.time_base else 1 / 25
        t0 = float(s.start_time * s.time_base) if s.start_time else 0.0
        half = 0.5 / float(s.average_rate or 25)
        if start > 0:
            c.seek(int((start + t0) / tb), stream=s)
        for frame in c.decode(s):
            ft = (frame.pts or 0) * tb - t0
            if ft > start + POSTER_SCAN:
                break
            if ft >= start - half and _visible(frame.reformat(width=64, height=36, format="rgba").to_ndarray()):
                return rgba_array_to_qimage(frame.to_ndarray(format="rgba"))
    return None


class PosterFinder(QObject):
    """Images des vignettes des vidéos et séquences : la première image visible après le point IN
    (une animation qui part du noir ou du transparent se reconnaît d'un coup d'œil), cherchée
    en arrière-plan. En attendant, ou si tout est noir, la vignette montre l'image au point IN."""

    ready = Signal()   # une image a été trouvée (émis depuis le fil de recherche)

    def __init__(self):
        super().__init__()
        self._found: dict[tuple, QImage | None] = {}
        self._pool: ThreadPoolExecutor | None = None

    def get(self, key: tuple, el) -> QImage | None:
        if key not in self._found:
            self._found[key] = None       # recherche lancée (reste None si rien n'est visible)
            if self._pool is None:
                self._pool = ThreadPoolExecutor(1, thread_name_prefix="vignette")
            self._pool.submit(self._find, key, el.type, el.path, el.media_in, el.fps)
        return self._found[key]

    def _find(self, key: tuple, *args):
        try:
            img = first_visible_frame(*args)
        except Exception:  # fichier illisible : la vignette garde l'image au point IN
            return
        if img is not None:
            self._found[key] = img
            self.ready.emit()

    def clear(self):
        self._found.clear()


# --------------------------------------------------------- résolveurs de média
class StaticMediaResolver:
    """Pour l'éditeur et les vignettes : image fixe / première image (mise en cache)."""

    def __init__(self):
        self._cache: dict[tuple, QImage | None] = {}
        self._seq: dict[str, ImageSequenceSource] = {}
        # position de défilement affichée dans l'éditeur, par id d'élément (non enregistrée)
        self.scrub: dict[str, float] = {}
        self.seeker = FrameSeeker()
        self.posters = PosterFinder()

    def _key(self, el):
        try:
            mtime = os.path.getmtime(el.path)
        except OSError:
            mtime = 0
        return (el.type, el.path, mtime)

    def __call__(self, el, t: float) -> QImage | None:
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
            # éditeur : image à la position de défilement (décodée hors de l'interface),
            # sinon et pour les vignettes : image au point IN
            pos = self.scrub.get(el.id)
            if pos is not None and abs(pos - el.media_in) > 1e-4:
                img = self.seeker.frame(el.path, pos)
                if img is not None:
                    return img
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

    def poster(self, el, t: float) -> QImage | None:
        """Pour les vignettes : première image visible des vidéos et séquences (voir PosterFinder)."""
        if el.type in ("video", "sequence") and el.path:
            img = self.posters.get(self._key(el) + (round(el.media_in, 3), el.fps), el)
            if img is not None:
                return img
        return self(el, t)

    def invalidate(self, path: str | None = None):
        if path is None:
            self._cache.clear()
            self._seq.clear()
        else:
            self._cache = {k: v for k, v in self._cache.items() if k[1] != path}
            self._seq.pop(path, None)
        self.seeker.clear()
        self.posters.clear()


def _end(el) -> float:
    """Point OUT effectif tel que VideoSource le retient (0 si absent ou avant IN)."""
    return el.media_out if el.media_out > max(0.0, el.media_in) else 0.0


class LiveMediaResolver:
    """Pour l'antenne : lecture temps réel des vidéos et séquences."""

    def __init__(self, static: StaticMediaResolver):
        self.static = static
        self._videos: dict[tuple, VideoSource] = {}
        self._seqs: dict[str, ImageSequenceSource] = {}
        self.waiting = False    # une vidéo n'avait pas encore son image du point IN (remis à zéro par l'appelant)

    def _video(self, el) -> VideoSource | None:
        """Lecteur de l'élément vidéo, (re)créé si son fichier, ses points IN / OUT ou sa boucle changent."""
        key, loop = (el.id, el.path), media_end(el) == "loop"
        vs = self._videos.get(key)
        if vs is None or (vs.loop, vs.start, vs.end) != (loop, el.media_in, _end(el)):
            if vs:
                vs.close()
            try:
                vs = self._videos[key] = VideoSource(el.path, loop, el.media_in, el.media_out)
            except Exception:
                return None
        return vs

    def preroll(self, title) -> bool:
        """Lance le décodage des vidéos du titre jusqu'à leur image du point IN, sans attendre.
        Faux si le titre n'a pas de vidéo."""
        for el in title.elements:
            if el.visible and el.type == "video" and el.path:
                self._video(el)
        return bool(self._videos)

    def __call__(self, el, t: float) -> QImage | None:
        if not el.path:
            return None
        action = media_end(el)
        loop = action == "loop"
        if el.type == "video":
            vs = self._video(el)
            if vs is None:
                return None
            if not vs.ready:        # jamais d'attente sur la première image : l'antenne ne se fige pas
                self.waiting = True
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

    def remaining(self, el, t: float) -> float | None:
        """Temps restant avant le point OUT (ou avant le bouclage) ; None si la durée est inconnue."""
        if el.type == "video":
            vs = self._videos.get((el.id, el.path))
            length = vs.length if vs else 0.0
        else:
            seq = self._seqs.get(el.path)
            length = seq.span(el.fps, el.media_in, el.media_out)[1] / el.fps if seq else 0.0
        if length <= 0:
            return None
        return length - t % length if media_end(el) == "loop" else max(0.0, length - t)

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
