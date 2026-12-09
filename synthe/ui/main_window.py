"""Fenêtre principale : chutier (gauche), fenêtre de création (centre),
propriétés (droite), visu des sorties KEY/FILL et saisie live (bas)."""
from __future__ import annotations

import contextlib
import os

from PySide6.QtCore import QByteArray, QSettings, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QDockWidget,
    QFileDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QTabWidget,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME, __version__, journal
from ..autosave import AutoSaver
from ..control.http_api import CommandBridge, HttpControl, connect_bridge
from ..control.streamdeck_control import StreamDeckControl
from ..media import StaticMediaResolver
from ..model import Project, demo_project
from ..outputs.decklink_output import DeckLinkOutput
from ..outputs.ndi_output import NdiOutput
from ..outputs.screen_output import ScreenOutput
from ..patterns import PATTERNS
from ..playout import Playout
from ..settings import AppSettings
from .bin_panel import BinPanel
from .canvas import EditorCanvas
from .document import Document
from .edit_lock import EditLockBar
from .live_text import LiveTextPanel
from .media_import import import_media
from .monitors import OutputMonitor
from .properties import ElementPanel, LayersPanel, TitlePanel
from .settings_dialog import SettingsDialog

FILE_FILTER = "Projet SynthéGen (*.synthe);;JSON (*.json)"
LOAD_WARN = 80   # % de la période image : au-delà, l'indicateur de charge passe à l'orange


