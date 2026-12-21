"""v1.2.4 : superviseur des sorties (relance automatique), écran débranché, endurance."""
import tracemalloc
from pathlib import Path

import pytest

from titrocast import journal
from titrocast.model import Element, Folder, Project, Title, Transition
from titrocast.outputs.supervisor import RETRY_FIRST, RETRY_MAX, OutputSupervisor, Slot
from titrocast.playout import Playout
from titrocast.settings import AppSettings


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class FakeOutput:
    """Sortie de test : consomme les déclinaisons comme une vraie sortie KEY / FILL."""

    def __init__(self):
        self.error, self.closed, self.frames = "", False, 0

    def push(self, fs):
        fs.fill_bgra()
        fs.key_bgra()
        self.frames += 1

    def fault(self):
        return self.error

    def describe(self):
        return f"{self.frames} images"

    def close(self):
        self.closed = True


class Factory:
    """Fabrique comptant ses appels ; échoue tant que `broken` est vrai."""

    def __init__(self, broken=False):
        self.broken, self.made = broken, []

    def __call__(self):
        if self.broken:
            raise RuntimeError("câble débranché : le rebrancher")
        self.made.append(FakeOutput())
        return self.made[-1]


@pytest.fixture
def logs(tmp_path):
    journal.set_logs_dir(str(tmp_path))
    yield lambda: Path(journal.journal_path()).read_text(encoding="utf-8")
    journal.set_logs_dir(None)


def project():
    def title(name):
        t = Title(name=name, elements=[Element(type="text", name="NOM", text=name, w=200, h=50),
                                       Element(type="timer", timer_duration=90, x=0, y=60, w=120, h=40)])
        t.transition_in = Transition("fade", 4)
        t.transition_out = Transition("fade", 4)
        return t
    p = Project(width=320, height=180, fps=25)
    p.folders = [Folder(name="A", titles=[title(f"T{i}") for i in range(4)])]
    return p


def make(clock=None):
    po = Playout(project(), AppSettings(navigate_takes=True))
    return po, OutputSupervisor(po, clock or Clock())


def test_open_failure_is_reported_and_others_run(qapp, logs):
    po, sup = make()
    good, bad = Factory(), Factory(broken=True)
    errors = sup.configure([Slot("NDI", good), Slot("SDI", bad)])
    assert errors == ["SDI : câble débranché : le rebrancher"]
    assert po.sinks == [good.made[0]]
    po.tick_render()
    assert good.made[0].frames == 1
    status = sup.status()
    assert "NDI : 1 images" in status and "SDI : EN DÉFAUT, câble débranché" in status
    assert logs().count("câble débranché") == 1


def test_live_fault_is_replaced_without_touching_the_others(qapp, logs):
    clock = Clock()
    po, sup = make(clock)
    a, b = Factory(), Factory()
    sup.configure([Slot("Écran FILL", a), Slot("NDI", b)])
    sup.check()                                          # sorties vues saines : en service
    a.made[0].error = "écran débranché"
    sup.check()
    assert a.made[0].closed and a.made[0] not in po.sinks and po.sinks == [b.made[0]]
    assert "nouvel essai dans 2 s" in sup.status()
    clock.t += RETRY_FIRST
    sup.check()
    assert len(a.made) == 2 and po.sinks == [b.made[0], a.made[1]] and len(b.made) == 1
    assert "rétablie" not in logs()                      # rétablie à la première vérification saine
    sup.check()
    text = logs()
    assert "Écran FILL en panne : écran débranché ; relance automatique" in text
    assert "Écran FILL rétablie" in text


def test_retry_delays_grow_then_cap(qapp, logs):
    clock = Clock()
    po, sup = make(clock)
    f = Factory(broken=True)
    sup.configure([Slot("SDI", f)])
    waits = []
    for _ in range(6):
        slot = sup.slots[0]
        waits.append(slot.retry_at - clock.t)
        clock.t = slot.retry_at
        sup.check()
    assert waits == [2.0, 4.0, 8.0, RETRY_MAX, RETRY_MAX, RETRY_MAX]
    assert logs().count("câble débranché") == 1         # une ligne par cause, pas par essai
    f.broken = False
    sup.retry_now()                                      # arrivée d'un écran : essai immédiat
    sup.check()
    assert po.sinks == [f.made[0]] and sup.slots[0].delay == RETRY_MAX
    sup.check()                                          # vue saine : délai remis à zéro
    assert sup.slots[0].delay == RETRY_FIRST


