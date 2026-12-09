"""Mires de contrôle des sorties (v1.2).

Elles remplacent l'image programme sur TOUTES les sorties (écrans, NDI, SDI) tant
qu'elles sont actives, pour caler un mélangeur ou un keyer avant l'antenne.

- bars     : barres EBU 100/0/75/0 (blanc 100 %, couleurs à 75 %), opaques.
             Valeurs RGB pleine échelle : la carte ou le récepteur les convertit
             en niveaux vidéo légaux (Y 16 à 235 en 8 bits).
- key_ramp : rampe de KEY, 11 paliers blancs de 0 à 100 % d'opacité par pas de 10 %.
             Sur la sortie KEY : 11 niveaux de gris ; permet de vérifier la linéarité
             du keyer et le réglage shaped / unshaped.
- grid     : grille de cadrage, zones de sécurité 93 % (action) et 90 % (graphisme)
             selon EBU R 95, croix centrale, format affiché. Fond transparent.
- white    : blanc 100 % opaque (KEY plein blanc, FILL blanc).
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen

PATTERNS = {
    "bars": "Barres EBU 100/0/75/0",
    "key_ramp": "Rampe de KEY 0 à 100 %",
    "grid": "Grille et zones de sécurité",
    "white": "Blanc 100 %",
}

# EBU 100/0/75/0 : blanc à 100 %, puis jaune, cyan, vert, magenta, rouge, bleu à 75 %, noir
EBU_BARS = [(255, 255, 255), (191, 191, 0), (0, 191, 191), (0, 191, 0),
            (191, 0, 191), (191, 0, 0), (0, 0, 191), (0, 0, 0)]


def _label(p: QPainter, text: str, rect: QRectF, size: float, color: QColor | None = None):
    f = QFont("Arial")
    f.setPixelSize(max(8, int(size)))
    f.setBold(True)
    p.setFont(f)
    p.setPen(color or QColor(255, 255, 255))
    p.drawText(rect, int(Qt.AlignmentFlag.AlignCenter), text)


def render_pattern(name: str, width: int, height: int, fps: float = 25.0) -> QImage:
    img = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    if name == "bars":
        n = len(EBU_BARS)
        for i, (r, g, b) in enumerate(EBU_BARS):
            x0 = round(i * width / n)
            x1 = round((i + 1) * width / n)
            p.fillRect(x0, 0, x1 - x0, height, QColor(r, g, b))
        _label(p, f"SyntheGen  EBU 100/0/75/0  {width}x{height}  {fps:g} i/s",
               QRectF(0, height * 0.86, width, height * 0.08), height * 0.035, QColor(0, 0, 0))
    elif name == "key_ramp":
        steps = 11
        for i in range(steps):
            x0 = round(i * width / steps)
            x1 = round((i + 1) * width / steps)
            a = round(255 * i / (steps - 1))
            p.fillRect(x0, 0, x1 - x0, height, QColor(255, 255, 255, a))
            # étiquette noire opaque en bas de chaque palier : lisible sur le FILL
            # (sur le KEY, ce bandeau opaque apparaît en blanc 100 %)
            p.fillRect(x0, round(height * 0.88), x1 - x0, round(height * 0.12), QColor(0, 0, 0))
            _label(p, f"{i * 10} %", QRectF(x0, height * 0.88, x1 - x0, height * 0.12),
                   height * 0.04)
    elif name == "grid":
        pen = QPen(QColor(255, 255, 255, 200), max(1, round(height / 540)))
        p.setPen(pen)
        cols, rows = 16, 9
        for c in range(1, cols):
            x = round(c * width / cols)
            p.drawLine(x, 0, x, height)
        for r in range(1, rows):
            y = round(r * height / rows)
            p.drawLine(0, y, width, y)
        for ratio, color in ((0.93, QColor(0, 220, 0)), (0.90, QColor(255, 200, 0))):
            w, h = width * ratio, height * ratio
            p.setPen(QPen(color, max(2, round(height / 360))))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(QRectF((width - w) / 2, (height - h) / 2, w, h))
        p.setPen(QPen(QColor(255, 0, 0), max(2, round(height / 360))))
        cx, cy, arm = width / 2, height / 2, height * 0.05
        p.drawLine(QPointF(cx - arm, cy), QPointF(cx + arm, cy))
        p.drawLine(QPointF(cx, cy - arm), QPointF(cx, cy + arm))
        p.fillRect(QRectF(width * 0.3, height * 0.28, width * 0.4, height * 0.08),
                   QColor(0, 0, 0, 180))
        _label(p, f"{width} x {height}  {fps:g} i/s  (vert 93 %, jaune 90 %)",
               QRectF(width * 0.3, height * 0.28, width * 0.4, height * 0.08), height * 0.03)
    elif name == "white":
        img.fill(QColor(255, 255, 255))
    p.end()
    return img