class MainWindow(QMainWindow):
    def __init__(self, settings: AppSettings, project: Project = None,
                 autosaver: AutoSaver = None):
        super().__init__()
        self.settings = settings
        project = project or self._initial_project()
        self.static = StaticMediaResolver()
        self.doc = Document(project)
        self.playout = Playout(project, settings, self.static)
        self.bridge = CommandBridge()
        connect_bridge(self.bridge, self.on_remote_command)
        self.http = None
        self.streamdeck = None
        self.ndi = None
        self.decklink = None
        self.pvw_outputs = []
        self.screens = {}
        self.autosaver = autosaver
        self.control_status = {"http": "désactivée", "streamdeck": "désactivé"}

        self.resize(1600, 980)
        self.setDockNestingEnabled(True)

        # ---------- fenêtre de création (centrale)
        central = QWidget()
        cl = QVBoxLayout(central)
        cl.setContentsMargins(0, 0, 0, 0)
        self.canvas = EditorCanvas(self.doc, self.static, settings)
        self.tools_bar = self._build_tools_bar()
        # verrou d'édition (cadenas) : armé à chaque passage à l'antenne
        self.lock_bar = EditLockBar()
        self.lock_bar.toggled.connect(self._edit_lock_toggled)
        self._lock_reason = ""          # "antenne" : posé par un IN, relâché à la fin d'antenne
        self._pending_reason = None
        self._was_on_air = False
        cl.addWidget(self.lock_bar)
        cl.addWidget(self.tools_bar)
        cl.addWidget(self.canvas, 1)
        self.setCentralWidget(central)

        # ---------- docks
        self.bin = BinPanel(self.doc, self.static)
        self.dock_bin = self._dock("Chutier", self.bin, Qt.DockWidgetArea.LeftDockWidgetArea)

        self.element_panel = ElementPanel(self.doc, self.static)
        self.title_panel = TitlePanel(self.doc)
        self.layers_panel = LayersPanel(self.doc)
        tabs = QTabWidget()
        tabs.addTab(self.element_panel, "Élément")
        tabs.addTab(self.title_panel, "Titre")
        tabs.addTab(self.layers_panel, "Calques")
        self.prop_tabs = tabs
        self.dock_props = self._dock("Propriétés", tabs, Qt.DockWidgetArea.RightDockWidgetArea)

        self.monitor = OutputMonitor()
        self.dock_mon = self._dock("Sorties KEY / FILL", self.monitor,
                                   Qt.DockWidgetArea.BottomDockWidgetArea)
        self.live = LiveTextPanel(self.doc, self.playout)
        self.dock_live = self._dock("Saisie live", self.live, Qt.DockWidgetArea.BottomDockWidgetArea)
        self.splitDockWidget(self.dock_mon, self.dock_live, Qt.Orientation.Horizontal)
        QTimer.singleShot(0, self._default_dock_sizes)

        self._build_menus()
        self._build_shortcuts()

        # ---------- câblage
        self.bin.title_cued.connect(self.playout.cue)
        self.bin.take_requested.connect(self._take_id)
        self.monitor.command.connect(lambda a: self.playout.execute(a))
        self.canvas.request_text_edit.connect(self._focus_text)
        self.element_panel.preview_changed.connect(self.canvas.update)
        self.doc.title_changed.connect(lambda _id: self.playout.mark_dirty())
        self.doc.modified_changed.connect(lambda _m: self._update_title_bar())
        self.doc.project_replaced.connect(self._project_replaced)
        self.playout.state_changed.connect(self._playout_state)
        self.playout.taken.connect(self._arm_edit_lock)
        self.playout.content_changed.connect(self.doc.title_changed.emit)
        self.playout.frame_ready.connect(self.monitor.show_frame)
        self._status_timer = QTimer(self)
        self._status_timer.timeout.connect(self._refresh_outputs_status)
        self._status_timer.start(1000)
        # sauvegarde de secours : seulement si le projet a changé depuis la dernière
        self._autosave_dirty = False
        for sig in (self.doc.title_changed, self.doc.structure_changed):
            sig.connect(self._mark_autosave)
        self.doc.modified_changed.connect(lambda m: m and self._mark_autosave())
        self._autosave_timer = QTimer(self)
        self._autosave_timer.timeout.connect(self.autosave)
        self._apply_autosave_interval()
        self.status_lbl = QLabel()
        self.statusBar().addPermanentWidget(self.status_lbl)
        self.load_lbl = QLabel()
        self.load_lbl.setToolTip(
            "Charge : part de la période image utilisée par le rendu et l'envoi aux sorties "
            f"(pic sur 1 s).\nAu-delà de {LOAD_WARN} % : désactiver les sorties inutiles, fermer la "
            "fenêtre de visu ou baisser la résolution du projet.")
        self.statusBar().addPermanentWidget(self.load_lbl)

        self._restore_layout()
        self.apply_outputs()
        self.apply_controls()
        self.playout.start()
        self._playout_state()
        self._update_title_bar()

    # ================================================================ construction
    def _initial_project(self) -> Project:
        last = self.settings.last_project
        if last and os.path.exists(last):
            with contextlib.suppress(Exception):
                return Project.load(last)
        return demo_project()

    def _default_dock_sizes(self):
        if QSettings(APP_NAME, APP_NAME).value("state") is not None:
            return  # disposition sauvegardée par l'utilisateur
        self.resizeDocks([self.dock_bin, self.dock_props], [260, 400], Qt.Orientation.Horizontal)
        self.resizeDocks([self.dock_mon], [330], Qt.Orientation.Vertical)
        self.resizeDocks([self.dock_mon, self.dock_live], [1100, 400], Qt.Orientation.Horizontal)

    def _dock(self, title, widget, area) -> QDockWidget:
        d = QDockWidget(title, self)
        d.setObjectName(title)
        d.setWidget(widget)
        d.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetMovable
                      | QDockWidget.DockWidgetFeature.DockWidgetFloatable
                      | QDockWidget.DockWidgetFeature.DockWidgetClosable)
        self.addDockWidget(area, d)
        return d

    def _build_tools_bar(self) -> QToolBar:
        tb = QToolBar("Outils de création")
        tb.setObjectName("tools")
        group = QActionGroup(self)
        self.tool_actions = {}
        for tool, label, tip in (("select", "Sélection", "Sélection / déplacement (Échap)"),
                                 ("text", "Texte", "Cliquer dans l'image pour créer un texte"),
                                 ("rect", "Rectangle", "Glisser pour dessiner (Maj = carré)"),
                                 ("ellipse", "Ellipse", "Ellipse ou cercle : glisser pour dessiner (Maj = cercle)"),
                                 ("line", "Ligne", "Glisser pour tracer (Maj = horizontale/verticale)"),
                                 ("triangle", "Triangle", "Glisser pour dessiner"),
                                 ("timer", "Minuteur", "Compte à rebours, chronomètre ou horloge "
                                                       "(cliquer pour placer)"),
                                 ("qrcode", "QR code", "QR code généré à partir d'un texte ou d'une "
                                                       "adresse (cliquer pour placer)")):
            a = QAction(label, self)
            a.setToolTip(tip)
            a.setCheckable(True)
            a.triggered.connect(lambda _=False, t=tool: self.canvas.set_tool(t))
            group.addAction(a)
            tb.addAction(a)
            self.tool_actions[tool] = a
        self.tool_actions["select"].setChecked(True)
        self.canvas.tool_changed.connect(lambda t: self.tool_actions[t].setChecked(True))
        tb.addSeparator()
        for mtype, label, tip in (("image", "PNG/TGA", "Importer une image PNG ou TGA avec alpha"),
                                  ("sequence", "Séq. TGA", "Importer une séquence d'images TGA numérotées"),
                                  ("video", "MOV", "Importer une vidéo .MOV avec alpha")):
            a = QAction(f"+ {label}", self)
            a.setToolTip(tip)
            a.triggered.connect(lambda _=False, m=mtype: import_media(self, self.doc, m))
            tb.addAction(a)
        tb.addSeparator()
        bg = QAction("Fond : damier", self)
        bg.setToolTip("Fond d'aperçu de la fenêtre de création (non diffusé)")
        bg.triggered.connect(self._cycle_background)
        self._bg_action = bg
        tb.addAction(bg)
        return tb

    def _cycle_background(self):
        order = ["checker", "black", "grey"]
        names = {"checker": "damier", "black": "noir", "grey": "gris"}
        nxt = order[(order.index(self.canvas.background) + 1) % 3]
        self.canvas.background = nxt
        self._bg_action.setText(f"Fond : {names[nxt]}")
        self.canvas.update()

    def _build_menus(self):
        mb = self.menuBar()
        m = mb.addMenu("&Fichier")
        m.addAction("Nouveau projet", self.new_project, QKeySequence.StandardKey.New)
        m.addAction("Ouvrir...", self.open_project, QKeySequence.StandardKey.Open)
        m.addAction("Enregistrer", self.save_project, QKeySequence.StandardKey.Save)
        m.addAction("Enregistrer sous...", self.save_project_as, QKeySequence("Ctrl+Shift+S"))
        m.addSeparator()
        m.addAction("Projet de démonstration", lambda: self._replace_project(demo_project()))
        m.addSeparator()
        m.addAction("Quitter", self.close, QKeySequence.StandardKey.Quit)

        m = mb.addMenu("&Édition")
        # actions grisées par le verrou d'édition (voir set_edit_lock)
        self.edit_actions = [
            m.addAction("Annuler", self.doc.undo, QKeySequence.StandardKey.Undo),
            m.addAction("Rétablir", self.doc.redo, QKeySequence.StandardKey.Redo)]
        m.addSeparator()
        self.edit_actions += [
            m.addAction("Dupliquer l'élément", self.doc.duplicate_selected, QKeySequence("Ctrl+D")),
            m.addAction("Supprimer l'élément", self.doc.delete_selected)]
        m.addSeparator()
        self.edit_actions += [
            m.addAction("Premier plan", lambda: self.doc.move_selected("top"),
                        QKeySequence("Ctrl+Shift+Up")),
            m.addAction("Arrière-plan", lambda: self.doc.move_selected("bottom"),
                        QKeySequence("Ctrl+Shift+Down"))]
        m.addSeparator()
        self.lock_action = m.addAction("Verrouiller / déverrouiller le titrage",
                                       lambda: self.lock_bar.set_locked(not self.edit_locked()),
                                       QKeySequence("Ctrl+L"))

        m = mb.addMenu("&Antenne")
        for action, label, key in (("play", "PLAY", "F1"), ("pause", "PAUSE", "F2"),
                                   ("return", "RETURN (précédent)", "F3"), ("next", "NEXT (suivant)", "F4"),
                                   ("folder_next", "FOLDER NEXT (dossier suivant)", "F5"),
                                   ("folder_previous", "Dossier précédent", "Shift+F5"),
                                   ("out", "OUT (sortie du titre)", "F8")):
            a = m.addAction(label, lambda a=action: self.playout.execute(a))
            a.setShortcut(QKeySequence(key))
            a.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
        m.addSeparator()
        m.addAction("Tout effacer (cut)", lambda: self.playout.execute("clear"), QKeySequence("Shift+F8"))

        m.addSeparator()
        tm = m.addMenu("Minuteurs")
        for ch in ("A", "B", "C", "D"):
            for act, label, key in (("toggle", "départ / pause", "F9" if ch == "A" else ""),
                                    ("reset", "remise à zéro", "Shift+F9" if ch == "A" else "")):
                a = tm.addAction(f"Minuteur {ch} : {label}",
                                 lambda a=act, c=ch: self.playout.timer_command(a, c))
                if key:
                    a.setShortcut(QKeySequence(key))
                    a.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
            tm.addSeparator()

        m = mb.addMenu("&Sorties")
        m.addAction("Paramètres des sorties et du contrôle...", self.open_settings, QKeySequence("Ctrl+,"))
        pm = m.addMenu("Mire de contrôle")
        self.pattern_actions = {}
        group = QActionGroup(self)
        for key, label in [(None, "Aucune (programme)")] + list(PATTERNS.items()):
            a = pm.addAction(label, lambda k=key: self.playout.set_pattern(k))
            a.setCheckable(True)
            a.setChecked(key is None)
            group.addAction(a)
            self.pattern_actions[key] = a
        m.addAction("Relancer les sorties", self.apply_outputs)
        m.addAction("Relancer le contrôle (HTTP / Stream Deck)", self.apply_controls)

        m = mb.addMenu("Fe&nêtres")
        for d in (self.dock_bin, self.dock_props, self.dock_mon, self.dock_live):
            m.addAction(d.toggleViewAction())
        m.addSeparator()
        m.addAction("Détacher la visu des sorties", lambda: self.dock_mon.setFloating(True))

        m = mb.addMenu("&Aide")
        m.addAction("Ouvrir le dossier des journaux", self._open_logs)
        m.addAction("À propos", self._about)

    def _build_shortcuts(self):
        # Télécommandes de présentation (PageUp / PageDown) : RETURN / NEXT
        for key, action in (("PgDown", "next"), ("PgUp", "return")):
            sc = QShortcut(QKeySequence(key), self)
            sc.setContext(Qt.ShortcutContext.ApplicationShortcut)
            sc.activated.connect(lambda a=action: self.playout.execute(a))

    # ================================================================ sorties
    def _close_outputs(self):
        for out in self.pvw_outputs:
            if out in self.playout.preview_sinks:
                self.playout.preview_sinks.remove(out)
            with contextlib.suppress(Exception):
                out.close()
                if isinstance(out, QWidget):
                    out.deleteLater()
        self.pvw_outputs = []
        for attr in ("ndi", "decklink"):
            out = getattr(self, attr)
            if out in self.playout.sinks:
                self.playout.sinks.remove(out)
            if out:
                out.close()
                setattr(self, attr, None)
        for w in self.screens.values():
            if w in self.playout.sinks:
                self.playout.sinks.remove(w)
            w.close()
            w.deleteLater()
        self.screens = {}

    def apply_outputs(self):
        self._close_outputs()
        s, p = self.settings, self.doc.project
        errors = []
        own_screen = self.screen().name() if self.screen() else ""
        for kind, name in (("fill", s.screen_fill), ("key", s.screen_key)):
            if name:
                if name == own_screen:
                    errors.append(f"Attention : la sortie {kind.upper()} recouvre l'écran de l'interface")
                try:
                    w = ScreenOutput(kind, name)
                    self.screens[kind] = w
                    self.playout.sinks.append(w)
                except Exception as exc:
                    errors.append(f"Écran {kind.upper()} : {exc}")
        if s.ndi_enabled:
            try:
                self.ndi = NdiOutput(s.ndi_name, s.ndi_mode, p.width, p.height, p.fps)
                self.playout.sinks.append(self.ndi)
            except Exception as exc:
                errors.append(f"NDI : {exc}")
        if s.decklink_enabled:
            try:
                self.decklink = DeckLinkOutput(s.decklink_mode, s.decklink_fill, s.decklink_key,
                                               s.decklink_video_mode, p.width, p.height, p.fps)
                self.playout.sinks.append(self.decklink)
            except Exception as exc:
                errors.append(f"SDI DeckLink : {exc}")
        # ---- preview (PVW) : titre en attente
        if s.pvw_screen:
            try:
                w = ScreenOutput("pvw", s.pvw_screen)
                self.pvw_outputs.append(w)
            except Exception as exc:
                errors.append(f"Écran PVW : {exc}")
        if s.pvw_ndi:
            try:
                self.pvw_outputs.append(NdiOutput(s.ndi_name, "pvw", p.width, p.height, p.fps))
            except Exception as exc:
                errors.append(f"NDI PVW : {exc}")
        if s.pvw_decklink:
            used = {s.decklink_fill, s.decklink_key} if s.decklink_enabled else set()
            if s.pvw_decklink in used:
                errors.append("SDI PVW : sortie déjà utilisée par le programme")
            else:
                try:
                    self.pvw_outputs.append(DeckLinkOutput("fill", s.pvw_decklink, "",
                                                           s.decklink_video_mode, p.width,
                                                           p.height, p.fps))
                except Exception as exc:
                    errors.append(f"SDI PVW : {exc}")
        self.playout.preview_sinks.extend(self.pvw_outputs)
        self.playout.mark_dirty()
        for e in errors:
            journal.event("ERREUR", e)
        if errors:
            self.statusBar().showMessage(" | ".join(errors), 15000)
        self._refresh_outputs_status()

    def apply_controls(self):
        s = self.settings
        if self.http:
            self.http.close()
            self.http = None
        if self.streamdeck:
            self.streamdeck.close()
            self.streamdeck = None
        self.control_status = {"http": "désactivée", "streamdeck": "désactivé"}
        if s.http_enabled:
            host = "0.0.0.0" if s.http_lan else "127.0.0.1"
            try:
                self.http = HttpControl(self.bridge, self.playout.live_status, host, s.http_port,
                                        fields_provider=self.playout.fields)
                self.http.start()
                self.control_status["http"] = f"port {s.http_port}"
            except Exception as exc:
                self.control_status["http"] = f"erreur ({exc})"
        if s.streamdeck_enabled:
            try:
                self.streamdeck = StreamDeckControl(self.bridge, s.streamdeck_keys,
                                                    s.streamdeck_brightness)
                self.control_status["streamdeck"] = self.streamdeck.start()
                self.streamdeck.refresh(self.playout.status)
            except Exception as exc:
                self.streamdeck = None
                self.control_status["streamdeck"] = "non connecté"
                self.status_lbl.setToolTip(f"Stream Deck : {exc}")
        self._refresh_outputs_status()

    def _outputs_text(self) -> str:
        parts = []
        for kind in ("fill", "key"):
            w = self.screens.get(kind)
            parts.append(f"Écran {kind.upper()} : {w.screen_name if w else 'off'}")
        if self.ndi:
            parts.append(f"NDI : {', '.join(self.ndi.stream_names())} "
                         f"({self.ndi.connections()} connexion(s))")
        else:
            parts.append("NDI : off")
        if self.decklink:
            parts.append(self.decklink.outputs_text())
        elif self.settings.decklink_enabled:
            parts.append("SDI : en défaut (voir Sorties > Relancer les sorties)")
        if self.pvw_outputs:
            names = []
            for o in self.pvw_outputs:
                if isinstance(o, ScreenOutput):
                    names.append(f"écran {o.screen_name}")
                elif isinstance(o, NdiOutput):
                    names.append(f"NDI {o.name} PVW")
                else:
                    names.append(f"SDI {o.fill_info.name}")
            parts.append("PVW : " + ", ".join(names))
        return " | ".join(parts)

    def _refresh_outputs_status(self):
        self.monitor.show_status(self.playout.status, self._outputs_text())
        if self.streamdeck:
            with contextlib.suppress(Exception):
                self.streamdeck.refresh_timers(self.playout.timer_status())
        p = self.doc.project
        self.status_lbl.setText(
            f"{p.width}x{p.height} @ {p.fps:g} i/s  |  Fill {'shaped' if self.settings.shaped_fill else 'unshaped'}"
            f"  |  HTTP : {self.control_status['http']}  |  Stream Deck : {self.control_status['streamdeck']}")
        self._show_load(*self.playout.take_load())

    def _show_load(self, load: float, skipped: int):
        pct = round(load * 100)
        color = "#c4161c" if pct >= 100 or skipped else "#c77800" if pct >= LOAD_WARN else "#3a8a3a"
        text = f"Charge {pct} %" + (f" ({skipped} image(s) sautée(s))" if skipped else "")
        self.load_lbl.setText(text)
        self.load_lbl.setStyleSheet(f"color:white;background:{color};padding:0 6px;border-radius:3px")

    # ================================================================ antenne
    def _playout_state(self):
        st = self.playout.status
        # plus rien à l'antenne (OUT, Tout effacer) : le verrou posé par l'IN se relâche
        on_air = bool(st.get("on_air"))
        if self._was_on_air and not on_air and self.edit_locked() and self._lock_reason == "antenne":
            self.set_edit_lock(False, "fin d'antenne")
        self._was_on_air = on_air
        self.bin.set_state(st["folder_index"], st["title_index"], st["program_id"], st["cued_id"])
        self.canvas.on_air_id = st["program_id"]
        self.canvas.update()
        # le titre en attente devient le titre édité (comportement PowerPoint)
        if st["cued_id"] and st["cued_id"] != self.doc.current_title_id:
            self.doc.set_current_title(st["cued_id"])
        elif not st["cued_id"]:
            self.doc.set_current_title(None)
        a = self.pattern_actions.get(st.get("pattern"))
        if a is not None and not a.isChecked():
            a.setChecked(True)
        if self.streamdeck:
            self.streamdeck.refresh(dict(st, timers=self.playout.timer_status()))
        self._refresh_outputs_status()

    # ================================================================ verrou d'édition
    def edit_locked(self) -> bool:
        return self.lock_bar.is_locked()

    def set_edit_lock(self, locked: bool, reason: str = "manuel") -> None:
        """Verrouille (grise) ou libère la zone de modification du titrage.
        reason : "antenne" (passage IN), "fin d'antenne", "manuel"."""
        if self.lock_bar.is_locked() != locked:
            self._pending_reason = reason
            self.lock_bar.set_locked(locked)      # -> _edit_lock_toggled
        else:
            if locked:
                self._lock_reason = reason
            self._apply_edit_lock(locked)

    def _arm_edit_lock(self, _title_id: str = ""):
        """Chaque passage IN réarme le verrou, même s'il avait été ouvert."""
        self.set_edit_lock(True, "antenne")

    def _edit_lock_toggled(self, locked: bool):
        # clic sur le cadenas : aucune raison en attente = action de l'opérateur
        reason, self._pending_reason = self._pending_reason or "manuel", None
        self._lock_reason = reason if locked else ""
        self._apply_edit_lock(locked)
        if reason == "manuel":
            journal.event("VERROU", "titrage " + ("verrouillé" if locked else "déverrouillé")
                          + " par l'opérateur")
        elif not locked:
            journal.event("VERROU", f"titrage déverrouillé ({reason})")

    def _apply_edit_lock(self, locked: bool):
        enabled = not locked
        self.canvas.setEnabled(enabled)
        self.tools_bar.setEnabled(enabled)
        self.prop_tabs.setEnabled(enabled)
        for a in self.edit_actions:
            a.setEnabled(enabled)
        self.canvas.update()
        self.statusBar().showMessage(
            "Titrage verrouillé : cliquer sur le cadenas pour modifier" if locked
            else "Titrage déverrouillé", 4000)

    def _take_id(self, title_id: str):
        self.playout.cue_title_id(title_id)
        self.playout.play()

    def on_remote_command(self, action: str, params: dict):
        """Commandes reçues du Stream Deck / de l'API HTTP (thread interface)."""
        if action == "text":
            name = params.get("name") or params.get("element") or ""
            ok = self.playout.set_live_text(name, params.get("value", ""),
                                            "cue" if params.get("target") == "cue" else "program")
            if not ok:
                self.statusBar().showMessage(f"API : champ texte « {name} » introuvable", 5000)
            return
        if action == "cue":
            with contextlib.suppress(ValueError):
                self.playout.cue(int(params.get("folder", self.playout.cue_folder)),
                                 int(params.get("title", 0)))
            return
        if action == "timer":
            value = params.get("value")
            try:
                value = float(value) if value not in (None, "") else None
            except ValueError:
                value = None
            if not self.playout.timer_command(params.get("action", "toggle"),
                                              params.get("ch", "A"), value):
                self.statusBar().showMessage("API : commande de minuteur invalide", 5000)
            return
        if action == "pattern":
            name = params.get("name", "off")
            self.playout.set_pattern(None if name in ("", "off", "none") else name)
            return
        self.playout.execute(action)

    def _focus_text(self):
        self.prop_tabs.setCurrentWidget(self.element_panel)
        QTimer.singleShot(0, self.element_panel.focus_text)

    # ================================================================ projet
    def _update_title_bar(self):
        p = self.doc.project
        name = os.path.basename(p.path) if p.path else p.name
        self.setWindowTitle(f"{APP_NAME} {__version__} - {name}{' *' if self.doc.modified else ''}")

    def _project_replaced(self):
        self.playout.set_project(self.doc.project)
        self.static.invalidate()
        self.apply_outputs()
        self._update_title_bar()

    def _replace_project(self, project: Project):
        if not self._confirm_discard():
            return
        self.doc.set_project(project)

    def _confirm_discard(self) -> bool:
        if not self.doc.modified:
            return True
        r = QMessageBox.question(self, "Projet modifié", "Enregistrer les modifications ?",
                                 QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard
                                 | QMessageBox.StandardButton.Cancel)
        if r == QMessageBox.StandardButton.Save:
            return self.save_project()
        return r == QMessageBox.StandardButton.Discard

    def new_project(self):
        p = Project(name="Nouveau projet", width=self.doc.project.width,
                    height=self.doc.project.height, fps=self.doc.project.fps)
        from ..model import Folder, make_lower_third
        p.folders = [Folder(name="Dossier 1", titles=[make_lower_third("Bandeau 1", w=p.width, h=p.height)])]
        self._replace_project(p)

    def open_project(self):
        if not self._confirm_discard():
            return
        path, _ = QFileDialog.getOpenFileName(self, "Ouvrir un projet", "", FILE_FILTER)
        if not path:
            return
        try:
            p = Project.load(path)
        except Exception as exc:
            QMessageBox.warning(self, "Ouverture impossible", str(exc))
            return
        self.doc.set_project(p)
        self.settings.last_project = path
        self.settings.save()

    def save_project(self) -> bool:
        if not self.doc.project.path:
            return self.save_project_as()
        try:
            self.doc.project.save(self.doc.project.path)
        except Exception as exc:
            QMessageBox.warning(self, "Enregistrement impossible", str(exc))
            return False
        self.doc.set_modified(False)
        self.settings.last_project = self.doc.project.path
        self.settings.save()
        self.statusBar().showMessage(f"Enregistré : {self.doc.project.path}", 4000)
        return True

    def save_project_as(self) -> bool:
        path, _ = QFileDialog.getSaveFileName(self, "Enregistrer le projet", "projet.synthe", FILE_FILTER)
        if not path:
            return False
        if not os.path.splitext(path)[1]:
            path += ".synthe"
        self.doc.project.path = path
        self.doc.project.name = os.path.splitext(os.path.basename(path))[0]
        return self.save_project()

    def open_settings(self):
        dlg = SettingsDialog(self, self.settings, self.doc.project)
        if dlg.exec():
            fmt_changed = dlg.apply()
            if fmt_changed:
                self.doc.set_modified(True)
                self.playout.start()  # nouvelle cadence
                self.bin.reload()
            self.apply_outputs()
            self.apply_controls()
            self._apply_autosave_interval()
            self.canvas.update()

    # ================================================================ secours et journaux
    def _mark_autosave(self, *_):
        self._autosave_dirty = True

    def _apply_autosave_interval(self):
        sec = int(self.settings.autosave_interval or 0)
        if sec > 0 and self.autosaver is not None:
            self._autosave_timer.start(sec * 1000)
        else:
            self._autosave_timer.stop()

    def autosave(self) -> bool:
        if self.autosaver is None or not self._autosave_dirty:
            return False
        try:
            self.autosaver.save(self.doc.project)
            self._autosave_dirty = False
            return True
        except Exception as exc:  # noqa: BLE001
            journal.log.warning("sauvegarde de secours impossible : %s", exc)
            self.statusBar().showMessage(f"Sauvegarde de secours impossible : {exc}", 8000)
            return False

    def _open_logs(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl.fromLocalFile(journal.logs_dir()))

    def _about(self):
        QMessageBox.about(self, APP_NAME,
                          f"<b>{APP_NAME} {__version__}</b><br>Générateur de caractères : sorties KEY/FILL "
                          "(écrans, NDI), ingest PNG/TGA/séquences/MOV alpha, pilotage Stream Deck et HTTP.<br><br>"
                          "Raccourcis : F1 PLAY, F2 PAUSE, F3 RETURN, F4 NEXT, F5 FOLDER NEXT, F8 OUT, "
                          "PageUp/PageDown = RETURN/NEXT.<br>"
                          "F9 / Maj+F9 : minuteur A départ-pause / remise à zéro.<br>"
                          "Champs dynamiques dans les textes : {HEURE}, {HM}, {DATE}.")

    # ================================================================ fermeture
    def _restore_layout(self):
        qs = QSettings(APP_NAME, APP_NAME)
        geo, state = qs.value("geometry"), qs.value("state")
        if isinstance(geo, QByteArray):
            self.restoreGeometry(geo)
        if isinstance(state, QByteArray):
            self.restoreState(state)

    def closeEvent(self, ev):
        if not self._confirm_discard():
            ev.ignore()
            return
        qs = QSettings(APP_NAME, APP_NAME)
        qs.setValue("geometry", self.saveGeometry())
        qs.setValue("state", self.saveState())
        self.playout.stop()
        self.playout.clear()
        self.playout.flush_journal(force=True)
        self._close_outputs()
        if self.http:
            self.http.close()
        if self.streamdeck:
            self.streamdeck.close()
        self.settings.save()
        if self.autosaver is not None:
            self.autosaver.end()
        journal.event("SESSION", "fermeture normale")
        ev.accept()
