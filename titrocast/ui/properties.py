"""Panneaux de propriétés : élément sélectionné, réglages du titre, calques."""
from __future__ import annotations

import time

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFontComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..media import find_sequence, probe_video, timecode
from ..model import (
    END_ACTIONS,
    TIMER_CHANNELS,
    TIMER_MODE_LABELS,
    TRANSITION_LABELS,
    TRANSITIONS,
    default_name,
    media_end,
)
from .document import Document
from .widgets import ColorEditor

TYPE_LABELS = {
    "text": "Texte", "rect": "Rectangle", "ellipse": "Ellipse / cercle", "line": "Ligne",
    "triangle": "Triangle", "image": "Image (PNG/TGA)", "sequence": "Séquence d'images",
    "video": "Vidéo (MOV alpha)", "timer": "Minuteur", "qrcode": "QR code",
}


def _spin(lo, hi, dec=0, step=1.0, suffix=""):
    sp = QDoubleSpinBox()
    sp.setRange(lo, hi)
    sp.setDecimals(dec)
    sp.setSingleStep(step)
    sp.setKeyboardTracking(False)
    if suffix:
        sp.setSuffix(suffix)
    return sp


class ElementPanel(QScrollArea):
    """Propriétés de l'élément sélectionné (formulaire construit selon le type)."""
    preview_changed = Signal()   # position de défilement d'un média modifiée : redessiner

    def __init__(self, doc: Document, static_resolver):
        super().__init__()
        self.doc = doc
        self.static = static_resolver
        self.setWidgetResizable(True)
        self._bindings = []   # (getter, setter_widget)
        self._text_edit = None
        self._timing_cache = {}
        self._trim_open = False   # section « Découpe IN / OUT » dépliée (gardé pendant la session)
        # lecture d'essai d'un média dans l'éditeur (barre de lecture)
        self._pv_timer = QTimer(self)
        self._pv_timer.setInterval(40)
        self._pv_timer.timeout.connect(self._pv_step)
        self._pv = None
        doc.selection_changed.connect(self.rebuild)
        doc.current_title_changed.connect(self.rebuild)
        doc.title_changed.connect(lambda _id: self.sync())
        self.rebuild()

    # -------------------------------------------------------------- liaison
    def _edit(self, el, attr, value):
        if getattr(el, attr) == value:
            return
        self.doc.checkpoint(f"{el.id}:{attr}")
        setattr(el, attr, value)
        self.doc.notify()

    def _bind_spin(self, form, label, el, attr, sp):
        sp.setValue(getattr(el, attr))
        sp.valueChanged.connect(lambda v: self._edit(el, attr, float(v)))
        self._bindings.append((lambda: getattr(el, attr), sp.setValue, sp))
        form.addRow(label, sp)
        return sp

    def _bind_check(self, form, label, el, attr):
        cb = QCheckBox(label)
        cb.setChecked(getattr(el, attr))
        cb.toggled.connect(lambda v: self._edit(el, attr, bool(v)))
        self._bindings.append((lambda: getattr(el, attr), cb.setChecked, cb))
        form.addRow("", cb)
        return cb

    def _bind_combo(self, form, label, el, attr, items):
        cb = QComboBox()
        for key, text in items:
            cb.addItem(text, key)
        cb.setCurrentIndex(max(0, cb.findData(getattr(el, attr))))
        cb.currentIndexChanged.connect(lambda _i: self._edit(el, attr, cb.currentData()))
        self._bindings.append((lambda: getattr(el, attr),
                               lambda v: cb.setCurrentIndex(max(0, cb.findData(v))), cb))
        form.addRow(label, cb)
        return cb

    def _bind_color(self, form, label, el, attr):
        ce = ColorEditor(getattr(el, attr))
        ce.colorChanged.connect(lambda c: self._edit(el, attr, list(c)))
        self._bindings.append((lambda: getattr(el, attr), ce.set_rgba, ce))
        form.addRow(label, ce)
        return ce

    def sync(self):
        """Rafraîchit les valeurs affichées (ex. après un déplacement à la souris)."""
        for getter, setter, widget in self._bindings:
            if widget.hasFocus():
                continue
            widget.blockSignals(True)
            try:
                setter(getter())
            finally:
                widget.blockSignals(False)
        if self._text_edit is not None:
            # Le texte ne diffère que s'il a été modifié ailleurs (saisie live, API) :
            # on le met à jour même si le champ a le focus, en conservant le curseur.
            el = self.doc.selected()
            if (el is not None and el.type in ("text", "qrcode")
                    and self._text_edit.toPlainText() != el.text):
                pos = self._text_edit.textCursor().position()
                self._text_edit.blockSignals(True)
                self._text_edit.setPlainText(el.text)
                cur = self._text_edit.textCursor()
                cur.setPosition(min(pos, len(el.text)))
                self._text_edit.setTextCursor(cur)
                self._text_edit.blockSignals(False)

    def focus_text(self):
        if self._text_edit is not None:
            self._text_edit.setFocus()
            self._text_edit.selectAll()

    # -------------------------------------------------------------- construction
    def rebuild(self):
        el = self.doc.selected()
        self._stop_preview()
        if self.static.scrub:
            self.static.scrub.clear()          # l'éditeur revient au point IN
            self.preview_changed.emit()
        self._bindings = []
        self._text_edit = None
        root = QWidget()
        lay = QVBoxLayout(root)
        lay.setContentsMargins(6, 6, 6, 6)
        if el is None:
            lab = QLabel("Aucun élément sélectionné.\n\nOutils : Texte, Rectangle, Ellipse "
                         "(Maj = cercle), Ligne, Triangle, ou import PNG / TGA / séquence / MOV.")
            lab.setWordWrap(True)
            lay.addWidget(lab)
            lay.addStretch(1)
            self.setWidget(root)
            return

        head = QLabel(f"<b>{TYPE_LABELS.get(el.type, el.type)}</b>")
        lay.addWidget(head)
        gen = QFormLayout()
        name = QLineEdit(el.name)
        name.setToolTip("Le nom sert aussi de champ pour la saisie live et l'API (/api/text?name=...)")
        name.editingFinished.connect(
            lambda: self._edit(el, "name", name.text().strip() or default_name(el.type)))
        gen.addRow("Nom", name)
        lay.addLayout(gen)

        # ---- minuteur
        if el.type == "timer":
            box = QGroupBox("Minuteur")
            f = QFormLayout(box)
            self._bind_combo(f, "Mode", el, "timer_mode", list(TIMER_MODE_LABELS.items()))
            self._bind_combo(f, "Canal", el, "timer_channel",
                             [(c, f"{c} (piloté par MINUT. {c}, API ch={c})") for c in TIMER_CHANNELS])
            dur = _spin(1, 359999, 0, 30, " s")
            dur.setToolTip("Durée du compte à rebours en secondes (300 s = 5 min)")
            self._bind_spin(f, "Durée", el, "timer_duration", dur)
            self._bind_combo(f, "Format", el, "timer_format",
                             [("auto", "Automatique (mm:ss, hh:mm:ss au-delà d'1 h)"),
                              ("mm:ss", "mm:ss (horloge : HH:MM)"), ("hh:mm:ss", "hh:mm:ss"),
                              ("ss", "secondes seules")])
            self._bind_spin(f, "Alerte à", el, "timer_warn", _spin(0, 3600, 0, 10, " s restantes"))
            self._bind_color(f, "Couleur alerte", el, "warn_color")
            self._bind_color(f, "Couleur fin", el, "end_color")
            self._bind_check(f, "Afficher le dépassement (-00:12)", el, "timer_overrun")
            self._bind_check(f, "Départ automatique au PLAY", el, "timer_autostart")
            hint = QLabel("Pilotage : touches Stream Deck MINUT. A/B, télécommande web, "
                          "menu Antenne > Minuteurs, ou /api/timer?ch=A&action=toggle.")
            hint.setWordWrap(True)
            f.addRow(hint)
            lay.addWidget(box)

        # ---- QR code
        if el.type == "qrcode":
            box = QGroupBox("QR code")
            f = QFormLayout(box)
            te = QPlainTextEdit(el.text)
            te.setFixedHeight(60)
            te.setToolTip("Adresse web, texte, Wi-Fi (WIFI:T:WPA;S:reseau;P:motdepasse;;)...")
            te.textChanged.connect(lambda: self._edit(el, "text", te.toPlainText()))
            self._text_edit = te
            f.addRow("Contenu", te)
            self._bind_color(f, "Modules", el, "fill")
            self._bind_color(f, "Fond", el, "back_color")
            hint = QLabel("Correction d'erreur M (15 %), marge de 2 modules. Garder un fort "
                          "contraste (modules foncés sur fond clair) pour la lecture par téléphone.")
            hint.setWordWrap(True)
            f.addRow(hint)
            lay.addWidget(box)

        # ---- texte
        if el.type in ("text", "timer"):
            box = QGroupBox("Texte" if el.type == "text" else "Apparence")
            f = QFormLayout(box)
            if el.type == "text":
                te = QPlainTextEdit(el.text)
                te.setFixedHeight(70)
                te.setToolTip("Champs dynamiques : {HEURE}, {HM}, {DATE}")
                te.textChanged.connect(lambda: self._edit(el, "text", te.toPlainText()))
                self._text_edit = te
                f.addRow(te)
            font = QFontComboBox()
            font.setCurrentFont(QFont(el.font_family))
            font.currentFontChanged.connect(lambda fo: self._edit(el, "font_family", fo.family()))
            f.addRow("Police", font)
            self._bind_spin(f, "Taille (px)", el, "font_size", _spin(4, 1000, 0))
            row = QHBoxLayout()
            for attr, label in (("bold", "Gras"), ("italic", "Italique"), ("autofit", "Ajuster à la largeur")):
                cb = QCheckBox(label)
                cb.setChecked(getattr(el, attr))
                cb.toggled.connect(lambda v, a=attr: self._edit(el, a, bool(v)))
                self._bindings.append((lambda a=attr: getattr(el, a), cb.setChecked, cb))
                row.addWidget(cb)
            f.addRow(row)
            self._bind_combo(f, "Alignement", el, "align",
                             [("left", "Gauche"), ("center", "Centré"), ("right", "Droite")])
            self._bind_combo(f, "Vertical", el, "valign",
                             [("top", "Haut"), ("middle", "Milieu"), ("bottom", "Bas")])
            self._bind_spin(f, "Interlettrage", el, "letter_spacing", _spin(-50, 200, 1, 0.5))
            self._bind_color(f, "Couleur", el, "fill")
            self._bind_color(f, "Contour", el, "stroke")
            self._bind_spin(f, "Épaisseur contour", el, "stroke_width", _spin(0, 100, 1, 0.5))
            self._bind_check(f, "Ombre portée", el, "shadow")
            self._bind_color(f, "Couleur ombre", el, "shadow_color")
            self._bind_spin(f, "Décalage ombre", el, "shadow_offset", _spin(-100, 100, 1))
            lay.addWidget(box)

        # ---- formes
        if el.type in ("rect", "ellipse", "triangle"):
            box = QGroupBox("Forme")
            f = QFormLayout(box)
            self._bind_color(f, "Remplissage", el, "fill")
            self._bind_color(f, "Contour", el, "stroke")
            self._bind_spin(f, "Épaisseur contour", el, "stroke_width", _spin(0, 200, 1, 0.5))
            if el.type == "rect":
                self._bind_spin(f, "Rayon des angles", el, "radius", _spin(0, 2000, 0))
            if el.type == "ellipse":
                btn = QPushButton("Rendre circulaire (L = H)")
                btn.clicked.connect(lambda: self._edit(el, "h", el.w))
                f.addRow("", btn)
            lay.addWidget(box)
        if el.type == "line":
            box = QGroupBox("Ligne")
            f = QFormLayout(box)
            self._bind_color(f, "Couleur", el, "stroke")
            self._bind_spin(f, "Épaisseur", el, "stroke_width", _spin(1, 200, 1, 0.5))
            lay.addWidget(box)

        # ---- médias
        if el.is_media:
            box = QGroupBox("Média")
            f = QFormLayout(box)
            path = QLineEdit(el.path)
            path.setReadOnly(True)
            btn = QPushButton("Changer...")
            btn.clicked.connect(lambda: self._change_media(el, path))
            row = QHBoxLayout()
            row.addWidget(path, 1)
            row.addWidget(btn)
            f.addRow("Fichier", row)
            f.addRow("Infos", QLabel(self._media_info(el)))
            self._bind_combo(f, "Ajustement", el, "fit",
                             [("contain", "Contenir (proportions)"), ("cover", "Remplir (rognage)"),
                              ("stretch", "Étirer")])
            if el.type == "sequence":
                self._bind_spin(f, "Cadence (i/s)", el, "fps", _spin(1, 120, 3))
            self._bind_color(f, "Cadre", el, "stroke")
            self._bind_spin(f, "Épaisseur cadre", el, "stroke_width", _spin(0, 100, 1))
            nat = QPushButton("Taille d'origine")
            nat.clicked.connect(lambda: self._native_size(el))
            f.addRow("", nat)
            lay.addWidget(box)
            if el.type in ("sequence", "video"):
                self._build_playback(lay, el)

        # ---- géométrie
        box = QGroupBox("Position et taille (px)")
        f = QFormLayout(box)
        self._bind_spin(f, "X", el, "x", _spin(-20000, 20000))
        self._bind_spin(f, "Y", el, "y", _spin(-20000, 20000))
        self._bind_spin(f, "Largeur", el, "w", _spin(-20000, 20000))
        self._bind_spin(f, "Hauteur", el, "h", _spin(-20000, 20000))
        self._bind_spin(f, "Rotation", el, "rotation", _spin(-360, 360, 1, 1, " °"))
        op = QSpinBox()
        op.setRange(0, 100)
        op.setSuffix(" %")
        op.setValue(int(round(el.opacity * 100)))
        op.valueChanged.connect(lambda v: self._edit(el, "opacity", v / 100.0))
        self._bindings.append((lambda: int(round(el.opacity * 100)), op.setValue, op))
        f.addRow("Opacité calque", op)
        center = QPushButton("Centrer horizontalement")
        center.clicked.connect(lambda: self._edit(el, "x", round((self.doc.project.width - el.w) / 2)))
        f.addRow("", center)
        self._bind_check(f, "Visible", el, "visible")
        self._bind_check(f, "Verrouillé (non déplaçable)", el, "locked")
        lay.addWidget(box)
        lay.addStretch(1)
        self.setWidget(root)

    # -------------------------------------------------------------- lecture (v1.2.2)
    def _media_timing(self, el):
        """(durée du fichier en s, cadence) d'une vidéo ou d'une séquence."""
        if el.type == "sequence":
            n = len(find_sequence(el.path)) if el.path else 0
            return n / max(1.0, el.fps), el.fps
        if el.path not in self._timing_cache:
            try:
                i = probe_video(el.path)
                self._timing_cache[el.path] = (i["duration"], i["fps"] or 25.0)
            except Exception:  # noqa: BLE001
                self._timing_cache[el.path] = (0.0, 25.0)
        return self._timing_cache[el.path]

    def _set_end_action(self, el, action):
        if media_end(el) == action:
            return
        self.doc.checkpoint(f"{el.id}:end_action")
        el.end_action, el.loop = action, action == "loop"
        self.doc.notify()

    def _build_playback(self, lay, el):
        dur, fps = self._media_timing(el)
        box = QGroupBox("Lecture")
        f = QFormLayout(box)
        end = QComboBox()
        for key, text in END_ACTIONS.items():
            end.addItem(text, key)
        end.setCurrentIndex(max(0, end.findData(media_end(el))))
        end.setToolTip("Ce qui se passe à l'antenne quand la lecture atteint le point OUT")
        end.currentIndexChanged.connect(lambda _i: self._set_end_action(el, end.currentData()))
        self._bindings.append((lambda: media_end(el),
                               lambda v: end.setCurrentIndex(max(0, end.findData(v))), end))
        f.addRow("Fin de lecture", end)

        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, max(0, int(round(dur * 1000))))
        slider.setEnabled(dur > 0)
        slider.setToolTip("Barre de lecture : position affichée dans la fenêtre de création "
                          "(n'agit pas sur l'antenne)")
        pos_lbl = QLabel(timecode(el.media_in, fps))
        pos_lbl.setMinimumWidth(78)

        def moved(v):
            t = v / 1000.0
            pos_lbl.setText(timecode(t, fps))
            self.static.scrub[el.id] = t
            self.preview_changed.emit()
        slider.valueChanged.connect(moved)
        slider.blockSignals(True)
        slider.setValue(int(round(el.media_in * 1000)))
        slider.blockSignals(False)
        row = QHBoxLayout()
        row.addWidget(slider, 1)
        row.addWidget(pos_lbl)
        f.addRow("Position", row)

        def pos():
            return slider.value() / 1000.0

        def out_point():
            return el.media_out if el.media_out > el.media_in else dur

        play = QPushButton("Lecture")
        play.setCheckable(True)
        play.setToolTip("Lecture d'essai dans la fenêtre de création, du curseur jusqu'au point OUT")
        play.toggled.connect(lambda on: self._start_preview(el, slider, play, dur, out_point)
                             if on else self._stop_preview())
        f.addRow("", play)

        # découpe IN / OUT : réglage expert, replié (charte « Facile »), résumé dans son en-tête
        def trim_text():
            if el.media_in <= 0 and el.media_out <= 0:
                return "Découpe IN / OUT : fichier entier"
            length = max(0.0, out_point() - el.media_in)
            return (f"Découpe IN / OUT : {timecode(el.media_in, fps)} à {timecode(out_point(), fps)} "
                    f"(durée jouée {timecode(length, fps)})")
        fold = QToolButton()
        fold.setCheckable(True)
        fold.setChecked(self._trim_open)
        fold.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        fold.setAutoRaise(True)
        fold.setText(trim_text())
        self._bindings.append((trim_text, fold.setText, fold))
        trim = QWidget()
        trim.setVisible(self._trim_open)
        t = QFormLayout(trim)
        t.setContentsMargins(0, 0, 0, 0)

        def toggled(on):
            self._trim_open = on
            fold.setArrowType(Qt.ArrowType.DownArrow if on else Qt.ArrowType.RightArrow)
            trim.setVisible(on)
        fold.toggled.connect(toggled)
        toggled(self._trim_open)
        f.addRow(fold)
        f.addRow(trim)

        go_in = QPushButton("Aller à IN")
        go_in.clicked.connect(lambda: slider.setValue(int(round(el.media_in * 1000))))
        go_out = QPushButton("Aller à OUT")
        go_out.clicked.connect(lambda: slider.setValue(int(round(out_point() * 1000))))
        r1 = QHBoxLayout()
        for b in (go_in, go_out):
            r1.addWidget(b)
        t.addRow("", r1)

        def mark_in():
            t = pos()
            self.doc.checkpoint(f"{el.id}:media_in")
            el.media_in = t
            if el.media_out and el.media_out <= t:
                el.media_out = 0.0                 # OUT avant IN : retour à la fin du fichier
            self.doc.notify()

        def mark_out():
            t = pos()
            if t <= el.media_in:
                return
            self._edit(el, "media_out", 0.0 if dur and t >= dur - 1e-3 else t)

        def clear_marks():
            self.doc.checkpoint(f"{el.id}:marks")
            el.media_in, el.media_out = 0.0, 0.0
            self.doc.notify()
        mi = QPushButton("Marquer IN")
        mi.setToolTip("Le point d'entrée prend la position du curseur")
        mi.clicked.connect(mark_in)
        mo = QPushButton("Marquer OUT")
        mo.setToolTip("Le point de sortie prend la position du curseur")
        mo.clicked.connect(mark_out)
        clr = QPushButton("Effacer")
        clr.setToolTip("IN au début, OUT à la fin du fichier")
        clr.clicked.connect(clear_marks)
        r2 = QHBoxLayout()
        for b in (mi, mo, clr):
            r2.addWidget(b)
        t.addRow("", r2)

        step = 1.0 / max(1.0, fps)
        sp_in = _spin(0, max(0.0, dur), 3, step, " s")
        self._bind_spin(t, "Point IN", el, "media_in", sp_in)
        sp_out = _spin(0, max(0.0, dur), 3, step, " s")
        sp_out.setSpecialValueText("fin du fichier")
        self._bind_spin(t, "Point OUT", el, "media_out", sp_out)
        lay.addWidget(box)

    def _start_preview(self, el, slider, button, dur, out_point):
        start = slider.value() / 1000.0
        if start >= out_point() - 1e-3 or start < el.media_in:
            start = el.media_in
        self._pv = {"el": el, "slider": slider, "button": button, "out": out_point,
                    "t0": time.monotonic(), "pos0": start}
        slider.setValue(int(round(start * 1000)))
        self._pv_timer.start()

    def _pv_step(self):
        pv = self._pv
        if pv is None:
            self._pv_timer.stop()
            return
        el, out = pv["el"], pv["out"]()
        t = pv["pos0"] + time.monotonic() - pv["t0"]
        if t >= out:
            if media_end(el) == "loop" and out > el.media_in:
                pv["pos0"], pv["t0"] = el.media_in, time.monotonic()
                t = el.media_in
            else:
                t = out
                pv["slider"].setValue(int(round(t * 1000)))
                self._stop_preview()
                return
        pv["slider"].setValue(int(round(t * 1000)))

    def _stop_preview(self):
        self._pv_timer.stop()
        pv, self._pv = self._pv, None
        if pv is not None:
            try:
                b = pv["button"]
                b.blockSignals(True)
                b.setChecked(False)
                b.blockSignals(False)
            except RuntimeError:       # widget déjà détruit (panneau reconstruit)
                pass

    def _media_info(self, el) -> str:
        if not el.path:
            return "-"
        try:
            if el.type == "sequence":
                n = len(find_sequence(el.path))
                return f"{n} images, {n / max(1, el.fps):.2f} s"
            if el.type == "video":
                i = probe_video(el.path)
                return (f"{i['width']}x{i['height']} {i['fps']:.3f} i/s, {i['duration']:.2f} s, "
                        f"{i['codec']} / {i['pix_fmt']}")
            img = self.static(el, 0)
            return f"{img.width()}x{img.height()}" if img else "illisible"
        except Exception as exc:
            return f"erreur : {exc}"

    def _change_media(self, el, line: QLineEdit):
        from .media_import import ask_media_path
        p = ask_media_path(self, el.type)
        if p:
            self._edit(el, "path", p)
            self.static.invalidate(p)
            line.setText(p)
            QTimer.singleShot(0, self.rebuild)

    def _native_size(self, el):
        img = self.static(el, 0)
        if img is not None:
            self.doc.checkpoint(f"{el.id}:size")
            el.w, el.h = img.width(), img.height()
            self.doc.notify()


