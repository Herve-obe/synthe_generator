"""API HTTP de pilotage (Bitfocus Companion, Stream Deck via requête HTTP, tablette...).

Routes (GET ou POST) :
  /api/play  /api/out  /api/pause  /api/previous (ou /api/return)  /api/next
  /api/folder_previous  /api/folder_next
  /api/status                      -> état JSON (minuteurs compris)
  /api/text?name=NOM&value=Texte   -> modifie un champ texte ou QR code du titre à l'antenne
            (&target=cue pour le titre en attente)
  /api/fields?target=program|cue   -> champs modifiables du titre (formulaire)
  /api/cue?folder=0&title=2        -> met un titre en attente (index à partir de 0)
  /api/take?id=<id>                -> ce titre à l'antenne, rien s'il y est déjà
            (identifiants des titres du dossier en cours : champ titles de /api/status)
  /api/timer?ch=A&action=toggle    -> minuteur : start | pause | toggle | reset | restart
            /api/timer?ch=A&action=add&value=60       (ajoute 60 s au compte à rebours)
            /api/timer?ch=A&action=duration&value=300 (impose 5 min au canal A)
  /api/pattern?name=bars           -> mire : bars | key_ramp | grid | white | off
  /                                 -> télécommande web (transport, minuteurs, formulaire)
"""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from PySide6.QtCore import QObject, Qt, Signal

from .. import ICON

ACTIONS = ("play", "pause", "next", "return", "previous", "folder_next", "folder_previous",
           "out", "text", "cue", "take", "timer", "pattern")

REMOTE_HTML = """<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>TitroCast - Télécommande</title>
<style>body{font-family:sans-serif;background:#16181d;color:#eee;margin:0;padding:14px;max-width:900px}
h2{font-size:15px;color:#9ab;margin:18px 0 8px;text-transform:uppercase;letter-spacing:1px}
.g{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}
button{font-size:19px;padding:20px 6px;border:0;border-radius:8px;background:#2c313a;color:#fff}
button:active{background:#000}
button.play{background:#b3261e}button.pause{background:#a07400}button.out{background:#444}
button.s{font-size:15px;padding:10px 8px}
#st{margin:6px 0;font-size:16px;line-height:1.6}
.tm{display:flex;align-items:center;gap:8px;margin:6px 0;flex-wrap:wrap}
.tv{font:bold 34px monospace;min-width:150px;text-align:center;background:#000;border-radius:6px;padding:4px 10px}
.warn{color:#ffaa00}.end{color:#ff4040}
.f{margin:8px 0}.f label{display:block;font-size:13px;color:#9ab;margin-bottom:3px}
.f input,.f textarea{width:100%;box-sizing:border-box;font-size:18px;padding:8px;border-radius:6px;
border:1px solid #444;background:#0e0f12;color:#fff}
.tabs button{font-size:14px;padding:8px 14px}.tabs button.on{background:#2c5d9c}
#pat{background:#c4161c;color:#fff;padding:6px;border-radius:6px;display:none;margin:6px 0;text-align:center}
</style></head><body>
<div id="pat"></div>
<div id="st">...</div>
<div class="g">
<button class="play" onclick="c('play')">PLAY</button>
<button class="out" onclick="c('out')">OUT</button>
<button class="pause" onclick="c('pause')">PAUSE</button>
<button onclick="c('previous')">PREVIOUS</button>
<button onclick="c('next')">NEXT</button>
<button onclick="c('folder_previous')">FOLDER PREV.</button>
<button onclick="c('folder_next')">FOLDER NEXT</button></div>
<h2>Minuteurs</h2><div id="timers"></div>
<h2>Champs du titre</h2>
<div class="tabs"><button id="t_program" class="on" onclick="tg('program')">À l'antenne</button>
<button id="t_cue" onclick="tg('cue')">En attente</button>
<label style="margin-left:12px"><input type="checkbox" id="live"> direct à chaque frappe</label></div>
<div id="ftitle" style="margin:8px 0;color:#9ab"></div><div id="form"></div>
<button class="s play" onclick="sendAll()">ENVOYER TOUT</button>
<h2>Mires</h2><div class="g">
<button class="s" onclick="pat('bars')">Barres EBU</button>
<button class="s" onclick="pat('key_ramp')">Rampe KEY</button>
<button class="s" onclick="pat('grid')">Grille</button>
<button class="s" onclick="pat('white')">Blanc</button>
<button class="s out" onclick="pat('off')">Arrêt mire</button></div>
<script>
let target='program',formId=null,timers=null,deb={};
function post(u,b){return fetch(u,{method:'POST',headers:{'Content-Type':'application/json'},
 body:JSON.stringify(b||{})})}
function c(a){post('/api/'+a).then(s)}
function pat(n){post('/api/pattern',{name:n}).then(s)}
function tm(ch,a,v){post('/api/timer',{ch:ch,action:a,value:v}).then(s)}
function esc(t){return String(t).replace(/[&<>"]/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[m]))}
function tg(t){target=t;formId=null;for(const k of ['program','cue'])
 document.getElementById('t_'+k).className=(k==t?'on':'');loadForm()}
function loadForm(){fetch('/api/fields?target='+target).then(r=>r.json()).then(j=>{
 formId=j.title_id||'';document.getElementById('ftitle').textContent=j.title?('Titre : '+j.title):'Aucun titre';
 let h='';(j.fields||[]).forEach((f,i)=>{const id='f'+i;
  h+='<div class="f"><label>'+esc(f.name)+(f.type=='qrcode'?' (QR code)':'')+'</label>'+
  (f.multiline?'<textarea rows="2" id="'+id+'" data-n="'+esc(f.name)+'">'+esc(f.value)+'</textarea>':
  '<input id="'+id+'" data-n="'+esc(f.name)+'" value="'+esc(f.value)+'">')+'</div>'});
 const form=document.getElementById('form');form.innerHTML=h;
 form.querySelectorAll('input,textarea').forEach(e=>{e.addEventListener('input',()=>{
  if(!document.getElementById('live').checked)return;clearTimeout(deb[e.id]);
  deb[e.id]=setTimeout(()=>send(e),250)});
  e.addEventListener('keydown',ev=>{if(ev.key=='Enter'&&e.tagName=='INPUT'){send(e)}})})})}
function send(e){return post('/api/text',{name:e.dataset.n,value:e.value,target:target})}
function sendAll(){document.querySelectorAll('#form input,#form textarea').forEach(send)}
function drawTimers(t){const el=document.getElementById('timers');
 if(!timers){let h='';for(const ch of ['A','B','C','D'])h+='<div class="tm"><b>'+ch+'</b>'+
  '<span class="tv" id="tv'+ch+'">--:--</span>'+
  '<button class="s" data-ch="'+ch+'" data-a="toggle">Départ / pause</button>'+
  '<button class="s" data-ch="'+ch+'" data-a="reset">RAZ</button>'+
  '<button class="s" data-ch="'+ch+'" data-a="add" data-v="60">+1 min</button>'+
  '<button class="s" data-ch="'+ch+'" data-a="add" data-v="-60">-1 min</button></div>';
  el.innerHTML=h;timers=1;
  el.addEventListener('click',ev=>{const b=ev.target.closest('button');
   if(b&&b.dataset.a)tm(b.dataset.ch,b.dataset.a,b.dataset.v)})}
 for(const ch in t){const v=document.getElementById('tv'+ch);if(!v)continue;
  v.textContent=t[ch].display+(t[ch].running?'':' ||');v.className='tv '+(t[ch].state||'')}}
function s(){fetch('/api/status').then(r=>r.json()).then(j=>{
 document.getElementById('st').innerHTML='Antenne : <b>'+esc(j.program||'-')+'</b>'+(j.paused?' (PAUSE)':'')+
 '<br>Suivant : <b>'+esc(j.cued||'-')+'</b><br>Dossier : '+esc(j.folder||'-');
 const p=document.getElementById('pat');p.style.display=j.pattern?'block':'none';
 p.textContent='MIRE ACTIVE SUR LES SORTIES : '+(j.pattern||'');
 drawTimers(j.timers||{});
 const id=(target=='program'?j.program_id:j.cued_id)||'';if(id!==formId)loadForm()})}
s();setInterval(s,500);
</script></body></html>"""


