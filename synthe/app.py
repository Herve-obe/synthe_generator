"""Point d'entrée de l'application."""
from __future__ import annotations

import argparse
import sys

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from . import APP_NAME
from .model import Project
from .settings import AppSettings


def dark_palette() -> QPalette:
    pal = QPalette()
    base, alt, text = QColor(37, 40, 46), QColor(30, 32, 37), QColor(225, 225, 225)
    pal.setColor(QPalette.ColorRole.Window, base)
    pal.setColor(QPalette.ColorRole.WindowText, text)
    pal.setColor(QPalette.ColorRole.Base, alt)
    pal.setColor(QPalette.ColorRole.AlternateBase, base)
    pal.setColor(QPalette.ColorRole.ToolTipBase, QColor(50, 50, 55))
    pal.setColor(QPalette.ColorRole.ToolTipText, text)
    pal.setColor(QPalette.ColorRole.Text, text)
    pal.setColor(QPalette.ColorRole.Button, QColor(50, 54, 62))
    pal.setColor(QPalette.ColorRole.ButtonText, text)
    pal.setColor(QPalette.ColorRole.Highlight, QColor(0, 120, 215))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor(255, 255, 255))
    pal.setColor(QPalette.ColorRole.PlaceholderText, QColor(130, 130, 130))
    for role in (QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText, QPalette.ColorRole.WindowText):
        pal.setColor(QPalette.ColorGroup.Disabled, role, QColor(120, 120, 120))
    return pal


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="synthegen", description="Générateur de caractères KEY/FILL")
    parser.add_argument("project", nargs="?", help="fichier projet .synthe à ouvrir")
    args = parser.parse_args(argv)

    app = QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(APP_NAME)
    app.setStyle("Fusion")
    app.setPalette(dark_palette())

    from .ui.main_window import MainWindow  # import après QApplication
    settings = AppSettings.load()
    project = None
    if args.project:
        try:
            project = Project.load(args.project)
        except Exception as exc:
            print(f"Impossible d'ouvrir {args.project} : {exc}", file=sys.stderr)
    win = MainWindow(settings, project)
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
