"""ROS 2 Node 2: Command Manager."""

import json

import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool, String


# ============================================================
# ROS 2 TOPICS
# ============================================================

COMMAND_TOPIC = '/robot_01/command/request'

STATUS_TOPIC = '/robot_01/command/status'

TEXT_TOPIC = '/robot_01/voice/text/send'

IMAGE_TOPIC = '/robot_01/voice/image/send'

VIDEO_TOPIC = '/robot_01/voice/video/enable'


# ============================================================
# COMMAND MANAGER
# ============================================================

class CommandManager(Node):

    def __init__(self):

        super().__init__('command_manager_node')

        # Text Publisher
        self.text_pub = self.create_publisher(
            String,
            TEXT_TOPIC,
            10
        )

        # Image Publisher
        self.image_pub = self.create_publisher(
            String,
            IMAGE_TOPIC,
            10
        )

        # Video Publisher
        self.video_pub = self.create_publisher(
            Bool,
            VIDEO_TOPIC,
            10
        )

        # Status Publisher
        self.status_pub = self.create_publisher(
            String,
            STATUS_TOPIC,
            10
        )

        # Command Subscriber
        self.command_sub = self.create_subscription(
            String,
            COMMAND_TOPIC,
            self.on_command,
            10
        )

        self.get_logger().info(
            f'Listening for commands: {COMMAND_TOPIC}'
        )

        self.get_logger().info(
            'Command Manager READY'
        )

    # ========================================================
    # PUBLISH STATUS
    # ========================================================

    def publish_status(
        self,
        command_id,
        intent,
        state,
        detail
    ):

        status = {
            'id': command_id,
            'intent': intent,
            'state': state,
            'detail': detail,
        }

        self.status_pub.publish(
            String(
                data=json.dumps(
                    status,
                    ensure_ascii=False
                )
            )
        )

    # ========================================================
    # RECEIVE COMMAND
    # ========================================================

    def on_command(self, msg):

        try:

            cmd = json.loads(msg.data)

            if not isinstance(cmd, dict):
                raise ValueError(
                    'JSON root must be an object'
                )

            command_id = str(cmd.get('id', ''))

            intent = cmd.get('intent')

            payload = cmd.get('payload', '')

            if (
                not isinstance(intent, str)
                or not isinstance(payload, str)
            ):
                raise ValueError(
                    'intent/payload must be strings'
                )

        except (ValueError, TypeError) as exc:

            self.get_logger().warning(
                f'Invalid command: {exc}'
            )

            self.publish_status(
                '',
                '',
                'REJECTED',
                f'Invalid command format: {exc}'
            )

            return

        # ====================================================
        # SEND TEXT
        # ====================================================

        if intent == 'TEXT' and payload.strip():

            self.text_pub.publish(
                String(data=payload)
            )

            topic = TEXT_TOPIC

        # ====================================================
        # SEND IMAGE
        # ====================================================

        elif intent == 'IMAGE_SEND':

            self.image_pub.publish(
                String(data='SEND_IMAGE')
            )

            topic = IMAGE_TOPIC

        # ====================================================
        # START VIDEO
        # ====================================================

        elif intent == 'VIDEO_START':

            self.video_pub.publish(
                Bool(data=True)
            )

            topic = VIDEO_TOPIC

        # ====================================================
        # STOP VIDEO
        # ====================================================

        elif intent == 'VIDEO_STOP':

            self.video_pub.publish(
                Bool(data=False)
            )

            topic = VIDEO_TOPIC

        # ====================================================
        # INVALID / UNKNOWN
        # ====================================================

        else:

            self.get_logger().warning(
                f'Rejected command: intent={intent!r}'
            )

            self.publish_status(
                command_id,
                intent,
                'REJECTED',
                'Unknown, unsafe or empty command'
            )

            return

        # ====================================================
        # DISPATCH STATUS
        # ====================================================

        self.publish_status(
            command_id,
            intent,
            'DISPATCHED',
            f'Published request to {topic}'
        )

        self.get_logger().info(
            f'Dispatched: {intent} -> {topic}'
        )


# ============================================================
# MAIN
# ============================================================

def main(args=None):

    rclpy.init(args=args)

    node = CommandManager()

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