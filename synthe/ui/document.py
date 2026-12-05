"""Document : projet en cours d'édition, titre courant, sélection, annuler/rétablir."""
from __future__ import annotations

import time
from typing import List, Optional, Tuple

from PySide6.QtCore import QObject, Signal

from ..model import Element, Project, Title


class Document(QObject):
    project_replaced = Signal()
    structure_changed = Signal()       # dossiers/titres ajoutés, supprimés, renommés, déplacés
    title_changed = Signal(str)        # contenu d'un titre modifié (id)
    current_title_changed = Signal()   # le titre affiché dans l'éditeur a changé
    selection_changed = Signal()
    modified_changed = Signal(bool)

    MAX_UNDO = 200

    def __init__(self, project: Project):
        super().__init__()
        self.project = project
        self.current_title_id: Optional[str] = None
        self.selected_id: Optional[str] = None
        self._modified = False
        self._undo: List[Tuple[str, dict]] = []
        self._redo: List[Tuple[str, dict]] = []
        self._last_ck: Tuple[str, float] = ("", 0.0)

    # ---------------------------------------------------------------- projet
    def set_project(self, project: Project):
        self.project = project
        self.current_title_id = None
        self.selected_id = None
        self._undo.clear()
        self._redo.clear()
        self.set_modified(False)
        self.project_replaced.emit()

    @property
    def modified(self) -> bool:
        return self._modified

    def set_modified(self, value: bool = True):
        if value != self._modified:
            self._modified = value
            self.modified_changed.emit(value)

    # --------------------------------------------------------------- titre
    def current_title(self) -> Optional[Title]:
        if not self.current_title_id:
            return None
        return self.project.find_title(self.current_title_id)[2]

    def set_current_title(self, title_id: Optional[str]):
        if title_id == self.current_title_id:
            return
        self.current_title_id = title_id
        self.selected_id = None
        self.current_title_changed.emit()
        self.selection_changed.emit()

    def selected(self) -> Optional[Element]:
        t = self.current_title()
        return t.find(self.selected_id) if (t and self.selected_id) else None

    def select(self, element_id: Optional[str]):
        if element_id != self.selected_id:
            self.selected_id = element_id
            self.selection_changed.emit()

    # --------------------------------------------------------- modifications
    def checkpoint(self, key: str = "", title: Optional[Title] = None):
        """À appeler AVANT une modification d'un titre (alimente l'historique).

        Les modifications successives avec la même clé en moins d'une seconde
        (ex. molette sur un champ numérique) sont regroupées.
        """
        title = title or self.current_title()
        if title is None:
            return
        now = time.monotonic()
        if key and key == self._last_ck[0] and now - self._last_ck[1] < 1.0:
            self._last_ck = (key, now)
            return
        self._last_ck = (key, now)
        self._undo.append((title.id, title.to_dict()))
        if len(self._undo) > self.MAX_UNDO:
            self._undo.pop(0)
        self._redo.clear()

    def notify(self, title: Optional[Title] = None):
        """À appeler APRÈS une modification du contenu d'un titre."""
        title = title or self.current_title()
        if title is not None:
            self.set_modified(True)
            self.title_changed.emit(title.id)

    def notify_structure(self):
        self.set_modified(True)
        self.structure_changed.emit()

    @staticmethod
    def _restore(title: Title, data: dict):
        tmp = Title.from_dict(data)
        title.name = tmp.name
        title.elements = tmp.elements
        title.transition_in = tmp.transition_in
        title.transition_out = tmp.transition_out
        title.auto_out = tmp.auto_out
        title.notes = tmp.notes

    def _swap(self, src: list, dst: list):
        while src:
            title_id, data = src.pop()
            title = self.project.find_title(title_id)[2]
            if title is None:
                continue
            dst.append((title_id, title.to_dict()))
            self._restore(title, data)
            self._last_ck = ("", 0.0)
            if self.current_title_id != title_id:
                self.set_current_title(title_id)
            if self.selected_id and title.find(self.selected_id) is None:
                self.select(None)
            self.notify(title)
            self.structure_changed.emit()  # le nom a pu changer
            self.selection_changed.emit()
            return

    def undo(self):
        self._swap(self._undo, self._redo)

    def redo(self):
        self._swap(self._redo, self._undo)

    # ------------------------------------------------------- opérations
    def add_element(self, el: Element, title: Optional[Title] = None):
        title = title or self.current_title()
        if title is None:
            return
        self.checkpoint("add", title)
        title.elements.append(el)
        self.notify(title)
        self.select(el.id)

    def delete_selected(self):
        title, el = self.current_title(), self.selected()
        if title and el:
            self.checkpoint("del", title)
            title.elements.remove(el)
            self.select(None)
            self.notify(title)

    def duplicate_selected(self):
        title, el = self.current_title(), self.selected()
        if title and el:
            dup = el.clone()
            dup.name = el.name + " copie"
            dup.x += 20
            dup.y += 20
            self.add_element(dup, title)

    def move_selected(self, where: str):
        """where : up | down | top | bottom (ordre d'empilement)."""
        title, el = self.current_title(), self.selected()
        if not (title and el):
            return
        lst = title.elements
        i = lst.index(el)
        j = {"up": i + 1, "down": i - 1, "top": len(lst) - 1, "bottom": 0}[where]
        j = max(0, min(len(lst) - 1, j))
        if i == j:
            return
        self.checkpoint("order", title)
        lst.pop(i)
        lst.insert(j, el)
        self.notify(title)
        self.selection_changed.emit()
