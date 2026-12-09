"""Verrou d'édition du titrage (v1.2.1).

À chaque passage à l'antenne (IN : PLAY / F1, NEXT, Stream Deck, API HTTP, chutier),
la zone de modification du titrage est verrouillée et grisée : fenêtre de création,
barre d'outils, panneau Propriétés et menu Édition. On évite ainsi de modifier par
erreur un titre diffusé.

Le bouton cadenas, au-dessus de la fenêtre de création, montre l'état et permet de
déverrouiller volontairement. Le verrou se réarme à CHAQUE nouveau passage IN.
Il se relâche tout seul quand plus rien n'est à l'antenne (OUT, Tout effacer).
Le chutier et la Saisie live restent actifs : ils servent à préparer et à piloter
l'antenne.
"""
from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QToolButton

LOCKED_TEXT = "Titrage verrouillé (antenne)"
UNLOCKED_TEXT = "Titrage déverrouillé"


def padlock_pixmap(locked: bool, size: int = 32) -> QPixmap:
    """Cadenas blanc dessiné au QPainter (aucun fichier image à embarquer)."""
    color = QColor(255, 255, 255)
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = size / 32.0
    # anse : arc de cercle ; ouverte = décalée vers le haut et à droite
    pen = QPen(color, 3.2 * s)
    pen.setCapStyle(Qt.PenCapStyle.FlatCap)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    path = QPainterPath()
    if locked:
        path.moveTo(9.5 * s, 15 * s)
        path.lineTo(9.5 * s, 10 * s)
        path.arcTo(QRectF(9.5 * s, 3.5 * s, 13 * s, 13 * s), 180, -180)
        path.lineTo(22.5 * s, 15 * s)
    else:
        path.moveTo(16.5 * s, 15 * s)
        path.lineTo(16.5 * s, 7 * s)
        path.arcTo(QRectF(16.5 * s, 0.5 * s, 12 * s, 12 * s), 180, -180)
        path.lineTo(28.5 * s, 10 * s)
    p.drawPath(path)
    # corps
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(color)
    p.drawRoundedRect(QRectF(5.5 * s, 14 * s, 21 * s, 16 * s), 3 * s, 3 * s)
    # trou de serrure
    p.setBrush(QColor(0, 0, 0, 170))
    p.drawEllipse(QRectF(14 * s, 18.5 * s, 4 * s, 4 * s))
    p.drawRect(QRectF(15.2 * s, 21 * s, 1.6 * s, 5 * s))
    p.end()
    return pm


class EditLockBar(QFrame):
    """Bandeau au-dessus de la fenêtre de création : bouton cadenas + état.

    Bouton enfoncé (checked) = titrage verrouillé. Cliquer bascule l'état.
    """
    toggled = Signal(bool)          # True = verrouillé

    _STYLE_LOCKED = ("QToolButton { background: #b01515; color: white; font-weight: bold;"
                     " border: 1px solid #ff5050; border-radius: 4px; padding: 3px 10px; }"
                     "QToolButton:hover { background: #c82020; }")
    _STYLE_UNLOCKED = ("QToolButton { background: #3a3d42; color: #d8d8d8;"
                       " border: 1px solid #5a5d62; border-radius: 4px; padding: 3px 10px; }"
                       "QToolButton:hover { background: #474a50; }")

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 4, 6, 2)
        self.button = QToolButton()
        self.button.setObjectName("editLockButton")
        self.button.setCheckable(True)
        self.button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.button.setIconSize(QSize(20, 20))
        self.button.setToolTip(
            "Verrou du titrage. Il s'active automatiquement à chaque passage à l'antenne (IN) : "
            "fenêtre de création, outils, Propriétés et menu Édition sont grisés.\n"
            "Cliquer pour déverrouiller (ou reverrouiller) volontairement. "
            "Le chutier et la Saisie live restent utilisables.")
        self.button.toggled.connect(self._on_toggled)
        lay.addWidget(self.button)
        self.info = QLabel()
        self.info.setStyleSheet("color: #9a9a9a;")
        lay.addWidget(self.info, 1)
        self._icons = {True: QIcon(padlock_pixmap(True)), False: QIcon(padlock_pixmap(False))}
        self._apply_look(False)

    def is_locked(self) -> bool:
        return self.button.isChecked()

    def set_locked(self, locked: bool) -> None:
        """Change l'état (émet toggled seulement s'il change)."""
        self.button.setChecked(bool(locked))

    def _on_toggled(self, locked: bool):
        self._apply_look(locked)
        self.toggled.emit(locked)

    def _apply_look(self, locked: bool):
        self.button.setIcon(self._icons[locked])
        self.button.setText(LOCKED_TEXT if locked else UNLOCKED_TEXT)
        self.button.setStyleSheet(self._STYLE_LOCKED if locked else self._STYLE_UNLOCKED)
        self.info.setText("Cliquer sur le cadenas pour modifier le titrage malgré l'antenne"
                          if locked else
                          "Le verrou se réactive à chaque passage à l'antenne (IN)")
