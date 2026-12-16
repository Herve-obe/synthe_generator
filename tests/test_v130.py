"""v1.3.0 : nouveau nom TitroCast ; reprise des réglages et des projets de SyntheGen (ancien nom)."""
import json

from PySide6.QtCore import QSettings, QStandardPaths

from titrocast import APP_NAME
from titrocast.model import Project
from titrocast.settings import LEGACY_NAME, AppSettings
from titrocast.ui.main_window import FILE_FILTER

KEY = "test_reprise_synthegen"   # clé propre au test, retirée à la fin (jamais la disposition réelle)


def test_name():
    assert APP_NAME == "TitroCast"
    assert AppSettings().ndi_name == "TitroCast"


def test_migrate_legacy(tmp_path, monkeypatch):
    new = tmp_path / "cfg" / APP_NAME / APP_NAME          # dossier de configuration du système, simulé
    old = tmp_path / "cfg" / LEGACY_NAME / LEGACY_NAME
    monkeypatch.delenv("TITROCAST_CONFIG_DIR")
    monkeypatch.setattr(QStandardPaths, "writableLocation", lambda _loc: str(new))
    assert AppSettings.migrate_legacy() is False          # rien à reprendre
    (old / "autosave").mkdir(parents=True)
    (old / "settings.json").write_text(json.dumps({"ndi_name": "SyntheGen", "streamdeck_keys": {"3": "return"}}))
    (old / "autosave" / "recovery.synthe").write_text("{}")
    legacy, current = QSettings(LEGACY_NAME, LEGACY_NAME), QSettings(APP_NAME, APP_NAME)
    legacy.setValue(KEY, "disposition")
    try:
        assert AppSettings.migrate_legacy() is True
        monkeypatch.setenv("TITROCAST_CONFIG_DIR", str(new))
        s = AppSettings.load()
        assert s.ndi_name == "SyntheGen"                   # nom NDI conservé : le mélangeur le reçoit toujours
        assert s.streamdeck_keys == {"3": "previous"}
        assert (new / "autosave" / "recovery.titrocast").exists()
        assert (old / "settings.json").exists()             # ancien dossier intact
        assert current.value(KEY) == "disposition"
        monkeypatch.delenv("TITROCAST_CONFIG_DIR")
        assert AppSettings.migrate_legacy() is False       # une seule fois
    finally:
        legacy.remove(KEY)
        current.remove(KEY)


def test_legacy_project_opens(tmp_path):
    p = Project(name="Évènement")
    data = p.to_dict()
    assert data["format"] == "titrocast"
    data["format"] = "synthegen"                           # projet enregistré par SyntheGen
    path = tmp_path / "ancien.synthe"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert Project.load(str(path)).name == "Évènement"
    assert "*.titrocast" in FILE_FILTER and "*.synthe" in FILE_FILTER
