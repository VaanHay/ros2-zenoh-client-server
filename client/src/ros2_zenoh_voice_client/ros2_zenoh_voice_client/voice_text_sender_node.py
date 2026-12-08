"""Voice-controlled copy of original Demo 02 TextSender.

Only functional change from original text sender:
Subscribe to /robot_01/voice/text/send instead of /robot_01/text/send.
Everything else (Zenoh keys, JSON, response, RTT and terminal mode) is unchanged.
"""
import json
import queue
import threading
import time
import uuid

import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import zenoh

REQUEST_KEY = "nvidia/nodes/server/inbox/text"
RESPONSE_KEY = "nvidia/nodes/client/inbox/response"
DEFAULT_ENDPOINT = "tcp/100.102.129.71:7447"
VOICE_TEXT_TOPIC = "/robot_01/voice/text/send"  # VOICE ADDITION


def open_session(endpoint):
    config = zenoh.Config.from_json5(json.dumps({
        "mode": "client",
        "connect": {"endpoints": [endpoint]},
        "scouting": {"multicast": {"enabled": False}},
    }))
    return zenoh.open(config)


class TextSender(Node):
    def __init__(self):
        super().__init__("zenoh_voice_text_sender")
        self.declare_parameter("endpoint", DEFAULT_ENDPOINT)
        self.declare_parameter("response_timeout_s", 5.0)
        self.declare_parameter("interactive", True)
        self.endpoint = str(self.get_parameter("endpoint").value)
        self.timeout_s = max(0.5, float(self.get_parameter("response_timeout_s").value))
        self.interactive = bool(self.get_parameter("interactive").value)

        self.outgoing = queue.Queue(maxsize=100)
        self.responses = queue.Queue(maxsize=100)
        self.pending = {}  # request_id -> (start_monotonic_ns, text)
        self.stop_requested = False
        self.last_wait_log = 0.0

        self.ros_received_response_pub = self.create_publisher(
            String, "/robot_01/text/response", 10
        )
        self.ros_outbound_sub = self.create_subscription(
            String, VOICE_TEXT_TOPIC, self.on_ros_text, 10  # VOICE ADDITION
        )

        self.z_session = open_session(self.endpoint)
        self.z_response_sub = self.z_session.declare_subscriber(
            RESPONSE_KEY, self.on_zenoh_response
        )
        self.z_request_pub = self.z_session.declare_publisher(
            REQUEST_KEY, congestion_control=zenoh.CongestionControl.BLOCK
        )
        self.timer = self.create_timer(0.02, self.tick)
        self.get_logger().info(f"Zenoh endpoint: {self.endpoint}")
        self.get_logger().info(f"TX request: {REQUEST_KEY}")
        self.get_logger().info(f"RX response: {RESPONSE_KEY}")
        self.get_logger().info(f"ROS input: {VOICE_TEXT_TOPIC}")
        self.get_logger().info("ROS output: /robot_01/text/response")

        if self.interactive:
            threading.Thread(target=self.read_terminal, daemon=True).start()

    def read_terminal(self):
        print("\nClient >> Type your message (exit to quit).\n", flush=True)
        while not self.stop_requested:
            try:
                text = input("Client >> ").strip()
            except (EOFError, KeyboardInterrupt):
                self.stop_requested = True
                break
            if text.lower() == "exit":
                self.stop_requested = True
                break
            if text:
                self.enqueue(text)

    def on_ros_text(self, msg):
        if msg.data.strip():
            self.enqueue(msg.data.strip())

    def enqueue(self, text):
        try:
            self.outgoing.put_nowait(text)
        except queue.Full:
            self.get_logger().warning("Outgoing queue full; text not queued")

    def on_zenoh_response(self, sample):
        received_ns = time.perf_counter_ns()
        try:
            response = json.loads(sample.payload.to_bytes().decode("utf-8"))
            if not isinstance(response, dict):
                return
            self.responses.put_nowait((received_ns, response))
        except (ValueError, UnicodeDecodeError, queue.Full) as exc:
            self.get_logger().warning(f"Invalid response: {exc}")

    def tick(self):
        for _ in range(50):
            try:
                received_ns, response = self.responses.get_nowait()
            except queue.Empty:
                break
            request_id = response.get("request_id")
            previous = self.pending.pop(request_id, None)
            if previous is None:
                self.get_logger().warning(f"Ignoring unmatched response id={request_id}")
                continue
            started_ns, original_text = previous
            rtt_ms = (received_ns - started_ns) / 1e6
            result = {
                "request_id": request_id,
                "text": original_text,
                "status": response.get("status", "ok"),
                "result": response.get("result", ""),
                "rtt_ms": round(rtt_ms, 3),
                "source": response.get("source", "server"),
            }
            self.ros_received_response_pub.publish(
                String(data=json.dumps(result, ensure_ascii=False))
            )
            self.get_logger().info(
                f"RESPONSE id={request_id[:8]} result={result['result']!r} "
                f"RTT={rtt_ms:.3f} ms"
            )

        now_ns = time.perf_counter_ns()
        expired = [key for key, (started_ns, _) in self.pending.items()
                   if (now_ns - started_ns) >= self.timeout_s * 1e9]
        for key in expired:
            self.pending.pop(key, None)
            self.get_logger().warning(f"TIMEOUT id={key[:8]} after {self.timeout_s:g}s")

        if not self.z_request_pub.matching_status:
            if not self.outgoing.empty() and time.monotonic() - self.last_wait_log > 2.0:
                self.get_logger().info("Waiting for Text Receiver on Server A...")
                self.last_wait_log = time.monotonic()
            return

        for _ in range(10):
            try:
                text = self.outgoing.get_nowait()
            except queue.Empty:
                break
            request_id = uuid.uuid4().hex
            request = {
                "source": "client",
                "destination": "server",
                "request_id": request_id,
                "text": text,
                "reply_to": RESPONSE_KEY,
            }
            payload = json.dumps(request, ensure_ascii=False).encode("utf-8")
            started_ns = time.perf_counter_ns()
            self.pending[request_id] = (started_ns, text)
            try:
                self.z_request_pub.put(payload)
                self.get_logger().info(f"SENT id={request_id[:8]} text={text!r}")
            except Exception as exc:
                self.pending.pop(request_id, None)
                self.get_logger().error(f"Send failed: {exc}")

    def close(self):
        self.stop_requested = True
        self.z_session.close()


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = TextSender()
        while rclpy.ok() and not node.stop_requested:
            rclpy.spin_once(node, timeout_sec=0.1)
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
