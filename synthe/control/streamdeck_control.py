"""Pilotage direct d'un Elgato Stream Deck en USB (bibliothèque python-elgato-streamdeck).

- Le logiciel Elgato Stream Deck doit être FERMÉ (accès exclusif au périphérique).
- Windows : la DLL hidapi doit être présente (voir README).
- Les touches affichent leur fonction et l'état (PLAY rouge à l'antenne, PAUSE orange).
Alternative sans accès USB direct : Bitfocus Companion ou toute action HTTP -> API HTTP.
"""
from __future__ import annotations

import threading
from typing import Dict, Optional

from ..settings import ACTIONS

try:
    from StreamDeck.DeviceManager import DeviceManager
    from StreamDeck.ImageHelpers import PILHelper
    from PIL import Image, ImageDraw, ImageFont
    STREAMDECK_LIB = True
    STREAMDECK_ERROR = ""
except Exception as exc:
    STREAMDECK_LIB = False
    STREAMDECK_ERROR = str(exc)

COLORS = {
    "play": (40, 40, 40), "pause": (40, 40, 40), "next": (25, 60, 110),
    "return": (25, 60, 110), "folder_next": (60, 40, 100), "folder_previous": (60, 40, 100),
    "out": (60, 60, 60),
    "timer_toggle_a": (20, 80, 60), "timer_reset_a": (20, 60, 50),
    "timer_toggle_b": (20, 80, 60), "timer_reset_b": (20, 60, 50),
    "pattern_toggle": (60, 60, 60),
}
# libellés courts pour les touches (les libellés longs sont pour les menus)
KEY_LABELS = {
    "timer_toggle_a": "MINUT. A", "timer_reset_a": "RAZ A",
    "timer_toggle_b": "MINUT. B", "timer_reset_b": "RAZ B",
    "pattern_toggle": "MIRE",
}
STATE_COLORS = {"normal": (20, 120, 70), "warn": (200, 120, 0), "end": (190, 20, 20)}


class StreamDeckControl:
    def __init__(self, bridge, key_map: Dict[str, str], brightness: int = 60):
        if not STREAMDECK_LIB:
            raise RuntimeError(f"Bibliothèque Stream Deck indisponible : {STREAMDECK_ERROR}")
        self.bridge = bridge
        self.key_map = {int(k): v for k, v in key_map.items() if v and v != "none"}
        self.brightness = brightness
        self.deck = None
        self.status: dict = {}
        self._lock = threading.Lock()
        self._timer_shown: Dict[int, tuple] = {}

    def start(self) -> str:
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
        raise RuntimeError("Aucun Stream Deck détecté (logiciel Elgato fermé ?)")

    def _on_key(self, deck, key: int, pressed: bool):
        if pressed and key in self.key_map:
            self.bridge.command.emit(self.key_map[key], {})

    def _key_image(self, label: str, color, sub: str = ""):
        img = PILHelper.create_key_image(self.deck, background=color)
        draw = ImageDraw.Draw(img)
        try:
            font = ImageFont.truetype("arial.ttf", 14)
            small = ImageFont.truetype("arial.ttf", 10)
        except OSError:
            font = small = ImageFont.load_default()
        w, h = img.size
        lines = label.split(" ")
        y = h / 2 - 9 * len(lines) - (6 if sub else 0)
        for line in lines:
            tw = draw.textlength(line, font=font)
            draw.text(((w - tw) / 2, y), line, font=font, fill="white")
            y += 18
        if sub:
            # réduit la police puis, en dernier recours, raccourcit le sous-titre
            for size in (10, 9, 8, 7):
                try:
                    small = ImageFont.truetype("arial.ttf", size)
                except OSError:
                    break
                if draw.textlength(sub, font=small) <= w - 4:
                    break
            while sub and draw.textlength(sub, font=small) > w - 4:
                sub = sub[:-2] + "." if len(sub) > 2 else ""
            tw = draw.textlength(sub, font=small)
            draw.text(((w - tw) / 2, h - 16), sub, font=small, fill=(220, 220, 220))
        return PILHelper.to_native_key_format(self.deck, img)

    def refresh(self, status: Optional[dict] = None):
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
                    color = (200, 130, 0)
                elif action in ("folder_next", "folder_previous"):
                    sub = st.get("folder") or ""
                elif action == "pattern_toggle" and st.get("pattern"):
                    color = (190, 20, 20)
                elif action.startswith("timer_"):
                    self._timer_shown.pop(key, None)
                    self._draw_timer(key, action, st.get("timers") or {})
                    continue
                self.deck.set_key_image(key, self._key_image(
                    KEY_LABELS.get(action, ACTIONS.get(action, action)), color, sub))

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
        self.deck.set_key_image(key, self._key_image(KEY_LABELS.get(action, action), color, sub))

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
