from titrocast.model import Element, Folder, Project, Title, Transition
from titrocast.playout import Playout
from titrocast.settings import AppSettings


class Sink:
    def __init__(self):
        self.frames = []

    def push(self, fs):
        self.frames.append(fs)


def make_project():
    def title(name, tr="cut", n=0):
        t = Title(name=name, elements=[Element(type="text", name="NOM", text=name,
                                               x=0, y=0, w=200, h=50),
                                       Element(type="rect", x=0, y=60, w=10, h=10)])
        t.transition_in = Transition(tr, n)
        t.transition_out = Transition(tr, n)
        return t
    p = Project(width=320, height=180, fps=25)
    p.folders = [Folder(name="A", titles=[title("A1"), title("A2"), title("A3", "fade", 4)]),
                 Folder(name="B", titles=[title("B1")])]
    return p


def run(po, n):
    for _ in range(n):
        po._advance()
        po.tick_render()


def test_commands(qapp):
    s = AppSettings(navigate_takes=True)
    po = Playout(make_project(), s)
    sink = Sink()
    po.sinks.append(sink)
    assert po.status["cued"] == "A1" and not po.on_air()
    po.execute("next")                       # rien à l'antenne : simple cue
    assert po.status["cued"] == "A2" and not po.on_air()
    po.execute("play")
    assert po.status["program"] == "A2"
    po.execute("next")                       # mode PowerPoint : passe à l'antenne
    assert po.status["program"] == "A3" and po.status["cued"] == "A3"
    po.execute("next")                       # fin de dossier : on reste
    assert po.status["cued"] == "A3"
    po.execute("return")
    assert po.status["program"] == "A2"
    po.execute("pause")
    assert po.paused
    po.execute("play")                       # reprise
    assert not po.paused and po.status["program"] == "A2"
    po.execute("folder_next")
    assert po.status["folder"] == "B" and po.status["cued"] == "B1"
    assert po.status["program"] == "A2"      # FOLDER NEXT ne prend pas l'antenne
    po.execute("folder_next")
    assert po.status["folder"] == "A"        # bouclage des dossiers
    po.execute("out")
    run(po, 6)   # A3 (fondu 4 images) était encore en sortie
    assert not po.on_air() and po.status["program"] is None
    assert sink.frames and sink.frames[-1].premultiplied()[..., 3].max() == 0


def test_navigate_without_take(qapp):
    po = Playout(make_project(), AppSettings(navigate_takes=False))
    po.play()
    po.next()
    assert po.status["program"] == "A1" and po.status["cued"] == "A2"
    po.play()
    assert po.status["program"] == "A2"


def test_fade_transition_and_pause(qapp):
    p = make_project()
    po = Playout(p, AppSettings())
    po.cue(0, 2)          # A3 : fondu 4 images
    po.play()
    fs = po.tick_render()
    a0 = fs.premultiplied()[65, 5, 3]
    run(po, 2)
    a2 = po.tick_render().premultiplied()[65, 5, 3]
    run(po, 3)
    a5 = po.tick_render().premultiplied()[65, 5, 3]
    assert a0 < a2 < a5 == 255
    # pause : l'horloge média est figée, la sortie auto ne part pas
    p.folders[0].titles[2].auto_out = 0.2
    po.pause()
    before = po.program.media_frame
    run(po, 20)
    assert po.program.media_frame == before and po.on_air()
    po.play()
    run(po, 10)
    assert not po.on_air()   # sortie auto après 0,2 s (5 images) + fondu


def test_live_text_and_frozen_copy(qapp):
    p = make_project()
    po = Playout(p, AppSettings(live_edit=True))
    po.play()
    assert po.set_live_text("nom", "Nouveau")
    assert p.folders[0].titles[0].elements[0].text == "Nouveau"
    po2 = Playout(make_project(), AppSettings(live_edit=False))
    po2.play()
    model_title = po2.project.folders[0].titles[0]
    model_title.elements[0].text = "modif éditeur"
    assert po2.program_title().elements[0].text == "A1"   # antenne protégée
