"""Pilotage direct d'un Elgato Stream Deck en USB (bibliothèque python-elgato-streamdeck).

- Le logiciel Elgato Stream Deck doit être FERMÉ (accès exclusif au périphérique).
- Windows : la DLL hidapi doit être présente (voir README).
- Les touches affichent leur fonction et l'état (PLAY rouge à l'antenne, PAUSE orange).
Alternative sans accès USB direct : Bitfocus Companion ou toute action HTTP -> API HTTP.
"""
from __future__ import annotations

import functools
import threading

from ..settings import ACTIONS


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


class StreamDeckControl:
    def __init__(self, bridge, key_map: dict[str, str], brightness: int = 60):
        if streamdeck_error():
            raise RuntimeError(f"Bibliothèque Stream Deck indisponible ({streamdeck_error()}) : réinstaller SynthéGen")
        self.bridge = bridge
        self.key_map = {int(k): v for k, v in key_map.items() if v and v != "none"}
        self.brightness = brightness
        self.deck = None
        self.status: dict = {}
        self._lock = threading.Lock()
        self._timer_shown: dict[int, tuple] = {}

    def start(self) -> str:
        from StreamDeck.DeviceManager import DeviceManager
        decks = DeviceManager().enumerate()
        for deck in decks:
            if not deck.is_visual():
                continue
            deck.open()
            deck.reset()
            deck.set_brightness(self.brightness)
            deck.set_key_callback(self._on_key)
            self.deck = deck
            self.refresh()
            return f"{deck.deck_type()} ({deck.key_count()} touches)"
        raise RuntimeError("Aucun Stream Deck détecté : le brancher, fermer le logiciel Elgato Stream Deck, puis "
                           "Sorties > Relancer le contrôle")

    def _on_key(self, deck, key: int, pressed: bool):
        if pressed and key in self.key_map:
            self.bridge.command.emit(self.key_map[key], {})

    def _key_image(self, label: str, color, sub: str = ""):
        from PIL import ImageDraw, ImageFont
        from StreamDeck.ImageHelpers import PILHelper
        img = PILHelper.create_key_image(self.deck, background=color)
        draw = ImageDraw.Draw(img)
        w, h = img.size

        def fit(texts, sizes):
            """Plus grande police de sizes où chaque texte tient dans la touche (police par défaut sans Arial)."""
            try:
                for size in sizes:
                    font = ImageFont.truetype("arial.ttf", size)
                    if all(draw.textlength(x, font=font) <= w - 4 for x in texts):
                        break
                return font
            except OSError:
                return ImageFont.load_default()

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

    def refresh(self, status: dict | None = None):
        if status is not None:
            self.status = status
        if self.deck is None:
            return
        st = self.status
        with self._lock:
            for key in range(self.deck.key_count()):
                action = self.key_map.get(key)
                if not action:
                    self.deck.set_key_image(key, None)
                    continue
                color = COLORS.get(action, (40, 40, 40))
                sub = ""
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
                    self._timer_shown.pop(key, None)
                    self._draw_timer(key, action, st.get("timers") or {})
                    continue
                self.deck.set_key_image(key, self._key_image(key_label(action), color, sub))

    def _draw_timer(self, key: int, action: str, timers: dict):
        ch = timers.get(action[-1].upper()) or {}
        disp, state, running = ch.get("display", ""), ch.get("state", "normal"), ch.get("running")
        shown = (disp, state, running)
        if self._timer_shown.get(key) == shown:
            return
        self._timer_shown[key] = shown
        color = STATE_COLORS.get(state, (20, 120, 70)) if running else (40, 40, 40)
        if action.startswith("timer_reset"):
            color = (20, 60, 50)
        sub = disp + ("" if running else " II")
        self.deck.set_key_image(key, self._key_image(key_label(action), color, sub))

    def refresh_timers(self, timers: dict):
        """Mise à jour légère, chaque seconde : seules les touches de minuteur sont redessinées."""
        if self.deck is None:
            return
        with self._lock:
            for key, action in self.key_map.items():
                if action.startswith("timer_") and key < self.deck.key_count():
                    self._draw_timer(key, action, timers)

    def close(self):
        if self.deck:
            try:
                with self._lock:
                    self.deck.reset()
                    self.deck.close()
            except Exception:
                pass
            self.deck = None
