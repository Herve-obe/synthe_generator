"""Moteur d'antenne : gestion du titre à l'antenne, du titre en attente (cue),
des transitions, de la pause et de la cadence de sortie.

Commandes (Stream Deck / HTTP / clavier / boutons) :
  PLAY        : met le titre en attente à l'antenne (ou reprend après PAUSE)
  PAUSE       : fige les médias (vidéos, séquences) et la sortie auto ; bascule
  NEXT        : titre suivant du dossier (passe à l'antenne si mode "PowerPoint")
  PREVIOUS    : titre précédent du dossier (idem ; « return » accepté, ancien nom)
  FOLDER PREV. / FOLDER NEXT : dossier précédent / suivant du chutier (premier titre en attente)
  OUT         : sortie du titre à l'antenne (transition de sortie)
  TAKE (id)   : ce titre à l'antenne, rien s'il y est déjà (touches titre du Stream Deck)
  CUE NEXT / CUE PREVIOUS : titre en attente suivant / précédent, sans passage à l'antenne (molette)
"""
from __future__ import annotations

import re
import time

from PySide6.QtCore import QElapsedTimer, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QPainter

from . import journal
from .frames import FrameSet
from .media import LiveMediaResolver, StaticMediaResolver, timecode
from .model import Project, Title, media_end
from .patterns import PATTERNS, render_pattern
from .renderer import dynamic_signature, new_canvas, paint_title, transition_transform
from .settings import AppSettings
from .timers import BANK

_TIMER_RE = re.compile(r"^timer_(toggle|start|pause|reset|restart)(?:_([a-d]))?$")


class OnAir:
    """Instance d'un titre à l'antenne."""

    def __init__(self, title: Title, resolver: LiveMediaResolver):
        self.title = title
        self.resolver = resolver
        self.media_frame = 0       # horloge des médias (figée en pause)
        self.shown = False         # image courante des médias affichée : l'horloge peut avancer
        self.phase = "in"          # in | on | out | done
        self.phase_frame = 0
        if self._frames(title.transition_in) == 0:
            self.phase = "on"

    @staticmethod
    def _frames(tr) -> int:
        return 0 if tr.type == "cut" else max(0, tr.frames)

    def progress(self) -> float:
        if self.phase == "in":
            n = self._frames(self.title.transition_in)
            return 1.0 if n == 0 else self.phase_frame / n
        if self.phase == "out":
            n = self._frames(self.title.transition_out)
            return 0.0 if n == 0 else 1.0 - self.phase_frame / n
        if self.phase == "done":
            return 0.0
        return 1.0

    def transition_kind(self) -> str:
        if self.phase == "in":
            return self.title.transition_in.type
        if self.phase == "out":
            return self.title.transition_out.type
        return "cut"

    def in_transition(self) -> bool:
        return self.phase in ("in", "out")

    def start_out(self):
        if self.phase in ("out", "done"):
            return
        self.phase = "out"
        self.phase_frame = 0
        if self._frames(self.title.transition_out) == 0:
            self.phase = "done"

    def paint(self, painter: QPainter, fps: float):
        """Peint le titre à son temps média. Tant qu'une vidéo n'a pas son image du point IN,
        l'horloge des médias reste au point IN : chaque média commence par sa première image."""
        self.resolver.waiting = False
        paint_title(painter, self.title, self.media_frame / fps, self.resolver)
        self.shown = not self.resolver.waiting

    def advance(self, paused: bool):
        if self.shown and not paused:
            self.media_frame += 1
        if self.phase in ("in", "out"):
            self.phase_frame += 1
            if self.phase == "in" and self.phase_frame >= self._frames(self.title.transition_in):
                self.phase = "on"
            elif self.phase == "out" and self.phase_frame >= self._frames(self.title.transition_out):
                self.phase = "done"


