"""Forward AI text from the server ROS 2 topic to a dedicated Zenoh key."""

import json

import rclpy
from rclpy.node import Node
from rclpy.executors import ExternalShutdownException
from std_msgs.msg import String
import zenoh


class ServerSendText(Node):
    def __init__(self):
        super().__init__('server_send_text')
        self.declare_parameter('endpoint', 'tcp/127.0.0.1:7447')
        self.declare_parameter('input_topic', '/robot_01/ai/text')
        self.declare_parameter('zenoh_key', 'nvidia/nodes/client/inbox/ai_text')

        endpoint = self.get_parameter('endpoint').value
        input_topic = self.get_parameter('input_topic').value
        zenoh_key = self.get_parameter('zenoh_key').value

        config = zenoh.Config.from_json5(json.dumps({
            'mode': 'client',
            'connect': {'endpoints': [endpoint]},
            'scouting': {'multicast': {'enabled': False}},
        }))

        self.session = None
        self.publisher = None
        try:
            self.session = zenoh.open(config)
            self.publisher = self.session.declare_publisher(
                zenoh_key,
                congestion_control=zenoh.CongestionControl.BLOCK,
                reliability=zenoh.Reliability.RELIABLE,
            )
            self.subscription = self.create_subscription(
                String, input_topic, self.on_text, 10
            )
        except Exception:
            self.close_zenoh()
            self.destroy_node()
            raise

        self.get_logger().info(f'Zenoh router: {endpoint}')
        self.get_logger().info(f'ROS 2 input: {input_topic}')
        self.get_logger().info(f'Zenoh output: {zenoh_key}')

    def on_text(self, msg):
        if not msg.data.strip():
            return
        payload = msg.data.encode('utf-8')
        try:
            self.publisher.put(payload)
            self.get_logger().info(f'Published AI text to Zenoh ({len(payload)} bytes)')
        except Exception as exc:
            self.get_logger().error(f'Zenoh publish failed: {exc}')

    def close_zenoh(self):
        if self.publisher is not None:
            try:
                self.publisher.undeclare()
            except Exception as exc:
                self.get_logger().warn(f'Publisher cleanup: {exc}')
            self.publisher = None
        if self.session is not None:
            try:
                self.session.close()
            except Exception as exc:
                self.get_logger().warn(f'Session cleanup: {exc}')
            self.session = None


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = ServerSendText()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.close_zenoh()
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
