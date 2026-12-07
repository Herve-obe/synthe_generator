"""Modèle de données : projet > dossiers (chutier) > titres (synthés) > éléments.

Le modèle est volontairement simple (dataclasses + JSON) pour que le fichier
projet (.synthe) reste lisible et éditable à la main si besoin.
"""
from __future__ import annotations

import copy
import json
import os
import uuid
from dataclasses import dataclass, field, fields, asdict
from typing import List, Optional

FILE_VERSION = 1

# Types d'éléments graphiques gérés
ELEMENT_TYPES = (
    "text",      # texte (génération de caractères)
    "rect",      # rectangle (coins arrondis possibles)
    "ellipse",   # ellipse / cercle
    "line",      # ligne
    "triangle",  # triangle
    "image",     # image fixe PNG / TGA (alpha)
    "sequence",  # séquence d'images TGA / PNG
    "video",     # vidéo .MOV avec alpha (ProRes 4444, Animation, PNG...)
    "timer",     # minuteur : compte à rebours, chronomètre ou horloge (v1.2)
    "qrcode",    # QR code généré à partir du texte (v1.2)
)

# Éléments qui se dessinent comme du texte (police, alignement, contour, ombre)
TEXT_LIKE_TYPES = ("text", "timer")

TIMER_MODES = ("countdown", "countup", "clock")
TIMER_MODE_LABELS = {
    "countdown": "Compte à rebours",
    "countup": "Chronomètre",
    "clock": "Horloge",
}
TIMER_FORMATS = ("auto", "mm:ss", "hh:mm:ss", "ss")
TIMER_CHANNELS = ("A", "B", "C", "D")

MEDIA_TYPES = ("image", "sequence", "video")
# Fin de lecture d'une vidéo ou d'une séquence (v1.2.2)
END_ACTIONS = {
    "hold": "Tenir la dernière image",
    "loop": "Boucle (IN vers OUT)",
    "hide": "Disparaître (élément masqué)",
    "out": "Sortie automatique du titre (OUT)",
}
SHAPE_TYPES = ("rect", "ellipse", "line", "triangle")

TRANSITIONS = ("cut", "fade", "slide_left", "slide_right", "slide_up", "slide_down")
TRANSITION_LABELS = {
    "cut": "Cut",
    "fade": "Fondu",
    "slide_left": "Glissé depuis la gauche",
    "slide_right": "Glissé depuis la droite",
    "slide_up": "Glissé depuis le bas",
    "slide_down": "Glissé depuis le haut",
}


def new_id() -> str:
    return uuid.uuid4().hex[:12]


def _filter_kwargs(cls, data: dict) -> dict:
    """Ignore les clés inconnues (compatibilité ascendante des fichiers)."""
    names = {f.name for f in fields(cls)}
    return {k: v for k, v in data.items() if k in names}


