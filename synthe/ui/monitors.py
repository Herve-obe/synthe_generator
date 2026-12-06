"""Fenêtre de visu de l'état des sorties : FILL, KEY, programme (sur damier),
état d'antenne et commandes de transport."""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter
from PySide6.QtWidgets import (QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
                               QVBoxLayout, QWidget)

from ..frames import qimage_bgra
from ..renderer import draw_checker

MON_W = 480


class MonitorView(QWidget):
    def __init__(self, label: str):
        super().__init__()
        self.label = label
        self.image = None
        self.setMinimumSize(200, 113)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.checker = False

    def set_image(self, img: QImage):
        self.image = img
        self.update()

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(25, 25, 28))
        if self.image is not None and self.image.width():
            ar = self.image.width() / self.image.height()
            w = self.width()
            h = w / ar
            if h > self.height() - 18:
                h = self.height() - 18
                w = h * ar
            r = QRectF((self.width() - w) / 2, 18, w, h)
            if self.checker:
                draw_checker(p, r, 8)
            else:
                p.fillRect(r, Qt.GlobalColor.black)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            p.drawImage(r, self.image)
            p.setPen(QColor(80, 80, 80))
            p.drawRect(r)
        f = QFont(self.font())
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(220, 220, 220))
        p.drawText(4, 13, self.label)
        p.end()


class OutputMonitor(QWidget):
    command = Signal(str)

    def __init__(self):
        super().__init__()
        self._serial = -1
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        # état d'antenne
        st = QGridLayout()
        self.lbl_pgm = QLabel("-")
        self.lbl_next = QLabel("-")
        self.lbl_folder = QLabel("-")
        self.lbl_state = QLabel("HORS ANTENNE")
        self.lbl_state.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_state.setMinimumWidth(150)
        self.lbl_outputs = QLabel("-")
        self.lbl_outputs.setWordWrap(True)
        st.addWidget(self.lbl_state, 0, 0, 2, 1)
        st.addWidget(QLabel("Antenne :"), 0, 1)
        st.addWidget(self.lbl_pgm, 0, 2)
        st.addWidget(QLabel("Suivant :"), 1, 1)
        st.addWidget(self.lbl_next, 1, 2)
        st.addWidget(QLabel("Dossier :"), 0, 3)
        st.addWidget(self.lbl_folder, 0, 4)
        st.addWidget(QLabel("Sorties :"), 1, 3)
        st.addWidget(self.lbl_outputs, 1, 4)
        st.setColumnStretch(2, 1)
        st.setColumnStretch(4, 1)
        lay.addLayout(st)
        # moniteurs
        mons = QHBoxLayout()
        self.fill = MonitorView("FILL")
        self.key = MonitorView("KEY")
        self.pgm = MonitorView("PROGRAMME (fill + key sur damier)")
        self.pgm.checker = True
        for m in (self.fill, self.key, self.pgm):
            mons.addWidget(m)
        lay.addLayout(mons, 1)
        # transport
        tr = QHBoxLayout()
        self.buttons = {}
        for action, label, color, key in (
                ("play", "PLAY", "#b3261e", "F1"), ("pause", "PAUSE", "#a07400", "F2"),
                ("return", "RETURN", "#2c4f7c", "F3"), ("next", "NEXT", "#2c4f7c", "F4"),
                ("folder_next", "FOLDER NEXT", "#553a85", "F5"), ("out", "OUT", "#555", "F8")):
            b = QPushButton(f"{label}\n{key}")
            b.setMinimumHeight(46)
            b.setStyleSheet(f"QPushButton{{background:{color};color:white;font-weight:bold;"
                            f"border-radius:4px}}QPushButton:pressed{{background:#000}}")
            b.clicked.connect(lambda _=False, a=action: self.command.emit(a))
            tr.addWidget(b)
            self.buttons[action] = b
        lay.addLayout(tr)

    def show_frame(self, fs):
        if fs.serial == self._serial or not self.isVisible():
            return
        self._serial = fs.serial
        small = fs.program.scaledToWidth(MON_W, Qt.TransformationMode.SmoothTransformation)
        if small.format() != QImage.Format.Format_ARGB32_Premultiplied:
            small = small.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        bgra = qimage_bgra(small)
        a = bgra[..., 3]
        if fs.shaped_fill:
            fill = bgra.copy()
        else:
            fill = qimage_bgra(small.convertToFormat(QImage.Format.Format_ARGB32))
        fill[..., 3] = 255
        key = np.repeat(a[..., None], 4, axis=2)
        key[..., 3] = 255
        self.fill.set_image(_to_qimage(fill))
        self.key.set_image(_to_qimage(key))
        self.pgm.set_image(small)

    def show_status(self, st: dict, outputs_text: str):
        self.lbl_pgm.setText(f"<b>{st.get('program') or '-'}</b>")
        self.lbl_next.setText(f"<b>{st.get('cued') or '-'}</b>")
        self.lbl_folder.setText(st.get("folder") or "-")
        self.lbl_outputs.setText(outputs_text)
        if st.get("pattern"):
            txt, col = "MIRE ACTIVE", "#8a1a8a"
        elif st.get("on_air"):
            txt, col = ("EN PAUSE" if st.get("paused") else "À L'ANTENNE"), (
                "#c77800" if st.get("paused") else "#c4161c")
        else:
            txt, col = "HORS ANTENNE", "#333"
        self.lbl_state.setText(txt)
        self.lbl_state.setStyleSheet(f"background:{col};color:white;font-weight:bold;"
                                     f"font-size:15px;padding:8px;border-radius:4px")


def _to_qimage(arr: np.ndarray) -> QImage:
    arr = np.ascontiguousarray(arr)
    h, w = arr.shape[:2]
    return QImage(arr.data, w, h, w * 4, QImage.Format.Format_RGB32).copy()
