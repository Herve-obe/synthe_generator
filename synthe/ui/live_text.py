"""Saisie live : modification des champs texte du titre à l'antenne (ou du suivant)
pendant la diffusion, à chaque frappe ou à la validation."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QHBoxLayout, QLabel,
                               QLineEdit, QPlainTextEdit, QPushButton, QScrollArea, QVBoxLayout,
                               QWidget)


class LiveTextPanel(QWidget):
    def __init__(self, doc, playout):
        super().__init__()
        self.doc = doc
        self.playout = playout
        self._title_id = None
        self._fields = {}   # element id -> widget
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        top = QHBoxLayout()
        self.target = QComboBox()
        self.target.addItem("Titre à l'antenne (PGM)", "program")
        self.target.addItem("Titre suivant (NEXT)", "cue")
        self.target.currentIndexChanged.connect(lambda _i: self.refresh(force=True))
        top.addWidget(QLabel("Cible :"))
        top.addWidget(self.target, 1)
        self.instant = QCheckBox("Direct à chaque frappe")
        self.instant.setChecked(True)
        self.instant.setToolTip("Décoché : le texte part à l'antenne avec Entrée ou « Envoyer »")
        top.addWidget(self.instant)
        lay.addLayout(top)
        self.title_lbl = QLabel("-")
        lay.addWidget(self.title_lbl)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        lay.addWidget(self.scroll, 1)
        self.send = QPushButton("Envoyer")
        self.send.clicked.connect(self.apply_all)
        lay.addWidget(self.send)
        self.instant.toggled.connect(lambda v: self.send.setVisible(not v))
        playout.state_changed.connect(self.refresh)
        doc.title_changed.connect(self._external_change)
        self.refresh(force=True)

    def _target_title(self):
        return (self.playout.program_title() if self.target.currentData() == "program"
                else self.playout.cued_title())

    def refresh(self, force: bool = False):
        title = self._target_title()
        tid = title.id if title else None
        if tid == self._title_id and not force:
            return
        self._title_id = tid
        self._fields = {}
        root = QWidget()
        form = QFormLayout(root)
        if title is None:
            self.title_lbl.setText("Aucun titre" + (" à l'antenne" if self.target.currentData()
                                                    == "program" else " en attente"))
        else:
            self.title_lbl.setText(f"<b>{title.name}</b>")
            texts = title.field_elements()
            if not texts:
                form.addRow(QLabel("Ce titre ne contient ni texte ni QR code."))
            for el in texts:
                if "\n" in el.text:
                    w = QPlainTextEdit(el.text)
                    w.setFixedHeight(54)
                    w.textChanged.connect(lambda e=el, ww=w: self._typed(e, ww.toPlainText()))
                else:
                    w = QLineEdit(el.text)
                    w.textEdited.connect(lambda txt, e=el: self._typed(e, txt))
                    w.returnPressed.connect(lambda e=el, ww=w: self._apply(e, ww.text()))
                self._fields[el.id] = w
                form.addRow(el.name + (" (QR)" if el.type == "qrcode" else ""), w)
        self.scroll.setWidget(root)
        self.send.setVisible(not self.instant.isChecked())

    def _typed(self, el, text):
        if self.instant.isChecked():
            self._apply(el, text)

    def _apply(self, el, text):
        if el.text == text:
            return
        title = self._target_title()
        if self.doc.project.find_title(title.id)[2] is title:  # pas une copie figée
            self.doc.checkpoint(f"live:{el.id}", title)
        el.text = text
        self.playout.mark_dirty()
        self.playout.note_live_edit(title, el, self.target.currentData())
        self.doc.notify(title)

    def apply_all(self):
        title = self._target_title()
        if title is None:
            return
        for el in title.field_elements():
            w = self._fields.get(el.id)
            if w is not None:
                self._apply(el, w.toPlainText() if isinstance(w, QPlainTextEdit) else w.text())

    def _external_change(self, title_id):
        """Mise à jour des champs si le texte a été modifié ailleurs (éditeur, API)."""
        if title_id != self._title_id:
            return
        title = self._target_title()
        if title is None:
            return
        for el in title.field_elements():
            w = self._fields.get(el.id)
            if w is None or w.hasFocus():
                continue
            cur = w.toPlainText() if isinstance(w, QPlainTextEdit) else w.text()
            if cur != el.text:
                w.blockSignals(True)
                if isinstance(w, QPlainTextEdit):
                    w.setPlainText(el.text)
                else:
                    w.setText(el.text)
                w.blockSignals(False)
        if len(self._fields) != len(title.field_elements()):
            self.refresh(force=True)
