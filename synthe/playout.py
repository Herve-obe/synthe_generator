"""Moteur d'antenne : gestion du titre à l'antenne, du titre en attente (cue),
des transitions, de la pause et de la cadence de sortie.

Commandes (Stream Deck / HTTP / clavier / boutons) :
  PLAY        : met le titre en attente à l'antenne (ou reprend après PAUSE)
  PAUSE       : fige les médias (vidéos, séquences) et la sortie auto ; bascule
  NEXT        : titre suivant du dossier (passe à l'antenne si mode "PowerPoint")
  RETURN      : titre précédent du dossier (idem)
  FOLDER NEXT : dossier suivant du chutier (premier titre en attente)
  OUT         : sortie du titre à l'antenne (transition de sortie)
"""
from __future__ import annotations

from typing import List, Optional

from PySide6.QtCore import QElapsedTimer, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QPainter

from .frames import FrameSet
from .media import LiveMediaResolver, StaticMediaResolver
from .model import Project, Title
from .renderer import new_canvas, paint_title, transition_transform
from .settings import AppSettings


class OnAir:
    """Instance d'un titre à l'antenne."""

    def __init__(self, title: Title, resolver: LiveMediaResolver):
        self.title = title
        self.resolver = resolver
        self.media_frame = 0       # horloge des médias (figée en pause)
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

    def advance(self, paused: bool):
        if not paused:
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

    def __init__(self, project: Project, settings: AppSettings,
                 static_resolver: Optional[StaticMediaResolver] = None):
        super().__init__()
        self.project = project
        self.settings = settings
        self.static = static_resolver or StaticMediaResolver()
        self.sinks: List[object] = []
        self.cue_folder = 0
        self.cue_index = 0
        self.program: Optional[OnAir] = None
        self.outgoing: List[OnAir] = []
        self.paused = False
        self._dirty = True
        self._serial = 0
        self._frameset: Optional[FrameSet] = None
        self._frames_done = 0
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
            due = 1
        for _ in range(due):
            self._advance()
            self._frames_done += 1
        self.tick_render()

    def _advance(self):
        for inst in self.outgoing + ([self.program] if self.program else []):
            if inst.in_transition():
                self._dirty = True  # garantit le rendu de la dernière image de transition
            inst.advance(self.paused)
        # sortie automatique
        p = self.program
        if p and p.phase == "on" and not self.paused and p.title.auto_out > 0:
            if p.media_frame >= p.title.auto_out * self.fps:
                self.out()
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

    def _needs_render(self) -> bool:
        if self._dirty or self._frameset is None:
            return True
        for inst in self.outgoing + ([self.program] if self.program else []):
            if inst.in_transition() or inst.title.is_dynamic():
                return True
        return False

    def tick_render(self) -> FrameSet:
        """Rend l'image programme si nécessaire et la pousse vers les sorties."""
        if self._needs_render():
            self._dirty = False
            self._serial += 1
            self._frameset = FrameSet(self.render_program(), self._serial,
                                      self.settings.shaped_fill)
        fs = self._frameset
        for sink in list(self.sinks):
            try:
                sink.push(fs)
            except Exception as exc:  # une sortie en défaut ne bloque pas les autres
                print(f"[sortie] {sink!r} : {exc}")
        self.frame_ready.emit(fs)
        return fs

    def render_program(self):
        w, h = self.project.width, self.project.height
        img = new_canvas(w, h)
        p = QPainter(img)
        for inst in self.outgoing + ([self.program] if self.program else []):
            t = inst.media_frame / self.fps
            op, dx, dy = transition_transform(inst.transition_kind(), inst.progress(), w, h)
            if op <= 0:
                continue
            if op >= 1.0:
                p.save()
                p.translate(dx, dy)
                paint_title(p, inst.title, t, inst.resolver)
                p.restore()
            else:
                # fondu "de groupe" : rendu dans un calque puis opacité globale
                layer = new_canvas(w, h)
                lp = QPainter(layer)
                paint_title(lp, inst.title, t, inst.resolver)
                lp.end()
                p.save()
                p.setOpacity(op)
                p.drawImage(int(round(dx)), int(round(dy)), layer)
                p.restore()
        p.end()
        return img

    # ----------------------------------------------------------- état
    def set_project(self, project: Project):
        self.clear(immediate=True)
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

    def cued_title(self) -> Optional[Title]:
        f = self.current_folder()
        if not f or not f.titles:
            return None
        self.cue_index = max(0, min(self.cue_index, len(f.titles) - 1))
        return f.titles[self.cue_index]

    def program_title(self) -> Optional[Title]:
        return self.program.title if self.program and self.program.phase != "done" else None

    def program_title_id(self) -> Optional[str]:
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
            "title_index": self.cue_index,
            "paused": self.paused,
            "fps": self.fps,
            "resolution": [self.project.width, self.project.height],
        }

    def _changed(self):
        self._dirty = True
        self._update_status()
        self.state_changed.emit()

    # ----------------------------------------------------------- commandes
    def execute(self, action: str, **kw) -> bool:
        handler = {
            "play": self.play, "pause": self.pause, "next": self.next,
            "return": self.previous, "previous": self.previous,
            "folder_next": self.folder_next, "folder_previous": self.folder_previous,
            "out": self.out, "clear": lambda: self.clear(True),
        }.get(action)
        if handler is None:
            return False
        handler()
        return True

    def cue(self, folder_index: int, title_index: int):
        self.cue_folder = folder_index
        self.cue_index = title_index
        self._changed()

    def cue_title_id(self, title_id: str):
        folder, idx, _ = self.project.find_title(title_id)
        if folder is not None:
            self.cue(self.project.folder_index(folder.id), idx)

    def take(self, title: Optional[Title]):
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
        self.program = OnAir(title, LiveMediaResolver(self.static))
        self.paused = False
        self._changed()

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
        self._changed()

    def out(self):
        if self.program:
            self.program.start_out()
            self.paused = False
            self._changed()

    def clear(self, immediate: bool = True):
        for inst in self.outgoing + ([self.program] if self.program else []):
            inst.resolver.close()
        self.outgoing = []
        self.program = None
        self.paused = False
        self._changed()

    def _navigate(self, delta: int):
        f = self.current_folder()
        if not f or not f.titles:
            return
        new = max(0, min(len(f.titles) - 1, self.cue_index + delta))
        self.cue_index = new
        if self.settings.navigate_takes and self.on_air():
            if f.titles[new].id != self.program_title_id():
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
        """Modifie un champ texte (par nom d'élément) du titre à l'antenne ou en attente."""
        title = self.program_title() if target == "program" else self.cued_title()
        if title is None:
            return False
        el = title.find_by_name(element_name)
        if el is None or el.type != "text":
            return False
        el.text = value
        self.mark_dirty()
        self.content_changed.emit(title.id)
        return True
