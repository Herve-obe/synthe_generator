"""Sortie SDI KEY / FILL sur carte Blackmagic DeckLink.

Deux modes :
  keyer : une seule sortie DeckLink en keyer externe. La carte reçoit une image BGRA
          et sort le FILL sur un connecteur SDI et le KEY (alpha) sur le connecteur
          associé, synchrones à l'image près (même horloge, même référence).
  two   : FILL sur une sortie DeckLink, KEY sur une autre (cartes sans keyer externe,
          ou deux cartes). Les deux sorties reçoivent les mêmes horodatages, mais
          leur synchronisation n'est garantie que si elles partagent la même
          référence (genlock / blackburst ou tri-level).

Accès à la carte : API COM du pilote Blackmagic Desktop Video (Windows), via
comtypes, à partir de la bibliothèque de types installée par le pilote. Aucun SDK
n'est nécessaire à la compilation et le logiciel suit la version du pilote installé.

Lecture planifiée (scheduled playback) : c'est l'horloge de la carte qui cadence la
sortie. Un thread dédié maintient quelques images d'avance dans la file de la carte
en y plaçant toujours la dernière image programme disponible.

Pour tester l'interface sans carte : variable d'environnement
SYNTHEGEN_DECKLINK_SIMULATION=1 (deux cartes simulées).
"""
from __future__ import annotations

import contextlib
import ctypes
import os
import sys
import threading
import time
from dataclasses import dataclass

import numpy as np

from .ndi_output import fps_fraction


def fourcc(code: str) -> int:
    """'Hi50' -> 0x48693530 (codage des constantes BMD du SDK DeckLink)."""
    b = code.encode("ascii")
    return (b[0] << 24) | (b[1] << 16) | (b[2] << 8) | b[3]


# (clé, libellé, largeur, hauteur, images/s, entrelacé)
# La clé est le code FourCC du mode vidéo DeckLink (BMDDisplayMode).
VIDEO_MODES: list[tuple[str, str, int, int, float, bool]] = [
    ("pal ", "576i50 (PAL)", 720, 576, 25.0, True),
    ("Hi50", "1080i50", 1920, 1080, 25.0, True),
    ("Hp25", "1080p25", 1920, 1080, 25.0, False),
    ("Hp50", "1080p50", 1920, 1080, 50.0, False),
    ("23ps", "1080p23.98", 1920, 1080, 23.976, False),
    ("24ps", "1080p24", 1920, 1080, 24.0, False),
    ("Hi59", "1080i59.94", 1920, 1080, 29.97, True),
    ("Hp29", "1080p29.97", 1920, 1080, 29.97, False),
    ("Hi60", "1080i60", 1920, 1080, 30.0, True),
    ("Hp30", "1080p30", 1920, 1080, 30.0, False),
    ("Hp59", "1080p59.94", 1920, 1080, 59.94, False),
    ("Hp60", "1080p60", 1920, 1080, 60.0, False),
    ("hp50", "720p50", 1280, 720, 50.0, False),
    ("hp59", "720p59.94", 1280, 720, 59.94, False),
    ("hp60", "720p60", 1280, 720, 60.0, False),
    ("4k25", "2160p25", 3840, 2160, 25.0, False),
    ("4k29", "2160p29.97", 3840, 2160, 29.97, False),
    ("4k30", "2160p30", 3840, 2160, 30.0, False),
    ("4k50", "2160p50", 3840, 2160, 50.0, False),
    ("4k59", "2160p59.94", 3840, 2160, 59.94, False),
    ("4k60", "2160p60", 3840, 2160, 60.0, False),
]
MODE_LABELS: dict[str, str] = {m[0]: m[1] for m in VIDEO_MODES}

