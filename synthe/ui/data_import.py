"""Boîte de dialogue d'import CSV / Excel : un titre par ligne à partir d'un gabarit."""
from __future__ import annotations

import os

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
                               QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QMessageBox, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout)

from .. import datasource as ds
from ..model import Project

DATA_FILTER = "Tableaux (*.xlsx *.xlsm *.csv *.txt *.tsv);;Excel (*.xlsx *.xlsm);;CSV (*.csv *.txt *.tsv)"
TYPE_LABELS = {"text": "texte", "qrcode": "QR code", "image": "image (chemin)"}


class DataImportDialog(QDialog):
    def __init__(self, parent, project: Project, default_template_id: str = None):
        super().__init__(parent)
        self.setWindowTitle("Importer un tableau (CSV / Excel)")
        self.resize(820, 640)
        self.project = project
        self.headers, self.rows = [], []
        self.folder = None

        lay = QVBoxLayout(self)
        form = QFormLayout()
        row = QHBoxLayout()
        self.path = QLineEdit()
        self.path.setPlaceholderText("Fichier .xlsx ou .csv")
        self.path.editingFinished.connect(self._load)
        browse = QPushButton("Parcourir...")
        browse.clicked.connect(self._browse)
        row.addWidget(self.path, 1)
        row.addWidget(browse)
        form.addRow("Fichier :", row)
        self.sheet = QComboBox()
        self.sheet.currentTextChanged.connect(lambda _t: self._read())
        form.addRow("Feuille :", self.sheet)
        self.template = QComboBox()
        for f in project.folders:
            for t in f.titles:
                self.template.addItem(f"{f.name} / {t.name}", t.id)
        if default_template_id:
            i = self.template.findData(default_template_id)
            if i >= 0:
                self.template.setCurrentIndex(i)
        self.template.currentIndexChanged.connect(lambda _i: self._fill_mapping(auto=True))
        form.addRow("Gabarit (titre modèle) :", self.template)
        self.name_col = QComboBox()
        form.addRow("Nom des titres :", self.name_col)
        self.folder_name = QLineEdit()
        form.addRow("Nouveau dossier :", self.folder_name)
        self.remember = QCheckBox("Mémoriser la source (menu du dossier : Resynchroniser)")
        self.remember.setChecked(True)
        form.addRow("", self.remember)
        lay.addLayout(form)

        box = QGroupBox("Correspondance champs du gabarit / colonnes")
        bl = QVBoxLayout(box)
        self.map_table = QTableWidget(0, 3)
        self.map_table.setHorizontalHeaderLabels(["Élément", "Type", "Colonne"])
        self.map_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.map_table.verticalHeader().setVisible(False)
        bl.addWidget(self.map_table)
        lay.addWidget(box, 1)

        box = QGroupBox("Aperçu des données")
        bl = QVBoxLayout(box)
        self.preview = QTableWidget(0, 0)
        self.preview.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        bl.addWidget(self.preview)
        self.info = QLabel("")
        bl.addWidget(self.info)
        lay.addWidget(box, 1)

        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                              | QDialogButtonBox.StandardButton.Cancel)
        bb.button(QDialogButtonBox.StandardButton.Ok).setText("Créer les titres")
        bb.accepted.connect(self._accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self._fill_mapping(auto=True)

    # ------------------------------------------------------------------ données
    def _browse(self):
        path, _ = QFileDialog.getOpenFileName(self, "Tableau à importer", "", DATA_FILTER)
        if path:
            self.path.setText(path)
            self._load()

    def _load(self):
        path = self.path.text().strip()
        if not path or not os.path.exists(path):
            return
        try:
            sheets = ds.list_sheets(path)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Lecture impossible", str(exc))
            return
        self.sheet.blockSignals(True)
        self.sheet.clear()
        self.sheet.addItems(sheets)
        self.sheet.setEnabled(bool(sheets))
        self.sheet.blockSignals(False)
        if not self.folder_name.text():
            self.folder_name.setText(os.path.splitext(os.path.basename(path))[0])
        self._read()

    def _read(self):
        path = self.path.text().strip()
        if not path:
            return
        try:
            self.headers, self.rows = ds.read_table(path, self.sheet.currentText() or None)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Lecture impossible", str(exc))
            self.headers, self.rows = [], []
        self.preview.clear()
        self.preview.setColumnCount(len(self.headers))
        self.preview.setHorizontalHeaderLabels(self.headers)
        shown = self.rows[:8]
        self.preview.setRowCount(len(shown))
        for r, row in enumerate(shown):
            for c, v in enumerate(row):
                self.preview.setItem(r, c, QTableWidgetItem(v))
        self.info.setText(f"{len(self.rows)} ligne(s) de données, {len(self.headers)} colonne(s)"
                          + (" (aperçu des 8 premières)" if len(self.rows) > 8 else ""))
        self._fill_mapping(auto=True)

    def template_title(self):
        tid = self.template.currentData()
        return self.project.find_title(tid)[2] if tid else None

    def _fill_mapping(self, auto: bool = False):
        t = self.template_title()
        self.map_table.setRowCount(0)
        if t is None:
            return
        mapping = ds.auto_mapping(t, self.headers) if auto else {}
        els = ds.fillable_elements(t)
        self.map_table.setRowCount(len(els))
        self._combos = []
        for r, el in enumerate(els):
            self.map_table.setItem(r, 0, QTableWidgetItem(el.name))
            self.map_table.setItem(r, 1, QTableWidgetItem(TYPE_LABELS.get(el.type, el.type)))
            cb = QComboBox()
            cb.addItem("(laisser tel quel)", "")
            for h in self.headers:
                cb.addItem(h, h)
            if el.id in mapping:
                cb.setCurrentIndex(cb.findData(mapping[el.id]))
            self.map_table.setCellWidget(r, 2, cb)
            self._combos.append((el.id, cb))
        self.name_col.clear()
        self.name_col.addItem("(numérotation automatique)", ds.AUTO_NAME)
        for h in self.headers:
            self.name_col.addItem(h, h)
        guess = ds.guess_name_column(self.headers, mapping)
        i = self.name_col.findData(guess)
        self.name_col.setCurrentIndex(max(0, i))

    def mapping(self):
        return {eid: cb.currentData() for eid, cb in self._combos if cb.currentData()}

    def _accept(self):
        t = self.template_title()
        path = self.path.text().strip()
        if t is None or not path or not self.headers:
            QMessageBox.warning(self, "Import", "Choisir un fichier de données et un gabarit.")
            return
        mapping = self.mapping()
        if not mapping:
            QMessageBox.warning(self, "Import", "Associer au moins une colonne à un champ du gabarit.")
            return
        try:
            self.folder = ds.make_folder(path, self.sheet.currentText() or None, t, mapping,
                                         self.name_col.currentData(),
                                         self.folder_name.text().strip() or "Import",
                                         self.remember.isChecked())
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Import impossible", str(exc))
            return
        if not self.folder.titles:
            QMessageBox.warning(self, "Import", "Aucune ligne utilisable dans le tableau.")
            return
        self.accept()
