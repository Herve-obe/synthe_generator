"""Pilotage direct d'un Elgato Stream Deck en USB (bibliothèque python-elgato-streamdeck).

- Le logiciel Elgato Stream Deck doit être FERMÉ (accès exclusif au périphérique).
- Windows : la DLL hidapi doit être présente (voir README).
- Les touches affichent leur fonction et l'état (PLAY rouge à l'antenne, PAUSE orange).
- Touches DOSSIER : dossiers du chutier ; touches TITRE : titres du dossier en cours, chacun
  passe à l'antenne d'un appui (rouge à l'antenne, vert en attente). Plus d'éléments que de
  touches : la dernière touche du groupe passe à la page suivante.
- Stream Deck + et + XL : molette 1 = dossiers, molette 2 = titre en attente ; appui sur la
  molette 1 = OUT, sur la molette 2 = PLAY.
- Détection automatique : un Stream Deck branché après le démarrage (au premier branchement,
  Windows installe le pilote pendant quelques secondes) ou rebranché est repris seul.
Alternative sans accès USB direct : Bitfocus Companion ou toute action HTTP -> API HTTP.
"""
from __future__ import annotations

import contextlib
import functools
import threading
import time
from collections.abc import Callable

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
PGM, NEXT, IDLE = (220, 30, 30), (30, 190, 80), (40, 40, 40)   # couleurs des badges du chutier
FOLDER, FOLDER_CURRENT, MORE = (60, 40, 100), (120, 80, 200), (25, 60, 110)
DIALS = {(0, 1): "folder_next", (0, -1): "folder_previous", (1, 1): "cue_next", (1, -1): "cue_previous",
         (0, 0): "out", (1, 0): "play"}   # (molette, sens ; 0 = appui) -> commande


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

    def __init__(self, bridge, layout_for: Callable[[int, int], dict[str, str]], brightness: int = 60):
        if streamdeck_error():
            raise RuntimeError(f"Bibliothèque Stream Deck indisponible ({streamdeck_error()}) : réinstaller TitroCast")
        self.bridge = bridge
        self.layout_for = layout_for          # (lignes, colonnes) -> disposition des touches du modèle
        self.brightness = brightness
        self.deck = None
        self.key_map: dict[int, str] = {}
        self._groups: dict[str, list[int]] = {}   # "folder_key" / "title_key" -> touches, dans l'ordre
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
        self.deck = deck
        deck.reset()
        deck.set_brightness(self.brightness)
        self._use(deck)
        self.state = f"{deck.deck_type()} ({deck.key_count()} touches)"
        journal.event("STREAM DECK", f"connecté : {self.state}")

    def _use(self, deck):
        """Adopte la disposition du modèle branché et reçoit ses touches et molettes."""
        rows, cols = deck.key_layout()
        self.deck, self._shown = deck, {}
        self.key_map = {int(k): a for k, a in self.layout_for(rows, cols).items() if int(k) < deck.key_count()}
        self._groups = {g: sorted(k for k, a in self.key_map.items() if a == g) for g in ("folder_key", "title_key")}
        deck.set_key_callback(self._on_key)
        if deck.dial_count():
            deck.set_dial_callback(self._on_dial)

    def _disconnect(self, cause: str):
        self.state, deck, self.deck = cause, self.deck, None
        if deck is not None:
            journal.event("STREAM DECK", cause)
            with contextlib.suppress(Exception):
                deck.reset()
            with contextlib.suppress(Exception):
                deck.close()

    def _on_key(self, deck, key: int, pressed: bool):
        command = self._resolve(key)[1] if pressed else None
        if command:
            self.bridge.command.emit(*command)

    def _on_dial(self, deck, dial: int, event, value):
        from StreamDeck.Devices.StreamDeck import DialEventType
        if not value:                                    # relâchement de la molette
            return
        sense = (1 if value > 0 else -1) if event == DialEventType.TURN else 0
        action = DIALS.get((dial, sense))
        if action:
            self.bridge.command.emit(action, {})

    def _key_image(self, label: str, color, sub: str = ""):
        from PIL import ImageDraw
        from StreamDeck.ImageHelpers import PILHelper
        img = PILHelper.create_key_image(self.deck, background=color)
        draw = ImageDraw.Draw(img)
        w, h = img.size
        scale = w / 72                              # tailles pensées pour les touches de 72 px (MK.2)

        def width(text, font):
            return draw.textlength(text, font=font)

        def wrap(text, font):
            """Mots répartis en lignes de la largeur de la touche (un mot trop long reste entier)."""
            lines = []
            for word in text.split():
                if lines and width(f"{lines[-1]} {word}", font) <= w - 4:
                    lines[-1] = f"{lines[-1]} {word}"
                else:
                    lines.append(word)
            return lines

        def shorten(text, font):
            while text and width(text, font) > w - 4:   # en dernier recours, raccourcir
                text = text[:-2] + "." if len(text) > 2 else ""
            return text

        max_lines = 3 if sub else 4
        for size in (14, 13, 12, 11, 10, 9):       # plus grande police où le libellé tient
            font = key_font(round(size * scale))
            lines = wrap(label, font)
            if len(lines) <= max_lines and all(width(x, font) <= w - 4 for x in lines):
                break
        else:
            lines = [shorten(x, font) for x in lines[:max_lines]]
        step = round(size * scale) * 1.25
        y = (h - step * len(lines)) / 2 - (6 * scale if sub else 0)
        for line in lines:
            draw.text(((w - width(line, font)) / 2, y), line, font=font, fill="white")
            y += step
        if sub:
            small = next((f for f in (key_font(round(x * scale)) for x in (10, 9, 8, 7)) if width(sub, f) <= w - 4),
                         key_font(round(7 * scale)))
            sub = shorten(sub, small)
            draw.text(((w - width(sub, small)) / 2, h - 16 * scale), sub, font=small, fill=(220, 220, 220))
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

    def _resolve(self, key: int) -> tuple[tuple | None, tuple | None]:
        """Ce qu'affiche la touche (libellé, couleur, sous-titre) et la commande qu'elle envoie."""
        action = self.key_map.get(key)
        st = self._status
        if action == "folder_key":
            return self._slot(key, st.get("folders") or [], st.get("folder_index", 0), self._folder)
        if action == "title_key":
            return self._slot(key, st.get("titles") or [], st.get("title_index", 0), self._title)
        return self._spec(action), ((action, {}) if action else None)

    def _slot(self, key: int, items: list, current: int, draw: Callable):
        """Touche d'accès direct : l'élément de la page en cours (celle de l'élément en attente) ;
        s'il y a plus d'éléments que de touches, la dernière touche passe à la page suivante."""
        keys = self._groups[self.key_map[key]]
        n, count = len(keys), len(items)
        per = n - 1 if count > n > 1 else n
        start = current // per * per
        rank = keys.index(key)
        if per < n and rank == n - 1:
            nxt = start + per if start + per < count else 0
            return draw(nxt, None, page=(start // per + 1, -(-count // per)))
        i = start + rank
        return draw(i, items[i]) if i < count else (None, None)

    def _folder(self, i: int, name: str | None, page=None):
        st = self._status
        current = st.get("folder_index", 0)
        keep = st.get("title_index", 0) if i == current else 0   # dossier déjà en cours : attente inchangée
        command = ("cue", {"folder": i, "title": keep})
        if page:
            return ("AUTRES DOSSIERS", MORE, f"page {page[0]}/{page[1]}"), command
        return (name, FOLDER_CURRENT if i == current else FOLDER, ""), command

    def _title(self, i: int, item: list | None, page=None):
        st = self._status
        if page:
            command = ("cue", {"folder": st.get("folder_index", 0), "title": i})
            return ("AUTRES TITRES", MORE, f"page {page[0]}/{page[1]}"), command
        title_id, name = item
        color = (PGM if st.get("on_air") and title_id == st.get("program_id")
                 else NEXT if title_id == st.get("cued_id") else IDLE)
        return (name, color, ""), ("take", {"id": title_id})

    def _redraw(self):
        """Redessine les seules touches dont l'affichage a changé."""
        for key in range(self.deck.key_count()):
            spec = self._resolve(key)[0]
            if key not in self._shown or self._shown[key] != spec:
                self.deck.set_key_image(key, None if spec is None else self._key_image(*spec))
                self._shown[key] = spec

    def close(self):
        self._running = False
        self._wake.set()
        if self._thread.is_alive():
            self._thread.join(2)
