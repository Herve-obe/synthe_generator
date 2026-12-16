"""v1.2 : minuteurs, QR code, mires, PVW, journal, sauvegarde de secours, import CSV/Excel,
API HTTP (champs, minuteurs, mires)."""
import json
import os
import time
import urllib.request
from pathlib import Path

import pytest

from titrocast import journal
from titrocast.autosave import AutoSaver, pid_alive
from titrocast.datasource import auto_mapping, build_titles, guess_name_column, make_folder, read_table, resync
from titrocast.frames import FrameSet
from titrocast.model import Element, Folder, Project, Title, Transition, make_lower_third
from titrocast.patterns import PATTERNS, render_pattern
from titrocast.playout import Playout
from titrocast.renderer import dynamic_signature, qr_matrix, render_title
from titrocast.settings import AppSettings
from titrocast.timers import TimerBank, format_seconds, timer_display


class Sink:
    def __init__(self):
        self.frames = []

    def push(self, fs):
        self.frames.append(fs)


# ------------------------------------------------------------------ minuteurs
def test_format_seconds():
    assert format_seconds(65) == "01:05"
    assert format_seconds(3725) == "01:02:05"
    assert format_seconds(65, "hh:mm:ss") == "00:01:05"
    assert format_seconds(3725, "mm:ss") == "62:05"
    assert format_seconds(42, "ss") == "42"


def test_countdown_states(monkeypatch):
    bank = TimerBank()
    el = Element(type="timer", timer_duration=120, timer_warn=30, timer_channel="B")
    ch = bank.get("B")
    assert timer_display(el, bank) == ("02:00", "normal")     # pas démarré : durée pleine
    ch._acc = 95.3                                              # 24,7 s restantes
    assert timer_display(el, bank) == ("00:25", "warn")         # arrondi supérieur
    ch._acc = 120.0
    assert timer_display(el, bank) == ("00:00", "end")
    ch._acc = 132.4
    assert timer_display(el, bank) == ("-00:12", "end")         # dépassement
    el.timer_overrun = False
    assert timer_display(el, bank) == ("00:00", "end")
    up = Element(type="timer", timer_mode="countup", timer_channel="B")
    assert timer_display(up, bank)[0] == "02:12"


def test_timer_bank_commands():
    bank = TimerBank()
    bank.command("start", "a")                 # canal insensible à la casse
    assert bank.get("A").running
    time.sleep(0.05)
    bank.command("pause", "A")
    e = bank.get("A").elapsed()
    assert 0.04 < e < 0.5 and not bank.get("A").running
    time.sleep(0.03)
    assert bank.get("A").elapsed() == e         # figé en pause
    bank.command("add", "A", 60)                # +1 min au compte à rebours
    assert bank.get("A").elapsed() == pytest.approx(e - 60)
    bank.command("duration", "A", 600)
    assert bank.get("A").duration == 600 and bank.get("A").elapsed() == 0
    with pytest.raises(ValueError):
        bank.command("explose", "A")


def test_timer_renders_and_colors(qapp):
    from titrocast.timers import BANK
    BANK.get("D").reset()
    BANK.get("D").running = False
    BANK.get("D").duration = None
    t = Title(elements=[Element(type="timer", timer_channel="D", timer_duration=10, x=0, y=0,
                                w=300, h=100, font_size=80, fill=[255, 255, 255, 255],
                                end_color=[255, 0, 0, 255], timer_overrun=False,
                                timer_warn=0)])
    assert t.is_dynamic()
    img = render_title(t, 320, 120)
    whites = [img.pixelColor(x, y) for x in range(0, 300, 3) for y in range(0, 100, 3)]
    assert any(c.alpha() == 255 and c.red() == 255 and c.blue() == 255 for c in whites)
    BANK.get("D")._acc = 11
    img = render_title(t, 320, 120)
    reds = [img.pixelColor(x, y) for x in range(0, 300, 3) for y in range(0, 100, 3)]
    assert any(c.alpha() == 255 and c.red() == 255 and c.blue() == 0 for c in reds)
    BANK.get("D").reset()


# ------------------------------------------------------------------ QR code
def test_qrcode_matrix_and_render(qapp):
    m = qr_matrix("https://example.com/programme")
    assert m is not None and len(m) == len(m[0]) and len(m) >= 21
    assert qr_matrix("") is None
    t = Title(elements=[Element(type="qrcode", text="https://example.com/programme", x=10, y=10,
                                w=250, h=250, fill=[0, 0, 0, 255])])
    img = render_title(t, 270, 270)
    n = len(m) + 4                              # 2 modules de marge de chaque côté
    mod = 250 / n
    # module du motif de repérage en haut à gauche : noir ; marge : blanche
    c = img.pixelColor(int(10 + 2.5 * mod), int(10 + 2.5 * mod))
    assert (c.red(), c.alpha()) == (0, 255)
    c = img.pixelColor(int(10 + 0.5 * mod), int(10 + 0.5 * mod))
    assert (c.red(), c.alpha()) == (255, 255)
    # relecture : le motif rendu correspond à la matrice (échantillonnage au centre des modules)
    for r in range(0, len(m), 3):
        for col in range(0, len(m), 3):
            px = img.pixelColor(int(10 + (col + 2.5) * mod), int(10 + (r + 2.5) * mod))
            assert (px.red() < 128) == m[r][col]


