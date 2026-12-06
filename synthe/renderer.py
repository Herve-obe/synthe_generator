"""Moteur de rendu : dessine un titre (synthé) dans une QImage ARGB32 prémultipliée.

Le même code sert pour l'éditeur (WYSIWYG), les vignettes du chutier et l'antenne,
ce qui garantit que ce qui est créé est exactement ce qui sort.
"""
from __future__ import annotations

import datetime
import math
from functools import lru_cache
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


def element_text(el: Element) -> str:
    """Texte réellement affiché (jetons {HEURE}... développés, valeur du minuteur)."""
    if el.type == "timer":
        from .timers import timer_display
        return timer_display(el)[0]
    return expand_tokens(el.text)


def text_path(el: Element, text: Optional[str] = None) -> QPainterPath:
    """Construit le chemin vectoriel du texte (multi-lignes, alignements, autofit)."""
    if text is None:
        text = element_text(el)
    lines = text.split("\n") if text else [""]
    size = el.font_size
    if el.autofit and el.w > 0:
        fm = QFontMetricsF(make_font(el, size))
        measured = lines
        if el.type == "timer":
            # minuteur : on mesure "88:88" pour que la taille ne varie pas chaque seconde
            measured = ["".join("8" if ch.isdigit() else ch for ch in line) for line in lines]
        widest = max((fm.horizontalAdvance(line) for line in measured), default=0.0)
        if widest > el.w:
            size = max(4.0, size * el.w / widest)
    path = _build_text_path(el, lines, size)
    if el.autofit and el.w > 0:
        # l'encre réelle peut dépasser l'avance typographique (approche, italique) :
        # on mesure le tracé et on réduit encore si nécessaire
        for _ in range(3 if el.type != "timer" else 0):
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
    elif el.type in ("text", "timer"):
        fill = el.fill
        if el.type == "timer":
            from .timers import timer_display
            text, state = timer_display(el)
            fill = {"warn": el.warn_color, "end": el.end_color}.get(state, el.fill)
            path = text_path(el, text)
        else:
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
        p.fillPath(path, qcolor(fill))
    elif el.type == "qrcode":
        paint_qrcode(p, el, rect)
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


@lru_cache(maxsize=64)
def qr_matrix(data: str):
    """Matrice du QR code (tuple de lignes de booléens), mise en cache par contenu.
    Retourne None si le contenu est vide ou si segno est absent."""
    if not data:
        return None
    try:
        import segno
    except ImportError:
        return None
    try:
        qr = segno.make(data, error="m", micro=False)
    except Exception:
        return None
    return tuple(tuple(bool(v) for v in row) for row in qr.matrix)


def paint_qrcode(p: QPainter, el: Element, rect: QRectF) -> None:
    """QR code carré centré dans la boîte, avec zone de silence de 2 modules."""
    matrix = qr_matrix(expand_tokens(el.text).strip())
    side = min(el.w, el.h)
    box = QRectF(el.x + (el.w - side) / 2, el.y + (el.h - side) / 2, side, side)
    if el.back_color[3] > 0:
        p.fillRect(box, qcolor(el.back_color))
    if matrix is None:
        # contenu vide : cadre barré, visible seulement dans l'éditeur en pratique
        pen = QPen(qcolor(el.fill), max(1.0, side / 60))
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(box)
        p.drawLine(box.topLeft(), box.bottomRight())
        return
    n = len(matrix)
    quiet = 2
    module = side / (n + 2 * quiet)
    path = QPainterPath()
    ox, oy = box.x() + quiet * module, box.y() + quiet * module
    for r, row in enumerate(matrix):
        c = 0
        while c < n:
            if row[c]:
                start = c
                while c < n and row[c]:
                    c += 1
                # +0,02 module de recouvrement : pas de filets clairs à l'antialiasing
                path.addRect(QRectF(ox + start * module, oy + r * module,
                                    (c - start) * module + 0.02 * module, module + 0.02 * module))
            else:
                c += 1
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    p.fillPath(path, qcolor(el.fill))
    p.restore()


def dynamic_signature(title: Title):
    """Ce qui change dans le temps pour un titre : None si le titre doit être rendu
    à chaque image (vidéo, séquence), sinon un tuple comparable (textes affichés et
    états des minuteurs). Évite de recalculer une image 1080p identique 25 fois par seconde."""
    sig = []
    for el in title.elements:
        if not el.visible:
            continue
        if el.type in ("sequence", "video"):
            return None
        if el.type == "timer":
            from .timers import timer_display
            sig.append(timer_display(el))
        elif el.type == "text" and "{" in el.text:
            sig.append(expand_tokens(el.text))
    return tuple(sig)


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