class TitlePanel(QWidget):
    """Réglages du titre : nom, transitions d'entrée/sortie, sortie automatique."""

    def __init__(self, doc: Document):
        super().__init__()
        self.doc = doc
        self.form = QFormLayout(self)
        self.name = QLineEdit()
        self.name.editingFinished.connect(self._set_name)
        self.form.addRow("Nom du titre", self.name)
        self.deck = QLineEdit()
        self.deck.setPlaceholderText("nom du titre")
        self.deck.setToolTip("Nom sur la touche TITRE du Stream Deck (enregistré avec le projet)")
        self.deck.editingFinished.connect(lambda: self._set("deck"))
        self.form.addRow("Nom Stream Deck", self.deck)
        self.tin = QComboBox()
        self.tout = QComboBox()
        for cb in (self.tin, self.tout):
            for t in TRANSITIONS:
                cb.addItem(TRANSITION_LABELS[t], t)
        self.tin_f = QSpinBox()
        self.tout_f = QSpinBox()
        for sp in (self.tin_f, self.tout_f):
            sp.setRange(0, 500)
            sp.setSuffix(" images")
        self.form.addRow("Transition entrée", self.tin)
        self.form.addRow("Durée entrée", self.tin_f)
        self.form.addRow("Transition sortie", self.tout)
        self.form.addRow("Durée sortie", self.tout_f)
        self.auto = QDoubleSpinBox()
        self.auto.setRange(0, 36000)
        self.auto.setDecimals(1)
        self.auto.setSuffix(" s")
        self.auto.setSpecialValueText("Manuelle")
        self.form.addRow("Sortie auto après", self.auto)
        self.notes = QPlainTextEdit()
        self.notes.setFixedHeight(60)
        self.notes.setPlaceholderText("Notes de conduite (non diffusées)")
        self.form.addRow("Notes", self.notes)
        self.tin.currentIndexChanged.connect(lambda: self._set("tin"))
        self.tout.currentIndexChanged.connect(lambda: self._set("tout"))
        self.tin_f.valueChanged.connect(lambda: self._set("tin_f"))
        self.tout_f.valueChanged.connect(lambda: self._set("tout_f"))
        self.auto.valueChanged.connect(lambda: self._set("auto"))
        self.notes.textChanged.connect(lambda: self._set("notes"))
        doc.current_title_changed.connect(self.load)
        doc.title_changed.connect(lambda _id: self.load())
        self.load()

    def load(self):
        t = self.doc.current_title()
        self.setEnabled(t is not None)
        if t is None:
            return
        widgets = (self.name, self.tin, self.tout, self.tin_f, self.tout_f, self.auto, self.notes)
        for w in widgets:
            w.blockSignals(True)
        if not self.name.hasFocus():
            self.name.setText(t.name)
        if not self.deck.hasFocus():
            self.deck.setText(t.deck_label)
        self.tin.setCurrentIndex(self.tin.findData(t.transition_in.type))
        self.tout.setCurrentIndex(self.tout.findData(t.transition_out.type))
        self.tin_f.setValue(t.transition_in.frames)
        self.tout_f.setValue(t.transition_out.frames)
        self.auto.setValue(t.auto_out)
        if not self.notes.hasFocus():
            self.notes.setPlainText(t.notes)
        for w in widgets:
            w.blockSignals(False)

    def _set_name(self):
        t = self.doc.current_title()
        if t and self.name.text().strip() and self.name.text() != t.name:
            self.doc.checkpoint("title-name")
            t.name = self.name.text().strip()
            self.doc.notify(t)
            self.doc.structure_changed.emit()

    def _set(self, what):
        t = self.doc.current_title()
        if t is None or (what == "deck" and self.deck.text().strip() == t.deck_label):
            return
        self.doc.checkpoint(f"title:{what}")
        if what == "deck":
            t.deck_label = self.deck.text().strip()
        elif what == "tin":
            t.transition_in.type = self.tin.currentData()
        elif what == "tout":
            t.transition_out.type = self.tout.currentData()
        elif what == "tin_f":
            t.transition_in.frames = self.tin_f.value()
        elif what == "tout_f":
            t.transition_out.frames = self.tout_f.value()
        elif what == "auto":
            t.auto_out = self.auto.value()
        elif what == "notes":
            t.notes = self.notes.toPlainText()
        self.doc.notify(t)


