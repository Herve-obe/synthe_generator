"""v1.3.1 : autotest de performance fiable et détaillé (médiane, 90e centile, détail, défauts de page)."""
import os
import re
import subprocess
import sys

import numpy as np

from titrocast.app import _page_faults


def test_page_faults_count_fresh_memory():
    before = _page_faults()
    fresh = np.ones(32_000_000, np.uint8)               # 32 Mo de pages neuves, toutes écrites
    assert _page_faults() > before                     # pages de 4 Kio ou de 2 Mio selon le système
    assert fresh[-1] == 1


def test_selftest_performance_line(tmp_path):
    report = tmp_path / "rapport.txt"
    subprocess.run([sys.executable, "-m", "titrocast", "--selftest", str(report)], timeout=180, check=False,
                   env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})
    line = next(x for x in report.read_text(encoding="utf-8").splitlines() if "Performance" in x)
    assert line.startswith("OK    Performance : 1080p rendu ")
    for h, budget in ((1080, 8), (2160, 20)):
        m = re.search(rf"{h}p rendu [\d.]+ ms, sorties ([\d.]+) ms \(FILL [\d.]+, KEY [\d.]+, NDI alpha [\d.]+ ; "
                      rf"90 % des images sous ([\d.]+) ms ; \d+ défauts de page "
                      rf"par image\), (dans le|AU-DELÀ DU) budget de {budget} ms", line)
        assert m, line
        assert float(m[2]) >= float(m[1])               # le 90e centile n'est jamais sous la médiane
        assert (m[3] == "dans le") == (float(m[1]) <= budget)
