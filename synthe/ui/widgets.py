"""Widgets réutilisables : éditeur de couleur RGB + transparence."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (QColorDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QSlider, QSpinBox, QWidget)

from ..renderer import draw_checker


class Swatch(QPushButton):
    def __init__(self):
        super().__init__()
        self.color = QColor(255, 255, 255, 255)
        self.setFixedSize(44, 44)
        self.setToolTip("Cliquer pour ouvrir le sélecteur de couleur")

    def paintEvent(self, _ev):
        p = QPainter(self)
        r = self.rect().adjusted(2, 2, -2, -2)
        draw_checker(p, r, 6)
        p.fillRect(r, self.color)
        p.setPen(QColor(20, 20, 20))
        p.drawRect(r)
        p.end()


class ColorEditor(QWidget):
    """Panneau couleur : nuancier + R, G, B (0-255) + opacité (%) + code hexadécimal."""
    colorChanged = Signal(list)  # [r, g, b, a]

    def __init__(self, rgba=(255, 255, 255, 255)):
        super().__init__()
        self._block = False
        lay = QGridLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setHorizontalSpacing(4)
        lay.setVerticalSpacing(2)
        self.swatch = Swatch()
        self.swatch.clicked.connect(self._pick)
        lay.addWidget(self.swatch, 0, 0, 2, 1)
        self.spins = []
        row = QHBoxLayout()
        for ch in "RGB":
            lab = QLabel(ch)
            sp = QSpinBox()
            sp.setRange(0, 255)
            sp.setFixedWidth(56)
            sp.valueChanged.connect(self._from_spins)
            row.addWidget(lab)
            row.addWidget(sp)
            self.spins.append(sp)
        self.hex = QLineEdit()
        self.hex.setFixedWidth(72)
        self.hex.setPlaceholderText("#RRGGBB")
        self.hex.editingFinished.connect(self._from_hex)
        row.addWidget(self.hex)
        row.addStretch(1)
        lay.addLayout(row, 0, 1)
        arow = QHBoxLayout()
        arow.addWidget(QLabel("Opacité"))
        self.alpha_slider = QSlider(Qt.Orientation.Horizontal)
        self.alpha_slider.setRange(0, 100)
        self.alpha_spin = QSpinBox()
        self.alpha_spin.setRange(0, 100)
        self.alpha_spin.setSuffix(" %")
        self.alpha_spin.setToolTip("100 % = opaque, 0 % = totalement transparent")
        self.alpha_slider.valueChanged.connect(self.alpha_spin.setValue)
        self.alpha_spin.valueChanged.connect(self.alpha_slider.setValue)
        self.alpha_spin.valueChanged.connect(self._from_spins)
        arow.addWidget(self.alpha_slider, 1)
        arow.addWidget(self.alpha_spin)
        lay.addLayout(arow, 1, 1)
        self.set_rgba(rgba)

    def rgba(self) -> list:
        c = self.swatch.color
        return [c.red(), c.green(), c.blue(), c.alpha()]

    def set_rgba(self, rgba):
        r, g, b, a = (list(rgba) + [255])[:4]
        self._block = True
        self.swatch.color = QColor(int(r), int(g), int(b), int(a))
        for sp, v in zip(self.spins, (r, g, b)):
            sp.setValue(int(v))
        self.alpha_spin.setValue(int(round(a * 100 / 255)))
        self.hex.setText(QColor(int(r), int(g), int(b)).name().upper())
        self.swatch.update()
        self._block = False

    def _emit(self):
        self.swatch.update()
        if not self._block:
            self.colorChanged.emit(self.rgba())

    def _from_spins(self):
        if self._block:
            return
        a = int(round(self.alpha_spin.value() * 255 / 100))
        rgba = [self.spins[0].value(), self.spins[1].value(), self.spins[2].value(), a]
        self.set_rgba(rgba)
        self.colorChanged.emit(rgba)

    def _from_hex(self):
        c = QColor(self.hex.text().strip())
        if c.isValid():
            rgba = [c.red(), c.green(), c.blue(), self.rgba()[3]]
            self.set_rgba(rgba)
            self.colorChanged.emit(rgba)

    def _pick(self):
        c = QColorDialog.getColor(self.swatch.color, self, "Couleur",
                                  QColorDialog.ColorDialogOption.ShowAlphaChannel)
        if c.isValid():
            rgba = [c.red(), c.green(), c.blue(), c.alpha()]
            self.set_rgba(rgba)
            self.colorChanged.emit(rgba)
