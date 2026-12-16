"""Mise en page commune des documents PDF TitroCast (reportlab).

Polices Liberation Sans (accents français), en-tête / pied de page « page x / y »,
sommaire, signets PDF, figures numérotées, encadrés, tableaux, champs remplissables.
"""
from __future__ import annotations

import io
import os

from PIL import Image as PILImage
from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    CondPageBreak,
    Flowable,
    Frame,
    Image,
    KeepTogether,
    ListFlowable,
    ListItem,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.tableofcontents import TableOfContents

HERE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HERE, "img")
LOGO = os.path.join(HERE, "..", "titrocast", "resources", "logo.png")   # texte clair : sur le bandeau sombre
FONT_DIR = "/usr/share/fonts/truetype/dejavu"

LIB = "/usr/share/fonts/truetype/liberation"
pdfmetrics.registerFont(TTFont("DV", os.path.join(LIB, "LiberationSans-Regular.ttf")))
pdfmetrics.registerFont(TTFont("DV-B", os.path.join(LIB, "LiberationSans-Bold.ttf")))
pdfmetrics.registerFont(TTFont("DV-I", os.path.join(LIB, "LiberationSans-Italic.ttf")))
pdfmetrics.registerFont(TTFont("DV-BI", os.path.join(LIB, "LiberationSans-BoldItalic.ttf")))
pdfmetrics.registerFont(TTFont("DVM", os.path.join(FONT_DIR, "DejaVuSansMono.ttf")))
pdfmetrics.registerFontFamily("DV", normal="DV", bold="DV-B", italic="DV-I", boldItalic="DV-BI")

NAVY = colors.HexColor("#1F3A5F")
RED = colors.HexColor("#C4161C")
GREEN = colors.HexColor("#1E9E50")
GREY = colors.HexColor("#5F6670")
LIGHT = colors.HexColor("#EEF2F7")
AMBER = colors.HexColor("#B07800")

PAGE_W, PAGE_H = A4
MARGIN = 2 * cm
FRAME_W = PAGE_W - 2 * MARGIN

S = {
    "body": ParagraphStyle("body", fontName="DV", fontSize=9.6, leading=13.6, spaceAfter=5),
    "small": ParagraphStyle("small", fontName="DV", fontSize=8.2, leading=10.8),
    "cell": ParagraphStyle("cell", fontName="DV", fontSize=8.4, leading=10.8),
    "cellb": ParagraphStyle("cellb", fontName="DV-B", fontSize=8.4, leading=10.8),
    "head": ParagraphStyle("head", fontName="DV-B", fontSize=8.4, leading=10.8, textColor=colors.white),
    "h1": ParagraphStyle("h1", fontName="DV-B", fontSize=17, leading=21, textColor=NAVY,
                         spaceBefore=12, spaceAfter=10),
    "h2": ParagraphStyle("h2", fontName="DV-B", fontSize=12.5, leading=16, textColor=NAVY,
                         spaceBefore=10, spaceAfter=5),
    "h3": ParagraphStyle("h3", fontName="DV-B", fontSize=10.4, leading=13.5, textColor=colors.black,
                         spaceBefore=7, spaceAfter=3),
    "caption": ParagraphStyle("caption", fontName="DV-I", fontSize=8.2, leading=10.5, textColor=GREY,
                              alignment=TA_CENTER, spaceBefore=3, spaceAfter=10),
    "code": ParagraphStyle("code", fontName="DVM", fontSize=8.2, leading=10.8, backColor=LIGHT,
                           borderPadding=5, spaceBefore=4, spaceAfter=8, leftIndent=5, rightIndent=5),
    "cover_t": ParagraphStyle("cover_t", fontName="DV-B", fontSize=30, leading=36, textColor=NAVY),
    "cover_s": ParagraphStyle("cover_s", fontName="DV", fontSize=15, leading=20, textColor=GREY),
    "toc1": ParagraphStyle("toc1", fontName="DV-B", fontSize=10, leading=15, leftIndent=0),
    "toc2": ParagraphStyle("toc2", fontName="DV", fontSize=9, leading=12.5, leftIndent=14),
}


# ------------------------------------------------------------------ éléments de contenu
def P(text, style="body"):
    return Paragraph(text, S[style] if isinstance(style, str) else style)


def H1(text):
    return [CondPageBreak(6 * cm), Heading(text, 1)]


def H2(text):
    return [CondPageBreak(4 * cm), Heading(text, 2)]


def H3(text):
    return Paragraph(text, S["h3"])


class Heading(Paragraph):
    """Titre repéré pour le sommaire et les signets."""

    def __init__(self, text, level):
        super().__init__(text, S["h1"] if level == 1 else S["h2"])
        self.level = level
        self.plain = text


