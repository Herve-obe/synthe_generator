import json
import socket
import time
import urllib.request

from titrocast.control.http_api import CommandBridge, HttpControl


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def test_http_api(qapp):
    bridge = CommandBridge()
    received = []
    bridge.command.connect(lambda a, p: received.append((a, p)))
    port = free_port()
    http = HttpControl(bridge, lambda: {"program": "X"}, "127.0.0.1", port)
    http.start()
    try:
        base = f"http://127.0.0.1:{port}"
        for a in ("play", "out", "pause", "previous", "next", "folder_previous", "folder_next", "return"):
            r = json.loads(urllib.request.urlopen(f"{base}/api/{a}", timeout=3).read())
            assert r["ok"]
        urllib.request.urlopen(f"{base}/api/text?name=NOM&value=J%C3%A9r%C3%B4me", timeout=3)
        st = json.loads(urllib.request.urlopen(f"{base}/api/status", timeout=3).read())
        assert st["program"] == "X"
        html = urllib.request.urlopen(base + "/", timeout=3).read().decode()
        assert "FOLDER NEXT" in html
        deadline = time.time() + 2
        while len(received) < 9 and time.time() < deadline:
            qapp.processEvents()
            time.sleep(0.01)
        assert [a for a, _ in received] == ["play", "out", "pause", "previous", "next", "folder_previous",
                                             "folder_next", "return", "text"]
        assert received[-1][1] == {"name": "NOM", "value": "Jérôme"}
    finally:
        http.close()


def test_ndi_sender(qapp):
    from fractions import Fraction

    from titrocast.frames import FrameSet
    from titrocast.outputs.ndi_output import NdiOutput, fps_fraction, ndi_error
    from titrocast.renderer import new_canvas
    assert fps_fraction(29.97) == Fraction(30000, 1001)
    assert fps_fraction(25) == Fraction(25, 1)
    if ndi_error():
        return
    out = NdiOutput("pytest", "both", 320, 180, 25)
    try:
        assert out.ready(5)
        fs = FrameSet(new_canvas(320, 180), 1)
        for _ in range(3):
            out.push(fs)
            time.sleep(0.05)
        assert out.error is None
        assert out.stream_names() == ["pytest", "pytest FILL", "pytest KEY"]
    finally:
        out.close()