# ------------------------------------------------------------------ mires
def test_patterns(qapp):
    for name in PATTERNS:
        img = render_pattern(name, 320, 180)
        assert img.width() == 320
    bars = FrameSet(render_pattern("bars", 320, 180), 1)
    fill = bars.fill_bgra()
    assert tuple(fill[10, 10][:3]) == (255, 255, 255)           # blanc 100 %
    assert tuple(fill[10, 60][:3]) == (0, 191, 191)             # jaune 75 % (BGR)
    assert (bars.key_bgra()[..., 0] == 255).all()               # barres opaques
    ramp = FrameSet(render_pattern("key_ramp", 1100, 200), 2)
    key = ramp.key_bgra()
    steps = [int(key[50, 50 + 100 * i, 0]) for i in range(11)]
    assert steps == [round(255 * i / 10) for i in range(11)]    # 0, 26, 51 ... 255
    grid = FrameSet(render_pattern("grid", 320, 180), 3)
    assert grid.key_bgra()[5, 5, 0] == 0                        # fond transparent


def make_project():
    p = Project(width=320, height=180, fps=25)
    t1 = Title(name="T1", elements=[Element(type="text", name="NOM", text="Un", w=200, h=50),
                                    Element(type="qrcode", name="LIEN", text="x", x=200, w=60, h=60)])
    t2 = Title(name="T2", elements=[Element(type="timer", name="CHRONO", timer_channel="C",
                                            timer_autostart=True, timer_duration=60, w=200, h=60)])
    for t in (t1, t2):
        t.transition_in = Transition("cut", 0)
        t.transition_out = Transition("cut", 0)
    p.folders = [Folder(name="F", titles=[t1, t2])]
    return p


def test_playout_pattern_overrides_program(qapp):
    po = Playout(make_project(), AppSettings())
    sink = Sink()
    po.sinks.append(sink)
    po.play()
    po.tick_render()
    assert po.execute("pattern", name="bars")
    assert po.status["pattern"] == "bars"
    fs = po.tick_render()
    assert tuple(fs.fill_bgra()[5, 5][:3]) == (255, 255, 255) and fs.shaped_fill
    serial = fs.serial
    assert po.tick_render().serial == serial                    # mire fixe : pas de re-rendu
    po.execute("pattern_toggle")                                # arrêt
    assert po.pattern is None
    fs = po.tick_render()
    assert fs.key_bgra()[5, 5, 0] == 0 or fs.serial != serial
    po.set_pattern("inconnue")
    assert po.pattern is None


def test_playout_timer_autostart_and_commands(qapp):
    po = Playout(make_project(), AppSettings())
    ch = po.timers.get("C")
    ch.reset()
    ch.running = False
    po.cue(0, 1)
    po.play()                                     # départ automatique du canal C
    assert ch.running and ch.elapsed() < 0.5
    assert po.execute("timer_toggle_c")           # forme Stream Deck
    assert not ch.running
    assert po.execute("timer_start", ch="C")      # forme API
    assert ch.running
    assert po.timer_command("reset", "C")
    st = po.timer_status()["C"]
    assert st["display"] in ("01:00", "00:59") and st["running"]
    assert not po.timer_command("nimporte", "C")
    po.timer_command("pause", "C")
    assert "C" in po.live_status()["timers"]


def test_dynamic_signature_limits_renders(qapp):
    po = Playout(make_project(), AppSettings())
    ch = po.timers.get("C")
    po.cue(0, 1)
    po.play()
    po.timer_command("pause", "C")
    po.timer_command("reset", "C")
    po.tick_render()
    s1 = po.tick_render().serial
    s2 = po.tick_render().serial
    assert s1 == s2                               # minuteur arrêté : image réutilisée
    ch._acc += 5
    assert po.tick_render().serial != s2          # la seconde affichée change : nouveau rendu
    t = Title(elements=[Element(type="video", path="x.mov")])
    assert dynamic_signature(t) is None