# Noms des constantes du SDK, avec leur valeur de repli si la bibliothèque de types
# ne les expose pas.
_MODE_CONST = {
    "pal ": "bmdModePAL", "Hi50": "bmdModeHD1080i50", "Hp25": "bmdModeHD1080p25",
    "Hp50": "bmdModeHD1080p50", "23ps": "bmdModeHD1080p2398", "24ps": "bmdModeHD1080p24",
    "Hi59": "bmdModeHD1080i5994", "Hp29": "bmdModeHD1080p2997", "Hi60": "bmdModeHD1080i6000",
    "Hp30": "bmdModeHD1080p30", "Hp59": "bmdModeHD1080p5994", "Hp60": "bmdModeHD1080p6000",
    "hp50": "bmdModeHD720p50", "hp59": "bmdModeHD720p5994", "hp60": "bmdModeHD720p60",
    "4k25": "bmdMode4K2160p25", "4k29": "bmdMode4K2160p2997", "4k30": "bmdMode4K2160p30",
    "4k50": "bmdMode4K2160p50", "4k59": "bmdMode4K2160p5994", "4k60": "bmdMode4K2160p60",
}


def compatible_modes(width: int, height: int, fps: float) -> list[str]:
    """Modes DeckLink de même résolution et de même cadence d'images que le projet."""
    return [m[0] for m in VIDEO_MODES
            if m[2] == width and m[3] == height and abs(m[4] - fps) < 0.01]


def auto_mode(width: int, height: int, fps: float) -> str | None:
    """Mode par défaut : en 1080 à 25 ou 29,97 i/s, l'entrelacé (usage courant des
    mélangeurs HD) ; sinon le premier mode compatible."""
    modes = compatible_modes(width, height, fps)
    for m in modes:
        if m.startswith("Hi"):
            return m
    return modes[0] if modes else None


def time_base(fps: float) -> tuple[int, int]:
    """(durée d'une image, échelle de temps) : 25 -> (1, 25) ; 29.97 -> (1001, 30000)."""
    f = fps_fraction(fps)
    return f.denominator, f.numerator


@dataclass
class DeviceInfo:
    index: int
    name: str
    model: str
    external_keying: bool


# =================================================================== API réelle (COM)
class ComDeckLinkApi:
    """Accès au pilote Desktop Video par COM (Windows uniquement)."""

    def __init__(self):
        if sys.platform != "win32":
            raise RuntimeError("cartes DeckLink gérées sous Windows uniquement : utiliser NDI ou les sorties écran")
        import comtypes  # noqa: F401
        import comtypes.client
        self._comtypes = comtypes
        self.mod = self._load_typelib()

    # ---------------------------------------------------------------- typelib
    @staticmethod
    def _registered_typelibs() -> list[tuple[str, int, int, str]]:
        import winreg
        found = []
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "TypeLib") as root:
            i = 0
            while True:
                try:
                    libid = winreg.EnumKey(root, i)
                except OSError:
                    break
                i += 1
                try:
                    with winreg.OpenKey(root, libid) as k:
                        j = 0
                        while True:
                            try:
                                ver = winreg.EnumKey(k, j)
                            except OSError:
                                break
                            j += 1
                            try:
                                desc = winreg.QueryValue(k, ver) or ""
                            except OSError:
                                continue
                            if "decklink" in desc.lower():
                                try:
                                    major, minor = (int(x, 16) for x in ver.split(".")[:2])
                                except ValueError:
                                    continue
                                found.append((libid, major, minor, desc))
                except OSError:
                    continue
        # la bibliothèque principale ("DeckLinkAPI ...") en premier, version la plus haute
        found.sort(key=lambda t: ("api" not in t[3].lower(), -t[1], -t[2]))
        return found

    def _load_typelib(self):
        from comtypes.client import GetModule
        errors = []
        candidates: list[object] = []
        try:
            candidates += [(lib, ma, mi) for lib, ma, mi, _ in self._registered_typelibs()]
        except Exception as exc:  # noqa: BLE001
            errors.append(f"registre : {exc}")
        sysdir = os.path.join(os.environ.get("SYSTEMROOT", r"C:\Windows"), "System32")
        candidates += [os.path.join(sysdir, n) for n in ("DeckLinkAPI64.dll", "DeckLinkAPI.dll")]
        for cand in candidates:
            if isinstance(cand, str) and not os.path.exists(cand):
                continue
            try:
                mod = GetModule(cand)
                if hasattr(mod, "CDeckLinkIterator") and hasattr(mod, "IDeckLinkOutput"):
                    return mod
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{cand} : {exc}")
        detail = f" ({'; '.join(errors)})" if errors else ""
        raise RuntimeError(f"pilote Blackmagic Desktop Video non détecté{detail} : l'installer (site Blackmagic "
                           "Design) puis redémarrer le PC")

    def const(self, name: str, fallback: int) -> int:
        return int(getattr(self.mod, name, fallback))

    # ---------------------------------------------------------------- threads
    def thread_init(self):
        # Appartement à thread unique : tous les objets DeckLink de la sortie sont créés
        # et utilisés dans ce même thread, sans rappel (callback) de la carte.
        self._comtypes.CoInitializeEx(self._comtypes.COINIT_APARTMENTTHREADED)

    def thread_exit(self):
        import gc
        gc.collect()
        self._comtypes.CoUninitialize()

    # ---------------------------------------------------------------- cartes
    def _iterate(self):
        from comtypes.client import CreateObject
        it = CreateObject(self.mod.CDeckLinkIterator, interface=self.mod.IDeckLinkIterator)
        while True:
            dl = it.Next()
            if not dl:
                break
            yield dl

    def _attributes(self, dl):
        for name in ("IDeckLinkProfileAttributes", "IDeckLinkAttributes"):
            itf = getattr(self.mod, name, None)
            if itf is not None:
                try:
                    return dl.QueryInterface(itf)
                except Exception:  # noqa: BLE001
                    continue
        return None

    def devices(self) -> list[DeviceInfo]:
        out = []
        for i, dl in enumerate(self._iterate()):
            try:
                name = dl.GetDisplayName()
            except Exception:  # noqa: BLE001
                name = f"DeckLink {i + 1}"
            try:
                model = dl.GetModelName()
            except Exception:  # noqa: BLE001
                model = ""
            ext = False
            attrs = self._attributes(dl)
            if attrs is not None:
                with contextlib.suppress(Exception):
                    ext = bool(attrs.GetFlag(self.const("BMDDeckLinkSupportsExternalKeying",
                                                        fourcc("keye"))))
            out.append(DeviceInfo(i, str(name), str(model), ext))
        return out

    def open(self, index: int) -> ComDevice:
        for i, dl in enumerate(self._iterate()):
            if i == index:
                return ComDevice(self, dl)
        raise RuntimeError(f"sortie DeckLink n° {index + 1} introuvable : vérifier la carte dans Desktop Video Setup")


