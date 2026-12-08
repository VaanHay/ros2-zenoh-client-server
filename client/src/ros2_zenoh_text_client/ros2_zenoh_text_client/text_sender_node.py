"""ROS 2 + Zenoh Text Sender.

ROS 2 control input: /robot_01/request (std_msgs/String containing JSON)
  {"command": "SEND_TEXT", "text": "Hello Server"}
ROS 2 voice text input: /robot_01/text/send (std_msgs/String containing recognized text)
Terminal input: optional (interactive:=true)
ROS 2 output: /robot_01/text/response (std_msgs/String containing JSON)

Only SEND_TEXT is handled on the control topic; other commands are ignored.
Voice text is automatically queued for transmission using the same Zenoh path.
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
ROS_REQUEST_TOPIC = "/robot_01/request"
ROS_RESPONSE_TOPIC = "/robot_01/text/response"
ROS_VOICE_TOPIC = "/robot_01/text/send"  # NEW: recognized speech text


def open_session(endpoint):
    config = zenoh.Config.from_json5(json.dumps({
        "mode": "client",
        "connect": {"endpoints": [endpoint]},
        "scouting": {"multicast": {"enabled": False}},
    }))
    return zenoh.open(config)


class TextSender(Node):
    def __init__(self):
        super().__init__("zenoh_text_sender")
        self.declare_parameter("endpoint", DEFAULT_ENDPOINT)
        self.declare_parameter("response_timeout_s", 5.0)
        self.declare_parameter("interactive", False)

        self.endpoint = str(self.get_parameter("endpoint").value)
        self.timeout_s = max(
            0.5, float(self.get_parameter("response_timeout_s").value)
        )
        self.interactive = bool(self.get_parameter("interactive").value)

        self.outgoing = queue.Queue(maxsize=100)
        self.responses = queue.Queue(maxsize=100)
        self.pending = {}  # request_id -> (start_perf_counter_ns, text)
        self.stop_requested = False
        self.last_wait_log = 0.0

        self.ros_received_response_pub = self.create_publisher(
            String, ROS_RESPONSE_TOPIC, 10
        )
        self.ros_request_sub = self.create_subscription(
            String, ROS_REQUEST_TOPIC, self.on_ros_request, 10
        )
        # NEW: listen to text produced by Google Speech Node.
        self.ros_voice_sub = self.create_subscription(
            String, ROS_VOICE_TOPIC, self.on_voice_text, 10
        )

        self.z_session = open_session(self.endpoint)
        # Declare response subscriber before sending requests.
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
        self.get_logger().info(f"ROS input: {ROS_REQUEST_TOPIC} (SEND_TEXT)")
        self.get_logger().info(f"ROS voice input: {ROS_VOICE_TOPIC}")  # NEW
        self.get_logger().info(f"ROS output: {ROS_RESPONSE_TOPIC}")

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

    def on_ros_request(self, msg):
        try:
            request = json.loads(msg.data)
        except (json.JSONDecodeError, TypeError):
            self.get_logger().warning("Ignored invalid request JSON")
            return

        if not isinstance(request, dict):
            return
        if request.get("command") != "SEND_TEXT":
            return

        text = request.get("text")
        if not isinstance(text, str) or not text.strip():
            self.get_logger().warning("SEND_TEXT ignored: empty or invalid text")
            return
        self.enqueue(text.strip())

    # NEW: voice transcript enters the SAME outgoing queue as manual text.
    def on_voice_text(self, msg):
        text = msg.data.strip()
        if not text:
            return
        self.enqueue(text)
        self.get_logger().info(f"VOICE TEXT: {text!r}")

    def enqueue(self, text):
        try:
            self.outgoing.put_nowait(text)
        except queue.Full:
            self.get_logger().warning("Outgoing queue full; text not queued")

    def on_zenoh_response(self, sample):
        # Zenoh callback runs on another thread: enqueue only.
        received_ns = time.perf_counter_ns()
        try:
            response = json.loads(sample.payload.to_bytes().decode("utf-8"))
            if not isinstance(response, dict):
                return
            self.responses.put_nowait((received_ns, response))
        except (ValueError, UnicodeDecodeError, queue.Full) as exc:
            self.get_logger().warning(f"Invalid response: {exc}")

    def tick(self):
        # Handle incoming responses before checking timeouts.
        for _ in range(50):
            try:
                received_ns, response = self.responses.get_nowait()
            except queue.Empty:
                break

            request_id = response.get("request_id")
            previous = self.pending.pop(request_id, None)
            if previous is None:
                self.get_logger().warning(
                    f"Ignoring unmatched response id={request_id}"
                )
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
        expired = [
            key for key, (started_ns, _) in self.pending.items()
            if (now_ns - started_ns) >= self.timeout_s * 1e9
        ]
        for key in expired:
            self.pending.pop(key, None)
            self.get_logger().warning(
                f"TIMEOUT id={key[:8]} after {self.timeout_s:g}s"
            )

        # Do not send until Zenoh has discovered a matching subscriber on A.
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
        if hasattr(self, "z_session"):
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