"""API HTTP de pilotage (Bitfocus Companion, Stream Deck via requête HTTP, tablette...).

Routes (GET ou POST) :
  /api/play  /api/pause  /api/next  /api/return  /api/folder_next
  /api/folder_previous  /api/out
  /api/status                      -> état JSON
  /api/text?name=NOM&value=Texte   -> modifie un champ texte du titre à l'antenne
            (&target=cue pour le titre en attente)
  /api/cue?folder=0&title=2        -> met un titre en attente (index à partir de 0)
  /                                 -> télécommande web simple
"""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Optional
from urllib.parse import parse_qs, urlparse

from PySide6.QtCore import QObject, Qt, Signal

REMOTE_HTML = """<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>SyntheGen - Télécommande</title>
<style>body{font-family:sans-serif;background:#16181d;color:#eee;margin:0;padding:16px}
.g{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}
button{font-size:20px;padding:22px 6px;border:0;border-radius:8px;background:#2c313a;color:#fff}
button.play{background:#b3261e}button.pause{background:#a07400}button.out{background:#444}
#st{margin:14px 0;font-size:16px;line-height:1.6}</style></head><body>
<div id="st">...</div><div class="g">
<button class="play" onclick="c('play')">PLAY</button>
<button class="pause" onclick="c('pause')">PAUSE</button>
<button class="out" onclick="c('out')">OUT</button>
<button onclick="c('return')">RETURN</button>
<button onclick="c('next')">NEXT</button>
<button onclick="c('folder_next')">FOLDER NEXT</button></div>
<script>
function c(a){fetch('/api/'+a,{method:'POST'}).then(s)}
function s(){fetch('/api/status').then(r=>r.json()).then(j=>{
document.getElementById('st').innerHTML='Antenne : <b>'+(j.program||'-')+'</b>'+(j.paused?' (PAUSE)':'')+
'<br>Suivant : <b>'+(j.cued||'-')+'</b><br>Dossier : '+(j.folder||'-')})}
s();setInterval(s,1000);
</script></body></html>"""


class CommandBridge(QObject):
    """Relaye les commandes des threads réseau/USB vers le thread de l'interface."""
    command = Signal(str, dict)


class HttpControl:
    def __init__(self, bridge: CommandBridge, status_provider, host: str = "0.0.0.0",
                 port: int = 8765):
        self.bridge = bridge
        self.status_provider = status_provider
        self.host, self.port = host, port
        self._server: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None

    def start(self):
        bridge, status = self.bridge, self.status_provider

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):  # silencieux
                pass

            def _send(self, code: int, body, ctype="application/json"):
                data = body if isinstance(body, bytes) else (
                    json.dumps(body, ensure_ascii=False).encode("utf-8")
                    if ctype == "application/json" else body.encode("utf-8"))
                self.send_response(code)
                self.send_header("Content-Type", f"{ctype}; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(data)

            def _handle(self):
                url = urlparse(self.path)
                params = {k: v[-1] for k, v in parse_qs(url.query).items()}
                if self.command == "POST":
                    length = int(self.headers.get("Content-Length") or 0)
                    if length:
                        raw = self.rfile.read(length).decode("utf-8", "replace")
                        try:
                            body = json.loads(raw)
                            if isinstance(body, dict):
                                params.update({k: str(v) for k, v in body.items()})
                        except ValueError:
                            params.update({k: v[-1] for k, v in parse_qs(raw).items()})
                path = url.path.rstrip("/")
                if path in ("", "/index.html"):
                    return self._send(200, REMOTE_HTML, "text/html")
                if not path.startswith("/api/"):
                    return self._send(404, {"error": "route inconnue"})
                action = path[5:]
                if action == "status":
                    return self._send(200, status())
                if action in ("play", "pause", "next", "return", "previous", "folder_next",
                              "folder_previous", "out", "text", "cue"):
                    bridge.command.emit(action, params)
                    return self._send(200, {"ok": True, "action": action})
                return self._send(404, {"error": f"action inconnue : {action}"})

            def do_GET(self):
                self._handle()

            def do_POST(self):
                self._handle()

        self._server = ThreadingHTTPServer((self.host, self.port), Handler)
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True,
                                        name="http-control")
        self._thread.start()

    def close(self):
        if self._server:
            self._server.shutdown()
            self._server.server_close()
            self._server = None


def connect_bridge(bridge: CommandBridge, slot):
    bridge.command.connect(slot, Qt.ConnectionType.QueuedConnection)