def test_push_error_triggers_restart(qapp, logs):
    class Exploding(FakeOutput):
        def push(self, fs):
            raise OSError("carte retirée")

    clock = Clock()
    po, sup = make(clock)
    good = Factory()
    made = []
    sup.configure([Slot("SDI", lambda: made.append(Exploding()) or made[-1]), Slot("NDI", good)])
    sup.check()
    po.tick_render()
    assert good.made[0].frames == 1                      # l'autre sortie a reçu l'image
    sup.check()
    assert made[0].closed and not po.sink_errors and po.sinks == [good.made[0]]
    assert "SDI en panne : carte retirée" in logs()


def test_preview_slot_goes_to_preview_sinks(qapp):
    po, sup = make()
    f = Factory()
    sup.configure([Slot("NDI PVW", f, preview=True)])
    assert po.preview_sinks == [f.made[0]] and not po.sinks
    sup.close()
    assert f.made[0].closed and not po.preview_sinks and sup.status() == "aucune sortie active"


def test_unplugged_screen_hides_and_reports(qapp):
    from PySide6.QtGui import QGuiApplication

    from titrocast.outputs.screen_output import ScreenOutput
    with pytest.raises(RuntimeError, match="non branché : le brancher"):
        ScreenOutput("fill", "écran inexistant")
    screen = QGuiApplication.primaryScreen()
    out = ScreenOutput("key", screen.name())
    assert out.isVisible() and out.fault() == "" and out.describe() == screen.name()
    out._screen_removed(screen)
    assert not out.isVisible() and "rebrancher" in out.fault()
    out.close()


def test_error_messages_say_what_to_do(qapp):
    from titrocast.outputs.decklink_output import DeckLinkOutput, SimulatedDeckLinkApi
    with pytest.raises(RuntimeError, match="choisir « Automatique »"):
        DeckLinkOutput("two", "", "", "1080i50", 1280, 720, 25, api=SimulatedDeckLinkApi())
    with pytest.raises(RuntimeError, match="Desktop Video Setup"):
        DeckLinkOutput("two", "", "", "auto", 1920, 1080, 25, api=SimulatedDeckLinkApi(devices=[]))


def test_endurance(qapp, logs):
    """Antenne accélérée : 4 000 images (2 min 40 s à 25 i/s), un titre toutes les 2 s, une sortie
    qui tombe en panne régulièrement. Aucune erreur, mémoire stable, les autres sorties ne perdent rien."""
    clock = Clock()
    po, sup = make(clock)
    steady, flaky = Factory(), Factory()
    sup.configure([Slot("NDI", steady), Slot("SDI", flaky), Slot("PVW", Factory(), preview=True)])
    po.execute("play")
    tracemalloc.start()
    baseline = 0
    for frame in range(4000):
        po._advance()
        po.tick_render()
        po.tick_preview()
        if frame % 50 == 49:
            po.execute("next" if po.cue_index < 3 else "return")
        if frame % 400 == 399:
            flaky.made[-1].error = "panne simulée"
        if frame % 25 == 24:                 # une seconde d'antenne : contrôle du superviseur
            clock.t += 1
            sup.check()
        if frame == 999:
            baseline = tracemalloc.get_traced_memory()[0]
    growth = tracemalloc.get_traced_memory()[0] - baseline
    tracemalloc.stop()
    assert steady.made[0].frames == 4000 and len(steady.made) == 1
    assert len(flaky.made) == 10                          # 9 pannes, 9 relances
    assert growth < 2_000_000, f"mémoire : +{growth} octets en 3 000 images"
    assert logs().count("rétablie") == 9
