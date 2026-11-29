import cv2
import numpy as np
from . import config


class RealSenseCamera:
    """RealSense D455 color camera, with optional webcam fallback for testing."""
    def __init__(self):
        self.use_webcam = config.USE_WEBCAM
        self.pipeline = None
        self.cap = None
        if self.use_webcam:
            self.cap = cv2.VideoCapture(config.WEBCAM_INDEX, cv2.CAP_V4L2)
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.WIDTH)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.HEIGHT)
            self.cap.set(cv2.CAP_PROP_FPS, config.FPS)
            self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'MJPG'))
            self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            self.cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.75)
            self.cap.set(cv2.CAP_PROP_AUTO_WB, 1)
            if not self.cap.isOpened():
                raise RuntimeError("Cannot open webcam")
        else:
            try:
                import pyrealsense2 as rs
            except ImportError as exc:
                raise RuntimeError("pyrealsense2 is required for RealSense mode") from exc
            self.rs = rs
            self.pipeline = rs.pipeline()

            candidates = [
                (config.WIDTH, config.HEIGHT, config.FPS),
                (640, 480, 15),
                (640, 480, 30),
                (848, 480, 15),
                (848, 480, 30),
                (1280, 720, 15),
            ]
            started = False
            last_err = None
            for w, h, fps in candidates:
                try:
                    cfg = rs.config()
                    cfg.enable_stream(rs.stream.color, w, h, rs.format.bgr8, fps)
                    # Keep only 1 frame in queue so we never show a stale image
                    cfg.resolve(rs.pipeline_wrapper(self.pipeline)) if False else None
                    self.pipeline.start(cfg)
                    print("[Camera] RealSense color %dx%d @ %d fps" % (w, h, fps))
                    started = True
                    break
                except RuntimeError as e:
                    last_err = e
                    continue

            if not started:
                raise RuntimeError(
                    "RealSense: no supported color stream found. Last error: %s" % last_err
                )

    def get_frames(self):
        if self.use_webcam:
            # Drop buffered frames so we always get the newest
            for _ in range(2):
                self.cap.grab()
            ok, frame = self.cap.read()
            return (frame, None) if ok else (None, None)

        try:
            frames = self.pipeline.wait_for_frames(timeout_ms=1000)
            # Drain queue → always use the newest frameset
            while True:
                extra = self.pipeline.poll_for_frames()
                if not extra:
                    break
                frames = extra
            color = frames.get_color_frame()
            if not color:
                return None, None
            return np.asanyarray(color.get_data()), None
        except Exception:
            return None, None

    def stop(self):
        if self.cap is not None:
            self.cap.release()
        if self.pipeline is not None:
            try:
                self.pipeline.stop()
            except Exception:
                pass