@dataclass
class Element:
    type: str = "rect"
    id: str = field(default_factory=new_id)
    name: str = ""
    # Géométrie en pixels dans le référentiel de sortie (ex. 1920x1080)
    x: float = 100.0
    y: float = 100.0
    w: float = 400.0
    h: float = 100.0
    rotation: float = 0.0
    opacity: float = 1.0
    visible: bool = True
    locked: bool = False
    # Couleurs RGBA 0-255. fill = couleur de remplissage / couleur du texte
    fill: List[int] = field(default_factory=lambda: [255, 255, 255, 255])
    stroke: List[int] = field(default_factory=lambda: [0, 0, 0, 255])
    stroke_width: float = 0.0
    radius: float = 0.0
    # Texte
    text: str = ""
    font_family: str = "Arial"
    font_size: float = 48.0
    bold: bool = False
    italic: bool = False
    align: str = "left"      # left | center | right
    valign: str = "middle"   # top | middle | bottom
    letter_spacing: float = 0.0
    autofit: bool = True     # réduit la police si le texte dépasse la largeur
    shadow: bool = False
    shadow_color: List[int] = field(default_factory=lambda: [0, 0, 0, 160])
    shadow_offset: float = 3.0
    # Médias
    path: str = ""
    fit: str = "contain"     # stretch | contain | cover
    loop: bool = True
    media_in: float = 0.0    # point d'entrée (s depuis le début du fichier)
    media_out: float = 0.0   # point de sortie (s) ; 0 = jusqu'à la fin du fichier
    end_action: str = ""     # hold | loop | hide | out ("" : déduit de loop, anciens projets)
    fps: float = 25.0        # cadence des séquences d'images
    # Minuteur (type "timer")
    timer_mode: str = "countdown"     # countdown | countup | clock
    timer_duration: float = 300.0     # durée du compte à rebours (s)
    timer_format: str = "auto"        # auto | mm:ss | hh:mm:ss | ss
    timer_channel: str = "A"          # canal partagé A à D (pilotage commun)
    timer_warn: float = 60.0          # seuil d'alerte (s restantes, 0 = aucun)
    warn_color: List[int] = field(default_factory=lambda: [255, 170, 0, 255])
    end_color: List[int] = field(default_factory=lambda: [230, 30, 30, 255])
    timer_overrun: bool = True        # affiche le dépassement (-00:12) après zéro
    timer_autostart: bool = False     # remise à zéro + départ au PLAY du titre
    # QR code (type "qrcode") : contenu dans "text", modules en "fill"
    back_color: List[int] = field(default_factory=lambda: [255, 255, 255, 255])

    def __post_init__(self):
        if self.type in ("video", "sequence"):
            if self.end_action not in END_ACTIONS:
                # projets antérieurs à 1.2.2 : seule la case "Lecture en boucle" existait
                self.end_action = "loop" if self.loop else "hold"
            self.loop = self.end_action == "loop"

    @classmethod
    def from_dict(cls, data: dict) -> "Element":
        el = cls(**_filter_kwargs(cls, data))
        el.media_in = max(0.0, float(el.media_in))
        el.media_out = max(0.0, float(el.media_out))
        if not el.name:
            el.name = default_name(el.type)
        return el

    def to_dict(self) -> dict:
        return asdict(self)

    def clone(self) -> "Element":
        el = copy.deepcopy(self)
        el.id = new_id()
        return el

    @property
    def is_media(self) -> bool:
        return self.type in MEDIA_TYPES


def media_end(el: "Element") -> str:
    """Action en fin de lecture d'un média animé."""
    return el.end_action if el.end_action in END_ACTIONS else ("loop" if el.loop else "hold")


def default_name(etype: str) -> str:
    return {
        "text": "Texte",
        "rect": "Rectangle",
        "ellipse": "Ellipse",
        "line": "Ligne",
        "triangle": "Triangle",
        "image": "Image",
        "sequence": "Séquence",
        "video": "Vidéo",
        "timer": "Minuteur",
        "qrcode": "QR code",
    }.get(etype, etype)


@dataclass
class Transition:
    type: str = "fade"
    frames: int = 12

    @classmethod
    def from_dict(cls, data: dict) -> "Transition":
        t = cls(**_filter_kwargs(cls, data or {}))
        if t.type not in TRANSITIONS:
            t.type = "cut"
        t.frames = max(0, int(t.frames))
        return t


@dataclass
class Title:
    """Un synthé (titrage) : une pile d'éléments + transitions."""
    name: str = "Nouveau titre"
    id: str = field(default_factory=new_id)
    elements: List[Element] = field(default_factory=list)
    transition_in: Transition = field(default_factory=Transition)
    transition_out: Transition = field(default_factory=Transition)
    auto_out: float = 0.0     # secondes à l'antenne avant sortie auto (0 = manuel)
    notes: str = ""

    @classmethod
    def from_dict(cls, data: dict) -> "Title":
        t = cls(
            name=data.get("name", "Titre"),
            id=data.get("id") or new_id(),
            elements=[Element.from_dict(e) for e in data.get("elements", [])],
            transition_in=Transition.from_dict(data.get("transition_in", {})),
            transition_out=Transition.from_dict(data.get("transition_out", {})),
            auto_out=float(data.get("auto_out", 0.0)),
            notes=data.get("notes", ""),
        )
        return t

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "id": self.id,
            "elements": [e.to_dict() for e in self.elements],
            "transition_in": asdict(self.transition_in),
            "transition_out": asdict(self.transition_out),
            "auto_out": self.auto_out,
            "notes": self.notes,
        }

    def clone(self) -> "Title":
        t = Title.from_dict(copy.deepcopy(self.to_dict()))
        t.id = new_id()
        for e in t.elements:
            e.id = new_id()
        return t

    def find(self, element_id: str) -> Optional[Element]:
        for e in self.elements:
            if e.id == element_id:
                return e
        return None

    def find_by_name(self, name: str) -> Optional[Element]:
        low = name.strip().lower()
        for e in self.elements:
            if e.name.strip().lower() == low:
                return e
        return None

    def text_elements(self) -> List[Element]:
        return [e for e in self.elements if e.type == "text"]

    def is_dynamic(self) -> bool:
        """Vrai si le rendu change dans le temps (vidéo, séquence, horloge)."""
        for e in self.elements:
            if not e.visible:
                continue
            if e.type in ("sequence", "video"):
                return True
            if e.type == "text" and ("{HEURE}" in e.text or "{HM}" in e.text
                                     or "{DATE}" in e.text):
                return True
            if e.type == "timer":
                return True
        return False

    def timer_elements(self) -> List[Element]:
        return [e for e in self.elements if e.type == "timer"]

    def field_elements(self) -> List[Element]:
        """Éléments remplissables en direct : textes et QR codes."""
        return [e for e in self.elements if e.type in ("text", "qrcode")]


