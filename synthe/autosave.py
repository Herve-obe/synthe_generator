"""Sauvegarde de secours et reprise après plantage (v1.2).

- Pendant la session, le projet est écrit toutes les N secondes (60 par défaut)
  dans <config>/autosave/recovery.synthe, seulement s'il a changé.
- Un fichier session.lock signale une session ouverte. À la fermeture normale,
  le verrou et la sauvegarde de secours sont supprimés.
- Au démarrage, un verrou orphelin (processus disparu) + une sauvegarde de secours
  = la session précédente s'est mal terminée : on propose de la restaurer.

Le fichier projet de l'utilisateur n'est jamais écrasé par la sauvegarde de secours.
"""
from __future__ import annotations

import datetime
import json
import os
import sys
from dataclasses import dataclass
from typing import Optional

from .model import Project
from .settings import AppSettings


def pid_alive(pid: int) -> bool:
    """Vrai si le processus existe encore (sans jamais lui envoyer de signal)."""
    if pid <= 0:
        return False
    if pid == os.getpid():
        return True
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenProcess.restype = wintypes.HANDLE
        handle = kernel32.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        try:
            code = wintypes.DWORD()
            ok = kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
            return bool(ok) and code.value == 259                # STILL_ACTIVE
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)          # POSIX : signal 0 = test d'existence, sans effet
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


@dataclass
class Recovery:
    path: str                 # fichier de secours
    original_path: str        # fichier projet d'origine ("" si jamais enregistré)
    name: str
    saved_at: str             # horodatage lisible
    crashed_at: str


class AutoSaver:
    def __init__(self, base_dir: Optional[str] = None):
        self.base = base_dir or AppSettings.config_dir()
        self.dir = os.path.join(self.base, "autosave")
        os.makedirs(self.dir, exist_ok=True)
        self.lock_path = os.path.join(self.base, "session.lock")
        self.file = os.path.join(self.dir, "recovery.synthe")
        self.meta = os.path.join(self.dir, "recovery.json")
        self.last_saved: Optional[datetime.datetime] = None

    # ------------------------------------------------------------ session
    def pending_recovery(self) -> Optional[Recovery]:
        """Sauvegarde laissée par une session qui ne s'est pas fermée normalement."""
        if not os.path.exists(self.lock_path):
            return None
        try:
            with open(self.lock_path, "r", encoding="utf-8") as fh:
                lock = json.load(fh)
        except (OSError, ValueError):
            lock = {}
        if pid_alive(int(lock.get("pid", 0) or 0)):
            return None          # une autre instance est ouverte : pas un plantage
        if not os.path.exists(self.file):
            return None
        try:
            with open(self.meta, "r", encoding="utf-8") as fh:
                meta = json.load(fh)
        except (OSError, ValueError):
            meta = {}
        return Recovery(self.file, meta.get("original_path", ""), meta.get("name", "?"),
                        meta.get("saved_at", "?"), lock.get("started", "?"))

    def begin(self) -> None:
        with open(self.lock_path, "w", encoding="utf-8") as fh:
            json.dump({"pid": os.getpid(),
                       "started": datetime.datetime.now().strftime("%d/%m/%Y %H:%M:%S")}, fh)

    def end(self) -> None:
        """Fermeture normale : plus rien à récupérer."""
        self.discard()
        try:
            os.remove(self.lock_path)
        except OSError:
            pass

    def discard(self) -> None:
        for p in (self.file, self.meta):
            try:
                os.remove(p)
            except OSError:
                pass

    # ------------------------------------------------------------ écriture
    def save(self, project: Project) -> str:
        original = project.path
        base = os.path.dirname(os.path.abspath(original)) if original else ""
        data = project.to_dict(base)
        tmp = self.file + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False)
        os.replace(tmp, self.file)
        self.last_saved = datetime.datetime.now()
        with open(self.meta, "w", encoding="utf-8") as fh:
            json.dump({"original_path": original, "name": project.name,
                       "saved_at": self.last_saved.strftime("%d/%m/%Y %H:%M:%S")}, fh,
                      ensure_ascii=False)
        return self.file

    @staticmethod
    def load(rec: Recovery) -> Project:
        with open(rec.path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        base = os.path.dirname(os.path.abspath(rec.original_path)) if rec.original_path else ""
        p = Project.from_dict(data, base)
        p.path = rec.original_path   # Ctrl+S réécrit le fichier d'origine
        return p