class Playout(QObject):
    state_changed = Signal()
    content_changed = Signal(str)  # id du titre modifié en direct
    frame_ready = Signal(object)   # FrameSet
    taken = Signal(str)            # id du titre passé à l'antenne (IN) : arme le verrou d'édition

    def __init__(self, project: Project, settings: AppSettings,
                 static_resolver: StaticMediaResolver | None = None):
        super().__init__()
        self.project = project
        self.settings = settings
        self.static = static_resolver or StaticMediaResolver()
        self.sinks: list[object] = []
        self.preview_sinks: list[object] = []     # sortie PVW (titre en attente)
        self.pattern: str | None = None        # mire active (remplace le programme)
        self.timers = BANK
        self.cue_folder = 0
        self.cue_index = 0
        self.program: OnAir | None = None
        self.outgoing: list[OnAir] = []
        self._preroll: tuple[str, LiveMediaResolver] | None = None   # vidéos du prochain titre, déjà décodées
        self.paused = False
        self._dirty = True
        self._serial = 0
        self._frameset: FrameSet | None = None
        self._sig = None
        self._pvw_dirty = True
        self._pvw_key = None
        self._pvw_frameset: FrameSet | None = None
        self.sink_errors: dict[object, str] = {}   # sortie -> première erreur d'envoi (lue par le superviseur)
        self._pending_log = {}    # saisie en direct : une ligne de journal par champ, après 1 s de calme
        self._frames_done = 0
        self._load_peak = 0.0     # depuis la dernière lecture (take_load) : pic de charge
        self._skipped = 0         # et images sautées (machine trop chargée)
        self._clock = QElapsedTimer()
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._on_timer)
        self.status = {}
        self._update_status()

    # ----------------------------------------------------------- cadence
    @property
    def fps(self) -> float:
        return max(1.0, float(self.project.fps))

    def start(self):
        self._clock.start()
        self._frames_done = 0
        self._timer.start(max(4, int(1000 / self.fps / 2)))

    def stop(self):
        self._timer.stop()

    def _on_timer(self):
        due = int(self._clock.elapsed() * self.fps / 1000.0) - self._frames_done
        if due <= 0:
            return
        if due > 5:  # rattrapage limité (machine chargée)
            self._frames_done += due - 1
            self._skipped += due - 1
            due = 1
        start = time.perf_counter()
        for _ in range(due):
            self._advance()
            self._frames_done += 1
        self.tick_render()
        self.tick_preview()
        if self._pending_log:
            self.flush_journal()
        self._load_peak = max(self._load_peak, (time.perf_counter() - start) * self.fps)

    def media_countdown(self) -> str:
        """Décompte du premier média animé du titre à l'antenne : « NOM -hh:mm:ss:ii », vide sinon."""
        p = self.program
        if p is None or p.phase not in ("in", "on"):
            return ""
        for el in p.title.elements:
            if el.visible and el.type in ("video", "sequence"):
                left = p.resolver.remaining(el, p.media_frame / self.fps)
                if left is not None:
                    return f"{el.name} -{timecode(left, self.fps)}" + (" (boucle)" if media_end(el) == "loop" else "")
        return ""

    def take_load(self) -> tuple[float, int]:
        """Depuis l'appel précédent : pic de charge (part de la période image prise par le
        rendu et l'envoi aux sorties, 1.0 = 100 %) et nombre d'images sautées."""
        load, skipped = self._load_peak, self._skipped
        self._load_peak, self._skipped = 0.0, 0
        return load, skipped

    def _advance(self):
        for inst in self.outgoing + ([self.program] if self.program else []):
            if inst.in_transition():
                self._dirty = True  # garantit le rendu de la dernière image de transition
            inst.advance(self.paused)
        # sortie automatique
        p = self.program
        if (p and p.phase == "on" and not self.paused and p.title.auto_out > 0
                and p.media_frame >= p.title.auto_out * self.fps):
            journal.event("AUTO", f"sortie automatique de « {p.title.name} »")
            self.out()
        # fin d'un média réglé sur "Sortie automatique du titre" (v1.2.2)
        if p and p.phase == "on" and not self.paused:
            t = p.media_frame / self.fps
            for el in p.title.elements:
                if (el.visible and el.type in ("video", "sequence") and media_end(el) == "out"
                        and p.resolver.finished(el, t)):
                    journal.event("AUTO", f"fin du média « {el.name} » : sortie de « {p.title.name} »")
                    self.out()
                    break
        if p and p.phase == "done":
            self._retire(p)
            self.program = None
            self._changed()
        for inst in list(self.outgoing):
            if inst.phase == "done":
                self._retire(inst)
                self.outgoing.remove(inst)
                self._dirty = True

    def _retire(self, inst: OnAir):
        inst.resolver.close()
        self._dirty = True

    # ----------------------------------------------------------- rendu
    def mark_dirty(self):
        self._dirty = True
        self._pvw_dirty = True

    def _needs_render(self) -> bool:
        if self._dirty or self._frameset is None:
            return True
        if self.pattern:
            return False
        insts = self.outgoing + ([self.program] if self.program else [])
        sig = []
        for inst in insts:
            if inst.in_transition():
                return True
            if inst.title.is_dynamic():
                d = dynamic_signature(inst.title)
                if d is None:            # vidéo ou séquence : chaque image compte
                    return True
                sig.append((inst.title.id, d))
        sig = tuple(sig)
        if sig != self._sig:
            self._sig = sig
            return True
        return False

    def _push(self, sinks, fs):
        for sink in list(sinks):
            try:
                sink.push(fs)
            except Exception as exc:  # une sortie en défaut ne bloque pas les autres
                self.sink_errors.setdefault(sink, str(exc))

    def tick_render(self) -> FrameSet:
        """Rend l'image programme si nécessaire et la pousse vers les sorties."""
        if self._needs_render():
            self._dirty = False
            self._serial += 1
            if self.pattern:
                img = render_pattern(self.pattern, self.project.width, self.project.height,
                                     self.fps)
                self._frameset = FrameSet(img, self._serial, True)
            else:
                self._frameset = FrameSet(self.render_program(), self._serial,
                                          self.settings.shaped_fill)
        fs = self._frameset
        self._push(self.sinks, fs)
        self.frame_ready.emit(fs)
        return fs

    # ----------------------------------------------------------- preview (PVW)
    def render_preview(self, title: Title | None):
        img = new_canvas(self.project.width, self.project.height)
        if title is not None:
            p = QPainter(img)
            paint_title(p, title, 0.0, self.static)
            p.end()
        return img

    def tick_preview(self) -> FrameSet | None:
        """Rend le titre en attente (image fixe, minuteurs vivants) pour les sorties PVW."""
        if not self.preview_sinks:
            return None
        title = self.cued_title()
        key = (title.id if title else None,
               dynamic_signature(title) if title is not None and title.is_dynamic() else ())
        if self._pvw_dirty or key != self._pvw_key or self._pvw_frameset is None:
            self._pvw_dirty = False
            self._pvw_key = key
            self._serial += 1
            self._pvw_frameset = FrameSet(self.render_preview(title), self._serial, True)
        self._push(self.preview_sinks, self._pvw_frameset)
        return self._pvw_frameset

    # ----------------------------------------------------------- mires
    def set_pattern(self, name: str | None):
        name = name if name in PATTERNS else None
        if name == self.pattern:
            return
        self.pattern = name
        journal.event("MIRE", PATTERNS[name] if name else "arrêt de la mire")
        self._changed()

    def render_program(self):
        w, h = self.project.width, self.project.height
        img = new_canvas(w, h)
        p = QPainter(img)
        for inst in self.outgoing + ([self.program] if self.program else []):
            op, dx, dy = transition_transform(inst.transition_kind(), inst.progress(), w, h)
            if op <= 0:
                continue
            if op >= 1.0:
                p.save()
                p.translate(dx, dy)
                inst.paint(p, self.fps)
                p.restore()
            else:
                # fondu "de groupe" : rendu dans un calque puis opacité globale
                layer = new_canvas(w, h)
                lp = QPainter(layer)
                inst.paint(lp, self.fps)
                lp.end()
                p.save()
                p.setOpacity(op)
                p.drawImage(int(round(dx)), int(round(dy)), layer)
                p.restore()
        p.end()
        return img

    # ----------------------------------------------------------- état
    def set_project(self, project: Project):
        self.clear()
        self.project = project
        self.cue_folder = 0
        self.cue_index = 0
        if self._timer.isActive():
            self.start()
        self._changed()

    def current_folder(self):
        if not self.project.folders:
            return None
        self.cue_folder = max(0, min(self.cue_folder, len(self.project.folders) - 1))
        return self.project.folders[self.cue_folder]

    def cued_title(self) -> Title | None:
        f = self.current_folder()
        if not f or not f.titles:
            return None
        self.cue_index = max(0, min(self.cue_index, len(f.titles) - 1))
        return f.titles[self.cue_index]

    def program_title(self) -> Title | None:
        return self.program.title if self.program and self.program.phase != "done" else None

    def program_title_id(self) -> str | None:
        t = self.program_title()
        return t.id if t else None

    def on_air(self) -> bool:
        return self.program is not None and self.program.phase in ("in", "on")

    def _update_status(self):
        f = self.current_folder()
        cued = self.cued_title()
        prog = self.program_title()
        self.status = {
            "on_air": self.on_air(),
            "program": prog.name if prog else None,
            "program_id": prog.id if prog else None,
            "cued": cued.name if cued else None,
            "cued_id": cued.id if cued else None,
            "folder": f.name if f else None,
            "folder_index": self.cue_folder,
            "folders": [fo.name for fo in self.project.folders],
            "titles": [[t.id, t.deck_name()] for t in f.titles] if f else [],   # dossier en cours
            "title_index": self.cue_index,
            "paused": self.paused,
            "fps": self.fps,
            "resolution": [self.project.width, self.project.height],
            "pattern": self.pattern,
            "timers": self.timers.status(),
        }

    def _changed(self):
        self._dirty = True
        self._pvw_dirty = True
        self._update_status()
        self._update_preroll()
        self.state_changed.emit()

    def _next_take(self) -> Title | None:
        """Titre que le prochain PLAY (ou NEXT en mode PowerPoint) enverra à l'antenne."""
        cued = self.cued_title()
        if cued is None or cued.id != self.program_title_id():
            return cued
        f = self.current_folder()
        if self.settings.navigate_takes and self.cue_index + 1 < len(f.titles):
            return f.titles[self.cue_index + 1]
        return None

    def _update_preroll(self):
        """Précharge les vidéos du prochain titre : au PLAY, leur image du point IN est déjà prête."""
        title = self._next_take()
        if self._preroll and (title is None or self._preroll[0] != title.id):
            self._preroll[1].close()
            self._preroll = None
        if title is not None and self._preroll is None:
            resolver = LiveMediaResolver(self.static)
            if resolver.preroll(title):
                self._preroll = (title.id, resolver)

    # ----------------------------------------------------------- commandes
    def execute(self, action: str, /, **kw) -> bool:
        m = _TIMER_RE.match(action)
        if m:
            return self.timer_command(m.group(1), kw.get("ch") or m.group(2) or "A")
        if action == "pattern_toggle":
            self.set_pattern(None if self.pattern else (kw.get("name") or "bars"))
            return True
        if action == "pattern":
            self.set_pattern(kw.get("name"))
            return True
        if action == "take":
            return self.take_id(str(kw.get("id", "")))
        handler = {
            "play": self.play, "pause": self.pause, "next": self.next,
            "return": self.previous, "previous": self.previous,
            "folder_next": self.folder_next, "folder_previous": self.folder_previous,
            "out": self.out, "clear": self.clear,
            "cue_next": lambda: self._navigate(+1, take=False), "cue_previous": lambda: self._navigate(-1, take=False),
        }.get(action)
        if handler is None:
            return False
        handler()
        return True

    def timer_command(self, action: str, channel: str = "A", value=None) -> bool:
        try:
            msg = self.timers.command(action, channel, value)
        except (ValueError, TypeError):
            return False
        journal.event("MINUTEUR", msg)
        self._changed()
        return True

    def cue(self, folder_index: int, title_index: int):
        self.cue_folder = folder_index
        self.cue_index = title_index
        self._changed()

    def cue_title_id(self, title_id: str):
        folder, idx, _ = self.project.find_title(title_id)
        if folder is not None:
            self.cue(self.project.folder_index(folder.id), idx)

    def take(self, title: Title | None):
        if title is None:
            return
        if self.program:
            self.program.start_out()
            if self.program.phase != "done":
                self.outgoing.append(self.program)
            else:
                self._retire(self.program)
        if not self.settings.live_edit:
            title = Title.from_dict(title.to_dict())  # copie figée (ids conservés)
        started = set()
        for el in title.timer_elements():
            if el.timer_autostart and el.timer_mode != "clock" and el.timer_channel not in started:
                started.add(el.timer_channel)
                self.timers.command("restart", el.timer_channel)
        if self._preroll and self._preroll[0] == title.id:
            resolver, self._preroll = self._preroll[1], None
        else:
            resolver = LiveMediaResolver(self.static)
        self.program = OnAir(title, resolver)
        self.paused = False
        f, _, _ = self.project.find_title(title.id)
        journal.event("PLAY", f"« {title.name} »" + (f" (dossier {f.name})" if f else "")
                      + (f", minuteur {', '.join(sorted(started))} lancé" if started else ""))
        self._changed()
        self.taken.emit(title.id)

    def take_id(self, title_id: str) -> bool:
        """Touche titre du Stream Deck : ce titre passe à l'antenne, avec sa transition d'entrée ;
        rien s'il y est déjà. False si le titre n'existe pas."""
        folder, _, _ = self.project.find_title(title_id)
        if folder is None:
            return False
        if not (self.on_air() and title_id == self.program_title_id()):
            self.cue_title_id(title_id)
            self.play()
        return True

    def refresh_status(self):
        """Projet modifié dans l'éditeur (titres renommés, ajoutés, déplacés) : état d'antenne à jour."""
        self._update_status()

    def play(self):
        cued = self.cued_title()
        if cued is not None and (not self.on_air() or cued.id != self.program_title_id()):
            self.take(cued)
        elif self.paused:
            self.paused = False
            self._changed()

    def pause(self):
        if self.program is None:
            return
        self.paused = not self.paused
        journal.event("PAUSE", ("pause" if self.paused else "reprise")
                      + f" de « {self.program.title.name} »")
        self._changed()

    def out(self):
        if self.program:
            if self.program.phase in ("in", "on"):
                journal.event("OUT", f"« {self.program.title.name} »")
            self.program.start_out()
            self.paused = False
            self._changed()

    def clear(self):
        if self.program is not None or self.outgoing:
            journal.event("CLEAR", "sorties vidées")
        for inst in self.outgoing + ([self.program] if self.program else []):
            inst.resolver.close()
        self.outgoing = []
        self.program = None
        self.paused = False
        self._changed()

    def _navigate(self, delta: int, take: bool = True):
        """Titre en attente suivant ou précédent ; en mode PowerPoint, il passe à l'antenne si take."""
        f = self.current_folder()
        if not f or not f.titles:
            return
        new = max(0, min(len(f.titles) - 1, self.cue_index + delta))
        self.cue_index = new
        if take and self.settings.navigate_takes and self.on_air() and f.titles[new].id != self.program_title_id():
            self.take(f.titles[new])
            return
        self._changed()

    def next(self):
        self._navigate(+1)

    def previous(self):
        self._navigate(-1)

    def folder_next(self):
        n = len(self.project.folders)
        if n:
            self.cue_folder = (self.cue_folder + 1) % n
            self.cue_index = 0
            self._changed()

    def folder_previous(self):
        n = len(self.project.folders)
        if n:
            self.cue_folder = (self.cue_folder - 1) % n
            self.cue_index = 0
            self._changed()

    # ----------------------------------------------------------- texte live
    def set_live_text(self, element_name: str, value: str, target: str = "program") -> bool:
        """Modifie un champ (texte ou QR code, par nom d'élément) du titre à l'antenne
        ou en attente."""
        title = self.program_title() if target == "program" else self.cued_title()
        if title is None:
            return False
        el = title.find_by_name(element_name)
        if el is None or el.type not in ("text", "qrcode"):
            return False
        if el.text == value:
            return True
        el.text = value
        self.mark_dirty()
        self.note_live_edit(title, el, target)
        self.content_changed.emit(title.id)
        return True

    def timer_status(self) -> dict:
        """État des canaux de minuteur, avec la valeur affichée par le titre à l'antenne
        (sinon en attente) qui utilise ce canal."""
        from .timers import format_seconds, timer_display
        out = {}
        titles = [t for t in (self.program_title(), self.cued_title()) if t is not None]
        for name, ch in self.timers.channels.items():
            st = ch.state()
            el = next((e for t in titles for e in t.timer_elements()
                       if e.timer_channel == name and e.timer_mode != "clock"), None)
            if el is not None:
                st["display"], st["state"] = timer_display(el, self.timers)
            else:
                st["display"], st["state"] = format_seconds(max(0.0, ch.elapsed())), "normal"
            out[name] = st
        return out

    def live_status(self) -> dict:
        """État pour l'API HTTP (minuteurs recalculés à chaque requête)."""
        st = dict(self.status)
        st["timers"] = self.timer_status()
        return st

    def note_live_edit(self, title: Title, el, target: str = "program"):
        """Journalise une saisie en direct (regroupée : une ligne après 1 s sans frappe)."""
        self._pending_log[(title.id, el.id)] = (
            time.monotonic(), f"{'antenne' if target == 'program' else 'attente'} "
                              f"« {title.name} » / {el.name} = {el.text!r}")

    def flush_journal(self, force: bool = False):
        now = time.monotonic()
        for key, (t, msg) in list(self._pending_log.items()):
            if force or now - t >= 1.0:
                journal.event("TEXTE", msg)
                del self._pending_log[key]

    def fields(self, target: str = "program") -> dict:
        """Champs modifiables d'un titre, pour le formulaire de la télécommande web."""
        title = self.program_title() if target == "program" else self.cued_title()
        if title is None:
            return {"title": None, "fields": []}
        return {"title": title.name, "title_id": title.id,
                "fields": [{"name": e.name, "type": e.type, "value": e.text,
                            "multiline": e.type == "text" and ("\n" in e.text
                                                                   or e.h > e.font_size * 2.2)}
                           for e in title.field_elements()]}
