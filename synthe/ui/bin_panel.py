"""Chutier : dossiers + titres présentés en vignettes (façon trieuse de diapositives).

- Vignette cerclée de ROUGE : titre à l'antenne (PGM)
- Vignette cerclée de VERT  : titre en attente (NEXT / cue)
- Glisser-déposer pour réordonner, clic droit pour les actions.
"""
from __future__ import annotations

import os

from PySide6.QtCore import QPoint, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListView,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QSplitter,
    QStyle,
    QStyledItemDelegate,
    QVBoxLayout,
    QWidget,
)

from .. import journal
from ..datasource import resync
from ..model import Folder, make_empty_title, make_lower_third
from ..renderer import render_thumbnail
from .document import Document

THUMB_W = 200
ID_ROLE = Qt.ItemDataRole.UserRole


class TitleList(QListWidget):
    """Vignettes des titres. Pendant le glisser, une barre montre où la vignette sera insérée
    (comme la trieuse de diapositives de PowerPoint) : verticale entre deux vignettes côte à côte,
    horizontale entre deux vignettes en colonne.

    Le dépôt ne déplace rien dans la vue : il signale le déplacement, le chutier réordonne le
    projet puis reconstruit la liste (pas de positions libres ni de vignette hors grille).
    """
    reordered = Signal(int, int)   # (ligne glissée, ligne de destination)
    BAR = QColor(255, 170, 0)

    def __init__(self):
        super().__init__()
        self._insert: tuple[int, int] | None = None   # (point d'insertion, ordonnée du curseur) pendant le glisser

    def _across(self) -> bool:
        """Vignettes côte à côte (grille) plutôt qu'en colonne."""
        return self.count() > 1 and self.visualItemRect(self.item(0)).top() == self.visualItemRect(self.item(1)).top()

    def insert_index(self, pos: QPoint) -> int:
        """Point d'insertion (0 à count) : nombre de vignettes avant le curseur dans l'ordre de lecture."""
        across = self._across()
        n = 0
        for i in range(self.count()):
            r = self.visualItemRect(self.item(i))
            if across:
                n += r.bottom() < pos.y() or (r.top() <= pos.y() <= r.bottom() and r.center().x() < pos.x())
            else:
                n += r.center().y() < pos.y()
        return n

    def _bar(self, index: int, y: int) -> QRect:
        """Barre d'insertion : avant la vignette index, ou après la précédente si elle est sur la
        ligne du curseur (fin de ligne d'une grille, fin du dossier)."""
        before = self.visualItemRect(self.item(index - 1)) if index else None
        if self._across():
            if before is not None and (index == self.count() or before.top() <= y <= before.bottom()):
                r, x = before, before.right()
            else:
                r = self.visualItemRect(self.item(index))
                x = r.left()
            return QRect(x - 2, r.top() + 4, 4, r.height() - 8)
        r = before if index == self.count() else self.visualItemRect(self.item(index))
        yb = r.bottom() if index == self.count() else r.top()
        return QRect(r.left() + 4, yb - 2, r.width() - 8, 4)

    def _show_insert(self, insert: tuple[int, int] | None):
        if insert != self._insert:
            self._insert = insert
            self.viewport().update()

    def paintEvent(self, e):
        super().paintEvent(e)
        if self._insert is not None and self.count():
            p = QPainter(self.viewport())
            p.fillRect(self._bar(*self._insert), self.BAR)
            p.end()

    def dragMoveEvent(self, e):
        super().dragMoveEvent(e)   # défilement automatique près des bords
        if e.source() is self:
            e.acceptProposedAction()
            pos = e.position().toPoint()
            self._show_insert((self.insert_index(pos), pos.y()))
        else:
            e.ignore()

    def dragLeaveEvent(self, e):
        super().dragLeaveEvent(e)
        self._show_insert(None)

    def dropEvent(self, e):
        self._show_insert(None)
        if e.source() is not self:
            e.ignore()
            return
        e.setDropAction(Qt.DropAction.IgnoreAction)   # rien à retirer à la source : la liste est reconstruite
        e.accept()
        src, ins = self.currentRow(), self.insert_index(e.position().toPoint())
        dst = ins - 1 if ins > src else ins          # ligne finale, une fois la vignette retirée
        if src >= 0 and dst != src:
            self.reordered.emit(src, dst)