class ComDevice:
    """Une sortie DeckLink (IDeckLinkOutput) et son keyer."""

    def __init__(self, api: ComDeckLinkApi, dl):
        self.api = api
        self.dl = dl
        self.out = dl.QueryInterface(api.mod.IDeckLinkOutput)
        self.keyer = None
        self.bgra = api.const("bmdFormat8BitBGRA", fourcc("BGRA"))
        self._scheduled = False

    def enable(self, mode: str):
        const = self.api.const(_MODE_CONST.get(mode, ""), fourcc(mode))
        self.out.EnableVideoOutput(const, self.api.const("bmdVideoOutputFlagDefault", 0))

    def set_external_keyer(self, on: bool):
        if on:
            self.keyer = self.dl.QueryInterface(self.api.mod.IDeckLinkKeyer)
            self.keyer.Enable(1)          # 1 = keyer externe (fill + key sur 2 connecteurs)
            self.keyer.SetLevel(255)
        elif self.keyer is not None:
            try:
                self.keyer.Disable()
            finally:
                self.keyer = None

    def create_frame(self, bgra):
        """Copie une image BGRA (h, w, 4) dans une image DeckLink."""
        h, w = bgra.shape[:2]
        row = w * 4
        frame = self.out.CreateVideoFrame(w, h, row, self.bgra,
                                          self.api.const("bmdFrameFlagDefault", 0))
        src = bgra.ctypes.data
        size = row * h
        if hasattr(frame, "GetBytes"):            # SDK jusqu'à 14.2
            ptr = frame.GetBytes()
            ctypes.memmove(_ptr_value(ptr), src, size)
        else:                                     # SDK récents : IDeckLinkVideoBuffer
            buf = frame.QueryInterface(self.api.mod.IDeckLinkVideoBuffer)
            access = self.api.const("bmdBufferAccessWrite", 2)
            buf.StartAccess(access)
            try:
                ctypes.memmove(_ptr_value(buf.GetBytes()), src, size)
            finally:
                buf.EndAccess(access)
        return frame

    def schedule(self, frame, t: int, duration: int, scale: int):
        self.out.ScheduleVideoFrame(frame, t, duration, scale)

    def start(self, t: int, scale: int):
        self.out.StartScheduledPlayback(t, scale, 1.0)
        self._scheduled = True

    def buffered(self) -> int:
        return int(self.out.GetBufferedVideoFrameCount())

    def stream_time(self, scale: int) -> int:
        res = self.out.GetScheduledStreamTime(scale)
        return int(res[0] if isinstance(res, (tuple, list)) else res)

    def reference_locked(self) -> bool | None:
        try:
            st = int(self.out.GetReferenceStatus())
        except Exception:  # noqa: BLE001
            return None
        if st & self.api.const("bmdReferenceNotSupportedByHardware", 1):
            return None
        return bool(st & self.api.const("bmdReferenceLocked", 2))

    def close(self):
        with contextlib.suppress(Exception):
            if self._scheduled:
                self.out.StopScheduledPlayback(0, 1)
        with contextlib.suppress(Exception):
            self.set_external_keyer(False)
        with contextlib.suppress(Exception):
            self.out.DisableVideoOutput()
        self.out = self.dl = None


