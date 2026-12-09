"""Import des médias : PNG/TGA (alpha), séquences TGA, vidéos MOV (alpha)."""
from __future__ import annotations

import os

from PySide6.QtWidgets import QFileDialog, QMessageBox

from ..media import find_sequence, load_image, probe_video, video_first_frame
from ..model import Element

FILTERS = {
    "image": "Images avec alpha (*.png *.tga *.tif *.tiff *.webp);;"
             "Toutes images (*.png *.tga *.jpg *.jpeg *.bmp *.tif *.tiff *.webp)",
    "sequence": "Image de la séquence (*.tga *.png *.tif *.tiff)",
    "video": "Vidéos (*.mov *.mp4 *.mkv *.avi *.webm *.mxf *.m4v)",
}
CAPTIONS = {
    "image": "Importer une image PNG / TGA",
    "sequence": "Importer une séquence d'images : choisir UNE image de la séquence",
    "video": "Importer une vidéo .MOV avec alpha",
}


def ask_media_path(parent, media_type: str) -> str | None:
    path, _ = QFileDialog.getOpenFileName(parent, CAPTIONS[media_type], "", FILTERS[media_type])
    return path or None


def make_media_element(path: str, media_type: str, frame_w: int, frame_h: int) -> Element:
    """Crée l'élément à la taille d'origine, réduit si plus grand que l'image de sortie, centré."""
    name = os.path.splitext(os.path.basename(path))[0]
    if media_type == "image":
        img = load_image(path)
        w, h = img.width(), img.height()
    elif media_type == "sequence":
        frames = find_sequence(path)
        if not frames:
            raise OSError("Aucune image numérotée trouvée (ex. nom_0001.tga, nom_0002.tga...)")
        img = load_image(frames[0])
        w, h = img.width(), img.height()
        name = f"{name.rstrip('0123456789_-. ')} ({len(frames)} img)"
    else:
        info = probe_video(path)
        w, h = info["width"], info["height"]
        if video_first_frame(path) is None:
            raise OSError("Impossible de décoder la vidéo : fichier endommagé ou codec non pris en charge ; "
                          "la réexporter en ProRes 4444 ou en QuickTime Animation")
    s = min(1.0, frame_w / max(1, w), frame_h / max(1, h))
    w, h = w * s, h * s
    el = Element(type=media_type, name=name, path=path, x=round((frame_w - w) / 2),
                 y=round((frame_h - h) / 2), w=round(w), h=round(h), stroke_width=0)
    if media_type == "sequence":
        el.fps = 25.0
    if media_type == "video":
        # v1.2.2 : une vidéo importée est jouée une fois puis tient sa dernière image
        el.end_action, el.loop = "hold", False
    return el


def import_media(parent, doc, media_type: str) -> None:
    if doc.current_title() is None:
        QMessageBox.information(parent, "Import", "Créez ou sélectionnez d'abord un titre dans le chutier.")
        return
    path = ask_media_path(parent, media_type)
    if not path:
        return
    try:
        el = make_media_element(path, media_type, doc.project.width, doc.project.height)
    except Exception as exc:
        QMessageBox.warning(parent, "Import impossible", f"{os.path.basename(path)}\n\n{exc}")
        return
    if media_type == "sequence":
        el.fps = doc.project.fps
    doc.add_element(el)
