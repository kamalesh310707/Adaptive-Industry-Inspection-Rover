#!/usr/bin/env python3
""" /map + robot pose (TF map→base_link) + defects → JPEG → WebSocket """

from __future__ import print_function

import base64
import json
import math
import threading
import time

import cv2
import numpy as np
import rclpy
from nav_msgs.msg import OccupancyGrid
from rclpy.node import Node
from std_msgs.msg import String
from tf2_ros import Buffer, TransformListener

try:
    import websocket
except ImportError:
    websocket = None

from . import config


class MapDashboardBridge(Node):
    def __init__(self):
        super().__init__('map_dashboard_bridge')
        self.ws = None
        self.connected = False
        self.lock = threading.Lock()
        self._stop = False
        self.min_interval = float(getattr(config, 'MAP_SEND_INTERVAL_SEC', 0.5))

        host = getattr(config, 'DASHBOARD_HOST', '127.0.0.1')
        if host in ('0.0.0.0', ''):
            host = '127.0.0.1'
        self.ws_host = host
        self.ws_port = int(getattr(config, 'DASHBOARD_WS_PORT', 5001))
        self.jpeg_quality = int(getattr(config, 'DASHBOARD_JPEG_QUALITY', 75))

        self.map_msg = None
        self.map_lock = threading.Lock()

        self.robot_x = 0.0
        self.robot_y = 0.0
        self.robot_yaw = 0.0
        self.have_pose = False

        self.defects = []
        self.defect_lock = threading.Lock()

        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)

        self.create_subscription(OccupancyGrid, '/map', self.on_map, 1)
        self.create_subscription(String, '/inspection/defect_map', self.on_defect, 10)

        # Push map + robot at ~2 Hz
        self.create_timer(0.5, self.timer_tick)

        if websocket is None:
            self.get_logger().error('Install websocket-client')
            return

        t = threading.Thread(target=self._reconnect_loop, daemon=True)
        t.start()
        self.get_logger().info(
            'Map bridge ready (TF pose) ws://%s:%d/ws' % (self.ws_host, self.ws_port))

    def _url(self):
        return 'ws://%s:%d/ws' % (self.ws_host, self.ws_port)

    def _reconnect_loop(self):
        while not self._stop and rclpy.ok():
            if not self.connected:
                try:
                    ws = websocket.WebSocket()
                    ws.connect(self._url(), timeout=2)
                    with self.lock:
                        if self.ws is not None:
                            try:
                                self.ws.close()
                            except Exception:
                                pass
                        self.ws = ws
                        self.connected = True
                    self.get_logger().info('Connected to dashboard WebSocket')
                except Exception:
                    with self.lock:
                        self.connected = False
                        self.ws = None
            time.sleep(2.0)

    def on_map(self, msg):
        with self.map_lock:
            self.map_msg = msg

    def update_pose_from_tf(self):
        """Robot pose in map frame from SLAM TF (works without /odom)."""
        try:
            t = self.tf_buffer.lookup_transform(
                'map', 'base_link', rclpy.time.Time())
            self.robot_x = t.transform.translation.x
            self.robot_y = t.transform.translation.y
            q = t.transform.rotation
            siny = 2.0 * (q.w * q.z + q.x * q.y)
            cosy = 1.0 - 2.0 * (q.y * q.y + q.z * q.z)
            self.robot_yaw = math.atan2(siny, cosy)
            self.have_pose = True
        except Exception:
            # map→odom may not exist yet at startup
            self.have_pose = False

    def on_defect(self, msg):
        try:
            d = json.loads(msg.data)
            if d.get('use_robot_pose') and self.have_pose:
                d['x'] = self.robot_x
                d['y'] = self.robot_y
            if 'x' not in d or 'y' not in d:
                return
            d['t'] = time.time()
            with self.defect_lock:
                self.defects.append(d)
                if len(self.defects) > 50:
                    self.defects = self.defects[-50:]
        except Exception:
            pass

    def world_to_pixel(self, wx, wy, info, img_h):
        res = info.resolution
        ox = info.origin.position.x
        oy = info.origin.position.y
        col = int((wx - ox) / res)
        row_from_bottom = int((wy - oy) / res)
        row = img_h - 1 - row_from_bottom
        return col, row

    def render(self):
        with self.map_lock:
            msg = self.map_msg
        if msg is None:
            return None

        w = int(msg.info.width)
        h = int(msg.info.height)
        if w < 2 or h < 2:
            return None

        data = np.array(msg.data, dtype=np.int8).reshape((h, w))
        img = np.full((h, w), 128, dtype=np.uint8)
        img[data == 0] = 255
        img[data >= 50] = 0
        img = np.flipud(img)
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)

        scale = 1
        if max(w, h) < 250:
            scale = max(2, 400 // max(w, h))
            img = cv2.resize(img, (w * scale, h * scale),
                             interpolation=cv2.INTER_NEAREST)

        info = msg.info

        if self.have_pose:
            col, row = self.world_to_pixel(self.robot_x, self.robot_y, info, h)
            col *= scale
            row *= scale
            if 0 <= col < img.shape[1] and 0 <= row < img.shape[0]:
                r = max(5, 4 * scale)
                cv2.circle(img, (col, row), r + 2, (255, 255, 255), -1)
                cv2.circle(img, (col, row), r, (0, 0, 255), -1)
                dx = int(14 * scale * math.cos(self.robot_yaw))
                dy = int(-14 * scale * math.sin(self.robot_yaw))
                cv2.arrowedLine(img, (col, row), (col + dx, row + dy),
                                (0, 255, 255), max(2, scale), tipLength=0.35)

        with self.defect_lock:
            defs = list(self.defects)
        for d in defs:
            try:
                col, row = self.world_to_pixel(
                    float(d['x']), float(d['y']), info, h)
                col *= scale
                row *= scale
                if 0 <= col < img.shape[1] and 0 <= row < img.shape[0]:
                    cv2.drawMarker(img, (col, row), (0, 255, 255),
                                   markerType=cv2.MARKER_CROSS,
                                   markerSize=max(10, 8 * scale),
                                   thickness=max(2, scale))
            except Exception:
                pass

        ok, buf = cv2.imencode(
            '.jpg', img,
            [int(cv2.IMWRITE_JPEG_QUALITY), self.jpeg_quality])
        if not ok:
            return None

        return {
            'type': 'map',
            'width': w,
            'height': h,
            'resolution': float(info.resolution),
            'origin_x': float(info.origin.position.x),
            'origin_y': float(info.origin.position.y),
            'robot_x': float(self.robot_x) if self.have_pose else None,
            'robot_y': float(self.robot_y) if self.have_pose else None,
            'n_defects': len(defs),
            'defect_list': [{'label': d.get('label','defect'), 'conf': float(d.get('conf',0)), 'x': float(d.get('x',0)), 'y': float(d.get('y',0))} for d in defs],
            'image': base64.b64encode(buf.tobytes()).decode('ascii'),
            'timestamp': time.time(),
        }

    def timer_tick(self):
        self.update_pose_from_tf()
        payload = self.render()
        if payload is None:
            return
        data_str = json.dumps(payload)
        with self.lock:
            if self.connected and self.ws is not None:
                try:
                    self.ws.send(data_str)
                except Exception:
                    self.connected = False
                    try:
                        self.ws.close()
                    except Exception:
                        pass
                    self.ws = None

    def destroy_node(self):
        self._stop = True
        with self.lock:
            if self.ws is not None:
                try:
                    self.ws.close()
                except Exception:
                    pass
                self.ws = None
            self.connected = False
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = MapDashboardBridge()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
