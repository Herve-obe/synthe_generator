"""Minuteurs partagés (v1.2) : canaux A à D pilotés par l'opérateur.

Chaque élément "timer" d'un titre lit l'état d'un canal. Plusieurs éléments
(dans plusieurs titres) peuvent afficher le même canal : un compte à rebours
d'intervention reste ainsi cohérent quand on change d'habillage.

Le temps de référence est time.monotonic() : insensible aux changements
d'heure système. Une horloge ("clock") lit l'heure locale.
"""
from __future__ import annotations

import datetime
import threading
import time
from typing import Dict, Optional, Tuple

from .model import TIMER_CHANNELS, Element


class TimerChannel:
    def __init__(self, name: str):
        self.name = name
        self.running = False
        self._acc = 0.0          # secondes écoulées avant le dernier départ
        self._start = 0.0        # instant monotonic du dernier départ
        self.duration: Optional[float] = None   # durée imposée (API), sinon celle de l'élément

    def elapsed(self, now: Optional[float] = None) -> float:
        if self.running:
            return self._acc + ((now if now is not None else time.monotonic()) - self._start)
        return self._acc

    def start(self) -> None:
        if not self.running:
            self._start = time.monotonic()
            self.running = True

    def pause(self) -> None:
        if self.running:
            self._acc = self.elapsed()
            self.running = False

    def toggle(self) -> None:
        self.pause() if self.running else self.start()

    def reset(self) -> None:
        self._acc = 0.0
        self._start = time.monotonic()

    def restart(self) -> None:
        self.reset()
        self.running = True

    def add(self, seconds: float) -> None:
        """Ajoute du temps au compte à rebours (retire du temps écoulé)."""
        self._acc -= seconds

    def state(self) -> dict:
        return {"running": self.running, "elapsed": round(self.elapsed(), 2),
                "duration": self.duration}


class TimerBank:
    def __init__(self):
        self.channels: Dict[str, TimerChannel] = {c: TimerChannel(c) for c in TIMER_CHANNELS}
        self.lock = threading.Lock()

    def get(self, name: str) -> TimerChannel:
        name = (name or "A").strip().upper()[:1]
        return self.channels.get(name) or self.channels["A"]

    def command(self, action: str, channel: str = "A", value: Optional[float] = None) -> str:
        """Commande opérateur. Retourne un libellé pour le journal."""
        ch = self.get(channel)
        with self.lock:
            if action == "start":
                ch.start()
            elif action == "pause":
                ch.pause()
            elif action == "toggle":
                ch.toggle()
            elif action == "reset":
                ch.reset()
            elif action == "restart":
                ch.restart()
            elif action == "add" and value is not None:
                ch.add(float(value))
            elif action == "duration":
                ch.duration = float(value) if value else None
                ch.reset()
            else:
                raise ValueError(f"commande de minuteur inconnue : {action}")
        return f"Minuteur {ch.name} : {action}" + (f" {value}" if value is not None else "")

    def status(self) -> dict:
        return {c: ch.state() for c, ch in self.channels.items()}


BANK = TimerBank()


def format_seconds(seconds: float, fmt: str = "auto") -> str:
    """Formate une durée positive. Les secondes sont arrondies à l'entier supérieur
    en compte à rebours (affiche 00:01 jusqu'au zéro réel), inférieur sinon."""
    s = int(seconds)
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    if fmt == "ss":
        return str(s)
    if fmt == "hh:mm:ss" or (fmt == "auto" and h > 0):
        return f"{h:02d}:{m:02d}:{sec:02d}"
    return f"{h * 60 + m:02d}:{sec:02d}"


def timer_display(el: Element, bank: TimerBank = BANK,
                  now: Optional[float] = None) -> Tuple[str, str]:
    """Texte à afficher et état ("normal" | "warn" | "end") d'un élément minuteur."""
    if el.timer_mode == "clock":
        t = datetime.datetime.now()
        if el.timer_format == "mm:ss":
            return t.strftime("%H:%M"), "normal"
        return t.strftime("%H:%M:%S"), "normal"
    ch = bank.get(el.timer_channel)
    elapsed = max(-1e9, ch.elapsed(now))
    if el.timer_mode == "countup":
        return format_seconds(max(0.0, elapsed), el.timer_format), "normal"
    duration = ch.duration if ch.duration is not None else el.timer_duration
    remaining = duration - elapsed
    if remaining > 0:
        # arrondi supérieur : 4,2 s restantes s'affichent 00:05 ; le zéro tombe pile à l'échéance
        shown = format_seconds(int(remaining) + (1 if remaining % 1 > 1e-6 else 0), el.timer_format)
        state = "warn" if el.timer_warn > 0 and remaining <= el.timer_warn else "normal"
        return shown, state
    if el.timer_overrun and remaining < -1e-6:
        return "-" + format_seconds(-remaining, el.timer_format), "end"
    return format_seconds(0, el.timer_format), "end"
