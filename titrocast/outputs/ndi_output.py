"""Sortie NDI (via cyndilib, qui embarque le runtime NDI).

Modes :
  alpha   : 1 flux "<nom>"            BGRA avec canal alpha (fill + key dans un seul flux)
  keyfill : 2 flux "<nom> FILL" et "<nom> KEY" (opaques), pour mélangeurs key/fill
  both    : les 3 flux

Chargement du runtime NDI, création des flux et envoi se font dans un fil dédié : activer ou
modifier le NDI ne bloque ni l'interface ni les autres sorties.
NDI attend un alpha non prémultiplié en BGRA : on envoie donc l'image "straight".
"""
from __future__ import annotations

import contextlib
import functools
import threading
from fractions import Fraction


@functools.cache
def ndi_error() -> str:
    """Charge cyndilib et le runtime NDI au premier usage seulement (démarrage plus léger).
    Renvoie "" si NDI est utilisable, sinon la cause."""
    try:
        import cyndilib.sender  # noqa: F401
    except Exception as exc:  # bibliothèque absente / runtime NDI introuvable
        return str(exc)
    return ""


def fps_fraction(fps: float) -> Fraction:
    """25 -> 25/1 ; 29.97 -> 30000/1001 ; 59.94 -> 60000/1001."""
    for base in (24, 30, 60, 120):
        if abs(fps - base * 1000 / 1001) < 0.01:
            return Fraction(base * 1000, 1001)
    return Fraction(fps).limit_denominator(1001)


class NdiOutput:
    def __init__(self, name: str, mode: str, width: int, height: int, fps: float):
        self.name = name
        self.mode = mode
        self.width, self.height, self.fps = width, height, fps
        self._latest = None
        self._event = threading.Event()
        self._running = True
        self._senders: list[tuple[str, object]] = []
        self._ready = threading.Event()
        self.error: str | None = None
        self._thread = threading.Thread(target=self._run, daemon=True, name="ndi-out")
        self._thread.start()

    def ready(self, timeout: float) -> bool:
        """Attend la création des flux (autotest) ; False si elle a échoué ou n'est pas finie."""
        return self._ready.wait(timeout) and not self.error

    def _make_sender(self, ndi_name: str):
        from cyndilib.sender import Sender
        from cyndilib.video_frame import VideoSendFrame
        from cyndilib.wrapper.ndi_structs import FourCC
        vf = VideoSendFrame()
        vf.set_resolution(self.width, self.height)
        vf.set_frame_rate(fps_fraction(self.fps))
        vf.set_fourcc(FourCC.BGRA)
        s = Sender(ndi_name, clock_video=False)
        s.set_video_frame(vf)
        s.open()
        return s

    def _open(self) -> bool:
        """Charge le runtime NDI et crée les flux ; en cas d'échec, la cause va dans self.error."""
        if ndi_error():
            self.error = f"NDI indisponible ({ndi_error()}) : réinstaller TitroCast"
            return False
        try:
            if self.mode in ("alpha", "both"):
                self._senders.append(("alpha", self._make_sender(self.name)))
            if self.mode in ("keyfill", "both"):
                self._senders.append(("fill", self._make_sender(f"{self.name} FILL")))
                self._senders.append(("key", self._make_sender(f"{self.name} KEY")))
            if self.mode == "pvw":   # preview : image opaque composée sur noir
                self._senders.append(("pvw", self._make_sender(f"{self.name} PVW")))
        except Exception as exc:
            self.error = (f"création des flux NDI impossible ({exc}) : nouvel essai automatique ; "
                          "si l'erreur persiste, redémarrer TitroCast")
            return False
        return True

    def _run(self):
        opened = self._open()
        self._ready.set()
        while opened and self._running:
            if not self._event.wait(0.5):
                continue
            self._event.clear()
            fs = self._latest
            if fs is None or fs.width != self.width or fs.height != self.height:
                continue
            for kind, sender in self._senders:
                if kind == "alpha":
                    data = fs.straight_bgra()
                elif kind == "fill":
                    data = fs.fill_bgra()
                elif kind == "pvw":
                    data = fs.premultiplied_over_black()
                else:
                    data = fs.key_bgra()
                try:
                    sender.write_video(data.ravel())
                except Exception as exc:
                    self.error = f"envoi NDI interrompu ({exc})"
        for _, s in self._senders:
            with contextlib.suppress(Exception):
                s.close()

    def push(self, frameset):
        # On envoie une image par période : NDI préfère un flux régulier,
        # même quand le contenu ne change pas.
        self._latest = frameset
        self._event.set()

    def fault(self) -> str:
        return self.error or ("" if self._thread.is_alive() else "fil d'envoi NDI arrêté")

    def describe(self) -> str:
        if not self._ready.is_set():
            return f"{', '.join(self.stream_names())} (ouverture en cours)"
        return f"{', '.join(self.stream_names())} ({self.connections()} connexion(s))"

    def connections(self) -> int:
        total = 0
        for _, s in self._senders:
            with contextlib.suppress(Exception):
                total += s.get_num_connections(0)
        return total

    def stream_names(self) -> list[str]:
        names = []
        if self.mode in ("alpha", "both"):
            names.append(self.name)
        if self.mode in ("keyfill", "both"):
            names += [f"{self.name} FILL", f"{self.name} KEY"]
        if self.mode == "pvw":
            names.append(f"{self.name} PVW")
        return names

    def close(self):
        self._running = False
        self._event.set()
        self._thread.join(2)
