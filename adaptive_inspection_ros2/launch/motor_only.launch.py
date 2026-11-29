from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        Node(
            package='adaptive_inspection_ros2',
            node_executable='motor_driver_node',
            node_name='motor_driver_node',
            output='screen',
        )
    ])
