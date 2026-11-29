import csv
import json
import os
import time
from datetime import datetime

import cv2
import rclpy
from rclpy.node import Node
from std_msgs.msg import String

from . import config
from .camera import RealSenseCamera
from .controller import AdaptiveController, ACTION_NO_FRAME
from .detector import DefectDetector
from .preprocess import ImagePreprocessor
from .quality import ImageQuality
from .dashboard_client import DashboardClient


class InspectionNode(Node):
    def __init__(self):
        super().__init__('inspection_node')
        self.pub = self.create_publisher(String, config.ACTION_TOPIC, 10)
        self.defect_map_pub = self.create_publisher(String, '/inspection/defect_map', 10)
        self.camera = RealSenseCamera()
        self.quality = ImageQuality()
        self.detector = DefectDetector()
        self.controller = AdaptiveController()
        self.preprocessor = ImagePreprocessor()
        self.dashboard = DashboardClient()
        self.frame_count = 0
        self.last_detection = self.detector.last_result
        self.last_quality = self.quality.measure(None)
        self.last_time = time.time()
        self.fps = 0.0
        self.log_file = None
        self.log_writer = None
        self._window_ready = False

        if config.LOG_TO_FILE:
            self.log_file = open(config.LOG_FILENAME, 'w', newline='')
            self.log_writer = csv.writer(self.log_file)
            self.log_writer.writerow([
                'frame', 'timestamp', 'quality', 'blur', 'contrast', 'brightness',
                'max_conf', 'inference_ms', 'action', 'fps', 'n_boxes'
            ])

        if config.SHOW_CV_WINDOW:
            try:
                cv2.namedWindow(config.CV_WINDOW_NAME, cv2.WINDOW_NORMAL)
                cv2.resizeWindow(config.CV_WINDOW_NAME, config.WIDTH, config.HEIGHT)
                self._window_ready = True
                self.get_logger().info('OpenCV window: %s' % config.CV_WINDOW_NAME)
            except Exception as exc:
                self.get_logger().warning('Cannot create OpenCV window: %s' % exc)

        self.timer = self.create_timer(1.0 / float(config.FPS), self.tick)
        self.get_logger().info('Inspection node started (dashboard=%s, cv_window=%s)' % (
            config.ENABLE_DASHBOARD, config.SHOW_CV_WINDOW))

    def publish_action(self, action):
        msg = String()
        msg.data = action
        self.pub.publish(msg)

    def tick(self):
        color, _ = self.camera.get_frames()
        if color is None:
            self.publish_action(ACTION_NO_FRAME)
            return

        self.frame_count += 1
        processed = self.preprocessor.process(color)
        quality = self.quality.measure(processed)
        self.last_quality = quality

        if self.frame_count % config.DETECT_EVERY_N_FRAMES == 0:
            self.last_detection = self.detector.detect(processed)

        action = self.controller.decide(quality, self.last_detection)
        self.publish_action(action)

        # Annotate frame for display + dashboard
        annotated = processed
        if config.DRAW_BOXES or config.DRAW_HUD:
            annotated = self.detector.draw_detections(
                processed, self.last_detection, quality, action, self.fps)

        # OpenCV window on the Jetson desktop / HDMI
        if self._window_ready and annotated is not None:
            try:
                cv2.imshow(config.CV_WINDOW_NAME, annotated)
                key = cv2.waitKey(1) & 0xFF
                if key == ord('q') or key == 27:
                    self.get_logger().info('Quit key pressed – shutting down')
                    raise KeyboardInterrupt
            except Exception:
                self._window_ready = False

        # Publish defect markers for the map
        try:
            boxes = (self.last_detection or {}).get("boxes") or []
            for b in boxes:
                conf = float(b.get("conf", 0))
                if conf >= getattr(config, "CONFIDENCE_HIGH", 0.8):
                    payload = {
                        "label": b.get("label", "defect"),
                        "conf": conf,
                        "x": 0.0,
                        "y": 0.0,
                        "use_robot_pose": True,
                    }
                    self.defect_map_pub.publish(String(data=json.dumps(payload)))
        except Exception:
            pass

        self.dashboard.send(
            annotated, self.last_detection, quality, action,
            self.frame_count, fps=self.fps)

        now = time.time()
        self.fps = 0.9 * self.fps + 0.1 / max(now - self.last_time, 1e-6)
        self.last_time = now

        if self.frame_count % config.PRINT_EVERY_N_FRAMES == 0:
            n = len(self.last_detection.get('boxes') or [])
            self.get_logger().info(
                'frame=%d quality=%d conf=%.2f boxes=%d action=%s fps=%.1f' % (
                    self.frame_count, quality['score'],
                    self.last_detection['max_confidence'], n, action, self.fps))

        if self.log_writer:
            d = self.last_detection
            self.log_writer.writerow([
                self.frame_count, datetime.now().isoformat(timespec='milliseconds'),
                quality['score'], quality['blur'], quality['contrast'], quality['brightness'],
                d['max_confidence'], d['inference_ms'], action, round(self.fps, 1),
                len(d.get('boxes') or []),
            ])
            self.log_file.flush()

    def destroy_node(self):
        try:
            self.camera.stop()
        except Exception:
            pass
        try:
            self.dashboard.close()
        except Exception:
            pass
        if self._window_ready:
            try:
                cv2.destroyAllWindows()
            except Exception:
                pass
        if self.log_file:
            try:
                self.log_file.close()
            except Exception:
                pass
        return super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = InspectionNode()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            node.destroy_node()
        try:
            cv2.destroyAllWindows()
        except Exception:
            pass
        rclpy.shutdown()