def _ptr_value(ptr) -> int:
    if hasattr(ptr, "value"):
        ptr = ptr.value
    if not ptr:
        raise RuntimeError("tampon d'image DeckLink inaccessible")
    return int(ptr)


# =================================================================== carte simulée
class SimulatedDevice:
    """Sortie simulée : horloge logicielle, enregistre les images reçues (tests, démo)."""

    def __init__(self, info: DeviceInfo):
        self.info = info
        self.mode = None
        self.keyer_on = False
        self.queue: list[tuple[int, object]] = []
        self._shown: list[object] = []
        self._t0 = None
        self._scale = 1
        self._dur = 1
        self.closed = False

    def enable(self, mode):
        self.mode = mode

    def set_external_keyer(self, on):
        if on and not self.info.external_keying:
            raise RuntimeError("keyer externe non pris en charge")
        self.keyer_on = on

    def create_frame(self, bgra):
        return bgra.copy()

    def schedule(self, frame, t, duration, scale):
        self._dur, self._scale = duration, scale
        self.queue.append((t, frame))

    def start(self, t, scale):
        self._t0 = time.perf_counter() - t / scale

    def _consume(self):
        if self._t0 is None:
            return
        now = self.stream_time(self._scale)
        while self.queue and self.queue[0][0] + self._dur <= now:
            self._shown.append(self.queue.pop(0)[1])
            del self._shown[:-3]

    @property
    def shown(self) -> list[object]:
        """Dernières images « sorties » par la carte simulée."""
        self._consume()
        return list(self._shown)

    def buffered(self):
        self._consume()
        return len(self.queue)

    def stream_time(self, scale):
        if self._t0 is None:
            return 0
        return int((time.perf_counter() - self._t0) * scale)

    def reference_locked(self):
        return None

    def close(self):
        self.closed = True


class SimulatedDeckLinkApi:

    def __init__(self, devices: list[DeviceInfo] | None = None):
        self._devices = devices if devices is not None else [
            DeviceInfo(0, "DeckLink simulée (1)", "Simulation keyer externe", True),
            DeviceInfo(1, "DeckLink simulée (2)", "Simulation sans keyer", False),
        ]
        self.opened: list[SimulatedDevice] = []

    def thread_init(self):
        pass

    def thread_exit(self):
        pass

    def devices(self):
        return list(self._devices)

    def open(self, index):
        for d in self._devices:
            if d.index == index:
                dev = SimulatedDevice(d)
                self.opened.append(dev)
                return dev
        raise RuntimeError(f"sortie DeckLink n° {index + 1} introuvable")


# =================================================================== chargement
_API = None
_API_ERROR = ""


def get_api():
    """API DeckLink (réelle ou simulée), chargée une seule fois. None si indisponible."""
    global _API, _API_ERROR
    if _API is None and not _API_ERROR:
        try:
            _API = SimulatedDeckLinkApi() if os.environ.get("SYNTHEGEN_DECKLINK_SIMULATION") else ComDeckLinkApi()
        except Exception as exc:  # noqa: BLE001
            _API_ERROR = str(exc)
    return _API



