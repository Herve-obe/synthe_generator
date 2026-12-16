"""Réglages machine (sorties, contrôle, comportement), stockés en JSON dans le profil utilisateur."""
from __future__ import annotations

import json
import os
import shutil
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths

from . import APP_NAME

LEGACY_NAME = "SyntheGen"   # nom du logiciel jusqu'à la 1.2.8 : ses réglages sont repris au premier lancement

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
    "none": "(aucune)",
}

DEFAULT_STREAMDECK_KEYS = {str(i): action for i, (action, _key) in enumerate(TRANSPORT)}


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
    streamdeck_keys: dict = field(default_factory=lambda: dict(DEFAULT_STREAMDECK_KEYS))
    # Comportement
    navigate_takes: bool = True         # NEXT/PREVIOUS passent directement à l'antenne
    live_edit: bool = True              # les modifications du titre à l'antenne sont immédiates
    show_safe_areas: bool = True
    autosave_interval: int = 60         # sauvegarde de secours (s), 0 = désactivée
    last_project: str = ""

    def __post_init__(self):
        # réglages antérieurs à 1.2.6 : PREVIOUS s'appelait RETURN (action "return")
        self.streamdeck_keys = {k: "previous" if a == "return" else a for k, a in self.streamdeck_keys.items()}

    @staticmethod
    def config_dir() -> str:
        """Dossier de configuration (TITROCAST_CONFIG_DIR le remplace, pour les tests)."""
        base = os.environ.get("TITROCAST_CONFIG_DIR") or QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.AppConfigLocation) or os.path.expanduser("~/.titrocast")
        os.makedirs(base, exist_ok=True)
        return base

    @staticmethod
    def migrate_legacy() -> bool:
        """Premier lancement sous le nom TitroCast : reprend le dossier de configuration de SyntheGen
        (réglages, touches Stream Deck, journaux, sauvegarde de secours) et la disposition des
        fenêtres. L'ancien dossier est laissé intact. Vrai si une reprise a eu lieu."""
        if os.environ.get("TITROCAST_CONFIG_DIR"):
            return False
        new = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppConfigLocation))
        old = Path(*(LEGACY_NAME if part == APP_NAME else part for part in new.parts))
        if old == new or not (old / "settings.json").is_file() or (new / "settings.json").exists():
            return False
        shutil.copytree(old, new, dirs_exist_ok=True)
        recovery = new / "autosave" / "recovery.synthe"
        if recovery.exists():
            recovery.replace(recovery.with_suffix(".titrocast"))
        legacy, current = QSettings(LEGACY_NAME, LEGACY_NAME), QSettings(APP_NAME, APP_NAME)
        for key in legacy.allKeys():
            current.setValue(key, legacy.value(key))
        return True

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
