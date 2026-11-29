#!/usr/bin/env python3
"""Save /map to PGM + YAML (no Nav2 required)."""

from __future__ import print_function

import argparse
import os
import sys
import time

import numpy as np
import rclpy
from nav_msgs.msg import OccupancyGrid
from rclpy.node import Node


class MapSaver(Node):
    def __init__(self, out_prefix, timeout_sec=20.0):
        super().__init__("map_saver_once")
        self.out_prefix = out_prefix
        self.timeout_sec = timeout_sec
        self.done = False
        self.create_subscription(OccupancyGrid, "/map", self.on_map, 1)
        self.get_logger().info("Waiting for /map...")

    def on_map(self, msg):
        if self.done:
            return
        w = int(msg.info.width)
        h = int(msg.info.height)
        res = float(msg.info.resolution)
        ox = float(msg.info.origin.position.x)
        oy = float(msg.info.origin.position.y)
        data = np.array(msg.data, dtype=np.int16).reshape((h, w))
        pgm = np.full((h, w), 205, dtype=np.uint8)
        pgm[data == 0] = 254
        pgm[data >= 50] = 0
        pgm[data < 0] = 205
        pgm = np.flipud(pgm)
        folder = os.path.dirname(self.out_prefix)
        if folder and not os.path.isdir(folder):
            os.makedirs(folder)
        with open(self.out_prefix + ".pgm", "wb") as f:
            f.write(("P5\n%d %d\n255\n" % (w, h)).encode("ascii"))
            f.write(pgm.tobytes())
        with open(self.out_prefix + ".yaml", "w") as f:
            f.write(
                "image: %s.pgm\nresolution: %.6f\norigin: [%.6f, %.6f, 0.0]\n"
                "negate: 0\noccupied_thresh: 0.65\nfree_thresh: 0.25\n"
                % (os.path.basename(self.out_prefix), res, ox, oy))
        self.get_logger().info("Saved %s (%dx%d)" % (self.out_prefix, w, h))
        self.done = True


def main(args=None):
    p = argparse.ArgumentParser()
    p.add_argument("-f", "--file", default=os.path.expanduser("~/maps/inspection_map"))
    p.add_argument("--timeout", type=float, default=20.0)
    a = p.parse_args(args=args)
    rclpy.init()
    node = MapSaver(os.path.expanduser(a.file), a.timeout)
    t0 = time.time()
    try:
        while rclpy.ok() and not node.done and time.time() - t0 < a.timeout:
            rclpy.spin_once(node, timeout_sec=0.2)
        if not node.done:
            node.get_logger().error("No /map — is SLAM running?")
            sys.exit(1)
    finally:
        node.destroy_node()
        try:
            rclpy.shutdown()
        except Exception:
            pass


if __name__ == "__main__":
    main()
