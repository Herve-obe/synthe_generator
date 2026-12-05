"""Moteur de rendu : dessine un titre (synthé) dans une QImage ARGB32 prémultipliée.

Le même code sert pour l'éditeur (WYSIWYG), les vignettes du chutier et l'antenne,
ce qui garantit que ce qui est créé est exactement ce qui sort.
"""
from __future__ import annotations

import datetime
import math
from typing import Callable, Optional

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetricsF, QImage, QPainter,
                           QPainterPath, QPen, QPolygonF)

from .model import Element, Title

Resolver = Callable[[Element, float], Optional[QImage]]


def qcolor(rgba) -> QColor:
    r, g, b, a = (list(rgba) + [255])[:4]
    return QColor(int(r), int(g), int(b), int(a))


def expand_tokens(text: str) -> str:
    """Champs dynamiques utilisables dans les textes."""
    if "{" not in text:
        return text
    now = datetime.datetime.now()
    return (text.replace("{HEURE}", now.strftime("%H:%M:%S"))
                .replace("{HM}", now.strftime("%H:%M"))
                .replace("{DATE}", now.strftime("%d/%m/%Y")))


def make_font(el: Element, size: float) -> QFont:
    f = QFont(el.font_family)
    f.setPixelSize(max(1, int(round(size))))
    f.setBold(el.bold)
    f.setItalic(el.italic)
    if el.letter_spacing:
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, el.letter_spacing)
    f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    return f


def _build_text_path(el: Element, lines, size: float) -> QPainterPath:
    font = make_font(el, size)
    fm = QFontMetricsF(font)
    line_h = fm.height()
    block_h = line_h * len(lines)
    if el.valign == "top":
        y0 = el.y
    elif el.valign == "bottom":
        y0 = el.y + el.h - block_h
    else:
        y0 = el.y + (el.h - block_h) / 2.0
    path = QPainterPath()
    for i, line in enumerate(lines):
        lw = fm.horizontalAdvance(line)
        if el.align == "center":
            x = el.x + (el.w - lw) / 2.0
        elif el.align == "right":
            x = el.x + el.w - lw
        else:
            x = el.x
        path.addText(QPointF(x, y0 + i * line_h + fm.ascent()), font, line)
    return path


def text_path(el: Element) -> QPainterPath:
    """Construit le chemin vectoriel du texte (multi-lignes, alignements, autofit)."""
    text = expand_tokens(el.text)
    lines = text.split("\n") if text else [""]
    size = el.font_size
    if el.autofit and el.w > 0:
        fm = QFontMetricsF(make_font(el, size))
        widest = max((fm.horizontalAdvance(line) for line in lines), default=0.0)
        if widest > el.w:
            size = max(4.0, size * el.w / widest)
    path = _build_text_path(el, lines, size)
    if el.autofit and el.w > 0:
        # l'encre réelle peut dépasser l'avance typographique (approche, italique) :
        # on mesure le tracé et on réduit encore si nécessaire
        for _ in range(3):
            ink = path.boundingRect().width()
            if ink <= el.w or size <= 4.0:
                break
            size = max(4.0, size * el.w / ink * 0.995)
            path = _build_text_path(el, lines, size)
    return path


def _fit_rect(el: Element, img: QImage) -> QRectF:
    box = QRectF(el.x, el.y, el.w, el.h)
    iw, ih = img.width(), img.height()
    if el.fit == "stretch" or iw == 0 or ih == 0:
        return box
    s = (min if el.fit == "contain" else max)(el.w / iw, el.h / ih)
    w, h = iw * s, ih * s
    return QRectF(el.x + (el.w - w) / 2, el.y + (el.h - h) / 2, w, h)


