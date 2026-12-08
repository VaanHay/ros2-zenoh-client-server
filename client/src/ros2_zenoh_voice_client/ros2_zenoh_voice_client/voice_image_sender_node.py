"""Voice-controlled copy of Demo 04 ImageSender.

Existing Zenoh IMAGE_KEY/ACK_KEY, wire format, image validation, ACK/RTT,
file/topic modes, max_fps and startup delay are retained.
VOICE additions: receive SEND_IMAGE; send exactly one image per request;
remain alive after ACK instead of exiting as a one-shot demo.
"""
import json
import queue
import time
import uuid
from pathlib import Path

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, HistoryPolicy, ReliabilityPolicy
from sensor_msgs.msg import CompressedImage
from std_msgs.msg import String
import zenoh

IMAGE_KEY = 'nvidia/nodes/server/inbox/image'
ACK_KEY = 'nvidia/nodes/client/inbox/image_ack'
MAX_IMAGE_BYTES = 25 * 1024 * 1024
VOICE_IMAGE_TOPIC = '/robot_01/voice/image/send'  # VOICE ADDITION


def open_zenoh(endpoint, config_file):
    if config_file:
        return zenoh.open(zenoh.Config.from_file(str(Path(config_file).expanduser())))
    cfg = zenoh.Config.from_json5(json.dumps({
        'mode': 'client',
        'connect': {'endpoints': [endpoint]},
        'scouting': {'multicast': {'enabled': False}},
    }))
    return zenoh.open(cfg)


