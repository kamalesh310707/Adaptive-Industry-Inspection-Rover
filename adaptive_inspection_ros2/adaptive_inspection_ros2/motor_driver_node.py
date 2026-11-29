#!/usr/bin/env python3
"""Motor node: camera action + optional LiDAR override."""

from __future__ import print_function

import time

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

from . import config
from .config import ACTION_TOPIC
from .motor_driver import DirectMotorDriver


class MotorDriverNode(Node):
    def __init__(self):
        super().__init__("motor_driver_node")
        self.driver = DirectMotorDriver()
        self.camera_action = "STOP"
        self.lidar_override = ""
        self.lidar_override_time = 0.0
        self.last_applied = None
        self.lidar_enabled = bool(getattr(config, "LIDAR_SAFETY_ENABLED", False))
        self.override_topic = str(
            getattr(config, "LIDAR_OVERRIDE_TOPIC", "/inspection/lidar_override"))
        self.override_timeout = float(
            getattr(config, "LIDAR_OVERRIDE_TIMEOUT_SEC", 0.4))

        self.create_subscription(String, ACTION_TOPIC, self.on_camera, 10)
        if self.lidar_enabled:
            self.create_subscription(String, self.override_topic, self.on_lidar, 10)
            self.get_logger().info(
                "Motors: camera(%s) + LiDAR override(%s)" % (
                    ACTION_TOPIC, self.override_topic))
        else:
            self.get_logger().info("Motors: camera only on %s" % ACTION_TOPIC)
        self.create_timer(0.05, self.on_timer)

    def on_camera(self, msg):
        self.camera_action = (msg.data or "").strip().upper() or "STOP"
        self._apply()

    def on_lidar(self, msg):
        self.lidar_override = (msg.data or "").strip().upper()
        self.lidar_override_time = time.monotonic()
        self._apply()

    def _final_action(self):
        if not self.lidar_enabled:
            return self.camera_action
        age = time.monotonic() - self.lidar_override_time
        if age <= self.override_timeout and self.lidar_override:
            return self.lidar_override
        return self.camera_action

    def _apply(self):
        action = self._final_action()
        if action != self.last_applied:
            self.get_logger().info(
                "motor=%s (cam=%s lidar=%s)" % (
                    action, self.camera_action, self.lidar_override or "-"))
            self.last_applied = action
        self.driver.apply_action(action)

    def on_timer(self):
        self.driver.watchdog()
        self._apply()

    def destroy_node(self):
        try:
            self.driver.close()
        except Exception:
            pass
        return super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = MotorDriverNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        try:
            rclpy.shutdown()
        except Exception:
            pass


if __name__ == "__main__":
    main()
