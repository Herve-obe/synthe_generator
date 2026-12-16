"""Génère les 3 documents PDF dans docs/ :
  python docs/build_docs.py
(les captures d'écran utilisées sont dans docs/img/)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import concurrence  # noqa: E402
import manuel  # noqa: E402
import protocole  # noqa: E402
import suggestions  # noqa: E402
from doclib import build  # noqa: E402

from titrocast import __version__  # noqa: E402

DOCS = [
    ("TitroCast_Mode_d_emploi.pdf", "Mode d'emploi", "Mode d'emploi", manuel.story),
    ("TitroCast_Protocole_de_test.pdf", "Protocole de test", "Protocole de test et points à vérifier", protocole.story),
    ("TitroCast_Suggestions_ameliorations.pdf", "Suggestions et améliorations", "Suggestions et améliorations",
     suggestions.story),
    ("TitroCast_Etude_concurrentielle.pdf", "Étude concurrentielle", "Étude concurrentielle", concurrence.story),
]

if __name__ == "__main__":
    for fname, title, subtitle, fn in DOCS:
        path = os.path.join(HERE, fname)
        n = build(path, title, subtitle, __version__, lambda fn=fn: fn(__version__))
        print(f"{fname} : {n} pages, {os.path.getsize(path) / 1e6:.2f} Mo")