class TitleDelegate(QStyledItemDelegate):
    def __init__(self, panel: BinPanel):
        super().__init__(panel)
        self.panel = panel

    def sizeHint(self, _opt, _idx):
        th = int(THUMB_W * self.panel.doc.project.height / self.panel.doc.project.width)
        return QSize(THUMB_W + 16, th + 36)

    def paint(self, p: QPainter, opt, idx):
        p.save()
        r = opt.rect.adjusted(4, 4, -4, -4)
        tid = idx.data(ID_ROLE)
        selected = bool(opt.state & QStyle.StateFlag.State_Selected)
        p.fillRect(r, QColor(55, 60, 70) if selected else QColor(40, 43, 50))
        pix = self.panel.thumbnail(tid)
        th = r.height() - 26
        img_rect = QRect(r.x() + 4, r.y() + 4, r.width() - 8, th - 4)
        if pix is not None:
            p.drawPixmap(img_rect, pix)
        on_air = tid == self.panel.program_id
        cued = tid == self.panel.cued_id
        if on_air or cued:
            col = QColor(220, 30, 30) if on_air else QColor(30, 190, 80)
            p.setPen(QPen(col, 4))
            p.drawRect(img_rect.adjusted(-1, -1, 1, 1))
            badge = "PGM" if on_air else "NEXT"
            if on_air and cued:
                badge = "PGM / NEXT"
            f = QFont(opt.font)
            f.setBold(True)
            f.setPointSizeF(max(7.0, f.pointSizeF() - 1))
            p.setFont(f)
            bw = p.fontMetrics().horizontalAdvance(badge) + 10
            p.fillRect(QRect(img_rect.x(), img_rect.y(), bw, 16), col)
            p.setPen(Qt.GlobalColor.white)
            p.drawText(QRect(img_rect.x(), img_rect.y(), bw, 16), Qt.AlignmentFlag.AlignCenter, badge)
        p.setPen(QColor(230, 230, 230))
        p.setFont(opt.font)
        num = idx.row() + 1
        name = idx.data(Qt.ItemDataRole.DisplayRole)
        text = p.fontMetrics().elidedText(f"{num}. {name}", Qt.TextElideMode.ElideRight, r.width() - 8)
        p.drawText(QRect(r.x() + 4, r.bottom() - 22, r.width() - 8, 20),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, text)
        p.restore()


