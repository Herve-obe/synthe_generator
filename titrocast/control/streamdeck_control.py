"""Pilotage direct d'un Elgato Stream Deck en USB (bibliothèque python-elgato-streamdeck).

- Le logiciel Elgato Stream Deck doit être FERMÉ (accès exclusif au périphérique).
- Windows : la DLL hidapi doit être présente (voir README).
- Les touches affichent leur fonction et l'état (PLAY rouge à l'antenne, PAUSE orange).
- Détection automatique : un Stream Deck branché après le démarrage (au premier branchement,
  Windows installe le pilote pendant quelques secondes) ou rebranché est repris seul.
Alternative sans accès USB direct : Bitfocus Companion ou toute action HTTP -> API HTTP.
"""
from __future__ import annotations

import contextlib
import functools
import threading
import time

from .. import journal
from ..settings import ACTIONS

SCAN_PERIOD = 2.0   # s : recherche d'un Stream Deck, contrôle qu'il est toujours branché


@functools.cache
def streamdeck_error() -> str:
    """Charge la bibliothèque Stream Deck (et Pillow) au premier usage seulement.
    Renvoie "" si elle est utilisable, sinon la cause."""
    try:
        import PIL.ImageDraw  # noqa: F401
        import StreamDeck.DeviceManager  # noqa: F401
    except Exception as exc:
        return str(exc)
    return ""

COLORS = {
    "play": (40, 40, 40), "pause": (160, 116, 0), "next": (25, 60, 110),   # PAUSE ambre comme dans la visu
    "previous": (25, 60, 110), "folder_next": (60, 40, 100), "folder_previous": (60, 40, 100),
    "out": (60, 60, 60),
    "timer_toggle_a": (20, 80, 60), "timer_reset_a": (20, 60, 50),
    "timer_toggle_b": (20, 80, 60), "timer_reset_b": (20, 60, 50),
    "pattern_toggle": (60, 60, 60),
}
# libellés courts pour les touches (les libellés longs sont pour les menus)
KEY_LABELS = {
    "previous": "PREV.",
    "timer_toggle_a": "MINUT. A", "timer_reset_a": "RAZ A",
    "timer_toggle_b": "MINUT. B", "timer_reset_b": "RAZ B",
    "pattern_toggle": "MIRE",
}
STATE_COLORS = {"normal": (20, 120, 70), "warn": (200, 120, 0), "end": (190, 20, 20)}


def key_label(action: str) -> str:
    """Libellé d'une action sur une touche : abrégé quand le nom complet ne tient pas."""
    return KEY_LABELS.get(action, ACTIONS.get(action, action))


@functools.cache
def key_font(size: int):
    """Arial à cette taille, chargée une seule fois (la recherche sur disque est lente) ;
    police par défaut de Pillow si Arial est absente."""
    from PIL import ImageFont
    try:
        return ImageFont.truetype("arial.ttf", size)
    except OSError:
        return ImageFont.load_default()


