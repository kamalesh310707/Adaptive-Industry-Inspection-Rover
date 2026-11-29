"""Start order: LiDAR → camera → motors."""

from launch import LaunchDescription
from launch.actions import TimerAction, SetEnvironmentVariable, LogInfo
from launch_ros.actions import Node


def generate_launch_description():
    unbuf = SetEnvironmentVariable("PYTHONUNBUFFERED", "1")

    lidar = Node(
        package="rplidar_ros",
        node_executable="rplidar_node",
        node_name="rplidar_node",
        parameters=[{
            "serial_port": "/dev/ttyUSB0",
            "serial_baudrate": 115200,
            "frame_id": "laser",
            "inverted": False,
            "angle_compensate": True,
        }],
        output="screen",
    )

    base_to_laser = Node(
        package="tf2_ros",
        node_executable="static_transform_publisher",
        node_name="base_to_laser",
        arguments=["0", "0", "0.15", "0", "0", "0", "base_link", "laser"],
        output="log",
    )

    laser_odom = Node(
        package="adaptive_inspection_ros2",
        node_executable="laser_odom",
        node_name="laser_odom",
        output="screen",
    )

    dashboard = Node(
        package="adaptive_inspection_ros2",
        node_executable="dashboard_server",
        node_name="dashboard_server",
        output="screen",
    )

    inspection = Node(
        package="adaptive_inspection_ros2",
        node_executable="inspection_node",
        node_name="inspection_node",
        output="screen",
        prefix="stdbuf -oL -eL",
    )

    motors = Node(
        package="adaptive_inspection_ros2",
        node_executable="motor_driver_node",
        node_name="motor_driver_node",
        output="screen",
        prefix="stdbuf -oL -eL",
    )

    lidar_safety = Node(
        package="adaptive_inspection_ros2",
        node_executable="lidar_safety_node",
        node_name="lidar_safety_node",
        output="screen",
        prefix="stdbuf -oL -eL",
    )

    slam = Node(
        package="slam_toolbox",
        node_executable="async_slam_toolbox_node",
        node_name="slam_toolbox",
        parameters=[{
            "use_sim_time": False,
            "odom_frame": "odom",
            "map_frame": "map",
            "base_frame": "base_link",
            "scan_topic": "/scan",
            "mode": "mapping",
            "max_laser_range": 12.0,
            "minimum_travel_distance": 0.12,
            "minimum_travel_heading": 0.12,
            "transform_timeout": 1.0,
            "tf_buffer_duration": 30.0,
            "map_update_interval": 2.0,
        }],
        output="screen",
    )

    map_bridge = Node(
        package="adaptive_inspection_ros2",
        node_executable="map_dashboard_bridge",
        node_name="map_dashboard_bridge",
        output="screen",
        prefix="stdbuf -oL -eL",
    )

    return LaunchDescription([
        unbuf,

        # --- 1) LiDAR only at t=0 ---
        LogInfo(msg="[LAUNCH] 1/3 starting LiDAR"),
        lidar,
        base_to_laser,
        laser_odom,
        dashboard,

        # --- 2) Camera at t=8 s ---
        TimerAction(
            period=8.0,
            actions=[
                LogInfo(msg="[LAUNCH] 2/3 starting CAMERA (inspection)"),
                inspection,
            ],
        ),

        # --- 3) Motors at t=20 s (after camera has time to open) ---
        TimerAction(
            period=20.0,
            actions=[
                LogInfo(msg="[LAUNCH] 3/3 starting MOTORS"),
                motors,
            ],
        ),

        # Helpers after lidar is up; SLAM last
        TimerAction(period=10.0, actions=[lidar_safety]),
        TimerAction(period=25.0, actions=[slam, map_bridge]),
    ])
