"""Optional laptop dashboard server. The Jetson does not need this to drive motors."""
from flask import Flask, jsonify, request, render_template_string
from datetime import datetime
import json
import os

app = Flask(__name__)
LOG_FILE = 'detections_log.json'
detections = []

if os.path.exists(LOG_FILE):
    try:
        with open(LOG_FILE) as f:
            detections = json.load(f)
    except Exception:
        detections = []

HTML = '''<!doctype html><html><head><meta http-equiv="refresh" content="3"><title>Adaptive Inspection</title>
<style>body{font-family:Arial;background:#111827;color:#e5e7eb;padding:24px} .card{background:#1f2937;padding:16px;margin:10px 0;border-radius:8px} .red{color:#f87171}</style></head>
<body><h1>Adaptive Inspection Dashboard</h1><p>Total defects: <b class="red">{{total}}</b></p>
{% for d in detections %}<div class="card"><b>{{d.label}}</b> — {{d.confidence}} — {{d.action}}<br>{{d.timestamp}} — frame {{d.frame_id}}<br>bbox={{d.bbox}}</div>{% else %}<p>Waiting for detections...</p>{% endfor %}</body></html>'''


def save():
    with open(LOG_FILE, 'w') as f:
        json.dump(detections[-1000:], f, indent=2)


@app.get('/')
def index():
    return render_template_string(HTML, total=len(detections), detections=list(reversed(detections[-50:])))


@app.post('/detect')
def detect():
    data = request.get_json(silent=True) or {}
    detections.append({
        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'label': data.get('label', 'unknown'),
        'confidence': data.get('confidence', 0),
        'bbox': data.get('bbox', []),
        'action': data.get('action', ''),
        'frame_id': data.get('frame_id', 0),
    })
    save()
    return jsonify({'status': 'ok'})


@app.get('/api/detections')
def api():
    return jsonify(detections)


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)
