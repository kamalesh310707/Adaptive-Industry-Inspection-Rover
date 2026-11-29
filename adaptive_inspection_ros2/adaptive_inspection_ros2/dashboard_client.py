"""WebSocket client — non-blocking, latest-frame-only (low latency)."""

from __future__ import print_function

import base64
import json
import threading
import time

import cv2

from . import config

try:
    import websocket
except ImportError:
    websocket = None


class DashboardClient(object):
    """
    Call send() from the ROS timer — it only stores the latest frame.
    A background thread encodes JPEG + sends over WebSocket so the
    camera loop never blocks on network or compression.
    """

    def __init__(self):
        self.enabled = bool(getattr(config, "ENABLE_DASHBOARD", False))
        self.host = getattr(config, "DASHBOARD_HOST", "127.0.0.1")
        if self.host in ("0.0.0.0", ""):
            self.host = "127.0.0.1"
        self.port = int(getattr(config, "DASHBOARD_WS_PORT", 5001))
        self.jpeg_quality = int(getattr(config, "DASHBOARD_JPEG_QUALITY", 40))
        # Max width for dashboard image (keeps encode + WS fast)
        self.max_width = int(getattr(config, "DASHBOARD_MAX_WIDTH", 320))

        self._ws = None
        self._lock = threading.Lock()
        self._connected = False
        self._stop = False
        self._last_connect_attempt = 0.0

        # Single-slot latest payload (drop older frames)
        self._pending = None
        self._pending_event = threading.Event()

        if not self.enabled:
            return
        if websocket is None:
            print("[Dashboard] WARNING: pip3 install websocket-client")
            self.enabled = False
            return

        threading.Thread(target=self._reconnect_loop, daemon=True).start()
        threading.Thread(target=self._sender_loop, daemon=True).start()

    def _url(self):
        return "ws://%s:%d/ws" % (self.host, self.port)

    def _reconnect_loop(self):
        while not self._stop:
            if not self._connected:
                now = time.time()
                if now - self._last_connect_attempt > 2.0:
                    self._last_connect_attempt = now
                    self._try_connect()
            time.sleep(0.5)

    def _try_connect(self):
        try:
            ws = websocket.WebSocket()
            ws.connect(self._url(), timeout=2)
            with self._lock:
                if self._ws is not None:
                    try:
                        self._ws.close()
                    except Exception:
                        pass
                self._ws = ws
                self._connected = True
            print("[Dashboard] Connected to %s" % self._url())
        except Exception:
            with self._lock:
                self._connected = False
                self._ws = None

    def send(self, annotated_bgr, detection, quality, action, frame_id, fps=0.0):
        """Non-blocking: store latest frame only. Background thread does the rest."""
        if not self.enabled:
            return

        # Copy metadata now (cheap). Image resized in sender thread.
        boxes_out = []
        for b in (detection.get("boxes") or []):
            xyxy = b.get("xyxy") or [0, 0, 0, 0]
            x1, y1, x2, y2 = xyxy
            boxes_out.append({
                "label": b.get("label", ""),
                "confidence": float(b.get("conf", 0)),
                "x1": int(x1), "y1": int(y1),
                "x2": int(x2), "y2": int(y2),
                "cx": int((x1 + x2) / 2),
                "cy": int((y1 + y2) / 2),
                "w": int(x2 - x1),
                "h": int(y2 - y1),
            })

        meta = {
            "type": "frame",
            "frame_id": int(frame_id),
            "fps": round(float(fps), 1),
            "action": action or "",
            "max_confidence": float(detection.get("max_confidence", 0)),
            "inference_ms": float(detection.get("inference_ms", 0)),
            "has_defect": bool(detection.get("has_defect", False)),
            "quality": {
                "score": int(quality.get("score", 0)) if quality else 0,
                "blur": float(quality.get("blur", 0)) if quality else 0,
                "contrast": float(quality.get("contrast", 0)) if quality else 0,
                "brightness": float(quality.get("brightness", 0)) if quality else 0,
                "is_good": bool(quality.get("is_good", False)) if quality else False,
            },
            "boxes": boxes_out,
            "timestamp": time.time(),
        }

        # Keep only the newest frame (drop backlog → low latency)
        img = None
        if annotated_bgr is not None:
            img = annotated_bgr.copy()

        with self._lock:
            self._pending = (img, meta)
        self._pending_event.set()

    def _sender_loop(self):
        while not self._stop:
            self._pending_event.wait(timeout=0.5)
            self._pending_event.clear()

            with self._lock:
                item = self._pending
                self._pending = None

            if item is None:
                continue
            if not self._connected or self._ws is None:
                continue

            img, meta = item
            try:
                if img is not None:
                    h, w = img.shape[:2]
                    if w > self.max_width:
                        scale = float(self.max_width) / float(w)
                        img = cv2.resize(
                            img,
                            (self.max_width, max(1, int(h * scale))),
                            interpolation=cv2.INTER_AREA,
                        )
                    ok, buf = cv2.imencode(
                        ".jpg", img,
                        [int(cv2.IMWRITE_JPEG_QUALITY), self.jpeg_quality],
                    )
                    if ok:
                        meta["image"] = base64.b64encode(buf.tobytes()).decode("ascii")

                data = json.dumps(meta)
                with self._lock:
                    if self._ws is not None and self._connected:
                        self._ws.send(data)
            except Exception:
                with self._lock:
                    self._connected = False
                    try:
                        if self._ws:
                            self._ws.close()
                    except Exception:
                        pass
                    self._ws = None

    def close(self):
        self._stop = True
        self._pending_event.set()
        with self._lock:
            self._connected = False
            try:
                if self._ws:
                    self._ws.close()
            except Exception:
                pass
            self._ws = None
