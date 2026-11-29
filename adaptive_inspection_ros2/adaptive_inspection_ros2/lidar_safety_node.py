#!/usr/bin/env python3
"""LiDAR safety with hysteresis, recovery cooldown, and chassis filtering."""

from __future__ import print_function

import math
import time

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import LaserScan
from std_msgs.msg import String

from . import config


def sector_stats(ranges, angle_min, angle_inc, a0, a1, range_min, range_max):
    n = len(ranges)
    if n < 2 or angle_inc == 0.0:
        return float("inf"), 0
    i0 = int(math.floor((a0 - angle_min) / angle_inc))
    i1 = int(math.ceil((a1 - angle_min) / angle_inc))
    if i0 > i1:
        i0, i1 = i1, i0
    i0 = max(0, min(n - 1, i0))
    i1 = max(0, min(n - 1, i1))
    best = float("inf")
    count = 0
    for i in range(i0, i1 + 1):
        r = float(ranges[i])
        if math.isnan(r) or math.isinf(r):
            continue
        if r < range_min or r > range_max:
            continue
        if r < best:
            best = r
        count += 1
    return best, count


class LidarSafetyNode(Node):
    def __init__(self):
        super().__init__("lidar_safety_node")
        self.enabled = bool(getattr(config, "LIDAR_SAFETY_ENABLED", True))
        self.stop_d = float(getattr(config, "LIDAR_STOP_DISTANCE_M", 0.35))
        self.slow_d = float(getattr(config, "LIDAR_SLOW_DISTANCE_M", 0.65))
        self.front_deg = float(getattr(config, "LIDAR_FRONT_ANGLE_DEG", 30.0))
        self.side_deg = float(getattr(config, "LIDAR_SIDE_ANGLE_DEG", 70.0))
        self.range_min_use = float(getattr(config, "LIDAR_RANGE_MIN_M", 0.28))
        self.smart_turn = bool(getattr(config, "LIDAR_SMART_TURN", True))
        self.recovery = bool(getattr(config, "LIDAR_RECOVERY_ENABLED", True))
        self.recovery_hold_s = float(getattr(config, "LIDAR_RECOVERY_HOLD_SEC", 0.9))
        self.recovery_cooldown_s = float(
            getattr(config, "LIDAR_RECOVERY_COOLDOWN_SEC", 2.5))
        self.min_valid = int(getattr(config, "LIDAR_MIN_VALID_BEAMS", 4))
        self.fail_safe = bool(getattr(config, "LIDAR_FAIL_SAFE", True))
        self.sides_affect_forward = bool(
            getattr(config, "LIDAR_SIDES_AFFECT_FORWARD", False))
        topic = str(getattr(config, "LIDAR_OVERRIDE_TOPIC", "/inspection/lidar_override"))
        cam_topic = str(getattr(config, "ACTION_TOPIC", "/inspection/action"))

        self.camera_action = "NORMAL SPEED"
        self.front_min = float("inf")
        self.left_min = float("inf")
        self.right_min = float("inf")
        self.scan_ok = False
        self.last_scan_time = 0.0
        self.scan_timeout = float(getattr(config, "LIDAR_SCAN_TIMEOUT_SEC", 1.0))

        self.recover_mode = None
        self.recover_until = 0.0
        self.recover_cooldown_until = 0.0

        # Hysteresis state for slow zone (enter/exit different thresholds)
        self.in_slow_zone = False

        self.pub = self.create_publisher(String, topic, 10)
        self.create_subscription(LaserScan, "/scan", self.on_scan, 5)
        self.create_subscription(String, cam_topic, self.on_camera, 10)
        self.create_timer(0.05, self.on_timer)

        self._last_log_override = None
        self._last_log_time = 0.0

        if self.enabled:
            self.get_logger().info(
                "LiDAR safety ENABLED stop=%.2fm slow=%.2fm front=+/-%.0f deg "
                "min_range=%.2fm cooldown=%.1fs fail_safe=%s" % (
                    self.stop_d, self.slow_d, self.front_deg,
                    self.range_min_use, self.recovery_cooldown_s, self.fail_safe))
        else:
            self.get_logger().warn("LiDAR safety DISABLED")

    def on_camera(self, msg):
        self.camera_action = (msg.data or "").strip().upper() or "NORMAL SPEED"

    def on_scan(self, msg):
        rmax = float(msg.range_max) if msg.range_max > 0.1 else 12.0
        rmin = max(self.range_min_use, float(msg.range_min) if msg.range_min > 0 else 0.05)
        front = math.radians(self.front_deg)
        side = math.radians(self.side_deg)

        f_min, f_n = sector_stats(
            msg.ranges, msg.angle_min, msg.angle_increment, -front, front, rmin, rmax)
        l_min, l_n = sector_stats(
            msg.ranges, msg.angle_min, msg.angle_increment, front, side, rmin, rmax)
        r_min, r_n = sector_stats(
            msg.ranges, msg.angle_min, msg.angle_increment, -side, -front, rmin, rmax)

        self.front_min = f_min if f_n >= self.min_valid else float("inf")
        self.left_min = l_min if l_n >= self.min_valid else float("inf")
        self.right_min = r_min if r_n >= self.min_valid else float("inf")
        self.scan_ok = True
        self.last_scan_time = time.monotonic()

    def _in_recovery(self):
        return self.recover_mode is not None and time.monotonic() < self.recover_until

    def _can_start_recovery(self):
        return time.monotonic() >= self.recover_cooldown_until

    def _start_recovery(self, mode):
        now = time.monotonic()
        self.recover_mode = mode
        self.recover_until = now + self.recovery_hold_s
        # Cooldown starts after hold ends
        self.recover_cooldown_until = self.recover_until + self.recovery_cooldown_s
        self.get_logger().warn(
            "RECOVERY -> %s for %.1fs (cooldown until +%.1fs)" % (
                mode, self.recovery_hold_s, self.recovery_cooldown_s))

    def decide(self):
        if not self.enabled:
            return ""

        now = time.monotonic()

        # Missing / stale scan
        if (not self.scan_ok) or (now - self.last_scan_time > self.scan_timeout):
            self.recover_mode = None
            self.in_slow_zone = False
            if self.fail_safe:
                return "STOP"
            return ""

        # Active recovery holds
        if self._in_recovery():
            return self.recover_mode

        # Clear finished recovery
        if self.recover_mode is not None:
            self.recover_mode = None

        cam = self.camera_action
        f = self.front_min
        L = self.left_min
        R = self.right_min

        # ----- Hard front obstacle -----
        if f < self.stop_d:
            if self.recovery and self._can_start_recovery():
                # Prefer turn toward more open side; reverse only if both sides tight
                open_L = L if L < 50 else 99.0
                open_R = R if R < 50 else 99.0
                if open_L < self.slow_d and open_R < self.slow_d:
                    self._start_recovery("REVERSE")
                    return "REVERSE"
                if open_L >= open_R:
                    self._start_recovery("TURN LEFT")
                    return "TURN LEFT"
                self._start_recovery("TURN RIGHT")
                return "TURN RIGHT"
            return "STOP"

        # ----- Smart turn: only when camera is turning -----
        if self.smart_turn and cam in ("TURN LEFT", "TURN RIGHT"):
            if cam == "TURN LEFT" and L < self.stop_d:
                if R > L and R > self.stop_d:
                    return "TURN RIGHT"
                return "STOP"
            if cam == "TURN RIGHT" and R < self.stop_d:
                if L > R and L > self.stop_d:
                    return "TURN LEFT"
                return "STOP"

        # ----- Soft slow zone with hysteresis -----
        # Enter slow when front < slow_d; exit only when front > slow_d + 0.12
        enter = self.slow_d
        exit_d = self.slow_d + 0.12
        if self.in_slow_zone:
            if f > exit_d:
                self.in_slow_zone = False
        else:
            if f < enter:
                self.in_slow_zone = True

        if self.in_slow_zone:
            # Do not override if camera already stopping / no frame
            if cam in ("STOP", "NO FRAME"):
                return ""
            # Let camera keep turning if that side is still open
            if cam in ("TURN LEFT", "TURN RIGHT"):
                side_ok = (L if cam == "TURN LEFT" else R) > self.stop_d
                if side_ok:
                    return ""
                return "STOP"
            # Forward motion only → ask for slow
            if cam in ("NORMAL SPEED", "SLOW DOWN"):
                return "SLOW DOWN"
            return "SLOW DOWN"

        # Optional: sides never force forward stop (default off)
        if self.sides_affect_forward:
            if min(L, R) < self.stop_d and cam in ("NORMAL SPEED", "SLOW DOWN"):
                return "SLOW DOWN"

        return ""

    def on_timer(self):
        ov = self.decide()
        msg = String()
        msg.data = ov
        self.pub.publish(msg)

        now = time.monotonic()
        # Log at most once per second unless override changes
        if ov != self._last_log_override or (now - self._last_log_time > 1.0):
            if ov or self._last_log_override:
                def fmt(x):
                    return x if x < 50 else -1.0
                self.get_logger().info(
                    "override=%-12s front=%.2f L=%.2f R=%.2f cam=%s" % (
                        ov if ov else "PASS",
                        fmt(self.front_min), fmt(self.left_min), fmt(self.right_min),
                        self.camera_action))
            self._last_log_override = ov
            self._last_log_time = now


def main(args=None):
    rclpy.init(args=args)
    node = LidarSafetyNode()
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