@dataclass
class Folder:
    """Un dossier du chutier."""
    name: str = "Dossier"
    id: str = field(default_factory=new_id)
    titles: List[Title] = field(default_factory=list)
    # Source de données (import CSV / Excel) pour resynchroniser le dossier :
    # {"path", "sheet", "template", "mapping", "name_column"}
    source: dict = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict) -> "Folder":
        return cls(
            name=data.get("name", "Dossier"),
            id=data.get("id") or new_id(),
            titles=[Title.from_dict(t) for t in data.get("titles", [])],
            source=dict(data.get("source") or {}),
        )

    def to_dict(self) -> dict:
        d = {"name": self.name, "id": self.id,
             "titles": [t.to_dict() for t in self.titles]}
        if self.source:
            d["source"] = copy.deepcopy(self.source)
        return d


@dataclass
class Project:
    name: str = "Sans titre"
    width: int = 1920
    height: int = 1080
    fps: float = 25.0
    folders: List[Folder] = field(default_factory=list)
    path: str = ""  # chemin du fichier, non sérialisé

    # ------------------------------------------------------------------ accès
    def find_title(self, title_id: str):
        """Retourne (folder, index, title) ou (None, -1, None)."""
        for f in self.folders:
            for i, t in enumerate(f.titles):
                if t.id == title_id:
                    return f, i, t
        return None, -1, None

    def folder_index(self, folder_id: str) -> int:
        for i, f in enumerate(self.folders):
            if f.id == folder_id:
                return i
        return -1

    def all_titles(self):
        for f in self.folders:
            yield from f.titles

    # ------------------------------------------------------- sérialisation
    def to_dict(self, base_dir: str = "") -> dict:
        data = {
            "format": "synthegen",
            "version": FILE_VERSION,
            "name": self.name,
            "width": self.width,
            "height": self.height,
            "fps": self.fps,
            "folders": [f.to_dict() for f in self.folders],
        }
        if base_dir:
            # Ajoute un chemin relatif pour pouvoir déplacer projet + médias
            for f in data["folders"]:
                for t in f["titles"]:
                    for e in t["elements"]:
                        if e.get("path"):
                            try:
                                e["path_rel"] = os.path.relpath(e["path"], base_dir)
                            except ValueError:  # autre lecteur sous Windows
                                pass
        return data

    @classmethod
    def from_dict(cls, data: dict, base_dir: str = "") -> "Project":
        p = cls(
            name=data.get("name", "Sans titre"),
            width=int(data.get("width", 1920)),
            height=int(data.get("height", 1080)),
            fps=float(data.get("fps", 25.0)),
            folders=[Folder.from_dict(f) for f in data.get("folders", [])],
        )
        # Résolution des chemins médias : absolu, sinon relatif au projet
        raw_folders = data.get("folders", [])
        for f, rf in zip(p.folders, raw_folders):
            for t, rt in zip(f.titles, rf.get("titles", [])):
                for e, re_ in zip(t.elements, rt.get("elements", [])):
                    if e.path and not os.path.exists(e.path) and base_dir:
                        rel = re_.get("path_rel")
                        if rel:
                            cand = os.path.normpath(os.path.join(base_dir, rel))
                            if os.path.exists(cand):
                                e.path = cand
        if not p.folders:
            p.folders.append(Folder(name="Dossier 1"))
        return p

    def save(self, path: str) -> None:
        base = os.path.dirname(os.path.abspath(path))
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.to_dict(base), fh, ensure_ascii=False, indent=2)
        os.replace(tmp, path)  # écriture atomique
        self.path = path

    @classmethod
    def load(cls, path: str) -> "Project":
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        p = cls.from_dict(data, os.path.dirname(os.path.abspath(path)))
        p.path = path
        return p


