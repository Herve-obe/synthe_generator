"""v1.3.0 : nom du logiciel, TitroCast."""
from titrocast import APP_NAME
from titrocast.settings import AppSettings
from titrocast.ui.main_window import FILE_FILTER


def test_name():
    assert APP_NAME == "TitroCast"
    assert AppSettings().ndi_name == "TitroCast"
    assert FILE_FILTER.startswith("Projet TitroCast (*.titrocast)")