class BinPanel(QWidget):
    title_cued = Signal(int, int)       # (index dossier, index titre) : sélection = mise en attente
    take_requested = Signal(str)        # id du titre à mettre à l'antenne

    def __init__(self, doc: Document, static_resolver):
        super().__init__()
        self.doc = doc
        self.static = static_resolver
        static_resolver.posters.ready.connect(self._refresh_thumbs)   # première image visible trouvée
        self.program_id = None
        self.cued_id = None
        self._thumbs: dict[str, QPixmap] = {}
        self._dirty_thumbs = set()
        self._thumb_timer = QTimer(self)
        self._thumb_timer.setSingleShot(True)
        self._thumb_timer.timeout.connect(self._flush_thumbs)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        split = QSplitter(Qt.Orientation.Vertical)
        lay.addWidget(split)

        # ---- dossiers
        top = QWidget()
        tl = QVBoxLayout(top)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.addWidget(QLabel("<b>Dossiers</b>"))
        self.folders = QListWidget()
        self.folders.currentRowChanged.connect(self._folder_picked)
        self.folders.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.folders.customContextMenuRequested.connect(self._folder_menu)
        self.folders.itemDoubleClicked.connect(lambda _it: self.rename_folder())
        tl.addWidget(self.folders)
        row = QHBoxLayout()
        for label, fn in (("+ Dossier", self.add_folder), ("Renommer", self.rename_folder),
                          ("Supprimer", self.delete_folder)):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
        tl.addLayout(row)
        split.addWidget(top)

        # ---- titres
        bottom = QWidget()
        bl = QVBoxLayout(bottom)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.addWidget(QLabel("<b>Titres</b>  (clic = en attente, glisser = réordonner)"))
        self.titles = TitleList()
        self.titles.setFlow(QListView.Flow.LeftToRight)   # liste ordonnée présentée en grille
        self.titles.setWrapping(True)
        self.titles.setResizeMode(QListView.ResizeMode.Adjust)
        self.titles.setSpacing(2)
        self.titles.setUniformItemSizes(True)
        self.titles.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.titles.setDropIndicatorShown(False)   # barre d'insertion dessinée par TitleList
        self.titles.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.titles.setItemDelegate(TitleDelegate(self))
        self.titles.currentRowChanged.connect(self._title_picked)
        self.titles.reordered.connect(self.move_title)
        self.titles.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.titles.customContextMenuRequested.connect(self._title_menu)
        bl.addWidget(self.titles)
        row = QHBoxLayout()
        for label, fn in (("+ Bandeau", lambda: self.add_title("lower")),
                          ("+ Vide", lambda: self.add_title("empty")),
                          ("Dupliquer", self.duplicate_title), ("Supprimer", self.delete_title)):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
        bl.addLayout(row)
        split.addWidget(bottom)
        split.setSizes([140, 600])

        doc.project_replaced.connect(self.reload)
        doc.structure_changed.connect(self.reload)
        doc.title_changed.connect(self._title_changed)
        self.reload()

    # ------------------------------------------------------------ vignettes
    def thumbnail(self, title_id: str):
        pix = self._thumbs.get(title_id)
        if pix is None:
            title = self.doc.project.find_title(title_id)[2]
            if title is None:
                return None
            img = render_thumbnail(title, self.doc.project.width, self.doc.project.height,
                                   THUMB_W, self.static.poster)
            pix = self._thumbs[title_id] = QPixmap.fromImage(img)
        return pix

    def _title_changed(self, title_id: str):
        self._dirty_thumbs.add(title_id)
        if not self._thumb_timer.isActive():
            self._thumb_timer.start(150)

    def _refresh_thumbs(self):
        self._thumbs.clear()
        self.titles.viewport().update()

    def _flush_thumbs(self):
        for tid in self._dirty_thumbs:
            self._thumbs.pop(tid, None)
        self._dirty_thumbs.clear()
        self.titles.viewport().update()

    # ------------------------------------------------------------ affichage
    def current_folder(self):
        i = self.folders.currentRow()
        f = self.doc.project.folders
        return f[i] if 0 <= i < len(f) else None

    def reload(self):
        self._thumbs.clear()
        cur_f = max(0, self.folders.currentRow())
        self.folders.blockSignals(True)
        self.folders.clear()
        for f in self.doc.project.folders:
            self.folders.addItem(f"{f.name}  ({len(f.titles)})")
        self.folders.setCurrentRow(min(cur_f, self.folders.count() - 1))
        self.folders.blockSignals(False)
        self._fill_titles()

    def _fill_titles(self):
        f = self.current_folder()
        keep = self.doc.current_title_id
        self.titles.blockSignals(True)
        self.titles.clear()
        if f:
            for t in f.titles:
                it = QListWidgetItem(t.name)
                it.setData(ID_ROLE, t.id)
                self.titles.addItem(it)
                if t.id == keep:
                    self.titles.setCurrentItem(it)
        self.titles.blockSignals(False)

    def set_state(self, folder_index: int, title_index: int, program_id, cued_id):
        """Synchronise l'affichage sur l'état d'antenne (FOLDER NEXT, NEXT, PREVIOUS...)."""
        self.program_id, self.cued_id = program_id, cued_id
        if folder_index != self.folders.currentRow() and 0 <= folder_index < self.folders.count():
            self.folders.blockSignals(True)
            self.folders.setCurrentRow(folder_index)
            self.folders.blockSignals(False)
            self._fill_titles()
        if 0 <= title_index < self.titles.count() and self.titles.currentRow() != title_index:
            self.titles.blockSignals(True)
            self.titles.setCurrentRow(title_index)
            self.titles.blockSignals(False)
        self.titles.viewport().update()

    # ------------------------------------------------------------ événements
    def _folder_picked(self, row: int):
        self._fill_titles()
        f = self.current_folder()
        self.title_cued.emit(row, 0)
        if f and f.titles:
            self.titles.setCurrentRow(0)
        else:
            self.doc.set_current_title(None)

    def _title_picked(self, row: int):
        f = self.current_folder()
        if f and 0 <= row < len(f.titles):
            self.doc.set_current_title(f.titles[row].id)
            self.title_cued.emit(self.folders.currentRow(), row)

    def move_title(self, src: int, dst: int):
        """Place le titre de la ligne src à la ligne dst du dossier courant."""
        f = self.current_folder()
        f.titles.insert(dst, f.titles.pop(src))
        self.doc.set_modified(True)
        self._fill_titles()
        self.title_cued.emit(self.folders.currentRow(), max(0, self.titles.currentRow()))

    # ------------------------------------------------------------ actions dossiers
    def add_folder(self):
        name, ok = QInputDialog.getText(self, "Nouveau dossier", "Nom :",
                                        text=f"Dossier {len(self.doc.project.folders) + 1}")
        if ok and name.strip():
            self.doc.project.folders.append(Folder(name=name.strip()))
            self.doc.notify_structure()
            self.folders.setCurrentRow(self.folders.count() - 1)

    def rename_folder(self):
        f = self.current_folder()
        if not f:
            return
        name, ok = QInputDialog.getText(self, "Renommer le dossier", "Nom :", text=f.name)
        if ok and name.strip():
            f.name = name.strip()
            self.doc.notify_structure()

    def delete_folder(self):
        f = self.current_folder()
        if not f or len(self.doc.project.folders) <= 1:
            return
        if QMessageBox.question(self, "Supprimer", f"Supprimer le dossier « {f.name} » et ses "
                                f"{len(f.titles)} titre(s) ?") == QMessageBox.StandardButton.Yes:
            self.doc.project.folders.remove(f)
            self.doc.set_current_title(None)
            self.doc.notify_structure()
            self._folder_picked(self.folders.currentRow())

    def _folder_menu(self, pos):
        m = QMenu(self)
        m.addAction("Nouveau dossier", self.add_folder)
        m.addAction("Renommer", self.rename_folder)
        m.addAction("Supprimer", self.delete_folder)
        m.addSeparator()
        m.addAction("Importer un tableau (CSV / Excel)...", self.import_table)
        f = self.current_folder()
        if f is not None and f.source:
            m.addAction(f"Resynchroniser avec {os.path.basename(f.source.get('path', ''))}",
                        self.resync_folder)
        m.exec(self.folders.mapToGlobal(pos))

    def import_table(self):
        from .data_import import DataImportDialog
        dlg = DataImportDialog(self, self.doc.project, self.doc.current_title_id)
        if dlg.exec() and dlg.folder is not None:
            self.doc.project.folders.append(dlg.folder)
            self.doc.notify_structure()
            self.folders.setCurrentRow(len(self.doc.project.folders) - 1)
            journal.event("IMPORT", f"{len(dlg.folder.titles)} titre(s) depuis "
                          f"{dlg.folder.source.get('path') or dlg.path.text()}")

    def resync_folder(self):
        f = self.current_folder()
        if f is None or not f.source:
            return
        try:
            before, after = resync(f)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Resynchronisation impossible", str(exc))
            return
        self.doc.notify_structure()
        for t in f.titles:
            self.doc.title_changed.emit(t.id)
        journal.event("IMPORT", f"dossier « {f.name} » resynchronisé : {before} -> {after} titre(s)")
        QMessageBox.information(self, "Resynchronisation",
                                f"Dossier « {f.name} » : {before} titre(s) avant, {after} maintenant.")

    # ------------------------------------------------------------ actions titres
    def add_title(self, kind: str):
        f = self.current_folder()
        if f is None:
            return
        n = len(f.titles) + 1
        p = self.doc.project
        t = (make_lower_third(f"Bandeau {n}", w=p.width, h=p.height) if kind == "lower"
             else make_empty_title(f"Titre {n}"))
        f.titles.append(t)
        self.doc.notify_structure()
        self.titles.setCurrentRow(len(f.titles) - 1)

    def duplicate_title(self):
        f, row = self.current_folder(), self.titles.currentRow()
        if f and 0 <= row < len(f.titles):
            dup = f.titles[row].clone()
            dup.name += " (copie)"
            f.titles.insert(row + 1, dup)
            self.doc.notify_structure()
            self.titles.setCurrentRow(row + 1)

    def delete_title(self):
        f, row = self.current_folder(), self.titles.currentRow()
        if f and 0 <= row < len(f.titles):
            t = f.titles[row]
            if QMessageBox.question(self, "Supprimer", f"Supprimer le titre « {t.name} » ?") \
                    == QMessageBox.StandardButton.Yes:
                f.titles.pop(row)
                self.doc.set_current_title(None)
                self.doc.notify_structure()
                if f.titles:
                    self.titles.setCurrentRow(min(row, len(f.titles) - 1))

    def rename_title(self):
        f, row = self.current_folder(), self.titles.currentRow()
        if f and 0 <= row < len(f.titles):
            t = f.titles[row]
            name, ok = QInputDialog.getText(self, "Renommer le titre", "Nom :", text=t.name)
            if ok and name.strip():
                t.name = name.strip()
                self.doc.notify_structure()

    def move_title_to(self, folder: Folder):
        f, row = self.current_folder(), self.titles.currentRow()
        if f and folder is not f and 0 <= row < len(f.titles):
            folder.titles.append(f.titles.pop(row))
            self.doc.set_current_title(None)
            self.doc.notify_structure()

    def _title_menu(self, pos):
        it = self.titles.itemAt(pos)
        m = QMenu(self)
        if it is not None:
            tid = it.data(ID_ROLE)
            m.addAction("Mettre à l'antenne (PLAY)", lambda: self.take_requested.emit(tid))
            m.addSeparator()
            m.addAction("Renommer", self.rename_title)
            m.addAction("Dupliquer", self.duplicate_title)
            sub = m.addMenu("Déplacer vers")
            for folder in self.doc.project.folders:
                if folder is not self.current_folder():
                    act = QAction(folder.name, sub)
                    act.triggered.connect(lambda _=False, fo=folder: self.move_title_to(fo))
                    sub.addAction(act)
            m.addAction("Supprimer", self.delete_title)
            m.addSeparator()
        m.addAction("Nouveau bandeau", lambda: self.add_title("lower"))
        m.addAction("Nouveau titre vide", lambda: self.add_title("empty"))
        m.exec(self.titles.mapToGlobal(pos))
