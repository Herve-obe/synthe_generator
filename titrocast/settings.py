"""Réglages machine (sorties, contrôle, comportement), stockés en JSON dans le profil utilisateur."""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field, fields

from PySide6.QtCore import QStandardPaths

# Commandes d'antenne dans l'ordre des boutons de la visu et des touches Stream Deck par défaut,
# avec leur raccourci clavier (F1 à F7 dans le même ordre)
TRANSPORT = (("play", "F1"), ("out", "F2"), ("pause", "F3"), ("previous", "F4"), ("next", "F5"),
             ("folder_previous", "F6"), ("folder_next", "F7"))

# Actions pilotables (Stream Deck, HTTP, clavier)
ACTIONS = {
    "play": "PLAY",
    "out": "OUT",
    "pause": "PAUSE",
    "previous": "PREVIOUS",
    "next": "NEXT",
    "folder_previous": "FOLDER PREV.",
    "folder_next": "FOLDER NEXT",
    # v1.2 : minuteurs (canaux A et B), mire
    "timer_toggle_a": "MINUT. A (départ/pause)",
    "timer_reset_a": "MINUT. A (remise à zéro)",
    "timer_toggle_b": "MINUT. B (départ/pause)",
    "timer_reset_b": "MINUT. B (remise à zéro)",
    "pattern_toggle": "MIRE (barres)",
    # v1.4 : accès direct (Stream Deck) aux dossiers du chutier et aux titres du dossier en cours
    "folder_key": "DOSSIER (accès direct)",
    "title_key": "TITRE (accès direct)",
    "none": "(aucune)",
}

# Modèles de Stream Deck : (nom, lignes, colonnes). La disposition est enregistrée par nombre de touches.
DECK_MODELS = (("Stream Deck MK.2 / Original (15 touches)", 3, 5), ("Stream Deck XL (32 touches)", 4, 8),
               ("Stream Deck + (8 touches, 4 molettes)", 2, 4), ("Stream Deck + XL (36 touches, 6 molettes)", 4, 9),
               ("Stream Deck Mini (6 touches)", 2, 3), ("Stream Deck Neo (8 touches)", 2, 4))
# ligne du haut : fonctions essentielles, autant que de colonnes
DECK_FUNCTIONS = ("play", "out", "pause", "previous", "next", "folder_previous", "folder_next", "pattern_toggle",
                  "timer_toggle_a")


def default_layout(rows: int, cols: int) -> dict[str, str]:
    """Disposition par défaut : fonctions essentielles en haut ; à partir de 3 lignes, une ligne de
    touches DOSSIER ; le reste en touches TITRE (titres du dossier en cours)."""
    roles = list(DECK_FUNCTIONS[:cols]) + ["none"] * (cols - min(cols, len(DECK_FUNCTIONS)))
    if rows >= 3:
        roles += ["folder_key"] * cols
    roles += ["title_key"] * (rows * cols - len(roles))
    return {str(i): a for i, a in enumerate(roles[:rows * cols]) if a != "none"}


@dataclass
class AppSettings:
    # Sorties
    shaped_fill: bool = True            # fill prémultiplié (shaped) ou non (unshaped)
    screen_fill: str = ""               # nom de l'écran recevant le FILL ("" = désactivé)
    screen_key: str = ""                # nom de l'écran recevant le KEY
    ndi_enabled: bool = False
    ndi_name: str = "TitroCast"
    ndi_mode: str = "both"              # alpha | keyfill | both
    decklink_enabled: bool = False
    decklink_mode: str = "keyer"        # keyer (keyer externe, 1 sortie) | two (FILL et KEY séparés)
    decklink_fill: str = ""             # nom de la sortie DeckLink (FILL, ou les deux en mode keyer)
    decklink_key: str = ""              # nom de la sortie DeckLink KEY (mode two)
    decklink_video_mode: str = "auto"   # code FourCC du mode vidéo (Hi50, Hp25...) ou auto
    # Sortie preview (PVW) : le titre en attente, pour un écran de contrôle ou une régie
    pvw_screen: str = ""                # écran recevant le PVW ("" = désactivé)
    pvw_ndi: bool = False               # flux NDI "<nom> PVW"
    pvw_decklink: str = ""              # sortie DeckLink dédiée au PVW (fill opaque) ou ""
    # Contrôle
    http_enabled: bool = True
    http_port: int = 8765
    http_lan: bool = True               # écoute sur le réseau (sinon 127.0.0.1)
    streamdeck_enabled: bool = True
    streamdeck_brightness: int = 60
    streamdeck_layouts: dict = field(default_factory=dict)   # nombre de touches -> disposition modifiée
    # Comportement
    navigate_takes: bool = True         # NEXT/PREVIOUS passent directement à l'antenne
    live_edit: bool = True              # les modifications du titre à l'antenne sont immédiates
    show_safe_areas: bool = True
    autosave_interval: int = 60         # sauvegarde de secours (s), 0 = désactivée
    last_project: str = ""

    def deck_layout(self, rows: int, cols: int) -> dict[str, str]:
        """Disposition des touches d'un modèle : celle modifiée dans les paramètres, sinon celle par défaut."""
        return self.streamdeck_layouts.get(str(rows * cols)) or default_layout(rows, cols)

    @staticmethod
    def config_dir() -> str:
        """Dossier de configuration (TITROCAST_CONFIG_DIR le remplace, pour les tests)."""
        base = os.environ.get("TITROCAST_CONFIG_DIR") or QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.AppConfigLocation) or os.path.expanduser("~/.titrocast")
        os.makedirs(base, exist_ok=True)
        return base

    @classmethod
    def config_path(cls) -> str:
        return os.path.join(cls.config_dir(), "settings.json")

    @classmethod
    def load(cls) -> AppSettings:
        path = cls.config_path()
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
            names = {f.name for f in fields(cls)}
            return cls(**{k: v for k, v in data.items() if k in names})
        except Exception:
            return cls()

    def save(self) -> None:
        with open(self.config_path(), "w", encoding="utf-8") as fh:
            json.dump(asdict(self), fh, ensure_ascii=False, indent=2)
