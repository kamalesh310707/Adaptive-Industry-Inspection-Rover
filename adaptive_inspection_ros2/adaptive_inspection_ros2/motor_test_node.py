import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from .config import ACTION_TOPIC


class MotorTestNode(Node):
    def __init__(self):
        super().__init__('motor_test_node')
        self.pub = self.create_publisher(String, ACTION_TOPIC, 10)
        self.actions = ["NORMAL SPEED", "SLOW DOWN", "STOP"]
        self.i = 0
        self.timer = self.create_timer(3.0, self.tick)
        self.tick()

    def tick(self):
        msg = String()
        msg.data = self.actions[self.i % len(self.actions)]
        self.pub.publish(msg)
        self.get_logger().info('Published: %s' % msg.data)
        self.i += 1


def main(args=None):
    rclpy.init(args=args)
    node = MotorTestNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()
