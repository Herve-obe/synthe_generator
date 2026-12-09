"""Import de données CSV / Excel (v1.2) : un titre par ligne à partir d'un gabarit.

Exemple : une feuille "Intervenants" (colonnes NOM, FONCTION, PHOTO) + le gabarit
"Bandeau" (éléments texte NOM et FONCTION, image PHOTO) -> un dossier de bandeaux
prêts à l'antenne. Le dossier garde la source : "Resynchroniser" relit le fichier
quand la régie le modifie (ordre de passage, fautes corrigées).

Formats : .xlsx / .xlsm (openpyxl, valeurs calculées), .csv / .txt / .tsv
(séparateur ; , tabulation ou | détecté, encodage UTF-8 avec ou sans BOM, sinon
Windows-1252, cas des exports Excel français).
"""
from __future__ import annotations

import csv
import datetime
import io
import os
import unicodedata

from .model import Folder, Title

FILLABLE = ("text", "qrcode", "image")
AUTO_NAME = ""   # colonne de nom vide = numérotation automatique


def _norm(s: str) -> str:
    """Comparaison tolérante : casse, accents, espaces et tirets ignorés."""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return "".join(ch for ch in s.lower() if ch.isalnum())


def _cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "VRAI" if v else "FAUX"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    if isinstance(v, datetime.datetime):
        return v.strftime("%d/%m/%Y %H:%M") if (v.hour or v.minute) else v.strftime("%d/%m/%Y")
    if isinstance(v, datetime.date):
        return v.strftime("%d/%m/%Y")
    if isinstance(v, datetime.time):
        return v.strftime("%H:%M")
    return str(v).strip()


def list_sheets(path: str) -> list[str]:
    if os.path.splitext(path)[1].lower() in (".xlsx", ".xlsm"):
        import openpyxl
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            return list(wb.sheetnames)
        finally:
            wb.close()
    return []


def _decode(raw: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def _sniff_delimiter(text: str) -> str:
    sample = "\n".join(text.splitlines()[:20])
    try:
        return csv.Sniffer().sniff(sample, delimiters=";,\t|").delimiter
    except csv.Error:
        first = text.splitlines()[0] if text else ""
        counts = {d: first.count(d) for d in ";,\t|"}
        return max(counts, key=counts.get) if any(counts.values()) else ";"


def read_table(path: str, sheet: str | None = None) -> tuple[list[str], list[list[str]]]:
    """Retourne (en-têtes, lignes). La première ligne non vide donne les en-têtes."""
    ext = os.path.splitext(path)[1].lower()
    if ext in (".xlsx", ".xlsm"):
        import openpyxl
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            ws = wb[sheet] if sheet and sheet in wb.sheetnames else wb.worksheets[0]
            raw = [[_cell(v) for v in row] for row in ws.iter_rows(values_only=True)]
        finally:
            wb.close()
    elif ext == ".xls":
        raise ValueError("format .xls (Excel 97-2003) non pris en charge : "
                         "enregistrer le fichier en .xlsx ou en CSV")
    else:
        with open(path, "rb") as fh:
            text = _decode(fh.read())
        delim = "\t" if ext == ".tsv" else _sniff_delimiter(text)
        raw = [[c.strip() for c in row] for row in csv.reader(io.StringIO(text), delimiter=delim)]
    raw = [r for r in raw if any(c for c in r)]
    if not raw:
        return [], []
    width = max(len(r) for r in raw)
    raw = [r + [""] * (width - len(r)) for r in raw]
    headers, seen = [], {}
    for i, h in enumerate(raw[0]):
        h = h or f"Colonne {i + 1}"
        if h in seen:
            seen[h] += 1
            h = f"{h} ({seen[h]})"
        else:
            seen[h] = 1
        headers.append(h)
    # on retire les colonnes vides à droite
    while headers and headers[-1].startswith("Colonne ") and not any(r[len(headers) - 1] for r in raw):
        headers.pop()
    rows = [r[:len(headers)] for r in raw[1:]]
    return headers, rows


def fillable_elements(template: Title):
    return [e for e in template.elements if e.type in FILLABLE]


def auto_mapping(template: Title, headers: list[str]) -> dict[str, str]:
    """{id d'élément du gabarit: en-tête} quand le nom de l'élément = l'en-tête."""
    by_norm = {_norm(h): h for h in headers}
    out = {}
    for el in fillable_elements(template):
        h = by_norm.get(_norm(el.name))
        if h:
            out[el.id] = h
    return out


def guess_name_column(headers: list[str], mapping: dict[str, str]) -> str:
    for h in headers:
        if _norm(h) in ("titre", "title", "nomdutitre", "nom"):
            return h
    return next(iter(mapping.values()), AUTO_NAME)


def build_titles(template: Title, headers: list[str], rows: list[list[str]],
                 mapping: dict[str, str], name_column: str = AUTO_NAME,
                 media_dir: str = "") -> list[Title]:
    """Un titre par ligne non vide (sur les colonnes utilisées)."""
    col = {h: i for i, h in enumerate(headers)}
    used = [col[h] for h in mapping.values() if h in col]
    titles = []
    for row in rows:
        if used and not any(row[i] for i in used):
            continue
        t = template.clone()
        for src, dst in zip(template.elements, t.elements, strict=True):
            h = mapping.get(src.id)
            if not h or h not in col:
                continue
            value = row[col[h]]
            if dst.type == "image":
                if value:
                    path = value if os.path.isabs(value) else os.path.join(media_dir, value)
                    dst.path = os.path.normpath(path)
                    dst.visible = True
                else:
                    dst.visible = False      # pas de photo : on masque le cadre
            else:
                dst.text = value
        n = len(titles) + 1
        label = row[col[name_column]] if name_column in col else ""
        t.name = label or f"{template.name} {n}"
        titles.append(t)
    return titles


def make_folder(path: str, sheet: str | None, template: Title, mapping: dict[str, str],
                name_column: str, folder_name: str, remember: bool = True) -> Folder:
    headers, rows = read_table(path, sheet)
    titles = build_titles(template, headers, rows, mapping, name_column, os.path.dirname(path))
    f = Folder(name=folder_name, titles=titles)
    if remember:
        f.source = {"path": path, "sheet": sheet or "", "template": template.to_dict(),
                    "mapping": dict(mapping), "name_column": name_column}
    return f


def resync(folder: Folder) -> tuple[int, int]:
    """Relit la source du dossier et régénère ses titres. Retourne (avant, après).
    Les identifiants des titres sont conservés par position (le titre en attente
    reste à sa place)."""
    src = folder.source
    if not src or not src.get("path"):
        raise ValueError("ce dossier n'a pas de source de données : importer le tableau avec le menu du dossier, "
                         "Importer un tableau (CSV / Excel), case « Mémoriser la source » cochée")
    if not os.path.exists(src["path"]):
        raise FileNotFoundError(f"fichier introuvable : {src['path']} : le remettre à cet emplacement "
                                "ou réimporter le tableau")
    template = Title.from_dict(src["template"])
    headers, rows = read_table(src["path"], src.get("sheet") or None)
    titles = build_titles(template, headers, rows, src.get("mapping", {}),
                          src.get("name_column", AUTO_NAME), os.path.dirname(src["path"]))
    before = len(folder.titles)
    for old, new in zip(folder.titles, titles, strict=False):   # tailles différentes possibles
        new.id = old.id
    folder.titles = titles
    return before, len(titles)
