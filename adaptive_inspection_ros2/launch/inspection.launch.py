from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    # ROS 2 Eloquent uses node_executable / node_name (executable / name are Foxy+).
    return LaunchDescription([
        Node(
            package='adaptive_inspection_ros2',
            node_executable='dashboard_server',
            node_name='dashboard_server',
            output='screen',
        ),
        Node(
            package='adaptive_inspection_ros2',
            node_executable='motor_driver_node',
            node_name='motor_driver_node',
            output='screen',
        ),
        Node(
            package='adaptive_inspection_ros2',
            node_executable='inspection_node',
            node_name='inspection_node',
            output='screen',
        ),
    ])
