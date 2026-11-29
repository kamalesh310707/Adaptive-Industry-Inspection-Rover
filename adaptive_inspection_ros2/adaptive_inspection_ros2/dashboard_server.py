#!/usr/bin/env python3
"""Dashboard: camera + upgraded live map UI + defect markers."""

from __future__ import print_function

import asyncio
import json
import threading
import time

from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn

try:
    from websockets.server import serve as ws_serve
except ImportError:
    ws_serve = None

_clients = set()

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Adaptive Inspection — Live Map</title>
<style>
  :root {
    --bg: #0b0e14; --card: #141a22; --border: #243044;
    --text: #e8eef7; --muted: #8b9bb4; --ok: #3dd68c;
    --bad: #ff6b6b; --warn: #ffd166; --accent: #5b9cff;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: "Segoe UI", system-ui, sans-serif;
    background: var(--bg); color: var(--text);
    min-height: 100vh; padding: 16px;
  }
  header {
    display: flex; align-items: center; justify-content: space-between;
    margin-bottom: 16px; flex-wrap: wrap; gap: 10px;
  }
  h1 { font-size: 1.25rem; font-weight: 600; }
  h1 span { color: var(--accent); font-weight: 500; font-size: 0.85rem; margin-left: 8px; }
  .badge {
    display: inline-flex; align-items: center; gap: 6px;
    padding: 5px 12px; border-radius: 999px; font-size: 0.8rem;
    background: var(--card); border: 1px solid var(--border);
  }
  .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--bad); }
  .dot.on { background: var(--ok); box-shadow: 0 0 8px var(--ok); }
  .grid {
    display: grid;
    grid-template-columns: 1.1fr 1fr;
    gap: 16px;
  }
  @media (max-width: 1000px) { .grid { grid-template-columns: 1fr; } }
  .card {
    background: var(--card); border: 1px solid var(--border);
    border-radius: 14px; padding: 14px; overflow: hidden;
  }
  .card-head {
    display: flex; align-items: center; justify-content: space-between;
    margin-bottom: 10px; gap: 8px; flex-wrap: wrap;
  }
  .card-head h2 {
    font-size: 0.8rem; font-weight: 600; color: var(--muted);
    text-transform: uppercase; letter-spacing: 0.06em;
  }
  .live {
    display: inline-flex; align-items: center; gap: 6px;
    padding: 3px 10px; border-radius: 999px; font-size: 0.7rem;
    font-weight: 700; letter-spacing: 0.05em;
    background: #14301f; color: var(--ok); border: 1px solid #2a5a3a;
  }
  .live.off { background: #222; color: var(--muted); border-color: var(--border); }
  .live .pulse {
    width: 7px; height: 7px; border-radius: 50%; background: var(--ok);
    animation: pulse 1s infinite;
  }
  .live.off .pulse { background: var(--muted); animation: none; }
  @keyframes pulse {
    0%, 100% { opacity: 1; } 50% { opacity: 0.35; }
  }
  #camImg, #mapImg {
    width: 100%; border-radius: 10px; background: #0a0c10;
    display: block; min-height: 220px; object-fit: contain;
  }
  .map-wrap { position: relative; }
  .legend {
    display: flex; flex-wrap: wrap; gap: 10px; margin-top: 10px;
    font-size: 0.75rem; color: var(--muted);
  }
  .legend i {
    display: inline-block; width: 12px; height: 12px; border-radius: 3px;
    margin-right: 4px; vertical-align: middle;
  }
  .stats {
    display: grid; grid-template-columns: 1fr 1fr; gap: 8px;
    margin-top: 12px; font-size: 0.85rem;
  }
  .stat { background: #0e1218; padding: 8px 10px; border-radius: 8px; }
  .stat span { color: var(--muted); display: block; font-size: 0.72rem; }
  .action {
    margin-top: 12px; padding: 10px; border-radius: 8px;
    text-align: center; font-weight: 600; font-size: 0.95rem;
    background: #1a1f28; border: 1px solid var(--border);
  }
  .action.normal { background: #14301f; color: var(--ok); }
  .action.slow { background: #3a3014; color: var(--warn); }
  .action.stop { background: #3a1414; color: var(--bad); }
  #mapInfo {
    font-size: 0.78rem; color: var(--muted); margin-top: 8px; line-height: 1.55;
  }
  table { width: 100%; border-collapse: collapse; font-size: 0.8rem; margin-top: 6px; }
  th, td { padding: 7px 8px; text-align: left; border-bottom: 1px solid var(--border); }
  th { color: var(--muted); font-weight: 500; }
  .marker-list { max-height: 160px; overflow-y: auto; margin-top: 8px; }
  .marker-item {
    display: flex; justify-content: space-between; gap: 8px;
    padding: 6px 8px; border-radius: 6px; background: #0e1218;
    margin-bottom: 4px; font-size: 0.78rem;
  }
  .marker-item b { color: var(--warn); }
</style>
</head>
<body>
<header>
  <h1>Adaptive Inspection <span>Live Map + Defects</span></h1>
  <div class="badge"><div class="dot" id="connDot"></div><span id="connText">Connecting…</span></div>
</header>

<div class="grid">
  <div class="card">
    <div class="card-head">
      <h2>Live Camera</h2>
    </div>
    <img id="camImg" alt="camera">
    <div class="stats">
      <div class="stat"><span>FPS</span><b id="fps">–</b></div>
      <div class="stat"><span>Inference</span><b id="infMs">–</b></div>
      <div class="stat"><span>Quality</span><b id="quality">–</b></div>
      <div class="stat"><span>Confidence</span><b id="conf">–</b></div>
    </div>
    <div class="action" id="actionBox">–</div>
  </div>

  <div class="card">
    <div class="card-head">
      <h2>Industry Map</h2>
      <span class="live off" id="mapLive"><span class="pulse"></span> LIVE</span>
    </div>
    <div class="map-wrap">
      <img id="mapImg" alt="map">
    </div>
    <div class="legend">
      <span><i style="background:#fff;border:1px solid #444"></i> Free</span>
      <span><i style="background:#000"></i> Wall / obstacle</span>
      <span><i style="background:#808080"></i> Unknown</span>
      <span><i style="background:#f00;border-radius:50%"></i> Rover</span>
      <span><i style="background:#ffd166"></i> Defect</span>
    </div>
    <div id="mapInfo">Waiting for map…</div>
    <div class="card-head" style="margin-top:12px"><h2>Defect markers on map</h2></div>
    <div class="marker-list" id="markerList">
      <div style="color:var(--muted);font-size:0.8rem">None yet</div>
    </div>
  </div>
</div>

<div class="card" style="margin-top:16px">
  <div class="card-head"><h2>Detected defects (camera)</h2></div>
  <table>
    <thead><tr><th>Class</th><th>Conf</th><th>Centre</th><th>Box</th></tr></thead>
    <tbody id="defectBody">
      <tr><td colspan="4" style="color:var(--muted)">No defects</td></tr>
    </tbody>
  </table>
</div>

<script>
const WS_PORT = 5001;
const protocol = location.protocol === "https:" ? "wss:" : "ws:";
const url = protocol + "//" + location.hostname + ":" + WS_PORT + "/ws";
let ws, retry = 0, mapCount = 0, lastMapTs = 0;

function setConnected(ok) {
  document.getElementById("connDot").className = "dot" + (ok ? " on" : "");
  document.getElementById("connText").textContent = ok ? "Connected" : "Disconnected";
}
function updateAction(action) {
  const box = document.getElementById("actionBox");
  box.textContent = action || "–";
  box.className = "action";
  if (!action) return;
  const a = action.toUpperCase();
  if (a.includes("NORMAL")) box.classList.add("normal");
  else if (a.includes("SLOW")) box.classList.add("slow");
  else box.classList.add("stop");
}
function updateDefects(boxes) {
  const body = document.getElementById("defectBody");
  if (!boxes || !boxes.length) {
    body.innerHTML = '<tr><td colspan="4" style="color:var(--muted)">No defects</td></tr>';
    return;
  }
  body.innerHTML = boxes.map(function (b) {
    return "<tr><td>" + (b.label||"") + "</td><td>" +
      (b.confidence||0).toFixed(2) + "</td><td>(" +
      (b.cx||0) + "," + (b.cy||0) + ")</td><td>" +
      (b.x1||0) + "," + (b.y1||0) + " → " + (b.x2||0) + "," + (b.y2||0) +
      "</td></tr>";
  }).join("");
}
function updateMarkers(list) {
  const el = document.getElementById("markerList");
  if (!list || !list.length) {
    el.innerHTML = '<div style="color:var(--muted);font-size:0.8rem">None yet</div>';
    return;
  }
  el.innerHTML = list.map(function (d, i) {
    return '<div class="marker-item"><span><b>#' + (i+1) + "</b> " +
      (d.label || "defect") + " (" + (d.conf||0).toFixed(2) + ")</span>" +
      "<span>(" + (d.x||0).toFixed(2) + ", " + (d.y||0).toFixed(2) + ")</span></div>";
  }).join("");
}
function markMapLive() {
  document.getElementById("mapLive").className = "live";
  lastMapTs = Date.now();
}
setInterval(function () {
  if (Date.now() - lastMapTs > 3000)
    document.getElementById("mapLive").className = "live off";
}, 500);

function connect() {
  ws = new WebSocket(url);
  ws.onopen = function () {
    setConnected(true); retry = 0;
    ws.send(JSON.stringify({ type: "subscribe" }));
  };
  ws.onmessage = function (ev) {
    try {
      var msg = JSON.parse(ev.data);
      if (msg.type === "map" && msg.image) {
        mapCount++;
        markMapLive();
        document.getElementById("mapImg").src = "data:image/jpeg;base64," + msg.image;
        var robot = (msg.robot_x != null)
          ? "  ·  rover (" + msg.robot_x.toFixed(2) + ", " + msg.robot_y.toFixed(2) + ")"
          : "";
        document.getElementById("mapInfo").textContent =
          msg.width + "×" + msg.height +
          "  ·  " + (msg.resolution||0).toFixed(3) + " m/px" +
          robot +
          "  ·  defects " + (msg.n_defects || 0) +
          "  ·  #" + mapCount +
          "  ·  " + new Date().toLocaleTimeString();
        if (msg.defect_list) updateMarkers(msg.defect_list);
        return;
      }
      if (msg.image) document.getElementById("camImg").src = "data:image/jpeg;base64," + msg.image;
      if (msg.fps !== undefined) document.getElementById("fps").textContent = msg.fps.toFixed(1);
      if (msg.inference_ms !== undefined) document.getElementById("infMs").textContent = msg.inference_ms.toFixed(0) + " ms";
      if (msg.quality !== undefined) {
        var q = msg.quality;
        document.getElementById("quality").textContent =
          (typeof q === "object" && q && q.score !== undefined) ? q.score : q;
      }
      if (msg.max_confidence !== undefined) document.getElementById("conf").textContent = msg.max_confidence.toFixed(2);
      if (msg.action) updateAction(msg.action);
      if (msg.boxes) updateDefects(msg.boxes);
    } catch (e) {}
  };
  ws.onclose = function () {
    setConnected(false);
    document.getElementById("mapLive").className = "live off";
    setTimeout(connect, Math.min(1000 * Math.pow(1.5, retry++), 8000));
  };
  ws.onerror = function () { try { ws.close(); } catch (e) {} };
}
connect();
</script>
</body>
</html>
"""


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass
    def do_GET(self):
        if self.path in ("/", "/index.html"):
            data = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        else:
            self.send_error(404)


class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True


async def _ws_handler(websocket, path):
    global _clients
    _clients.add(websocket)
    try:
        async for raw in websocket:
            try:
                msg = json.loads(raw)
            except Exception:
                continue
            mtype = msg.get("type") if isinstance(msg, dict) else None
            if mtype in ("frame", "map") or (isinstance(msg, dict) and "image" in msg):
                dead = []
                for client in list(_clients):
                    if client is websocket:
                        continue
                    try:
                        await client.send(raw)
                    except Exception:
                        dead.append(client)
                for d in dead:
                    _clients.discard(d)
    finally:
        _clients.discard(websocket)


def _run_http(host, port):
    server = ThreadedHTTPServer((host, port), _Handler)
    print("[Dashboard] HTTP UI  http://%s:%d" % (host, port))
    server.serve_forever()


def _run_ws(host, port):
    if ws_serve is None:
        print("[Dashboard] websockets not installed")
        return
    print("[Dashboard] WebSocket ws://%s:%d/ws" % (host, port))
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(ws_serve(_ws_handler, host, port, max_size=8 * 1024 * 1024))
    loop.run_forever()


def main(args=None):
    from adaptive_inspection_ros2 import config
    host = getattr(config, "DASHBOARD_HOST", "0.0.0.0")
    http_port = getattr(config, "DASHBOARD_HTTP_PORT", 5000)
    ws_port = getattr(config, "DASHBOARD_WS_PORT", 5001)
    t1 = threading.Thread(target=_run_http, args=(host, http_port), daemon=True)
    t2 = threading.Thread(target=_run_ws, args=(host, ws_port), daemon=True)
    t1.start()
    t2.start()
    print("[Dashboard] Ready — http://<nano-ip>:%d" % http_port)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
