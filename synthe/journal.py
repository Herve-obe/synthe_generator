"""Journal d'exploitation (v1.2).

- journal_AAAA-MM-JJ.txt : une ligne horodatée par événement d'antenne (PLAY, OUT,
  NEXT, texte en direct, minuteurs, mires, erreurs de sortie). Lisible par l'équipe
  après l'événement, utile pour un rapport d'incident ou une facturation à l'acte.
- synthegen.log : journal technique (exceptions, avertissements) via logging,
  avec rotation (3 fichiers de 1 Mo).
"""
from __future__ import annotations

import contextlib
import datetime
import faulthandler
import logging
import logging.handlers
import os
import sys
import threading

_lock = threading.Lock()
_dir: str | None = None
_fault_file = None
log = logging.getLogger("synthegen")


def logs_dir() -> str:
    global _dir
    if _dir is None:
        from .settings import AppSettings
        _dir = os.path.join(AppSettings.config_dir(), "logs")
    os.makedirs(_dir, exist_ok=True)
    return _dir


def set_logs_dir(path: str | None) -> None:
    """Change le dossier des journaux (tests)."""
    global _dir
    _dir = path


def journal_path(day: datetime.date | None = None) -> str:
    day = day or datetime.date.today()
    return os.path.join(logs_dir(), f"journal_{day:%Y-%m-%d}.txt")


def event(category: str, message: str) -> None:
    """Ajoute une ligne au journal du jour. Ne lève jamais d'exception."""
    now = datetime.datetime.now()
    line = f"{now:%H:%M:%S}.{now.microsecond // 1000:03d}\t{category:<8}\t{message}\n"
    try:
        with _lock, open(journal_path(now.date()), "a", encoding="utf-8") as fh:
            fh.write(line)
    except OSError:
        pass


def setup_logging() -> str:
    """Journal technique + capture des exceptions non gérées et des plantages natifs."""
    global _fault_file
    path = os.path.join(logs_dir(), "synthegen.log")
    if not any(isinstance(h, logging.handlers.RotatingFileHandler) for h in log.handlers):
        h = logging.handlers.RotatingFileHandler(path, maxBytes=1_000_000, backupCount=3,
                                                 encoding="utf-8")
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s : %(message)s"))
        log.addHandler(h)
        log.setLevel(logging.INFO)

    previous = sys.excepthook

    def hook(exc_type, exc, tb):
        log.error("Exception non gérée", exc_info=(exc_type, exc, tb))
        event("ERREUR", f"{exc_type.__name__} : {exc}")
        previous(exc_type, exc, tb)

    sys.excepthook = hook
    # plantage natif (pilote, DLL) : pile Python écrite dans crash.log. Le fichier reste
    # ouvert pendant toute la session : faulthandler y écrit au moment du plantage.
    with contextlib.suppress(OSError, RuntimeError, ValueError):
        _fault_file = open(os.path.join(logs_dir(), "crash.log"), "a", encoding="utf-8")  # noqa: SIM115
        faulthandler.enable(_fault_file)
    return path
