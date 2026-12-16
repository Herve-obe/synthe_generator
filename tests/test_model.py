from titrocast.model import Element, Project, Title, demo_project


def test_roundtrip(tmp_path):
    p = demo_project()
    path = tmp_path / "p.titrocast"
    p.save(str(path))
    q = Project.load(str(path))
    assert [f.name for f in q.folders] == [f.name for f in p.folders]
    t1, t2 = p.folders[0].titles[0], q.folders[0].titles[0]
    assert t1.to_dict() == t2.to_dict()


def test_relative_media_path(tmp_path):
    media = tmp_path / "proj" / "media"
    media.mkdir(parents=True)
    (media / "a.png").write_bytes(b"x")
    p = Project()
    t = Title(elements=[Element(type="image", path=str(media / "a.png"))])
    p.folders[0:0] = []
    from titrocast.model import Folder
    p.folders = [Folder(titles=[t])]
    p.save(str(tmp_path / "proj" / "p.titrocast"))
    # on déplace le projet entier
    (tmp_path / "proj").rename(tmp_path / "moved")
    q = Project.load(str(tmp_path / "moved" / "p.titrocast"))
    assert q.folders[0].titles[0].elements[0].path == str(tmp_path / "moved" / "media" / "a.png")


def test_unknown_keys_ignored():
    el = Element.from_dict({"type": "rect", "nouveau_champ": 1})
    assert el.type == "rect" and el.name == "Rectangle"


def test_clone_new_ids():
    t = demo_project().folders[0].titles[0]
    c = t.clone()
    assert c.id != t.id and all(a.id != b.id for a, b in zip(c.elements, t.elements, strict=True))


def test_dynamic():
    t = Title(elements=[Element(type="text", text="{HEURE}")])
    assert t.is_dynamic()
    assert not Title(elements=[Element(type="rect")]).is_dynamic()
