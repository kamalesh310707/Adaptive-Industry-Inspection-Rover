#!/usr/bin/env python3
"""Laser-scan odometry: estimates motion from consecutive /scan messages.
Publishes /odom and TF odom→base_link so slam_toolbox can map while moving.
Publishes zero odom on a timer from startup so TF exists before first scan.
"""

from __future__ import print_function

import math

import numpy as np
import rclpy
from geometry_msgs.msg import TransformStamped, Quaternion
from nav_msgs.msg import Odometry
from rclpy.node import Node
from sensor_msgs.msg import LaserScan
from tf2_ros import TransformBroadcaster


def yaw_to_quat(yaw):
    q = Quaternion()
    q.z = math.sin(yaw * 0.5)
    q.w = math.cos(yaw * 0.5)
    return q


def scan_to_xy(scan, max_range=8.0):
    ranges = np.array(scan.ranges, dtype=np.float32)
    n = len(ranges)
    angles = scan.angle_min + np.arange(n, dtype=np.float32) * scan.angle_increment
    valid = np.isfinite(ranges) & (ranges > 0.15) & (ranges < max_range)
    r = ranges[valid]
    a = angles[valid]
    x = r * np.cos(a)
    y = r * np.sin(a)
    return np.column_stack([x, y])


def estimate_motion(prev_xy, curr_xy):
    if prev_xy is None or len(prev_xy) < 20 or len(curr_xy) < 20:
        return 0.0, 0.0, 0.0

    step_p = max(1, len(prev_xy) // 80)
    step_c = max(1, len(curr_xy) // 80)
    p = prev_xy[::step_p]
    c = curr_xy[::step_c]

    cc = c.mean(axis=0)
    best_yaw = 0.0
    best_score = 1e9
    best_shift = np.zeros(2, dtype=np.float32)

    for yaw_deg in range(-25, 26, 2):
        yaw = math.radians(yaw_deg)
        cos_a, sin_a = math.cos(yaw), math.sin(yaw)
        pr = np.empty_like(p)
        pr[:, 0] = cos_a * p[:, 0] - sin_a * p[:, 1]
        pr[:, 1] = sin_a * p[:, 0] + cos_a * p[:, 1]
        prc = pr.mean(axis=0)
        shift = cc - prc
        score = np.linalg.norm(shift) + abs(yaw) * 0.05
        if score < best_score:
            best_score = score
            best_yaw = yaw
            best_shift = shift

    dx, dy = float(best_shift[0]), float(best_shift[1])
    return -dx, -dy, -best_yaw


class LaserOdom(Node):
    def __init__(self):
        super().__init__('laser_odom')
        self.x = 0.0
        self.y = 0.0
        self.yaw = 0.0
        self.prev_xy = None

        self.pub = self.create_publisher(Odometry, '/odom', 10)
        self.tf_broadcaster = TransformBroadcaster(self)
        self.sub = self.create_subscription(LaserScan, '/scan', self.on_scan, 5)

        # Publish TF / odom at 20 Hz from t=0 so SLAM never starts without odom→base_link
        self.create_timer(0.05, self.on_timer)
        self.get_logger().info('Laser odometry started (scan-to-scan + timer TF)')

    def on_timer(self):
        self.publish(self.get_clock().now().to_msg())

    def on_scan(self, msg):
        curr = scan_to_xy(msg)
        if self.prev_xy is not None and len(curr) > 20:
            dx, dy, dyaw = estimate_motion(self.prev_xy, curr)
            dx = max(-0.3, min(0.3, dx))
            dy = max(-0.3, min(0.3, dy))
            dyaw = max(-0.4, min(0.4, dyaw))

            cos_y = math.cos(self.yaw)
            sin_y = math.sin(self.yaw)
            self.x += cos_y * dx - sin_y * dy
            self.y += sin_y * dx + cos_y * dy
            self.yaw += dyaw
            self.yaw = math.atan2(math.sin(self.yaw), math.cos(self.yaw))

        self.prev_xy = curr
        self.publish(msg.header.stamp)

    def publish(self, stamp):
        odom = Odometry()
        odom.header.stamp = stamp
        odom.header.frame_id = 'odom'
        odom.child_frame_id = 'base_link'
        odom.pose.pose.position.x = self.x
        odom.pose.pose.position.y = self.y
        odom.pose.pose.orientation = yaw_to_quat(self.yaw)
        self.pub.publish(odom)

        t = TransformStamped()
        t.header.stamp = stamp
        t.header.frame_id = 'odom'
        t.child_frame_id = 'base_link'
        t.transform.translation.x = self.x
        t.transform.translation.y = self.y
        t.transform.rotation = yaw_to_quat(self.yaw)
        self.tf_broadcaster.sendTransform(t)


def main(args=None):
    rclpy.init(args=args)
    node = LaserOdom()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
