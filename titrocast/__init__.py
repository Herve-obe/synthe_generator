"""TitroCast : générateur de caractères (synthés) avec sorties KEY/FILL et NDI."""
from pathlib import Path

__version__ = "1.3.5"
APP_NAME = "TitroCast"
RESOURCES = Path(__file__).parent / "resources"   # livrées avec l'exécutable (PyInstaller --add-data)
ICON = RESOURCES / "TitroCast.ico"                 # 16 à 256 px : fenêtres, exécutable, installeur, télécommande
LOGO = RESOURCES / "logo.png"                      # texte clair : sur fond sombre uniquement
