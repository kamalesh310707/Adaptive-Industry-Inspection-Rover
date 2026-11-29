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

        # Laser odometry (motion from lidar — required to map while driving)
        Node(
            package='adaptive_inspection_ros2',
            node_executable='laser_odom',
            node_name='laser_odom',
            output='screen'
        ),

        # base_link → laser
        Node(
            package='tf2_ros',
            node_executable='static_transform_publisher',
            node_name='base_to_laser',
            arguments=['0', '0', '0.15', '0', '0', '0', 'base_link', 'laser'],
            output='screen'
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
                'max_laser_range': 12.0,
                'minimum_travel_distance': 0.05,
                'minimum_travel_heading': 0.05,
                'transform_timeout': 0.5,
                'tf_buffer_duration': 30.0,
            }],
            output='screen'
        ),

        # Map → dashboard
        Node(
            package='adaptive_inspection_ros2',
            node_executable='map_dashboard_bridge',
            node_name='map_dashboard_bridge',
            output='screen'
        ),

        # Dashboard
        Node(
            package='adaptive_inspection_ros2',
            node_executable='dashboard_server',
            node_name='dashboard_server',
            output='screen'
        ),
    ])