class LayersPanel(QWidget):
    """Liste des calques (haut de liste = premier plan)."""
    request_text_edit = Signal()

    def __init__(self, doc: Document):
        super().__init__()
        self.doc = doc
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.list = QListWidget()
        self.list.currentItemChanged.connect(self._picked)
        lay.addWidget(self.list)
        row = QHBoxLayout()
        for label, tip, fn in (("▲", "Monter", lambda: doc.move_selected("up")),
                               ("▼", "Descendre", lambda: doc.move_selected("down")),
                               ("Premier plan", "Tout en haut", lambda: doc.move_selected("top")),
                               ("Arrière-plan", "Tout en bas", lambda: doc.move_selected("bottom")),
                               ("Dupliquer", "Ctrl+D", doc.duplicate_selected),
                               ("Suppr.", "Supprimer", doc.delete_selected)):
            b = QPushButton(label)
            b.setToolTip(tip)
            b.clicked.connect(fn)
            row.addWidget(b)
        lay.addLayout(row)
        doc.current_title_changed.connect(self.refresh)
        doc.selection_changed.connect(self.refresh)
        doc.title_changed.connect(self._maybe_refresh)
        self.refresh()

    def _maybe_refresh(self, _id):
        t = self.doc.current_title()
        if t is not None and _id == t.id:
            self.refresh()

    def refresh(self):
        self.list.blockSignals(True)
        self.list.clear()
        t = self.doc.current_title()
        if t is not None:
            for el in reversed(t.elements):
                flags = ("" if el.visible else " [masqué]") + (" [verrou]" if el.locked else "")
                it = QListWidgetItem(f"{el.name}  ({TYPE_LABELS.get(el.type, el.type)}){flags}")
                it.setData(Qt.ItemDataRole.UserRole, el.id)
                self.list.addItem(it)
                if el.id == self.doc.selected_id:
                    self.list.setCurrentItem(it)
        self.list.blockSignals(False)

    def _picked(self, cur, _prev):
        self.doc.select(cur.data(Qt.ItemDataRole.UserRole) if cur else None)
