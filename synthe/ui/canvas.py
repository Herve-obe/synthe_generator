"""Fenêtre de création : canevas WYSIWYG avec outils de dessin, sélection,
déplacement, redimensionnement et zones de sécurité."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget

from ..model import Element
from ..renderer import draw_checker, paint_title
from .document import Document

HANDLE = 7  # demi-taille des poignées (pixels écran)
TOOLS = ("select", "text", "rect", "ellipse", "line", "triangle", "timer", "qrcode")


class EditorCanvas(QWidget):
    tool_changed = Signal(str)
    request_text_edit = Signal()

    def __init__(self, doc: Document, resolver, settings):
        super().__init__()
        self.doc = doc
        self.resolver = resolver
        self.settings = settings
        self.tool = "select"
        self.background = "checker"   # checker | black | grey
        self.on_air_id: Optional[str] = None
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(480, 270)
        self._drag = None   # (mode, handle, start_scene_pt, original_geom)
        self._snap_guides = []
        doc.title_changed.connect(lambda _id: self.update())
        doc.current_title_changed.connect(self.update)
        doc.selection_changed.connect(self.update)

    # ------------------------------------------------------------ géométrie
    def frame_rect(self) -> QRectF:
        pw, ph = self.doc.project.width, self.doc.project.height
        m = 24
        aw, ah = max(1, self.width() - 2 * m), max(1, self.height() - 2 * m)
        s = min(aw / pw, ah / ph)
        w, h = pw * s, ph * s
        return QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)

    def scale(self) -> float:
        return self.frame_rect().width() / self.doc.project.width

    def to_scene(self, pt) -> QPointF:
        f = self.frame_rect()
        s = self.scale()
        return QPointF((pt.x() - f.x()) / s, (pt.y() - f.y()) / s)

    def to_widget(self, x: float, y: float) -> QPointF:
        f = self.frame_rect()
        s = self.scale()
        return QPointF(f.x() + x * s, f.y() + y * s)

    def set_tool(self, tool: str):
        self.tool = tool
        self.setCursor(Qt.CursorShape.ArrowCursor if tool == "select"
                       else Qt.CursorShape.CrossCursor)
        self.tool_changed.emit(tool)

    # ------------------------------------------------------------ dessin
    def paintEvent(self, _ev):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(32, 34, 38))
        f = self.frame_rect()
        if self.background == "checker":
            draw_checker(p, f, 12)
        elif self.background == "black":
            p.fillRect(f, Qt.GlobalColor.black)
        else:
            p.fillRect(f, QColor(128, 128, 128))
        title = self.doc.current_title()
        if title is None:
            p.setPen(QColor(160, 160, 160))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                       "Sélectionnez ou créez un titre dans le chutier")
            p.end()
            return
        s = self.scale()
        p.save()
        p.translate(f.topLeft())
        p.scale(s, s)
        p.setClipRect(QRectF(0, 0, self.doc.project.width, self.doc.project.height))
        paint_title(p, title, 0.0, self.resolver)
        p.restore()
        # cadre + zones de sécurité (EBU R95 : action 93 %, graphisme 90 %)
        p.setPen(QPen(QColor(90, 90, 90), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(f)
        if self.settings.show_safe_areas:
            for ratio, col in ((0.93, QColor(255, 255, 255, 70)), (0.90, QColor(255, 200, 0, 90))):
                pen = QPen(col, 1, Qt.PenStyle.DashLine)
                p.setPen(pen)
                dw, dh = f.width() * (1 - ratio) / 2, f.height() * (1 - ratio) / 2
                p.drawRect(f.adjusted(dw, dh, -dw, -dh))
        for (x1, y1, x2, y2) in self._snap_guides:
            p.setPen(QPen(QColor(255, 0, 200), 1))
            p.drawLine(self.to_widget(x1, y1), self.to_widget(x2, y2))
        locked = not self.isEnabled()
        if locked:
            # verrou d'édition : voile gris sur l'image (rien n'est modifiable)
            p.fillRect(f, QColor(40, 42, 46, 110))
        # bandeau "à l'antenne"
        on_air = bool(self.on_air_id and self.on_air_id == title.id)
        if on_air or locked:
            fnt = QFont(self.font())
            fnt.setBold(True)
            p.setFont(fnt)
            if on_air and locked:
                label = "À L'ANTENNE : titrage verrouillé"
            elif on_air:
                label = ("À L'ANTENNE : édition en direct" if self.settings.live_edit
                         else "À L'ANTENNE (copie figée)")
            else:
                label = "TITRAGE VERROUILLÉ"
            color = QColor(200, 20, 20) if on_air else QColor(110, 110, 110)
            if on_air:
                p.setPen(QPen(QColor(220, 30, 30), 3))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRect(f.adjusted(-2, -2, 2, 2))
            width = p.fontMetrics().horizontalAdvance(label) + 14
            p.fillRect(QRectF(f.x(), f.y() - 20, width, 18), color)
            p.setPen(Qt.GlobalColor.white)
            p.drawText(QRectF(f.x() + 6, f.y() - 20, width, 18),
                       Qt.AlignmentFlag.AlignVCenter, label)
        # sélection
        el = self.doc.selected()
        if el is not None:
            r = self._el_widget_rect(el)
            p.setPen(QPen(QColor(0, 170, 255), 1, Qt.PenStyle.DashLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            if el.type != "line":
                p.drawRect(r)
            p.setPen(QPen(QColor(0, 120, 215), 1))
            p.setBrush(QColor(255, 255, 255))
            if not el.locked:
                for _, c in self._handles(el):
                    p.drawRect(QRectF(c.x() - HANDLE / 2, c.y() - HANDLE / 2, HANDLE, HANDLE))
        p.end()

    def _el_widget_rect(self, el: Element) -> QRectF:
        a = self.to_widget(el.x, el.y)
        b = self.to_widget(el.x + el.w, el.y + el.h)
        return QRectF(a, b).normalized()

    def _handles(self, el: Element):
        if el.type == "line":
            return [("p1", self.to_widget(el.x, el.y)),
                    ("p2", self.to_widget(el.x + el.w, el.y + el.h))]
        r = self._el_widget_rect(el)
        cx, cy = r.center().x(), r.center().y()
        return [("tl", r.topLeft()), ("t", QPointF(cx, r.top())), ("tr", r.topRight()),
                ("r", QPointF(r.right(), cy)), ("br", r.bottomRight()),
                ("b", QPointF(cx, r.bottom())), ("bl", r.bottomLeft()), ("l", QPointF(r.left(), cy))]

    # ------------------------------------------------------------ souris
    def _hit(self, pt) -> Optional[Element]:
        title = self.doc.current_title()
        if not title:
            return None
        sp = self.to_scene(pt)
        tol = 6 / self.scale()
        for el in reversed(title.elements):
            if not el.visible:
                continue
            r = QRectF(el.x, el.y, el.w, el.h).normalized().adjusted(-tol, -tol, tol, tol)
            if r.contains(sp):
                return el
        return None

    def mousePressEvent(self, ev):
        self.setFocus()
        title = self.doc.current_title()
        if title is None or ev.button() != Qt.MouseButton.LeftButton:
            return
        pos = ev.position()
        sp = self.to_scene(pos)
        if self.tool != "select":
            el = self._new_shape(self.tool, sp)
            self.doc.add_element(el, title)
            self._drag = ("create", "br" if el.type != "line" else "p2", sp,
                          (el.x, el.y, el.w, el.h))
            return
        sel = self.doc.selected()
        if sel is not None and not sel.locked:
            for name, c in self._handles(sel):
                if abs(c.x() - pos.x()) <= HANDLE and abs(c.y() - pos.y()) <= HANDLE:
                    self.doc.checkpoint(f"geom:{sel.id}:{id(ev)}")
                    self._drag = ("resize", name, sp, (sel.x, sel.y, sel.w, sel.h))
                    return
        el = self._hit(pos)
        self.doc.select(el.id if el else None)
        if el is not None and not el.locked:
            self.doc.checkpoint(f"geom:{el.id}:{id(ev)}")
            self._drag = ("move", None, sp, (el.x, el.y, el.w, el.h))

    def _new_shape(self, tool: str, sp: QPointF) -> Element:
        x, y = round(sp.x()), round(sp.y())
        if tool == "text":
            return Element(type="text", name="Texte", x=x, y=y, w=700, h=90, text="Texte",
                           font_size=60)
        if tool == "timer":
            return Element(type="timer", name="Minuteur", x=x, y=y, w=360, h=130, font_size=110,
                           bold=True, align="center", font_family="Arial")
        if tool == "qrcode":
            return Element(type="qrcode", name="QR code", x=x, y=y, w=300, h=300,
                           text="https://", fill=[0, 0, 0, 255])
        el = Element(type=tool, x=x, y=y, w=1, h=1)
        if tool == "rect":
            el.name, el.fill = "Rectangle", [0, 90, 180, 230]
        elif tool == "ellipse":
            el.name, el.fill = "Ellipse", [230, 60, 40, 255]
        elif tool == "triangle":
            el.name, el.fill = "Triangle", [255, 200, 0, 255]
        elif tool == "line":
            el.name, el.stroke, el.stroke_width = "Ligne", [255, 255, 255, 255], 4
        return el

    def mouseMoveEvent(self, ev):
        if not self._drag:
            sel = self.doc.selected()
            cursor = Qt.CursorShape.ArrowCursor if self.tool == "select" else Qt.CursorShape.CrossCursor
            if sel is not None and not sel.locked and self.tool == "select":
                for name, c in self._handles(sel):
                    if abs(c.x() - ev.position().x()) <= HANDLE and abs(c.y() - ev.position().y()) <= HANDLE:
                        cursor = Qt.CursorShape.SizeAllCursor
            self.setCursor(cursor)
            return
        el = self.doc.selected()
        if el is None:
            return
        mode, handle, start, (ox, oy, ow, oh) = self._drag
        sp = self.to_scene(ev.position())
        dx, dy = sp.x() - start.x(), sp.y() - start.y()
        shift = bool(ev.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        self._snap_guides = []
        if mode == "move":
            if shift:  # contrainte d'axe
                if abs(dx) > abs(dy):
                    dy = 0
                else:
                    dx = 0
            nx, ny = ox + dx, oy + dy
            nx, ny = self._snap(el, nx, ny, ow, oh)
            el.x, el.y = round(nx), round(ny)
        else:
            x, y, w, h = ox, oy, ow, oh
            if handle in ("p1",):
                x, y, w, h = ox + dx, oy + dy, ow - dx, oh - dy
            elif handle in ("p2",):
                w, h = ow + dx, oh + dy
                if shift:  # ligne horizontale / verticale
                    if abs(w) > abs(h):
                        h = 0
                    else:
                        w = 0
            else:
                if "l" in handle:
                    x, w = ox + dx, ow - dx
                if "r" in handle:
                    w = ow + dx
                if "t" in handle:
                    y, h = oy + dy, oh - dy
                if "b" in handle:
                    h = oh + dy
                if shift and len(handle) == 2:
                    # Maj : carré / cercle à la création, proportions conservées sinon
                    ratio = 1.0 if (mode == "create" or not (ow and oh)) else abs(ow / oh)
                    if abs(w) / ratio >= abs(h):
                        nw, nh = abs(w), abs(w) / ratio
                    else:
                        nw, nh = abs(h) * ratio, abs(h)
                    if "l" in handle:
                        x = ox + ow - nw
                    if "t" in handle:
                        y = oy + oh - nh
                    w, h = nw, nh
            if el.type != "line":
                if w < 0:
                    x, w = x + w, -w
                if h < 0:
                    y, h = y + h, -h
                w, h = max(2, w), max(2, h)
            el.x, el.y, el.w, el.h = round(x), round(y), round(w), round(h)
        self.doc.notify()

    def _snap(self, el, nx, ny, w, h):
        """Aimantation sur le centre et les bords de l'image."""
        pw, ph = self.doc.project.width, self.doc.project.height
        tol = 8 / self.scale()
        cx, cy = nx + w / 2, ny + h / 2
        if abs(cx - pw / 2) < tol:
            nx = pw / 2 - w / 2
            self._snap_guides.append((pw / 2, 0, pw / 2, ph))
        if abs(cy - ph / 2) < tol:
            ny = ph / 2 - h / 2
            self._snap_guides.append((0, ph / 2, pw, ph / 2))
        return nx, ny

    def mouseReleaseEvent(self, ev):
        if self._drag and self._drag[0] == "create":
            el = self.doc.selected()
            if el is not None and el.type != "text" and abs(el.w) < 5 and abs(el.h) < 5:
                # simple clic : taille par défaut
                if el.type == "line":
                    el.w, el.h = 400, 0
                else:
                    el.w, el.h = 300, 200 if el.type != "ellipse" else 300
                self.doc.notify()
            if el is not None and el.type == "text":
                self.request_text_edit.emit()
            self.set_tool("select")
        self._drag = None
        self._snap_guides = []
        self.update()

    def mouseDoubleClickEvent(self, ev):
        el = self._hit(ev.position())
        if el is not None and el.type == "text":
            self.doc.select(el.id)
            self.request_text_edit.emit()

    def changeEvent(self, ev):
        if ev.type() == QEvent.Type.EnabledChange and not self.isEnabled():
            self._drag = None            # verrou posé pendant un glisser : on l'abandonne
            self._snap_guides = []
        self.update()
        super().changeEvent(ev)

    def keyPressEvent(self, ev):
        el = self.doc.selected()
        key = ev.key()
        if el is not None and key in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.doc.delete_selected()
            return
        if el is not None and not el.locked and key in (Qt.Key.Key_Left, Qt.Key.Key_Right,
                                                         Qt.Key.Key_Up, Qt.Key.Key_Down):
            step = 10 if ev.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1
            self.doc.checkpoint(f"nudge:{el.id}")
            if key == Qt.Key.Key_Left:
                el.x -= step
            elif key == Qt.Key.Key_Right:
                el.x += step
            elif key == Qt.Key.Key_Up:
                el.y -= step
            else:
                el.y += step
            self.doc.notify()
            return
        if key == Qt.Key.Key_Escape:
            self.set_tool("select")
            self.doc.select(None)
            return
        super().keyPressEvent(ev)