def bullets(items, style="body"):
    return ListFlowable([ListItem(P(i, style), leftIndent=12, value="•") for i in items],
                        bulletType="bullet", start="•", bulletFontName="DV", bulletFontSize=9,
                        leftIndent=12, spaceAfter=4)


def steps(items):
    return ListFlowable([ListItem(P(i), leftIndent=16) for i in items], bulletType="1",
                        bulletFontName="DV-B", bulletFontSize=9, leftIndent=16, spaceAfter=4)


def code(text):
    return Paragraph(text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                     .replace("\n", "<br/>").replace(" ", "&nbsp;"), S["code"])


def box(title, text, kind="note"):
    col = {"note": NAVY, "warn": RED, "tip": GREEN}[kind]
    bg = {"note": LIGHT, "warn": colors.HexColor("#FBECEC"), "tip": colors.HexColor("#E9F6EE")}[kind]
    content = [P(f"<font color='{col.hexval()}'><b>{title}</b></font>", "body")]
    for t in (text if isinstance(text, list) else [text]):
        content.append(P(t, "body") if isinstance(t, str) else t)
    t = Table([[content]], colWidths=[FRAME_W])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), bg),
                           ("LINEBEFORE", (0, 0), (0, -1), 3, col),
                           ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                           ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    return KeepTogether([Spacer(1, 3), t, Spacer(1, 7)])


_fig = [0]


def reset_figures():
    _fig[0] = 0


def fig(name, caption, width=1.0, max_h=11.5 * cm):
    path = os.path.join(IMG, name)
    with PILImage.open(path) as im:
        w, h = im.size
    tw = FRAME_W * width
    th = tw * h / w
    if th > max_h:
        th, tw = max_h, max_h * w / h
    _fig[0] += 1
    img = Image(path, width=tw, height=th)
    frame = Table([[img]], colWidths=[tw + 2])
    frame.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#9AA3AE")),
                               ("LEFTPADDING", (0, 0), (-1, -1), 1), ("RIGHTPADDING", (0, 0), (-1, -1), 1),
                               ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
    return KeepTogether([Spacer(1, 4), frame, P(f"Figure {_fig[0]} : {caption}", "caption")])


def table(rows, widths, header=True, zebra=True, head_color=NAVY, style_extra=None, font="cell"):
    """rows : liste de listes de str ou Flowables. widths : en cm (somme <= 17)."""
    data = []
    for r_i, row in enumerate(rows):
        line = []
        for c in row:
            if isinstance(c, str):
                line.append(P(c, "head" if (header and r_i == 0) else font))
            else:
                line.append(c)
        data.append(line)
    t = Table(data, colWidths=[w * cm for w in widths], repeatRows=1 if header else 0)
    st = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#B8C0CA")),
          ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
          ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    if header:
        st.append(("BACKGROUND", (0, 0), (-1, 0), head_color))
    if zebra:
        for i in range(1 if header else 0, len(data)):
            if i % 2 == 0:
                st.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#F5F7FA")))
    if style_extra:
        st += style_extra
    t.setStyle(TableStyle(st))
    return t


# ------------------------------------------------------------------ champs remplissables
class CheckBox(Flowable):
    """Case à cocher remplissable (AcroForm), imprimable."""
    _n = [0]

    def __init__(self, prefix="cb", size=9.5):
        super().__init__()
        CheckBox._n[0] += 1
        self.name = f"{prefix}_{CheckBox._n[0]}"
        self.size = size

    def wrap(self, aw, ah):
        return self.size, self.size

    def draw(self):
        self.canv.acroForm.checkbox(name=self.name, size=self.size, x=0, y=0, relative=True,
                                    buttonStyle="check", borderWidth=0.8, fieldFlags="",
                                    borderColor=colors.HexColor("#4A5360"), fillColor=colors.white,
                                    textColor=colors.black, forceBorder=True)


class TextField(Flowable):
    """Zone de texte remplissable (une ou plusieurs lignes)."""
    _n = [0]

    def __init__(self, prefix="tf", height=16, width=None, multiline=False, value=""):
        super().__init__()
        TextField._n[0] += 1
        self.name = f"{prefix}_{TextField._n[0]}"
        self.h = height
        self.w = width
        self.multiline = multiline
        self.value = value

    def wrap(self, aw, ah):
        self._aw = self.w or aw
        return self._aw, self.h

    def draw(self):
        self.canv.acroForm.textfield(name=self.name, x=0, y=0, width=self._aw, height=self.h,
                                     relative=True, borderWidth=0.6, value=self.value,
                                     borderColor=colors.HexColor("#8A939E"), fillColor=colors.HexColor("#FBFCFE"),
                                     textColor=colors.black, fontSize=8 if self.multiline else 8.5,
                                     fieldFlags="multiline" if self.multiline else "", forceBorder=True,
                                     maxlen=2000 if self.multiline else 200)


