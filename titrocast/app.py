"""Point d'entrée de l'application."""
from __future__ import annotations

import argparse
import sys

from PySide6.QtGui import QColor, QIcon, QPalette
from PySide6.QtWidgets import QApplication

from . import APP_NAME, ICON
from .model import Project
from .settings import AppSettings


def dark_palette() -> QPalette:
    pal = QPalette()
    base, alt, text = QColor(37, 40, 46), QColor(30, 32, 37), QColor(225, 225, 225)
    pal.setColor(QPalette.ColorRole.Window, base)
    pal.setColor(QPalette.ColorRole.WindowText, text)
    pal.setColor(QPalette.ColorRole.Base, alt)
    pal.setColor(QPalette.ColorRole.AlternateBase, base)
    pal.setColor(QPalette.ColorRole.ToolTipBase, QColor(50, 50, 55))
    pal.setColor(QPalette.ColorRole.ToolTipText, text)
    pal.setColor(QPalette.ColorRole.Text, text)
    pal.setColor(QPalette.ColorRole.Button, QColor(50, 54, 62))
    pal.setColor(QPalette.ColorRole.ButtonText, text)
    pal.setColor(QPalette.ColorRole.Highlight, QColor(0, 120, 215))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor(255, 255, 255))
    pal.setColor(QPalette.ColorRole.PlaceholderText, QColor(130, 130, 130))
    for role in (QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText, QPalette.ColorRole.WindowText):
        pal.setColor(QPalette.ColorGroup.Disabled, role, QColor(120, 120, 120))
    return pal


def _frozen_dll_path():
    """Exécutable compilé : rend les DLL livrées à côté de l'exe (hidapi.dll) trouvables."""
    import os
    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(sys.executable)
        os.environ["PATH"] = exe_dir + os.pathsep + os.environ.get("PATH", "")
        if hasattr(os, "add_dll_directory"):
            os.add_dll_directory(exe_dir)


