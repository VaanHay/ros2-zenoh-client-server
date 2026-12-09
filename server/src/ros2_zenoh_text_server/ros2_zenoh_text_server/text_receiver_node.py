"""ROS 2 + Zenoh Demo 02: Server A receives text and sends matching response.

Publishes received text on /robot_01/text/received (std_msgs/String).
"""
import json
import queue
import time

import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import zenoh

REQUEST_KEY = "nvidia/nodes/server/inbox/text"
RESPONSE_KEY = "nvidia/nodes/client/inbox/response"
DEFAULT_ENDPOINT = "tcp/100.102.129.71:7447"


def open_session(endpoint):
    config = zenoh.Config.from_json5(json.dumps({
        "mode": "client",
        "connect": {"endpoints": [endpoint]},
        "scouting": {"multicast": {"enabled": False}},
    }))
    return zenoh.open(config)


class TextReceiver(Node):
    def __init__(self):
        super().__init__("zenoh_text_receiver")
        self.declare_parameter("endpoint", DEFAULT_ENDPOINT)
        self.endpoint = str(self.get_parameter("endpoint").value)
        self.incoming = queue.Queue(maxsize=100)
        self.ros_text_pub = self.create_publisher(
            String, "/robot_01/text/received", 10
        )
        self.z_session = open_session(self.endpoint)
        self.z_response_pub = self.z_session.declare_publisher(
            RESPONSE_KEY, congestion_control=zenoh.CongestionControl.BLOCK
        )
        self.z_request_sub = self.z_session.declare_subscriber(
            REQUEST_KEY, self.on_request
        )
        self.timer = self.create_timer(0.01, self.process_queue)
        self.get_logger().info(f"Connected to Zenoh Router: {self.endpoint}")
        self.get_logger().info(f"RX request: {REQUEST_KEY}")
        self.get_logger().info(f"TX response: {RESPONSE_KEY}")
        self.get_logger().info("ROS output: /robot_01/text/received")

    def on_request(self, sample):
        try:
            # Reject exceptionally large text packets; intended for short data.
            payload = sample.payload.to_bytes()
            if len(payload) > 65536:
                self.get_logger().warning("Ignoring oversized text request")
                return
            request = json.loads(payload.decode("utf-8"))
            if not isinstance(request, dict):
                return
            self.incoming.put_nowait(request)
        except (ValueError, UnicodeDecodeError, queue.Full) as exc:
            self.get_logger().warning(f"Bad request: {exc}")

    def process_queue(self):
        for _ in range(20):
            try:
                request = self.incoming.get_nowait()
            except queue.Empty:
                return
            request_id = request.get("request_id")
            message = request.get("text")
            # Do not route ACK to an arbitrary key from incoming network data.
            if (not isinstance(request_id, str) or not request_id
                or not isinstance(message, str)
                or request.get("reply_to") != RESPONSE_KEY):
                self.get_logger().warning("Request missing required fields")
                continue
            self.get_logger().info(
                f"RECEIVED from={request.get('source', 'client')} "
                f"id={request_id[:8]} text={message!r}"
            )
            self.ros_text_pub.publish(String(data=message))
            reply = {
                "source": "server",
                "destination": "client",
                "request_id": request_id,
                "status": "ok",
                "result": f"Server A received: {message}",
            }
            try:
                self.z_response_pub.put(json.dumps(reply, ensure_ascii=False).encode("utf-8"))
                self.get_logger().info(f"RESPONSE SENT id={request_id[:8]}")
            except Exception as exc:
                self.get_logger().error(f"Failed to send response: {exc}")

    def close(self):
        self.z_session.close()


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = TextReceiver()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            node.close()
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
