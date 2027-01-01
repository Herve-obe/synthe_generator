"""Paramètres : format, sorties KEY/FILL (écrans, NDI, SDI), preview, contrôle (HTTP, Stream Deck),
comportement."""
from __future__ import annotations

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..control.streamdeck_control import streamdeck_error
from ..outputs.decklink_output import MODE_LABELS, auto_mode, compatible_modes, list_devices
from ..outputs.screen_output import screen_label
from ..settings import ACTIONS, DECK_MODELS, AppSettings, default_layout

RESOLUTIONS = [(1920, 1080), (1280, 720), (3840, 2160), (1080, 1920), (1024, 576), (720, 576)]
FRAMERATES = [23.976, 24.0, 25.0, 29.97, 30.0, 50.0, 59.94, 60.0]


class SettingsDialog(QDialog):
    def __init__(self, parent, settings: AppSettings, project, deck_keys: int = 0):
        """deck_keys : nombre de touches du Stream Deck branché (sa disposition s'affiche d'abord)."""
        super().__init__(parent)
        self.setWindowTitle("Paramètres")
        self.settings = settings
        self.project = project
        self.resize(620, 560)
        lay = QVBoxLayout(self)
        tabs = QTabWidget()
        lay.addWidget(tabs)

        # ---------------------------------------------------- format & sorties
        w = QWidget()
        v = QVBoxLayout(w)
        g = QGroupBox("Format du projet")
        f = QFormLayout(g)
        self.res = QComboBox()
        res_list = list(RESOLUTIONS)
        if (project.width, project.height) not in res_list:
            res_list.append((project.width, project.height))
        for rw, rh in res_list:
            self.res.addItem(f"{rw} x {rh}", f"{rw}x{rh}")
        self.res.setCurrentIndex(max(0, self.res.findData(f"{project.width}x{project.height}")))
        f.addRow("Résolution", self.res)
        self.fps = QComboBox()
        for r in FRAMERATES:
            self.fps.addItem(f"{r:g} i/s", r)
        idx = self.fps.findData(project.fps)
        if idx < 0:
            self.fps.addItem(f"{project.fps:g} i/s", project.fps)
            idx = self.fps.count() - 1
        self.fps.setCurrentIndex(idx)
        f.addRow("Cadence", self.fps)
        v.addWidget(g)

        g = QGroupBox("Signal FILL")
        f = QFormLayout(g)
        self.shaped = QComboBox()
        self.shaped.addItem("Shaped / prémultiplié (keyer en mode shaped)", True)
        self.shaped.addItem("Unshaped / non prémultiplié (keyer en mode linear)", False)
        self.shaped.setCurrentIndex(0 if settings.shaped_fill else 1)
        f.addRow("Type de fill", self.shaped)
        v.addWidget(g)

        g = QGroupBox("Sorties écran (GPU -> convertisseur HDMI/SDI -> mélangeur)")
        f = QFormLayout(g)
        self.scr_fill = QComboBox()
        self.scr_key = QComboBox()
        for cb, cur in ((self.scr_fill, settings.screen_fill), (self.scr_key, settings.screen_key)):
            cb.addItem("Désactivée", "")
            for s in QGuiApplication.screens():
                cb.addItem(screen_label(s), s.name())
            i = cb.findData(cur)
            cb.setCurrentIndex(max(0, i))
        f.addRow("Écran FILL", self.scr_fill)
        f.addRow("Écran KEY", self.scr_key)
        f.addRow(QLabel("Astuce : régler les écrans de sortie à la résolution et à la cadence du projet."))
        v.addWidget(g)

        g = QGroupBox("NDI")
        f = QFormLayout(g)
        self.ndi_on = QCheckBox("Activer la sortie NDI")
        self.ndi_on.setChecked(settings.ndi_enabled)
        f.addRow(self.ndi_on)
        self.ndi_name = QLineEdit(settings.ndi_name)
        f.addRow("Nom de la source", self.ndi_name)
        self.ndi_mode = QComboBox()
        self.ndi_mode.addItem("1 flux avec alpha (fill + key intégrés)", "alpha")
        self.ndi_mode.addItem("2 flux séparés : « nom FILL » et « nom KEY »", "keyfill")
        self.ndi_mode.addItem("Les 3 flux (alpha + FILL + KEY)", "both")
        self.ndi_mode.setCurrentIndex(max(0, self.ndi_mode.findData(settings.ndi_mode)))
        f.addRow("Mode", self.ndi_mode)
        v.addWidget(g)
        v.addStretch(1)
        tabs.addTab(w, "Format et sorties")

        # ---------------------------------------------------- SDI DeckLink
        w = QWidget()
        v = QVBoxLayout(w)
        g = QGroupBox("Sortie SDI KEY / FILL (carte Blackmagic DeckLink)")
        f = QFormLayout(g)
        self.dl_on = QCheckBox("Activer la sortie SDI DeckLink")
        self.dl_on.setChecked(settings.decklink_enabled)
        f.addRow(self.dl_on)
        self.dl_mode = QComboBox()
        self.dl_mode.addItem("Keyer externe : FILL et KEY sur 2 connecteurs d'une même sortie "
                             "(synchrones)", "keyer")
        self.dl_mode.addItem("Deux sorties : FILL sur une sortie, KEY sur une autre", "two")
        self.dl_mode.setCurrentIndex(max(0, self.dl_mode.findData(settings.decklink_mode)))
        f.addRow("Mode", self.dl_mode)
        self.dl_devices, dl_err = list_devices()
        self.dl_fill = QComboBox()
        self.dl_key = QComboBox()
        for cb, cur in ((self.dl_fill, settings.decklink_fill), (self.dl_key, settings.decklink_key)):
            for d in self.dl_devices:
                keyer = "keyer externe" if d.external_keying else "sans keyer externe"
                cb.addItem(f"{d.name}  ({keyer})", d.name)
            if cur and cb.findData(cur) < 0:
                cb.addItem(f"{cur} (absente)", cur)
            i = cb.findData(cur)
            cb.setCurrentIndex(i if i >= 0 else (min(1, cb.count() - 1) if cb is self.dl_key else 0))
        self.dl_fill_lbl = QLabel("Sortie DeckLink")
        f.addRow(self.dl_fill_lbl, self.dl_fill)
        self.dl_key_lbl = QLabel("Sortie KEY")
        f.addRow(self.dl_key_lbl, self.dl_key)
        self.dl_vmode = QComboBox()
        f.addRow("Mode vidéo SDI", self.dl_vmode)
        self.dl_info = QLabel()
        self.dl_info.setWordWrap(True)
        f.addRow(self.dl_info)
        help_lbl = QLabel(
            "Prérequis : pilote Blackmagic Desktop Video installé. Le type de fill (shaped / unshaped) "
            "est celui de l'onglet « Format et sorties ». En mode keyer externe, le connecteur qui porte "
            "le KEY dépend de la carte et de son profil (Blackmagic Desktop Video Setup). En mode deux "
            "sorties, la synchronisation FILL / KEY n'est garantie que si les deux sorties sont sur la "
            "même référence (genlock).")
        help_lbl.setWordWrap(True)
        f.addRow(help_lbl)
        if not self.dl_devices:
            lab = QLabel(f"Aucune carte DeckLink disponible : {dl_err or 'aucune carte détectée'}")
            lab.setWordWrap(True)
            f.addRow(lab)
            if not settings.decklink_enabled:
                self.dl_on.setEnabled(False)
        v.addWidget(g)
        v.addStretch(1)
        tabs.addTab(w, "Sortie SDI DeckLink")
        self.dl_mode.currentIndexChanged.connect(self._dl_update)
        self.dl_fill.currentIndexChanged.connect(self._dl_update)
        self.res.currentIndexChanged.connect(self._dl_modes)
        self.fps.currentIndexChanged.connect(self._dl_modes)
        self._dl_modes()

        # ---------------------------------------------------- preview (PVW)
        w = QWidget()
        v = QVBoxLayout(w)
        g = QGroupBox("Sortie preview (PVW) : le titre en attente, sur fond noir")
        f = QFormLayout(g)
        self.pvw_screen = QComboBox()
        self.pvw_screen.addItem("Désactivée", "")
        for sc in QGuiApplication.screens():
            self.pvw_screen.addItem(screen_label(sc), sc.name())
        self.pvw_screen.setCurrentIndex(max(0, self.pvw_screen.findData(settings.pvw_screen)))
        f.addRow("Écran PVW", self.pvw_screen)
        self.pvw_ndi = QCheckBox("Flux NDI « <nom de la source> PVW »")
        self.pvw_ndi.setChecked(settings.pvw_ndi)
        f.addRow(self.pvw_ndi)
        self.pvw_dl = QComboBox()
        self.pvw_dl.addItem("Désactivée", "")
        for d in self.dl_devices:
            self.pvw_dl.addItem(d.name, d.name)
        if settings.pvw_decklink and self.pvw_dl.findData(settings.pvw_decklink) < 0:
            self.pvw_dl.addItem(f"{settings.pvw_decklink} (absente)", settings.pvw_decklink)
        self.pvw_dl.setCurrentIndex(max(0, self.pvw_dl.findData(settings.pvw_decklink)))
        f.addRow("Sortie SDI PVW", self.pvw_dl)
        lab = QLabel("Le PVW montre ce que PLAY enverra à l'antenne : le titre en attente (cadre vert du "
                     "chutier), image fixe, minuteurs vivants. Utile pour un moniteur de régie ou "
                     "l'entrée preview d'un mélangeur. La sortie SDI PVW doit être une sortie DeckLink "
                     "libre (pas celle du programme) et utilise le mode vidéo de l'onglet SDI.")
        lab.setWordWrap(True)
        f.addRow(lab)
        v.addWidget(g)
        v.addStretch(1)
        tabs.addTab(w, "Preview (PVW)")

        # ---------------------------------------------------- contrôle
        w = QWidget()
        v = QVBoxLayout(w)
        g = QGroupBox("API HTTP (Companion, Stream Deck, télécommande web)")
        f = QFormLayout(g)
        self.http_on = QCheckBox("Activer")
        self.http_on.setChecked(settings.http_enabled)
        f.addRow(self.http_on)
        self.http_port = QSpinBox()
        self.http_port.setRange(1024, 65535)
        self.http_port.setValue(settings.http_port)
        f.addRow("Port", self.http_port)
        self.http_lan = QCheckBox("Accessible depuis le réseau (sinon cette machine uniquement)")
        self.http_lan.setChecked(settings.http_lan)
        f.addRow(self.http_lan)
        v.addWidget(g)

        g = QGroupBox("Stream Deck (USB direct)")
        sd = QVBoxLayout(g)
        f = QFormLayout()
        self.sd_on = QCheckBox("Activer (fermer le logiciel Elgato Stream Deck)")
        self.sd_on.setChecked(settings.streamdeck_enabled)
        f.addRow(self.sd_on)
        self.sd_bright = QSpinBox()
        self.sd_bright.setRange(0, 100)
        self.sd_bright.setSuffix(" %")
        self.sd_bright.setValue(settings.streamdeck_brightness)
        f.addRow("Luminosité", self.sd_bright)
        self.sd_model = QComboBox()
        for name, rows, cols in DECK_MODELS:
            self.sd_model.addItem(name, (rows, cols))
        self.sd_model.setCurrentIndex(next((i for i, (_n, r, c) in enumerate(DECK_MODELS) if r * c == deck_keys), 0))
        reset = QPushButton("Disposition par défaut")
        reset.clicked.connect(lambda: self._sd_fill(default_layout(*self.sd_model.currentData())))
        row = QHBoxLayout()
        row.addWidget(self.sd_model, 1)
        row.addWidget(reset)
        f.addRow("Disposition pour", row)
        sd.addLayout(f)
        self.sd_grid = QGridLayout()
        sd.addLayout(self.sd_grid)
        hint = QLabel("Touches DOSSIER : dossiers du chutier. Touches TITRE : titres du dossier en cours, dans "
                      "l'ordre du chutier ; un appui passe le titre à l'antenne. Plus d'éléments que de touches : "
                      "la dernière touche du groupe passe à la page suivante. Nom d'un titre sur sa touche : "
                      "propriétés du titre.")
        hint.setWordWrap(True)
        sd.addWidget(hint)
        if streamdeck_error():
            lab = QLabel(f"Bibliothèque Stream Deck indisponible : {streamdeck_error()}")
            lab.setWordWrap(True)
            sd.addWidget(lab)
        self._sd_layouts = {n: dict(layout) for n, layout in settings.streamdeck_layouts.items()}
        self._sd_model: tuple[int, int] | None = None     # modèle affiché dans la grille
        self.sd_keys: list[QComboBox] = []
        self.sd_model.currentIndexChanged.connect(self._sd_show)
        self._sd_show()
        v.addWidget(g)
        v.addStretch(1)
        tabs.addTab(w, "Contrôle")

        # ---------------------------------------------------- comportement
        w = QWidget()
        f = QFormLayout(w)
        self.nav = QCheckBox("NEXT / PREVIOUS envoient directement le titre à l'antenne "
                             "quand un titre est déjà à l'antenne (mode PowerPoint)")
        self.nav.setChecked(settings.navigate_takes)
        f.addRow(self.nav)
        self.live = QCheckBox("Édition en direct : toute modification du titre à l'antenne "
                              "est diffusée immédiatement")
        self.live.setChecked(settings.live_edit)
        f.addRow(self.live)
        self.safe = QCheckBox("Afficher les zones de sécurité (93 % / 90 %)")
        self.safe.setChecked(settings.show_safe_areas)
        f.addRow(self.safe)
        self.autosave = QSpinBox()
        self.autosave.setRange(0, 3600)
        self.autosave.setSingleStep(15)
        self.autosave.setSuffix(" s")
        self.autosave.setSpecialValueText("désactivée")
        self.autosave.setValue(settings.autosave_interval)
        self.autosave.setToolTip("Copie de secours du projet en cours, proposée au redémarrage "
                                 "après un plantage. Le fichier projet n'est pas modifié.")
        f.addRow("Sauvegarde de secours toutes les", self.autosave)
        tabs.addTab(w, "Comportement")

        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    # ---------------------------------------------------- DeckLink : listes dépendantes
    # ---------------------------------------------------- Stream Deck
    def _sd_show(self):
        """Grille des touches du modèle choisi, avec sa disposition (modifiée ou par défaut)."""
        self._sd_store()
        for cb in self.sd_keys:
            self.sd_grid.removeWidget(cb)
            cb.deleteLater()
        rows, cols = self._sd_model = self.sd_model.currentData()
        self.sd_keys = []
        for i in range(rows * cols):
            cb = QComboBox()
            cb.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            cb.setMinimumContentsLength(6)
            cb.setToolTip(f"Touche {i + 1}")
            for k, label in ACTIONS.items():
                cb.addItem(label, k)
            self.sd_grid.addWidget(cb, *divmod(i, cols))
            self.sd_keys.append(cb)
        self._sd_fill(self._sd_layouts.get(str(rows * cols)) or default_layout(rows, cols))

    def _sd_fill(self, layout: dict[str, str]):
        for i, cb in enumerate(self.sd_keys):
            cb.setCurrentIndex(max(0, cb.findData(layout.get(str(i), "none"))))

    def _sd_store(self):
        """Garde la disposition affichée ; identique à celle par défaut, rien n'est enregistré."""
        if self._sd_model is None:
            return
        rows, cols = self._sd_model
        layout = {str(i): cb.currentData() for i, cb in enumerate(self.sd_keys) if cb.currentData() != "none"}
        if layout == default_layout(rows, cols):
            self._sd_layouts.pop(str(rows * cols), None)
        else:
            self._sd_layouts[str(rows * cols)] = layout

    def _dl_modes(self):
        rw, rh = (int(v) for v in self.res.currentData().split("x"))
        fps = float(self.fps.currentData())
        cur = self.dl_vmode.currentData() if self.dl_vmode.count() else self.settings.decklink_video_mode
        self.dl_vmode.blockSignals(True)
        self.dl_vmode.clear()
        auto = auto_mode(rw, rh, fps)
        self.dl_vmode.addItem(f"Automatique ({MODE_LABELS[auto]})" if auto
                              else "Automatique (aucun mode compatible)", "auto")
        for m in compatible_modes(rw, rh, fps):
            self.dl_vmode.addItem(MODE_LABELS[m], m)
        self.dl_vmode.setCurrentIndex(max(0, self.dl_vmode.findData(cur)))
        self.dl_vmode.blockSignals(False)
        self._dl_update()

    def _dl_update(self):
        two = self.dl_mode.currentData() == "two"
        self.dl_fill_lbl.setText("Sortie FILL" if two else "Sortie DeckLink")
        self.dl_key.setVisible(two)
        self.dl_key_lbl.setVisible(two)
        rw, rh = (int(v) for v in self.res.currentData().split("x"))
        fps = float(self.fps.currentData())
        if not compatible_modes(rw, rh, fps):
            self.dl_info.setText(f"Le format du projet ({rw}x{rh} à {fps:g} i/s) n'existe pas en SDI : "
                                 "choisir par exemple 1920 x 1080 à 25 i/s.")
            return
        dev = next((d for d in self.dl_devices if d.name == self.dl_fill.currentData()), None)
        if dev and not two and not dev.external_keying:
            self.dl_info.setText(f"« {dev.name} » n'annonce pas de keyer externe : choisir le mode "
                                 "« deux sorties » ou changer le profil de la carte.")
        else:
            self.dl_info.setText("")

    def apply(self) -> bool:
        """Écrit les valeurs dans settings/projet. Retourne True si le format a changé."""
        s = self.settings
        rw, rh = (int(v) for v in self.res.currentData().split("x"))
        fps = float(self.fps.currentData())
        fmt_changed = (rw, rh, fps) != (self.project.width, self.project.height, self.project.fps)
        self.project.width, self.project.height, self.project.fps = rw, rh, fps
        s.shaped_fill = bool(self.shaped.currentData())
        s.screen_fill = self.scr_fill.currentData()
        s.screen_key = self.scr_key.currentData()
        s.ndi_enabled = self.ndi_on.isChecked()
        s.ndi_name = self.ndi_name.text().strip() or "TitroCast"
        s.ndi_mode = self.ndi_mode.currentData()
        s.decklink_enabled = self.dl_on.isChecked()
        s.decklink_mode = self.dl_mode.currentData()
        s.decklink_fill = self.dl_fill.currentData() or ""
        s.decklink_key = self.dl_key.currentData() or ""
        s.decklink_video_mode = self.dl_vmode.currentData() or "auto"
        s.http_enabled = self.http_on.isChecked()
        s.http_port = self.http_port.value()
        s.http_lan = self.http_lan.isChecked()
        s.streamdeck_enabled = self.sd_on.isChecked()
        s.streamdeck_brightness = self.sd_bright.value()
        self._sd_store()
        s.streamdeck_layouts = self._sd_layouts
        s.navigate_takes = self.nav.isChecked()
        s.live_edit = self.live.isChecked()
        s.show_safe_areas = self.safe.isChecked()
        s.autosave_interval = self.autosave.value()
        s.pvw_screen = self.pvw_screen.currentData() or ""
        s.pvw_ndi = self.pvw_ndi.isChecked()
        s.pvw_decklink = self.pvw_dl.currentData() or ""
        s.save()
        return fmt_changed