class StreamDeckControl:
    """Le Stream Deck vit dans son propre fil : recherche, reconnexion et dessin des touches.
    L'interface dépose seulement l'état à afficher (update) : elle n'attend jamais l'USB."""

    def __init__(self, bridge, key_map: dict[str, str], brightness: int = 60):
        if streamdeck_error():
            raise RuntimeError(f"Bibliothèque Stream Deck indisponible ({streamdeck_error()}) : réinstaller TitroCast")
        self.bridge = bridge
        self.key_map = {int(k): v for k, v in key_map.items() if v and v != "none"}
        self.brightness = brightness
        self.deck = None
        self.state = "recherche en cours"
        self._status: dict = {}
        self._timers: dict = {}
        self._shown: dict[int, tuple | None] = {}   # touche -> (libellé, couleur, sous-titre) affiché
        self._wake = threading.Event()
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True, name="streamdeck")

    def start(self):
        """Lance le fil du Stream Deck : recherche immédiate, puis toutes les SCAN_PERIOD secondes."""
        self._thread.start()

    def update(self, status: dict | None = None, timers: dict | None = None):
        """Dépose l'état d'antenne et/ou des minuteurs ; le fil du Stream Deck redessine ce qui change."""
        if status is not None:
            self._status = status
        if timers is not None:
            self._timers = timers
        self._wake.set()

    def _run(self):
        from StreamDeck.DeviceManager import DeviceManager
        manager, next_scan = None, 0.0
        while self._running:
            try:
                if time.monotonic() >= next_scan:
                    next_scan = time.monotonic() + SCAN_PERIOD
                    if self.deck is None:
                        manager = manager or DeviceManager()
                        self._connect(manager.enumerate())
                    elif not self.deck.connected():
                        self._disconnect("débranché : le rebrancher (reprise automatique)")
                if self.deck is not None:
                    self._redraw()
            except Exception as exc:   # boîtier arraché, tenu par le logiciel Elgato, pilote absent
                self._disconnect(f"erreur ({exc}) : fermer le logiciel Elgato Stream Deck, vérifier le câble ; "
                                 "nouvel essai automatique")
            self._wake.wait(SCAN_PERIOD)
            self._wake.clear()
        self._disconnect("désactivé")

    def _connect(self, decks):
        deck = next((d for d in decks if d.is_visual()), None)
        if deck is None:
            self.state = ("aucun Stream Deck détecté : le brancher (détection automatique), "
                          "fermer le logiciel Elgato Stream Deck")
            return
        deck.open()
        self.deck, self._shown = deck, {}
        deck.reset()
        deck.set_brightness(self.brightness)
        deck.set_key_callback(self._on_key)
        self.state = f"{deck.deck_type()} ({deck.key_count()} touches)"
        journal.event("STREAM DECK", f"connecté : {self.state}")

    def _disconnect(self, cause: str):
        self.state, deck, self.deck = cause, self.deck, None
        if deck is not None:
            journal.event("STREAM DECK", cause)
            with contextlib.suppress(Exception):
                deck.reset()
            with contextlib.suppress(Exception):
                deck.close()

    def _on_key(self, deck, key: int, pressed: bool):
        if pressed and key in self.key_map:
            self.bridge.command.emit(self.key_map[key], {})

    def _key_image(self, label: str, color, sub: str = ""):
        from PIL import ImageDraw
        from StreamDeck.ImageHelpers import PILHelper
        img = PILHelper.create_key_image(self.deck, background=color)
        draw = ImageDraw.Draw(img)
        w, h = img.size

        def fit(texts, sizes):
            """Plus grande police de sizes où chaque texte tient dans la touche."""
            for size in sizes:
                font = key_font(size)
                if all(draw.textlength(x, font=font) <= w - 4 for x in texts):
                    break
            return font

        lines = label.split(" ")
        font = fit(lines, (14, 13, 12, 11, 10))   # filet de sécurité : les libellés courts tiennent en 14
        y = h / 2 - 9 * len(lines) - (6 if sub else 0)
        for line in lines:
            tw = draw.textlength(line, font=font)
            draw.text(((w - tw) / 2, y), line, font=font, fill="white")
            y += 18
        if sub:
            small = fit([sub], (10, 9, 8, 7))
            while sub and draw.textlength(sub, font=small) > w - 4:   # en dernier recours, raccourcir
                sub = sub[:-2] + "." if len(sub) > 2 else ""
            tw = draw.textlength(sub, font=small)
            draw.text(((w - tw) / 2, h - 16), sub, font=small, fill=(220, 220, 220))
        return PILHelper.to_native_key_format(self.deck, img)

    def _spec(self, action: str | None) -> tuple | None:
        """Ce qu'affiche la touche d'une action : (libellé, couleur, sous-titre), ou None (touche vide)."""
        if not action:
            return None
        st, color, sub = self._status, COLORS.get(action, (40, 40, 40)), ""
        if action == "play":
            if st.get("on_air"):
                color = (190, 20, 20)
            sub = st.get("cued") or ""
        elif action == "pause" and st.get("paused"):
            color, sub = (240, 150, 0), "EN PAUSE"
        elif action in ("folder_next", "folder_previous"):
            sub = st.get("folder") or ""
        elif action == "pattern_toggle" and st.get("pattern"):
            color = (190, 20, 20)
        elif action.startswith("timer_"):
            ch = self._timers.get(action[-1].upper()) or {}
            running = ch.get("running")
            color = STATE_COLORS.get(ch.get("state"), (20, 120, 70)) if running else (40, 40, 40)
            if action.startswith("timer_reset"):
                color = (20, 60, 50)
            sub = ch.get("display", "") + ("" if running else " II")
        return key_label(action), color, sub

    def _redraw(self):
        """Redessine les seules touches dont l'affichage a changé."""
        for key in range(self.deck.key_count()):
            spec = self._spec(self.key_map.get(key))
            if key not in self._shown or self._shown[key] != spec:
                self.deck.set_key_image(key, None if spec is None else self._key_image(*spec))
                self._shown[key] = spec

    def close(self):
        self._running = False
        self._wake.set()
        if self._thread.is_alive():
            self._thread.join(2)