class ImageSender(Node):
    def __init__(self):
        super().__init__('zenoh_voice_image_sender')
        self.declare_parameter('endpoint', 'tcp/100.102.129.71:7447')
        self.declare_parameter('config_file', '')
        self.declare_parameter('mode', 'file')  # file or topic
        self.declare_parameter('image_path', '')
        self.declare_parameter('image_topic', '/robot_01/camera/image/compressed')
        self.declare_parameter('max_fps', 2.0)
        self.declare_parameter('ack_timeout_s', 15.0)
        self.declare_parameter('startup_delay_s', 1.0)

        self.mode = str(self.get_parameter('mode').value)
        self.timeout_s = max(0.1, float(self.get_parameter('ack_timeout_s').value))
        self.max_fps = max(0.1, float(self.get_parameter('max_fps').value))
        self.ready_at = time.monotonic() + max(0., float(self.get_parameter('startup_delay_s').value))
        self.last_sent_at = 0.0
        self.pending = {}  # request_id -> (perf_counter_ns, filename, size)
        self.ack_queue = queue.Queue(maxsize=128)
        self.ack_ros_pub = self.create_publisher(String, '/robot_01/image/ack', 10)

        # VOICE ADDITION: requests do not send until requested.
        self.request_count = 0
        self.voice_sub = self.create_subscription(
            String, VOICE_IMAGE_TOPIC, self.on_voice_request, 10)

        self.file_path = None
        if self.mode == 'file':
            image_path = str(self.get_parameter('image_path').value)
            self.file_path = Path(image_path).expanduser().resolve()
            if not self.file_path.is_file():
                raise RuntimeError(f'Image not found: {self.file_path}')
        elif self.mode == 'topic':
            qos = QoSProfile(history=HistoryPolicy.KEEP_LAST, depth=2,
                             reliability=ReliabilityPolicy.BEST_EFFORT)
            self.image_sub = self.create_subscription(
                CompressedImage, str(self.get_parameter('image_topic').value),
                self.on_ros_image, qos)
        else:
            raise RuntimeError('mode must be file or topic')

        self.session = open_zenoh(
            str(self.get_parameter('endpoint').value),
            str(self.get_parameter('config_file').value))
        self.ack_sub = self.session.declare_subscriber(ACK_KEY, self.on_ack)
        self.image_pub = self.session.declare_publisher(
            IMAGE_KEY, congestion_control=zenoh.CongestionControl.BLOCK)
        self.timer = self.create_timer(0.05, self.tick)
        self.get_logger().info(f'DEMO 04 ROS2 sender | mode={self.mode}')
        self.get_logger().info(f'TX={IMAGE_KEY} | ACK={ACK_KEY}')
        self.get_logger().info('ACK ROS 2 topic: /robot_01/image/ack')
        self.get_logger().info(f'VOICE control: {VOICE_IMAGE_TOPIC}')

    # VOICE ADDITION: only explicit SEND_IMAGE commands increment the budget.
    def on_voice_request(self, msg):
        if msg.data.strip().upper() != 'SEND_IMAGE':
            return
        if self.request_count >= 4:
            self.get_logger().warning('Image request queue full (4); request ignored')
            return
        self.request_count += 1
        self.get_logger().info(f'VOICE IMAGE_SEND accepted (queued={self.request_count})')

    def send_image(self, image_bytes, filename):
        if not 0 < len(image_bytes) <= MAX_IMAGE_BYTES:
            self.get_logger().error('Invalid image size (max 25 MiB)')
            return False
        if image_bytes.startswith(b'\xff\xd8'):
            ext = '.jpg'
        elif image_bytes.startswith(b'\x89PNG\r\n\x1a\n'):
            ext = '.png'
        else:
            self.get_logger().error('Only JPEG and PNG images are supported')
            return False
        filename = Path(filename).name or ('camera' + ext)
        request_id = uuid.uuid4().hex
        metadata = {
            'request_id': request_id,
            'source': 'client',
            'destination': 'server',
            'filename': filename,
        }
        metadata_bytes = json.dumps(metadata, ensure_ascii=False).encode('utf-8')
        payload = len(metadata_bytes).to_bytes(4, 'big') + metadata_bytes + image_bytes
        start_ns = time.perf_counter_ns()
        self.pending[request_id] = (start_ns, filename, len(image_bytes))
        try:
            self.image_pub.put(payload)
        except Exception as exc:
            self.pending.pop(request_id, None)
            self.get_logger().error(f'Zenoh publish failed: {exc}')
            return False
        self.get_logger().info(
            f'SENT request_id={request_id[:8]} file={filename} size={len(image_bytes)} B')
        return True

    def on_ros_image(self, msg):
        # VOICE ADDITION: do NOT stream pictures automatically every max_fps.
        if self.request_count <= 0:
            return
        now = time.monotonic()
        if now < self.ready_at or now - self.last_sent_at < 1.0 / self.max_fps:
            return
        if len(self.pending) >= 4:
            return
        fmt = str(msg.format).lower()
        ext = '.png' if 'png' in fmt else '.jpg'
        if self.send_image(bytes(msg.data), f'camera_{time.time_ns()}{ext}'):
            self.request_count -= 1  # VOICE ADDITION: one frame per request
            self.last_sent_at = now

    def on_ack(self, sample):
        try:
            ack = json.loads(sample.payload.to_bytes().decode('utf-8'))
            self.ack_queue.put_nowait(ack)
        except (ValueError, UnicodeDecodeError, queue.Full) as exc:
            self.get_logger().warning(f'Invalid/full ACK queue: {exc}')

    def tick(self):
        now = time.monotonic()
        # VOICE ADDITION: file mode also waits for an explicit request.
        if (self.mode == 'file' and self.request_count > 0
                and now >= self.ready_at and len(self.pending) < 4):
            self.request_count -= 1
            self.send_image(self.file_path.read_bytes(), self.file_path.name)

        # Original Demo 04 ACK processing; keep node running after ACK.
        while True:
            try:
                ack = self.ack_queue.get_nowait()
            except queue.Empty:
                break
            rid = str(ack.get('request_id', ''))
            pending = self.pending.pop(rid, None)
            if pending is None:
                self.get_logger().warning(f'Unmatched ACK id={rid[:8]}')
                continue
            start_ns, filename, size = pending
            rtt_ms = (time.perf_counter_ns() - start_ns) / 1e6
            result = dict(ack)
            result.update({'rtt_ms': round(rtt_ms, 3), 'client_filename': filename,
                           'bytes': size})
            self.ack_ros_pub.publish(String(data=json.dumps(result, ensure_ascii=False)))
            self.get_logger().info(
                f'ACK status={ack.get("status")} file={filename} '
                f'RTT={rtt_ms:.3f} ms '
                f'server={ack.get("processing_ms", "-")} ms '
                f'saved={ack.get("filename", "-")} '
                f'resolution={ack.get("width", "?")}x{ack.get("height", "?")}')

        expired = [rid for rid, (started, _, _) in self.pending.items()
                   if (time.perf_counter_ns() - started) / 1e9 >= self.timeout_s]
        for rid in expired:
            self.pending.pop(rid, None)
            self.get_logger().warning(f'ACK TIMEOUT id={rid[:8]} after {self.timeout_s:.1f}s')

    def close(self):
        if hasattr(self, 'session'):
            self.session.close()


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = ImageSender()
        rclpy.spin(node)  # VOICE ADDITION: persistent, instead of one-shot file sender
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            node.close()
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
