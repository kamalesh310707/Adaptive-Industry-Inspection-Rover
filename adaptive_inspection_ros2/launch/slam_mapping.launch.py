from launch import LaunchDescription
from launch_ros.actions import Node

def generate_launch_description():
    return LaunchDescription([

        # RPLidar
        Node(
            package='rplidar_ros',
            node_executable='rplidar_node',
            node_name='rplidar_node',
            parameters=[{
                'serial_port': '/dev/ttyUSB0',
                'serial_baudrate': 115200,
                'frame_id': 'laser',
                'inverted': False,
                'angle_compensate': True,
            }],
            output='screen'
        ),

        # Temporary: odom → base_link (static for now)
        Node(
            package='tf2_ros',
            node_executable='static_transform_publisher',
            node_name='odom_to_base',
            arguments=['0', '0', '0', '0', '0', '0', 'odom', 'base_link']
        ),

        # base_link → laser
        Node(
            package='tf2_ros',
            node_executable='static_transform_publisher',
            node_name='base_to_laser',
            arguments=['0', '0', '0.1', '0', '0', '0', 'base_link', 'laser']
        ),

        # Slam Toolbox
        Node(
            package='slam_toolbox',
            node_executable='async_slam_toolbox_node',
            node_name='slam_toolbox',
            parameters=[{
                'use_sim_time': False,
                'odom_frame': 'odom',
                'map_frame': 'map',
                'base_frame': 'base_link',
                'scan_topic': '/scan',
                'mode': 'mapping',
            }],
            output='screen'
        ),
    ])