def paint_element(p: QPainter, el: Element, t: float, resolver: Optional[Resolver]) -> None:
    if not el.visible or el.opacity <= 0:
        return
    p.save()
    p.setOpacity(p.opacity() * max(0.0, min(1.0, el.opacity)))
    if el.rotation:
        cx, cy = el.x + el.w / 2, el.y + el.h / 2
        p.translate(cx, cy)
        p.rotate(el.rotation)
        p.translate(-cx, -cy)

    pen = QPen(qcolor(el.stroke), el.stroke_width) if el.stroke_width > 0 else Qt.PenStyle.NoPen
    if isinstance(pen, QPen):
        pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
    rect = QRectF(el.x, el.y, el.w, el.h)

    if el.type == "rect":
        p.setPen(pen)
        p.setBrush(QBrush(qcolor(el.fill)))
        if el.radius > 0:
            r = min(el.radius, el.w / 2, el.h / 2)
            p.drawRoundedRect(rect, r, r)
        else:
            p.drawRect(rect)
    elif el.type == "ellipse":
        p.setPen(pen)
        p.setBrush(QBrush(qcolor(el.fill)))
        p.drawEllipse(rect)
    elif el.type == "triangle":
        p.setPen(pen)
        p.setBrush(QBrush(qcolor(el.fill)))
        p.drawPolygon(QPolygonF([QPointF(el.x + el.w / 2, el.y),
                                 QPointF(el.x + el.w, el.y + el.h),
                                 QPointF(el.x, el.y + el.h)]))
    elif el.type == "line":
        lp = QPen(qcolor(el.stroke), max(1.0, el.stroke_width))
        lp.setCapStyle(Qt.PenCapStyle.FlatCap)
        p.setPen(lp)
        p.drawLine(QPointF(el.x, el.y), QPointF(el.x + el.w, el.y + el.h))
    elif el.type == "text":
        path = text_path(el)
        if el.shadow:
            p.save()
            p.translate(el.shadow_offset, el.shadow_offset)
            p.fillPath(path, qcolor(el.shadow_color))
            if el.stroke_width > 0:
                p.strokePath(path, QPen(qcolor(el.shadow_color), el.stroke_width * 2))
            p.restore()
        if el.stroke_width > 0:
            # contour "extérieur" : trait double largeur sous le remplissage
            sp = QPen(qcolor(el.stroke), el.stroke_width * 2)
            sp.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.strokePath(path, sp)
        p.fillPath(path, qcolor(el.fill))
    elif el.type in ("image", "sequence", "video"):
        img = resolver(el, t) if resolver else None
        if img is not None and not img.isNull():
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            target = _fit_rect(el, img)
            if el.fit == "cover":
                p.setClipRect(rect, Qt.ClipOperation.IntersectClip)
            p.drawImage(target, img)
            if el.stroke_width > 0:
                p.setPen(pen)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRect(rect)
    p.restore()


def paint_title(p: QPainter, title: Title, t: float, resolver: Optional[Resolver]) -> None:
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    for el in title.elements:  # ordre de la liste = ordre d'empilement (bas -> haut)
        paint_element(p, el, t, resolver)


def new_canvas(width: int, height: int) -> QImage:
    img = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    return img


def render_title(title: Title, width: int, height: int, t: float = 0.0,
                 resolver: Optional[Resolver] = None) -> QImage:
    img = new_canvas(width, height)
    p = QPainter(img)
    paint_title(p, title, t, resolver)
    p.end()
    return img


def render_thumbnail(title: Title, src_w: int, src_h: int, thumb_w: int,
                     resolver: Optional[Resolver] = None, checker: bool = True) -> QImage:
    """Vignette pour le chutier (rendu vectoriel direct à petite taille)."""
    thumb_h = int(round(thumb_w * src_h / src_w))
    img = QImage(thumb_w, thumb_h, QImage.Format.Format_ARGB32_Premultiplied)
    p = QPainter(img)
    if checker:
        draw_checker(p, QRectF(0, 0, thumb_w, thumb_h), 8)
    else:
        p.fillRect(0, 0, thumb_w, thumb_h, Qt.GlobalColor.black)
    p.scale(thumb_w / src_w, thumb_h / src_h)
    paint_title(p, title, 0.0, resolver)
    p.end()
    return img


def draw_checker(p: QPainter, rect: QRectF, cell: int = 16,
                 c1: QColor = QColor(70, 70, 70), c2: QColor = QColor(100, 100, 100)) -> None:
    """Damier pour visualiser la transparence."""
    p.save()
    p.setClipRect(rect)
    p.fillRect(rect, c1)
    x0, y0 = int(rect.left()), int(rect.top())
    cols = int(math.ceil(rect.width() / cell)) + 1
    rows = int(math.ceil(rect.height() / cell)) + 1
    for r in range(rows):
        for c in range(cols):
            if (r + c) % 2:
                p.fillRect(x0 + c * cell, y0 + r * cell, cell, cell, c2)
    p.restore()


# ------------------------------------------------------------ transitions
def ease(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def transition_transform(kind: str, progress: float, width: int, height: int):
    """Retourne (opacité, dx, dy) pour une progression 0 (invisible) -> 1 (visible)."""
    k = ease(progress)
    if kind == "cut":
        return (1.0 if progress >= 1.0 else 0.0), 0.0, 0.0
    if kind == "fade":
        return k, 0.0, 0.0
    inv = 1.0 - k
    if kind == "slide_left":
        return min(1.0, k * 1.5), -inv * width, 0.0
    if kind == "slide_right":
        return min(1.0, k * 1.5), inv * width, 0.0
    if kind == "slide_up":
        return min(1.0, k * 1.5), 0.0, inv * height * 0.35
    if kind == "slide_down":
        return min(1.0, k * 1.5), 0.0, -inv * height * 0.35
    return k, 0.0, 0.0