def _page_faults() -> int:
    """Défauts de page du processus depuis son lancement : pages mémoire que le système a dû fournir.
    Nombreux à chaque image, ils ralentissent les sorties et font varier les temps mesurés."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):   # PROCESS_MEMORY_COUNTERS (psapi.h)
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
                (f"size{i}", ctypes.c_size_t) for i in range(8)]

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE   # pseudo-handle -1 : 64 bits, pas un int
        info = kernel32.K32GetProcessMemoryInfo
        info.argtypes = (wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD)
        c = Counters()
        c.cb = ctypes.sizeof(c)
        if not info(kernel32.GetCurrentProcess(), ctypes.byref(c), c.cb):
            raise ctypes.WinError(ctypes.get_last_error())
        return c.PageFaultCount
    import resource
    return resource.getrusage(resource.RUSAGE_SELF).ru_minflt


def main(argv=None) -> int:
    _frozen_dll_path()
    parser = argparse.ArgumentParser(prog="titrocast", description="Générateur de caractères KEY/FILL")
    parser.add_argument("project", nargs="?", help="fichier projet .titrocast à ouvrir")
    parser.add_argument("--selftest", metavar="RAPPORT",
                        help="vérifie les composants (rendu, PNG/TGA, MOV, NDI, Stream Deck) "
                             "et écrit un rapport, sans ouvrir l'interface")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest(args.selftest)

    app = QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(APP_NAME)
    app.setStyle("Fusion")
    app.setPalette(dark_palette())
    app.setWindowIcon(QIcon(str(ICON)))   # toutes les fenêtres et la barre des tâches

    from . import __version__, journal
    from .autosave import AutoSaver
    from .ui.main_window import MainWindow  # import après QApplication
    journal.setup_logging()
    journal.event("SESSION", f"démarrage {APP_NAME} {__version__}")
    settings = AppSettings.load()
    project = None
    if args.project:
        try:
            project = Project.load(args.project)
        except Exception as exc:
            print(f"Impossible d'ouvrir {args.project} : {exc}", file=sys.stderr)
    saver = AutoSaver()
    recovered = _offer_recovery(saver)
    if recovered is not None:
        project = recovered
    saver.begin()
    win = MainWindow(settings, project, autosaver=saver)
    if recovered is not None:
        win.doc.set_modified(True)
    win.show()
    return app.exec()


def _offer_recovery(saver):
    """Session précédente mal terminée : proposer la sauvegarde de secours."""
    from PySide6.QtWidgets import QMessageBox

    from . import journal
    rec = saver.pending_recovery()
    if rec is None:
        return None
    journal.event("SESSION", f"session du {rec.crashed_at} mal terminée, secours du {rec.saved_at}")
    where = rec.original_path or "projet jamais enregistré"
    r = QMessageBox.question(
        None, "Reprise après incident",
        f"{APP_NAME} ne s'est pas fermé normalement (session ouverte le {rec.crashed_at}).\n\n"
        f"Une sauvegarde de secours du projet « {rec.name} » existe ({rec.saved_at}).\n"
        f"Fichier d'origine : {where}\n\n"
        "Restaurer cette sauvegarde ? (le fichier d'origine n'est pas modifié tant que vous "
        "n'enregistrez pas)",
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
    if r != QMessageBox.StandardButton.Yes:
        saver.discard()
        return None
    try:
        p = saver.load(rec)
        journal.event("SESSION", "sauvegarde de secours restaurée")
        return p
    except Exception as exc:  # noqa: BLE001
        QMessageBox.warning(None, "Restauration impossible", str(exc))
        return None


def selftest(report_path: str) -> int:
    """Autotest de l'exécutable (utilisé par la compilation Windows)."""
    import os
    import tempfile
    if sys.platform != "win32":
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    lines, ok = [], True

    def check(name, fn):
        nonlocal ok
        try:
            lines.append(f"OK    {name} : {fn()}")
        except Exception as exc:  # noqa: BLE001
            ok = False
            lines.append(f"ECHEC {name} : {exc!r}")

    app = QApplication(sys.argv[:1])  # noqa: F841
    tmp = tempfile.mkdtemp()

    def render():
        from .frames import FrameSet
        from .model import demo_project
        from .renderer import render_title
        img = render_title(demo_project().folders[0].titles[0], 1920, 1080)
        fs = FrameSet(img, 1)
        assert fs.key_bgra()[900, 300, 0] > 0 and fs.fill_bgra().shape == (1080, 1920, 4)
        return "titre 1920x1080 + key/fill"

    def perf():
        import gc
        import statistics
        import time

        from .frames import BUDGET_MS, FrameSet
        from .model import demo_project
        from .renderer import render_title
        title, res = demo_project().folders[0].titles[0], []
        warmup, frames = 5, 30   # chauffe (fils, tampons, caches) puis images mesurées
        gc.disable()   # un passage du ramasse-miettes pendant une image fausserait sa mesure
        try:
            for w, h in ((1920, 1080), (3840, 2160)):
                ms = {"rendu": [], "FILL": [], "KEY": [], "NDI alpha": []}
                faults = 0
                for i in range(warmup + frames):
                    t = [time.perf_counter()]
                    fs = FrameSet(render_title(title, w, h), 1)
                    f0 = _page_faults()
                    t.append(time.perf_counter())
                    for step in (fs.fill_bgra, fs.key_bgra, fs.straight_bgra):
                        step()
                        t.append(time.perf_counter())
                    if i >= warmup:
                        faults += _page_faults() - f0
                        for v, a, b in zip(ms.values(), t[:-1], t[1:], strict=True):
                            v.append((b - a) * 1000)
                outs = [f + k + n for f, k, n in zip(ms["FILL"], ms["KEY"], ms["NDI alpha"], strict=True)]
                med, p90 = statistics.median(outs), statistics.quantiles(outs, n=10)[-1]
                detail = ", ".join(f"{name} {statistics.median(v):.1f}" for name, v in ms.items() if name != "rendu")
                res.append(f"{h}p rendu {statistics.median(ms['rendu']):.1f} ms, sorties {med:.1f} ms "
                           f"({detail} ; 90 % des images sous {p90:.1f} ms ; {faults // frames} défauts de page "
                           f"par image), {'dans le' if med <= BUDGET_MS[h] else 'AU-DELÀ DU'} budget de "
                           f"{BUDGET_MS[h]:g} ms")
        finally:
            gc.enable()
        return " ; ".join(res)

    def images():
        import numpy as np
        from PIL import Image

        from .media import ImageSequenceSource, load_image
        a = np.zeros((8, 8, 4), np.uint8)
        a[..., 3] = 200
        Image.fromarray(a, "RGBA").save(os.path.join(tmp, "a.png"))
        for i in range(3):
            Image.fromarray(a, "RGBA").save(os.path.join(tmp, f"s_{i:04d}.tga"), compression="tga_rle")
        assert load_image(os.path.join(tmp, "a.png")).pixelColor(1, 1).alpha() == 200
        seq = ImageSequenceSource(os.path.join(tmp, "s_0001.tga"))
        assert seq.frame_count == 3 and seq.frame(2).pixelColor(1, 1).alpha() == 200
        return "PNG alpha + séquence TGA RLE"

    def video():
        import av
        import numpy as np

        from .media import VideoSource
        path = os.path.join(tmp, "t.mov")
        with av.open(path, "w") as c:
            s = c.add_stream("qtrle", rate=25)
            s.width, s.height, s.pix_fmt = 64, 36, "argb"
            for i in range(10):
                arr = np.zeros((36, 64, 4), np.uint8)
                arr[..., 2] = 255
                arr[..., 3] = 20 * i
                for pkt in s.encode(av.VideoFrame.from_ndarray(arr, format="rgba")):
                    c.mux(pkt)
            for pkt in s.encode():
                c.mux(pkt)
        vs = VideoSource(path, loop=False)
        try:
            a = vs.get(0.3, wait=3).pixelColor(5, 5).alpha()
        finally:
            vs.close()
        assert a > 100, a
        return f"MOV alpha décodé (PyAV {av.__version__})"

    def ndi():
        from .frames import FrameSet
        from .outputs.ndi_output import NdiOutput
        from .renderer import new_canvas
        out = NdiOutput("selftest", "both", 320, 180, 25)
        if not out.ready(10):
            out.close()
            raise RuntimeError(out.fault() or "flux NDI non créés en 10 s")
        out.push(FrameSet(new_canvas(320, 180), 1))
        out.close()
        return "3 flux NDI créés"

    def streamdeck():
        from .control.streamdeck_control import streamdeck_error
        if streamdeck_error():
            raise RuntimeError(streamdeck_error())
        from StreamDeck.DeviceManager import DeviceManager
        try:
            n = len(DeviceManager().enumerate())
            return f"HID disponible, {n} Stream Deck branché(s)"
        except Exception as exc:  # pas de DLL hidapi : signalé mais non bloquant
            return f"bibliothèque OK, accès USB indisponible ({exc})"

    def com():
        if sys.platform != "win32":
            return "non applicable hors Windows"
        import comtypes.client
        mod = comtypes.client.GetModule("scrrun.dll")       # bibliothèque de types standard
        d = comtypes.client.CreateObject("Scripting.Dictionary", interface=mod.IDictionary)
        assert d.Count == 0
        return "comtypes : génération des interfaces et création d'objet COM"

    def decklink_sim():
        import time

        from .frames import FrameSet
        from .outputs.decklink_output import DeckLinkOutput, SimulatedDeckLinkApi
        from .renderer import new_canvas
        api = SimulatedDeckLinkApi()
        out = DeckLinkOutput("two", "", "", "auto", 1920, 1080, 25, api=api)
        try:
            out.push(FrameSet(new_canvas(1920, 1080), 1))
            time.sleep(0.3)
            assert out.sent >= 5 and not out.error, (out.sent, out.error)
        finally:
            out.close()
        return f"planification 1080i50 FILL + KEY ({out.sent} images)"

    def decklink():
        from .outputs.decklink_output import list_devices
        devs, err = list_devices()
        if err:   # sans carte ni pilote : signalé, non bloquant
            return f"aucune carte utilisable ({err})"
        return f"{len(devs)} sortie(s) : " + ", ".join(
            f"{d.name}{' [keyer externe]' if d.external_keying else ''}" for d in devs)

    def v12():
        from .datasource import read_table
        from .model import Element, Title
        from .patterns import PATTERNS, render_pattern
        from .renderer import qr_matrix, render_title
        m = qr_matrix("https://example.com")
        assert m is not None and len(m) >= 21, "segno absent"
        t = Title(elements=[Element(type="timer", timer_duration=90, w=300, h=100),
                            Element(type="qrcode", text="selftest", x=400, w=200, h=200)])
        img = render_title(t, 640, 360)
        assert img.pixelColor(500, 100).alpha() == 255
        for name in PATTERNS:
            render_pattern(name, 320, 180)
        import openpyxl
        wb = openpyxl.Workbook()
        wb.active.append(["NOM", "FONCTION"])
        wb.active.append(["Marie", "DG"])
        path = os.path.join(tmp, "t.xlsx")
        wb.save(path)
        headers, rows = read_table(path)
        assert headers == ["NOM", "FONCTION"] and rows == [["Marie", "DG"]], (headers, rows)
        return f"QR code {len(m)}x{len(m)}, minuteur, {len(PATTERNS)} mires, lecture Excel"

    def resources():
        from PySide6.QtGui import QImage

        from . import LOGO
        sizes = sorted(s.width() for s in QIcon(str(ICON)).availableSizes())
        assert sizes and sizes[-1] >= 256, sizes
        assert not QImage(str(LOGO)).isNull(), LOGO
        return f"icône {sizes[0]} à {sizes[-1]} px, logo"

    for name, fn in (("Rendu", render), ("Ressources", resources), ("Performance", perf), ("Images", images),
                     ("Vidéo", video), ("v1.2", v12), ("NDI", ndi), ("Stream Deck", streamdeck), ("COM", com),
                     ("DeckLink (simulation)", decklink_sim), ("DeckLink (pilote)", decklink)):
        check(name, fn)
    lines.append("RESULTAT : " + ("OK" if ok else "ECHEC"))
    with open(report_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