def list_devices() -> tuple[list[DeviceInfo], str]:
    api = get_api()
    if api is None:
        return [], _API_ERROR
    try:
        return api.devices(), ""
    except Exception as exc:  # noqa: BLE001
        return [], f"énumération des cartes impossible : {exc}"


# =================================================================== sortie
class DeckLinkOutput:
    """Puits d'images du playout (méthode push) vers une ou deux sorties DeckLink."""

    PREROLL = 3          # images d'avance dans la file de la carte

    def __init__(self, mode: str, fill_device: str, key_device: str, video_mode: str,
                 width: int, height: int, fps: float, api=None):
        self.api = api or get_api()
        if self.api is None:
            raise RuntimeError(f"DeckLink indisponible : {_API_ERROR}")
        if mode not in ("keyer", "two", "fill"):
            raise ValueError(f"mode DeckLink inconnu : {mode}")
        self.mode = mode
        self.width, self.height, self.fps = width, height, fps
        vm = auto_mode(width, height, fps) if video_mode in ("", "auto") else video_mode
        if vm is None or vm not in compatible_modes(width, height, fps):
            fmt = f"({width}x{height} à {fps:g} i/s)"
            raise RuntimeError(
                f"aucun mode SDI DeckLink ne correspond au format du projet {fmt} : choisir un format SDI "
                "dans Sorties > Paramètres > Format et sorties, ou utiliser NDI" if vm is None else
                f"le mode {MODE_LABELS.get(vm, vm)} ne correspond pas au format du projet {fmt} : choisir "
                "« Automatique » dans Sorties > Paramètres > Sortie SDI DeckLink")
        self.video_mode = vm
        self.duration, self.scale = time_base(fps)
        devices = self.api.devices()
        self.fill_info = self._find(devices, fill_device, "FILL")
        self.key_info = self._find(devices, key_device, "KEY") if mode == "two" else None
        if self.key_info is not None and self.key_info.index == self.fill_info.index:
            raise RuntimeError("les sorties FILL et KEY doivent être deux sorties DeckLink différentes : en choisir "
                               "deux dans Sorties > Paramètres > Sortie SDI DeckLink")
        if mode == "keyer" and not self.fill_info.external_keying:
            raise RuntimeError(
                f"« {self.fill_info.name} » ne propose pas le keyer externe : choisir le mode "
                "« deux sorties », ou activer un profil adapté dans Blackmagic Desktop Video Setup")
        self._latest = None
        self._running = True
        self._ready = threading.Event()
        self.error: str | None = None
        self.late = 0            # images manquées (file vide)
        self.sent = 0
        self.reference: bool | None = None
        self._devs: list[tuple[str, object]] = []
        self._frame_cache: dict[str, tuple[int, object]] = {}
        self._next_t = 0
        self._thread = threading.Thread(target=self._run, daemon=True, name="decklink-out")
        self._thread.start()
        self._ready.wait(10)
        if self.error:
            self._thread.join(2)
            raise RuntimeError(self.error)

    @staticmethod
    def _find(devices: list[DeviceInfo], name: str, role: str) -> DeviceInfo:
        if not devices:
            raise RuntimeError("aucune carte DeckLink détectée : vérifier la carte et son pilote dans "
                               "Desktop Video Setup")
        for d in devices:
            if d.name == name:
                return d
        if not name:
            return devices[0] if role == "FILL" else devices[min(1, len(devices) - 1)]
        raise RuntimeError(f"sortie {role} « {name} » introuvable : la choisir de nouveau dans "
                           "Sorties > Paramètres > Sortie SDI DeckLink")

    # ---------------------------------------------------------------- images
    def _images(self, fs) -> dict[str, object]:
        """Image à envoyer à chaque sortie, selon le mode."""
        if self.mode == "keyer":
            # BGRA avec alpha : la carte sort le FILL (RVB) et le KEY (alpha)
            src = fs.premultiplied() if fs.shaped_fill else fs.straight_bgra()
            return {"main": src}
        if self.mode == "fill":
            # une seule sortie, image composée sur noir (preview, moniteur de contrôle)
            return {"fill": fs.premultiplied_over_black()}
        return {"fill": fs.fill_bgra(), "key": fs.key_bgra()}

    def _black(self):
        a = np.zeros((self.height, self.width, 4), np.uint8)
        if self.mode == "keyer":
            return {"main": a}
        a[..., 3] = 255
        if self.mode == "fill":
            return {"fill": a}
        return {"fill": a, "key": a}

    # ---------------------------------------------------------------- thread
    def _open(self):
        if self.mode == "keyer":
            dev = self.api.open(self.fill_info.index)
            self._devs.append(("main", dev))
            dev.enable(self.video_mode)
            dev.set_external_keyer(True)
        else:
            roles = [("fill", self.fill_info)]
            if self.mode == "two":
                roles.append(("key", self.key_info))
            for role, info in roles:
                dev = self.api.open(info.index)
                self._devs.append((role, dev))
                dev.enable(self.video_mode)

    def _run(self):
        try:
            self.api.thread_init()
        except Exception as exc:  # noqa: BLE001
            self.error = f"initialisation COM impossible ({exc}) : redémarrer SynthéGen"
            self._ready.set()
            return
        try:
            try:
                self._open()
                for _ in range(self.PREROLL):
                    self._schedule_latest()
                for _, dev in self._devs:
                    dev.start(0, self.scale)
            except Exception as exc:  # noqa: BLE001
                self.error = (f"ouverture de la sortie DeckLink impossible ({exc}) : fermer Media Express "
                              "et les autres logiciels Blackmagic")
                self._ready.set()
                return
            self._ready.set()
            period = self.duration / self.scale
            last_ref = 0.0
            while self._running:
                try:
                    self._service()
                    now = time.perf_counter()
                    if now - last_ref > 1.0:
                        last_ref = now
                        self.reference = self._devs[0][1].reference_locked()
                except Exception as exc:  # noqa: BLE001
                    self.error = f"sortie SDI interrompue ({exc})"
                time.sleep(period / 4)
        finally:
            for _, dev in self._devs:
                with contextlib.suppress(Exception):
                    dev.close()
            self._devs = []
            self._frame_cache = {}
            with contextlib.suppress(Exception):
                self.api.thread_exit()

    def _service(self):
        dev0 = self._devs[0][1]
        n = dev0.buffered()
        if n == 0:
            # file vide (machine trop chargée) : on se recale sur l'horloge de la carte
            self.late += 1
            now = dev0.stream_time(self.scale)
            self._next_t = max(self._next_t, (now // self.duration + 1) * self.duration)
        while n < self.PREROLL:
            self._schedule_latest()
            n += 1

    def _schedule_latest(self):
        fs = self._latest
        if fs is not None and (fs.width, fs.height) == (self.width, self.height):
            serial, images = fs.serial, None
        else:
            serial, images = -1, None
        for role, dev in self._devs:
            cached = self._frame_cache.get(role)
            if cached is None or cached[0] != serial:
                if images is None:
                    images = self._images(fs) if serial >= 0 else self._black()
                frame = dev.create_frame(np.ascontiguousarray(images[role]))
                self._frame_cache[role] = (serial, frame)
            # une même image DeckLink peut être planifiée plusieurs fois (contenu fixe)
            dev.schedule(self._frame_cache[role][1], self._next_t, self.duration, self.scale)
        self._next_t += self.duration
        self.sent += 1

    # ---------------------------------------------------------------- puits
    def push(self, frameset):
        self._latest = frameset

    def fault(self) -> str:
        return self.error or ("" if self._thread.is_alive() else "fil de la sortie SDI arrêté")

    def describe(self) -> str:
        vm = MODE_LABELS.get(self.video_mode, self.video_mode)
        if self.mode == "keyer":
            where = f"{self.fill_info.name} (keyer externe)"
        elif self.mode == "fill":
            where = f"{self.fill_info.name} (image seule)"
        else:
            where = f"FILL {self.fill_info.name}, KEY {self.key_info.name}"
        ref = {None: "", True: ", réf. verrouillée", False: ", réf. NON verrouillée"}[self.reference]
        late = f", {self.late} image(s) manquée(s)" if self.late else ""
        return f"{where} {vm}{ref}{late}"

    def close(self):
        self._running = False
        self._thread.join(3)
