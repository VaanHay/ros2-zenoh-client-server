"""Receive AI text over Zenoh and publish it to a Client ROS 2 topic."""

import json

import rclpy
from rclpy.node import Node
from rclpy.executors import ExternalShutdownException
from std_msgs.msg import String
import zenoh


class ClientReceiveText(Node):
    def __init__(self):
        super().__init__('client_receive_text')

        self.declare_parameter('endpoint', 'tcp/100.102.129.71:7447')
        self.declare_parameter('zenoh_key', 'nvidia/nodes/client/inbox/ai_text')
        self.declare_parameter('output_topic', '/robot_01/ai/text/received')

        endpoint = self.get_parameter('endpoint').value
        zenoh_key = self.get_parameter('zenoh_key').value
        output_topic = self.get_parameter('output_topic').value

        self.session = None
        self.subscriber = None
        self.closing = False

        try:
            self.publisher = self.create_publisher(
                String, output_topic, 10
            )

            config = zenoh.Config.from_json5(json.dumps({
                'mode': 'client',
                'connect': {'endpoints': [endpoint]},
                'scouting': {'multicast': {'enabled': False}},
            }))

            self.session = zenoh.open(config)

            self.subscriber = self.session.declare_subscriber(
                zenoh_key, self.on_text
            )

        except Exception:
            self.close_zenoh()
            self.destroy_node()
            raise

        self.get_logger().info(f'Zenoh router: {endpoint}')
        self.get_logger().info(f'Zenoh input: {zenoh_key}')
        self.get_logger().info(f'ROS 2 output: {output_topic}')

    def on_text(self, sample):
        if self.closing:
            return

        try:
            payload = sample.payload.to_bytes()
            text = payload.decode('utf-8')

            if not text.strip():
                return

            if self.closing or not rclpy.ok():
                return

            # Publish text to ROS 2
            msg = String()
            msg.data = text
            self.publisher.publish(msg)

            self.get_logger().info(
                f'Received AI text from Zenoh ({len(payload)} bytes)'
            )

            # Display AI response on terminal
            print(
                "\n" + "=" * 60 + "\n"
                "AI RESPONSE FROM SERVER\n"
                + "=" * 60 + "\n"
                + text + "\n"
                + "=" * 60 + "\n",
                flush=True
            )

        except Exception as exc:
            if not self.closing and rclpy.ok():
                self.get_logger().error(f'Text receive failed: {exc}')

    def close_zenoh(self):
        self.closing = True

        if self.subscriber is not None:
            try:
                self.subscriber.undeclare()
            except Exception as exc:
                self.get_logger().warn(f'Subscriber cleanup: {exc}')

            self.subscriber = None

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
        node = ClientReceiveText()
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