# ---------------------------------------------------------------- gabarits
def make_lower_third(name: str = "Bandeau", line1: str = "Prénom NOM",
                     line2: str = "Fonction", w: int = 1920, h: int = 1080,
                     accent=(0, 120, 215, 255)) -> Title:
    """Bandeau bas d'écran classique : 2 rectangles + 2 lignes de texte."""
    sx, sy = w / 1920.0, h / 1080.0
    t = Title(name=name)
    t.transition_in = Transition("slide_left", 10)
    t.transition_out = Transition("fade", 8)
    t.elements = [
        Element(type="rect", name="Fond", x=150 * sx, y=820 * sy, w=820 * sx, h=150 * sy,
                fill=[15, 20, 30, 220], radius=6 * sx),
        Element(type="rect", name="Accent", x=150 * sx, y=820 * sy, w=14 * sx, h=150 * sy,
                fill=list(accent)),
        Element(type="text", name="NOM", x=190 * sx, y=830 * sy, w=760 * sx, h=75 * sy,
                text=line1, font_size=56 * sy, bold=True, fill=[255, 255, 255, 255]),
        Element(type="text", name="FONCTION", x=190 * sx, y=900 * sy, w=760 * sx, h=60 * sy,
                text=line2, font_size=38 * sy, fill=[200, 210, 225, 255]),
    ]
    return t


def make_empty_title(name: str = "Nouveau titre") -> Title:
    return Title(name=name)


def demo_project() -> Project:
    """Projet de démonstration (aucun média externe nécessaire)."""
    p = Project(name="Démo")
    f1 = Folder(name="Intervenants")
    f1.titles = [
        make_lower_third("Intervenant 1", "Marie DURAND", "Directrice générale"),
        make_lower_third("Intervenant 2", "Paul MARTIN", "Responsable technique",
                         accent=(220, 60, 50, 255)),
        make_lower_third("Intervenant 3", "Léa BERNARD", "Modératrice",
                         accent=(30, 170, 90, 255)),
    ]
    f2 = Folder(name="Habillage")
    bug = Title(name="Horloge")
    bug.transition_in = Transition("fade", 10)
    bug.elements = [
        Element(type="rect", name="Fond horloge", x=1620, y=60, w=240, h=70,
                fill=[0, 0, 0, 170], radius=35),
        Element(type="ellipse", name="Point direct", x=1645, y=82, w=26, h=26,
                fill=[230, 30, 30, 255]),
        Element(type="text", name="HEURE", x=1680, y=60, w=170, h=70, text="{HEURE}",
                font_size=36, bold=True, align="center"),
    ]
    full = Title(name="Plein écran - Titre")
    full.transition_in = Transition("fade", 15)
    full.transition_out = Transition("fade", 15)
    full.elements = [
        Element(type="rect", name="Voile", x=0, y=0, w=1920, h=1080, fill=[10, 15, 40, 200]),
        Element(type="line", name="Filet", x=660, y=600, w=600, h=0,
                stroke=[255, 200, 0, 255], stroke_width=4),
        Element(type="text", name="TITRE", x=160, y=420, w=1600, h=160,
                text="CONFÉRENCE 2026", font_size=110, bold=True, align="center"),
        Element(type="text", name="SOUS-TITRE", x=160, y=620, w=1600, h=80,
                text="Session plénière", font_size=48, align="center",
                fill=[255, 200, 0, 255]),
    ]
    f2.titles = [bug, full]
    p.folders = [f1, f2]
    return p