def center(flowable):
    t = Table([[flowable]])
    t.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
    return t


# ------------------------------------------------------------------ document
class Doc(BaseDocTemplate):
    def __init__(self, path, title, subtitle, version, total_pages=0, **kw):
        super().__init__(path, pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN,
                         topMargin=MARGIN + 0.3 * cm, bottomMargin=MARGIN, title=title,
                         author="TitroCast", subject=subtitle, creator="TitroCast docs", **kw)
        self.doc_title, self.subtitle, self.version = title, subtitle, version
        self.total_pages = total_pages
        frame = Frame(MARGIN, MARGIN, FRAME_W, PAGE_H - 2 * MARGIN - 0.3 * cm, id="f",
                      leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        self.addPageTemplates([PageTemplate("cover", [frame], onPage=self._cover),
                               PageTemplate("normal", [frame], onPage=self._page)])
        self._heading_n = 0

    def _cover(self, canv, doc):
        canv.saveState()
        canv.setFillColor(NAVY)
        canv.rect(0, PAGE_H - 7.2 * cm, PAGE_W, 7.2 * cm, stroke=0, fill=1)
        canv.setFillColor(RED)
        canv.rect(0, PAGE_H - 7.5 * cm, PAGE_W, 0.3 * cm, stroke=0, fill=1)
        canv.drawImage(LOGO, MARGIN, PAGE_H - 3.75 * cm, 9.5 * cm, 2.4 * cm, mask="auto",
                       preserveAspectRatio=True, anchor="sw")
        canv.setFillColor(colors.white)
        canv.setFont("DV", 12.5)
        canv.drawString(MARGIN, PAGE_H - 4.7 * cm, "Générateur de caractères KEY / FILL, NDI, Stream Deck")
        canv.setFont("DV", 10)
        canv.drawString(MARGIN, PAGE_H - 5.6 * cm, f"Version logicielle {self.version}")
        canv.setFillColor(GREY)
        canv.setFont("DV", 8)
        canv.drawString(MARGIN, 1.2 * cm, "Document généré depuis le dépôt du projet (docs/build_docs.py).")
        canv.restoreState()

    def _page(self, canv, doc):
        canv.saveState()
        canv.setStrokeColor(colors.HexColor("#C7CDD5"))
        canv.setLineWidth(0.5)
        y = PAGE_H - MARGIN + 0.35 * cm
        canv.line(MARGIN, y - 0.15 * cm, PAGE_W - MARGIN, y - 0.15 * cm)
        canv.setFont("DV-B", 8)
        canv.setFillColor(NAVY)
        canv.drawString(MARGIN, y, f"TitroCast {self.version}")
        canv.setFont("DV", 8)
        canv.setFillColor(GREY)
        canv.drawRightString(PAGE_W - MARGIN, y, self.doc_title)
        canv.line(MARGIN, MARGIN - 0.45 * cm, PAGE_W - MARGIN, MARGIN - 0.45 * cm)
        total = f" / {self.total_pages}" if self.total_pages else ""
        canv.drawRightString(PAGE_W - MARGIN, MARGIN - 0.85 * cm, f"Page {doc.page}{total}")
        canv.drawString(MARGIN, MARGIN - 0.85 * cm, self.subtitle)
        canv.restoreState()

    def beforeDocument(self):
        self._heading_n = 0  # même clé de signet à chaque passe (sommaire stable)

    def afterFlowable(self, flowable):
        if isinstance(flowable, Heading):
            self._heading_n += 1
            key = f"h{self._heading_n}"
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(flowable.plain, key, level=flowable.level - 1, closed=False)
            self.notify("TOCEntry", (flowable.level - 1, flowable.plain, self.page, key))


def cover(title, subtitle, lines: list[str]):
    out = [Spacer(1, 6.2 * cm), P(title, "cover_t"), Spacer(1, 0.4 * cm), P(subtitle, "cover_s"),
           Spacer(1, 1.2 * cm)]
    for l in lines:
        out.append(P(l))
    out += [NextPageTemplate("normal"), PageBreak()]
    return out


def toc():
    t = TableOfContents()
    t.levelStyles = [S["toc1"], S["toc2"]]
    t.dotsMinLevel = 0
    return [P("Sommaire", "h1"), t, PageBreak()]


def build(path, title, subtitle, version, story_fn):
    """Deux passes : la première compte les pages (pour « page x / y »)."""
    def make(target, total):
        reset_figures()
        CheckBox._n[0] = 0
        TextField._n[0] = 0
        d = Doc(target, title, subtitle, version, total)
        d.multiBuild(story_fn())
    buf = io.BytesIO()
    make(buf, 0)
    n = len(PdfReader(io.BytesIO(buf.getvalue())).pages)
    make(path, n)
    return n