class _QuietServer(ThreadingHTTPServer):
    """Un client qui coupe la connexion (onglet fermé, téléphone en veille) n'est pas une
    erreur : on le note dans le journal technique au lieu d'écrire sur la console
    (inexistante dans l'exécutable Windows)."""

    def handle_error(self, _request, client_address):
        import sys
        exc = sys.exc_info()[1]
        from .. import journal
        if isinstance(exc, (BrokenPipeError, ConnectionResetError, ConnectionAbortedError)):
            journal.log.debug("HTTP %s : connexion interrompue par le client", client_address[0])
        else:
            journal.log.warning("HTTP %s : %r", client_address[0], exc, exc_info=True)


class CommandBridge(QObject):
    """Relaye les commandes des threads réseau/USB vers le thread de l'interface."""
    command = Signal(str, dict)


class HttpControl:
    def __init__(self, bridge: CommandBridge, status_provider, host: str = "0.0.0.0",
                 port: int = 8765, fields_provider=None):
        self.bridge = bridge
        self.status_provider = status_provider
        self.fields_provider = fields_provider or (lambda target: {"title": None, "fields": []})
        self.host, self.port = host, port
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    def start(self):
        bridge, status, fields = self.bridge, self.status_provider, self.fields_provider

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
                if path == "/favicon.ico":     # icône de l'onglet et du raccourci sur la tablette
                    return self._send(200, ICON.read_bytes(), "image/x-icon")
                if not path.startswith("/api/"):
                    return self._send(404, {"error": "route inconnue"})
                action = path[5:]
                if action == "status":
                    return self._send(200, status())
                if action == "fields":
                    return self._send(200, fields("cue" if params.get("target") == "cue"
                                                  else "program"))
                if action in ACTIONS:
                    bridge.command.emit(action, params)
                    return self._send(200, {"ok": True, "action": action})
                return self._send(404, {"error": f"action inconnue : {action}"})

            def do_GET(self):
                self._handle()

            def do_POST(self):
                self._handle()

        self._server = _QuietServer((self.host, self.port), Handler)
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
