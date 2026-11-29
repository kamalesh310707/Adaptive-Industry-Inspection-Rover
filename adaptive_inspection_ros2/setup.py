from setuptools import setup
from glob import glob
import os

package_name = "adaptive_inspection_ros2"

setup(
    name=package_name,
    version="1.3.0",
    packages=[package_name],
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
        (os.path.join("share", package_name, "launch"), glob("launch/*.py")),
        (os.path.join("share", package_name, "models"), glob("models/*")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    entry_points={
        "console_scripts": [
            "inspection_node = adaptive_inspection_ros2.inspection_node:main",
            "motor_driver_node = adaptive_inspection_ros2.motor_driver_node:main",
            "motor_test_node = adaptive_inspection_ros2.motor_test_node:main",
            "dashboard_server = adaptive_inspection_ros2.dashboard_server:main",
            "fake_odom = adaptive_inspection_ros2.fake_odom:main",
            "map_dashboard_bridge = adaptive_inspection_ros2.map_dashboard_bridge:main",
            "laser_odom = adaptive_inspection_ros2.laser_odom:main",
            "lidar_safety_node = adaptive_inspection_ros2.lidar_safety_node:main",
            "map_saver_node = adaptive_inspection_ros2.map_io:main",
        ],
    },
)