def test_preview_output(qapp):
    po = Playout(make_project(), AppSettings())
    assert po.tick_preview() is None              # aucune sortie PVW : aucun rendu
    pvw = Sink()
    po.preview_sinks.append(pvw)
    fs = po.tick_preview()
    assert fs is pvw.frames[-1]
    over_black = fs.premultiplied_over_black()
    assert (over_black[..., 3] == 255).all()
    assert po.tick_preview().serial == fs.serial  # inchangé
    po.next()                                     # le titre en attente change
    assert po.tick_preview().serial != fs.serial


def test_live_fields_and_qrcode(qapp):
    po = Playout(make_project(), AppSettings())
    po.play()
    f = po.fields("program")
    assert f["title"] == "T1"
    assert [(x["name"], x["type"]) for x in f["fields"]] == [("NOM", "text"), ("LIEN", "qrcode")]
    assert po.set_live_text("LIEN", "https://example.org")
    assert po.program_title().find_by_name("LIEN").text == "https://example.org"
    assert po.fields("cue")["title"] == "T1"


# ------------------------------------------------------------------ journal
def test_journal(qapp, tmp_path):
    journal.set_logs_dir(str(tmp_path))
    try:
        po = Playout(make_project(), AppSettings())
        po.play()
        po.set_live_text("NOM", "Deux")
        po.set_live_text("NOM", "Trois")          # saisie rapide : une seule ligne
        po.flush_journal(force=True)
        po.out()
        po.set_pattern("grid")
        po.timer_command("start", "A")
        po.timer_command("pause", "A")
        text = Path(journal.journal_path()).read_text(encoding="utf-8")
        assert "PLAY" in text and "« T1 »" in text and "OUT" in text
        assert "'Trois'" in text and "'Deux'" not in text
        assert "Grille" in text and "Minuteur A : start" in text
        broken = _Broken()
        po.sinks.append(broken)
        po.tick_render()
        po.tick_render()            # la panne est relevée pour le superviseur (journal : test_v124)
        assert po.sink_errors == {broken: "panne simulée"}
    finally:
        journal.set_logs_dir(None)


class _Broken:
    def push(self, fs):
        raise RuntimeError("panne simulée")

    def __repr__(self):
        return "Sortie test"


# ------------------------------------------------------------------ secours
def test_autosave_and_recovery(tmp_path):
    saver = AutoSaver(str(tmp_path))
    assert saver.pending_recovery() is None
    saver.begin()
    p = make_project()
    p.path = str(tmp_path / "evt.titrocast")
    p.name = "Evt"
    saver.save(p)
    assert saver.pending_recovery() is None        # notre propre processus est vivant
    # simulation de plantage : verrou d'un processus disparu
    with open(saver.lock_path, "w") as fh:
        json.dump({"pid": 99999999, "started": "01/01/2026 10:00:00"}, fh)
    rec = AutoSaver(str(tmp_path)).pending_recovery()
    assert rec is not None and rec.name == "Evt" and rec.original_path == p.path
    restored = AutoSaver.load(rec)
    assert restored.path == p.path
    assert [t.name for t in restored.folders[0].titles] == ["T1", "T2"]
    saver.end()                                    # fermeture normale
    assert not os.path.exists(saver.lock_path) and not os.path.exists(saver.file)
    assert saver.pending_recovery() is None
    assert pid_alive(os.getpid()) and not pid_alive(99999999)


# ------------------------------------------------------------------ CSV / Excel
def test_read_csv_french_excel_export(tmp_path):
    path = tmp_path / "liste.csv"
    path.write_bytes("Nom;Fonction;Photo\r\nRené DUPONT;Maire;\r\n;;\r\nÉlise MARTIN;Adjointe;elise.png\r\n"
                     .encode("cp1252"))
    headers, rows = read_table(str(path))
    assert headers == ["Nom", "Fonction", "Photo"]
    assert rows == [["René DUPONT", "Maire", ""], ["Élise MARTIN", "Adjointe", "elise.png"]]
    path2 = tmp_path / "liste2.csv"
    path2.write_text("﻿NOM,FONCTION\nA,B\n", encoding="utf-8")
    assert read_table(str(path2)) == (["NOM", "FONCTION"], [["A", "B"]])


def test_read_xlsx(tmp_path):
    import datetime

    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Plateau"
    ws.append(["NOM", "FONCTION", "Passage"])
    ws.append(["Marie", "DG", datetime.datetime(2026, 12, 6, 14, 30)])
    ws.append([None, None, None])
    ws.append(["Paul", 42.0, None])
    wb.create_sheet("Autre").append(["X"])
    path = tmp_path / "d.xlsx"
    wb.save(path)
    from titrocast.datasource import list_sheets
    assert list_sheets(str(path)) == ["Plateau", "Autre"]
    headers, rows = read_table(str(path), "Plateau")
    assert headers == ["NOM", "FONCTION", "Passage"]
    assert rows == [["Marie", "DG", "06/12/2026 14:30"], ["Paul", "42", ""]]
    assert read_table(str(path), "Autre") == (["X"], [])
    with pytest.raises(ValueError, match="xls"):
        read_table(str(tmp_path / "vieux.xls"))


