#!/usr/bin/env python3

import json
import subprocess
import uuid

import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class AIRequestNode(Node):

    def __init__(self):
        super().__init__('ai_request_node')

        self.declare_parameter(
            'session_key', 'agent:main:main'
        )

        self.session_key = self.get_parameter(
            'session_key'
        ).value

        self.subscription = self.create_subscription(
            String,
            '/robot_01/text/received',
            self.on_request,
            10
        )

        self.get_logger().info('AI Request Node started')
        self.get_logger().info(
            f'Session: {self.session_key}'
        )

    def on_request(self, msg):

        text = msg.data.strip()

        # Support JSON from text_receiver
        try:
            data = json.loads(text)

            if isinstance(data, dict):
                text = (
                    data.get('text')
                    or data.get('message')
                    or data.get('data')
                    or ''
                )

        except json.JSONDecodeError:
            pass

        if not isinstance(text, str) or not text.strip():
            return

        self.get_logger().info(f'Received: {text}')

        params = {
            'sessionKey': self.session_key,
            'message': text,
            'idempotencyKey': str(uuid.uuid4())
        }

        command = [
            'openclaw',
            'gateway',
            'call',
            'chat.send',
            '--params',
            json.dumps(params, ensure_ascii=False),
            '--json'
        ]

        try:
            subprocess.run(
                command,
                check=True,
                timeout=30
            )

            self.get_logger().info(
                'Request sent to OpenClaw'
            )

        except Exception as e:
            self.get_logger().error(str(e))


def main(args=None):

    rclpy.init(args=args)

    node = AIRequestNode()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()