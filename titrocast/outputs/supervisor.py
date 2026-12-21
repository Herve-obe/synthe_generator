"""Superviseur des sorties : ouverture, surveillance et relance automatique.

Chaque sortie demandée par les réglages est un « emplacement » : sa fabrique, l'instance
vivante et son état. Une sortie en panne est retirée de l'antenne, puis rouverte à
intervalles croissants (2, 4, 8 puis 10 s) jusqu'à ce qu'elle revienne ; les autres
sorties et l'interface continuent sans interruption. Une nouvelle configuration garde telles
quelles les sorties dont le réglage n'a pas changé : modifier le NDI ne coupe pas les écrans.

Une sortie fournit : push(frameset), fault() -> "" si elle est saine, sinon la cause,
describe() -> son état en clair, close(). Une sortie peut finir de s'ouvrir dans son propre fil
(NDI) : elle n'est déclarée rétablie qu'à la première vérification saine, et un échec avant
cela compte comme un échec d'ouverture (une seule ligne de journal par cause).
"""
from __future__ import annotations

import contextlib
import time
from collections.abc import Callable
from dataclasses import dataclass

from .. import journal

RETRY_FIRST = 2.0     # s : délai avant le premier nouvel essai, doublé ensuite
RETRY_MAX = 10.0      # s : délai maximal entre deux essais


@dataclass(eq=False)
class Slot:
    label: str                      # « Écran FILL », « NDI », « SDI PVW »...
    make: Callable[[], object]      # ouvre la sortie, lève une exception si impossible
    preview: bool = False           # reçoit le titre en attente (PVW) et non le programme
    spec: tuple | None = None       # réglages de la sortie : inchangés, elle est gardée ouverte
    out: object | None = None
    confirmed: bool = False         # vue saine à une vérification depuis son ouverture
    fault: str = ""
    retry_at: float = 0.0
    delay: float = RETRY_FIRST


class OutputSupervisor:
    def __init__(self, playout, clock: Callable[[], float] = time.monotonic):
        self.playout = playout
        self.slots: list[Slot] = []
        self._clock = clock

    def configure(self, slots: list[Slot]) -> list[str]:
        """Applique une nouvelle liste de sorties : celles de même libellé et de mêmes réglages (spec)
        restent ouvertes, les autres sont fermées ou ouvertes. Renvoie les erreurs d'ouverture."""
        kept = {self._identity(s): s for s in self.slots if s.spec is not None}
        slots = [kept.pop(self._identity(s), s) for s in slots]
        for slot in self.slots:
            if slot not in slots and slot.out is not None:
                self._release(slot)
        old, self.slots = self.slots, slots
        return [f"{s.label} : {s.fault}" for s in slots if s not in old and not self._open(s)]

    def check(self):
        """À appeler régulièrement (chaque seconde) : relève les pannes, relance ce qui doit l'être."""
        now = self._clock()
        for slot in self.slots:
            if slot.out is not None:
                cause = slot.out.fault() or self.playout.sink_errors.pop(slot.out, "")
                if cause:
                    live = slot.confirmed
                    self._release(slot)
                    self._fail(slot, cause, live)
                elif not slot.confirmed:
                    self._confirm(slot)
            elif now >= slot.retry_at:
                self._open(slot)

    def retry_now(self):
        """Nouvel essai immédiat des sorties en défaut (par exemple à l'arrivée d'un écran)."""
        for slot in self.slots:
            slot.retry_at = 0.0

    def status(self) -> str:
        if not self.slots:
            return "aucune sortie active"
        parts = []
        for s in self.slots:
            if s.out is not None:
                parts.append(f"{s.label} : {s.out.describe()}")
            else:
                wait = max(0, round(s.retry_at - self._clock()))
                parts.append(f"{s.label} : EN DÉFAUT, {s.fault} (nouvel essai dans {wait} s)")
        return " | ".join(parts)

    def close(self):
        for slot in self.slots:
            if slot.out is not None:
                self._release(slot)
        self.slots = []

    # ---------------------------------------------------------------- interne
    @staticmethod
    def _identity(slot: Slot) -> tuple:
        return slot.label, slot.preview, slot.spec

    def _sinks(self, slot: Slot) -> list:
        return self.playout.preview_sinks if slot.preview else self.playout.sinks

    def _open(self, slot: Slot) -> bool:
        try:
            slot.out = slot.make()
        except Exception as exc:  # une sortie qui ne s'ouvre pas ne bloque pas les autres
            self._fail(slot, str(exc), live=False)
            return False
        slot.confirmed = False
        self._sinks(slot).append(slot.out)
        self.playout.mark_dirty()
        return True

    def _confirm(self, slot: Slot):
        if slot.fault:
            journal.event("SORTIE", f"{slot.label} rétablie")
        slot.confirmed, slot.fault, slot.delay = True, "", RETRY_FIRST

    def _release(self, slot: Slot):
        out, slot.out = slot.out, None
        sinks = self._sinks(slot)
        if out in sinks:
            sinks.remove(out)
        self.playout.sink_errors.pop(out, None)
        with contextlib.suppress(Exception):
            out.close()

    def _fail(self, slot: Slot, cause: str, live: bool):
        if live:
            journal.event("ERREUR", f"{slot.label} en panne : {cause} ; relance automatique")
        elif cause != slot.fault:   # une ligne de journal par cause, pas par essai
            journal.event("ERREUR", f"{slot.label} : {cause}")
        slot.fault = cause
        slot.retry_at = self._clock() + slot.delay
        slot.delay = min(slot.delay * 2, RETRY_MAX)