def test_build_titles_and_resync(tmp_path):
    tpl = make_lower_third("Bandeau")                 # éléments NOM et FONCTION
    tpl.elements.append(Element(type="image", name="Photo", path="", w=100, h=100))
    path = tmp_path / "intervenants.csv"
    path.write_text("nom;Fonction;PHOTO\nMarie;DG;m.png\nPaul;CTO;\n", encoding="utf-8")
    headers, rows = read_table(str(path))
    mapping = auto_mapping(tpl, headers)              # casse et accents ignorés
    assert sorted(mapping.values()) == ["Fonction", "PHOTO", "nom"]
    assert guess_name_column(headers, mapping) == "nom"
    titles = build_titles(tpl, headers, rows, mapping, "nom", str(tmp_path))
    assert [t.name for t in titles] == ["Marie", "Paul"]
    assert titles[0].find_by_name("NOM").text == "Marie"
    assert titles[1].find_by_name("FONCTION").text == "CTO"
    assert titles[0].find_by_name("Photo").path == str(tmp_path / "m.png")
    assert not titles[1].find_by_name("Photo").visible    # pas de photo : masquée
    assert titles[0].id != titles[1].id and titles[0].elements[0].id != tpl.elements[0].id
    folder = make_folder(str(path), None, tpl, mapping, "nom", "Intervenants")
    ids = [t.id for t in folder.titles]
    # sauvegarde / relecture du projet : la source est conservée
    p = Project(folders=[folder])
    p2 = Project.from_dict(json.loads(json.dumps(p.to_dict())))
    assert p2.folders[0].source["path"] == str(path)
    # la régie modifie le fichier : une ligne de plus, une faute corrigée
    path.write_text("nom;Fonction;PHOTO\nMarie;Directrice;m.png\nPaul;CTO;\nLéa;Modératrice;\n",
                    encoding="utf-8")
    assert resync(p2.folders[0]) == (2, 3)
    f = p2.folders[0]
    assert [t.name for t in f.titles] == ["Marie", "Paul", "Léa"]
    assert f.titles[0].find_by_name("FONCTION").text == "Directrice"
    assert [t.id for t in f.titles[:2]] == ids            # positions conservées
    with pytest.raises(ValueError):
        resync(Folder(name="vide"))


# ------------------------------------------------------------------ API HTTP
def test_http_fields_timer_pattern(qapp):
    from tests.test_control import free_port
    from titrocast.control.http_api import CommandBridge, HttpControl
    po = Playout(make_project(), AppSettings())
    po.play()
    bridge = CommandBridge()
    received = []
    bridge.command.connect(lambda a, p: received.append((a, p)))
    port = free_port()
    http = HttpControl(bridge, po.live_status, "127.0.0.1", port, fields_provider=po.fields)
    http.start()
    try:
        base = f"http://127.0.0.1:{port}"
        f = json.loads(urllib.request.urlopen(f"{base}/api/fields?target=program", timeout=3).read())
        assert f["title"] == "T1" and f["fields"][0]["name"] == "NOM"
        st = json.loads(urllib.request.urlopen(f"{base}/api/status", timeout=3).read())
        assert set(st["timers"]) == {"A", "B", "C", "D"} and "display" in st["timers"]["A"]
        req = urllib.request.Request(f"{base}/api/timer", method="POST",
                                     data=json.dumps({"ch": "B", "action": "add", "value": 60}).encode(),
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=3)
        urllib.request.urlopen(f"{base}/api/pattern?name=key_ramp", timeout=3)
        html = urllib.request.urlopen(base + "/", timeout=3).read().decode()
        assert "Minuteurs" in html and "/api/fields" in html and "Rampe KEY" in html
        deadline = time.time() + 2
        while len(received) < 2 and time.time() < deadline:
            qapp.processEvents()
            time.sleep(0.01)
        assert received[0] == ("timer", {"ch": "B", "action": "add", "value": "60"})
        assert received[1] == ("pattern", {"name": "key_ramp"})
    finally:
        http.close()


def test_remote_page_javascript_compiles(tmp_path):
    """La page de télécommande est du HTML dans une chaîne Python : un échappement raté
    casse tout le script sans erreur côté serveur. On le fait compiler par Node."""
    import shutil
    import subprocess

    from titrocast.control.http_api import REMOTE_HTML
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js absent")
    js = REMOTE_HTML[REMOTE_HTML.index("<script>") + 8:REMOTE_HTML.index("</script>")]
    src = tmp_path / "remote.js"
    src.write_text(js, encoding="utf-8")
    r = subprocess.run([node, "--check", str(src)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
