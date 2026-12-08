"""
Client B: ROS 2 image/file -> Zenoh Demo 04 protocol -> ACK/RTT ROS 2 topic.

Wire format (unchanged from original Demo 04):
    [4-byte metadata length big endian][UTF-8 JSON metadata][image bytes]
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
REQUEST_TOPIC = '/robot_01/request'


def open_zenoh(endpoint, config_file):
    if config_file:
        return zenoh.open(
            zenoh.Config.from_file(
                str(Path(config_file).expanduser())
            )
        )

    cfg = zenoh.Config.from_json5(json.dumps({
        'mode': 'client',
        'connect': {'endpoints': [endpoint]},
        'scouting': {'multicast': {'enabled': False}},
    }))

    return zenoh.open(cfg)


class ImageSender(Node):

    def __init__(self):
        super().__init__('zenoh_image_sender')

        # ============================================================
        # ROS 2 PARAMETERS
        # ============================================================

        self.declare_parameter('endpoint', 'tcp/100.102.129.71:7447')
        self.declare_parameter('config_file', '')

        self.declare_parameter('mode', 'file')
        self.declare_parameter('image_path', '')

        self.declare_parameter(
            'image_dir',
            str(
                Path.home()
                / 'nvidia_communication_ros2_client'
                / 'images'
            )
        )

        self.declare_parameter(
            'image_topic',
            '/robot_01/camera/image/compressed'
        )

        self.declare_parameter('max_fps', 2.0)
        self.declare_parameter('ack_timeout_s', 15.0)
        self.declare_parameter('startup_delay_s', 1.0)

        # ============================================================
        # INITIALIZATION
        # ============================================================

        self.mode = str(self.get_parameter('mode').value)

        self.timeout_s = max(
            0.1,
            float(self.get_parameter('ack_timeout_s').value)
        )

        self.max_fps = max(
            0.1,
            float(self.get_parameter('max_fps').value)
        )

        self.ready_at = time.monotonic() + max(
            0.0,
            float(self.get_parameter('startup_delay_s').value)
        )

        self.last_sent_at = 0.0
        self.request_pending = False

        # request_id -> (perf_counter_ns, filename, size)
        self.pending = {}

        self.ack_queue = queue.Queue(maxsize=128)

        self.ack_ros_pub = self.create_publisher(
            String,
            '/robot_01/image/ack',
            10
        )

        self.request_sub = self.create_subscription(
            String, REQUEST_TOPIC, self.on_request, 10
        )

        # ============================================================
        # IMAGE SOURCE SELECTION
        # ============================================================

        self.file_path = None
        self.image_path_override = None
        self.image_dir = None

        if self.mode == 'file':

            image_path = str(
                self.get_parameter('image_path').value
            ).strip()

            # Case 1: Explicit image_path always takes priority
            if image_path:

                self.image_path_override = (
                    Path(image_path)
                    .expanduser()
                    .resolve()
                )

                if not self.image_path_override.is_file():
                    raise RuntimeError(
                        f'Image not found: {self.image_path_override}'
                    )

                self.get_logger().info(
                    f'Image source: explicit image_path={self.image_path_override}'
                )

            # Case 2: Select newest added/modified image when sending
            else:

                self.image_dir = Path(
                    str(self.get_parameter('image_dir').value)
                ).expanduser().resolve()

                if not self.image_dir.is_dir():
                    raise RuntimeError(
                        f'Image directory not found: {self.image_dir}'
                    )

                self.get_logger().info(
                    f'Image source: auto-select newest file in {self.image_dir}'
                )

        elif self.mode == 'topic':

            qos = QoSProfile(
                history=HistoryPolicy.KEEP_LAST,
                depth=2,
                reliability=ReliabilityPolicy.BEST_EFFORT
            )

            self.image_sub = self.create_subscription(
                CompressedImage,
                str(self.get_parameter('image_topic').value),
                self.on_ros_image,
                qos
            )

        else:
            raise RuntimeError(
                'mode must be file or topic'
            )

        # ============================================================
        # ZENOH CONNECTION
        # ============================================================

        self.session = open_zenoh(
            str(self.get_parameter('endpoint').value),
            str(self.get_parameter('config_file').value)
        )

        self.ack_sub = self.session.declare_subscriber(
            ACK_KEY,
            self.on_ack
        )

        self.image_pub = self.session.declare_publisher(
            IMAGE_KEY,
            congestion_control=zenoh.CongestionControl.BLOCK
        )

        # ROS 2 timer
        self.timer = self.create_timer(
            0.05,
            self.tick
        )

        self.get_logger().info(
            f'DEMO 04 ROS2 sender | mode={self.mode}'
        )

        self.get_logger().info(
            f'TX={IMAGE_KEY} | ACK={ACK_KEY}'
        )

        self.get_logger().info(
            'ACK ROS 2 topic: /robot_01/image/ack'
        )
        self.get_logger().info(f'Waiting for SEND_IMAGE on {REQUEST_TOPIC}')

    # ================================================================
    # REQUEST CONTROL
    # ================================================================

    def on_request(self, msg):
        try:
            data = json.loads(msg.data)
        except (ValueError, TypeError):
            return

        if not isinstance(data, dict) or data.get('command') != 'SEND_IMAGE':
            return

        if self.request_pending or self.pending:
            self.get_logger().warning('Image Sender busy; SEND_IMAGE ignored')
            return

        self.request_pending = True
        self.get_logger().info('SEND_IMAGE accepted')

    # ================================================================
    # SELECT IMAGE FILE (FILE MODE)
    # ================================================================

    def select_image_file(self):

        # A user-specified path must not be overridden by auto-selection.
        if self.image_path_override is not None:
            return self.image_path_override

        image_files = [
            p for p in self.image_dir.iterdir()
            if p.is_file()
            and p.suffix.lower() in ('.jpg', '.jpeg', '.png')
        ]

        if not image_files:
            raise RuntimeError(
                f'No images found in: {self.image_dir}'
            )

        # On Linux, a newly copied image may retain the old modified time
        # (mtime). Inode change time (ctime) also changes when the file is
        # added to this directory. Use ctime first, mtime as a tie-breaker.
        return max(
            image_files,
            key=lambda p: (
                p.stat().st_ctime_ns,
                p.stat().st_mtime_ns,
                p.name
            )
        )

    # ================================================================
    # SEND IMAGE
    # ================================================================

    def send_image(self, image_bytes, filename):

        if not 0 < len(image_bytes) <= MAX_IMAGE_BYTES:
            self.get_logger().error(
                'Invalid image size (max 25 MiB)'
            )
            return False

        # Detect image format
        if image_bytes.startswith(b'\xff\xd8'):
            ext = '.jpg'

        elif image_bytes.startswith(b'\x89PNG\r\n\x1a\n'):
            ext = '.png'

        else:
            self.get_logger().error(
                'Only JPEG and PNG images are supported'
            )
            return False

        filename = Path(filename).name or ('camera' + ext)

        request_id = uuid.uuid4().hex

        metadata = {
            'request_id': request_id,
            'source': 'client',
            'destination': 'server',
            'filename': filename,
        }

        metadata_bytes = json.dumps(
            metadata,
            ensure_ascii=False
        ).encode('utf-8')

        # Wire format:
        # [4-byte metadata length][JSON metadata][image bytes]
        payload = (
            len(metadata_bytes).to_bytes(4, 'big')
            + metadata_bytes
            + image_bytes
        )

        start_ns = time.perf_counter_ns()

        self.pending[request_id] = (
            start_ns,
            filename,
            len(image_bytes)
        )

        try:
            self.image_pub.put(payload)

        except Exception as exc:

            self.pending.pop(request_id, None)

            self.get_logger().error(
                f'Zenoh publish failed: {exc}'
            )

            return False

        self.get_logger().info(
            f'SENT request_id={request_id[:8]} '
            f'file={filename} '
            f'size={len(image_bytes)} B'
        )

        return True

    # ================================================================
    # ROS 2 IMAGE TOPIC CALLBACK
    # ================================================================

    def on_ros_image(self, msg):

        if not self.request_pending or self.pending:
            return

        now = time.monotonic()

        if (
            now < self.ready_at
            or now - self.last_sent_at < 1.0 / self.max_fps
        ):
            return

        # Backpressure
        if len(self.pending) >= 4:
            return

        fmt = str(msg.format).lower()

        ext = '.png' if 'png' in fmt else '.jpg'

        filename = f'camera_{time.time_ns()}{ext}'

        if self.send_image(
            bytes(msg.data),
            filename
        ):
            self.last_sent_at = now
            self.request_pending = False

    # ================================================================
    # ZENOH ACK CALLBACK
    # ================================================================

    def on_ack(self, sample):

        try:

            ack = json.loads(
                sample.payload.to_bytes().decode('utf-8')
            )

            self.ack_queue.put_nowait(ack)

        except (
            ValueError,
            UnicodeDecodeError,
            queue.Full
        ) as exc:

            self.get_logger().warning(
                f'Invalid/full ACK queue: {exc}'
            )

    # ================================================================
    # ROS 2 TIMER
    # ================================================================

    def tick(self):

        now = time.monotonic()

        # ------------------------------------------------------------
        # Send image in file mode
        # ------------------------------------------------------------

        if (
            self.mode == 'file'
            and self.request_pending
            and not self.pending
            and now >= self.ready_at
        ):
            self.request_pending = False
            try:
                self.file_path = self.select_image_file()
                image_bytes = self.file_path.read_bytes()
            except (OSError, RuntimeError) as exc:
                self.get_logger().error(f'Cannot load image: {exc}')
            else:
                self.get_logger().info(f'Selected image: {self.file_path}')
                self.send_image(image_bytes, self.file_path.name)

        # ------------------------------------------------------------
        # Process ACKs inside ROS 2 executor thread
        # ------------------------------------------------------------

        while True:

            try:
                ack = self.ack_queue.get_nowait()

            except queue.Empty:
                break

            rid = str(
                ack.get('request_id', '')
            )

            pending = self.pending.pop(
                rid,
                None
            )

            if pending is None:

                self.get_logger().warning(
                    f'Unmatched ACK id={rid[:8]}'
                )

                continue

            start_ns, filename, size = pending

            rtt_ms = (
                time.perf_counter_ns() - start_ns
            ) / 1e6

            result = dict(ack)

            result.update({
                'rtt_ms': round(rtt_ms, 3),
                'client_filename': filename,
                'bytes': size
            })

            self.ack_ros_pub.publish(
                String(
                    data=json.dumps(
                        result,
                        ensure_ascii=False
                    )
                )
            )

            self.get_logger().info(
                f'ACK status={ack.get("status")} '
                f'file={filename} '
                f'RTT={rtt_ms:.3f} ms '
                f'server={ack.get("processing_ms", "-")} ms '
                f'saved={ack.get("filename", "-")} '
                f'resolution={ack.get("width", "?")}x'
                f'{ack.get("height", "?")}'
            )


        # ------------------------------------------------------------
        # ACK timeout
        # ------------------------------------------------------------

        expired = [
            rid
            for rid, (started, _, _) in self.pending.items()
            if (
                time.perf_counter_ns() - started
            ) / 1e9 >= self.timeout_s
        ]

        for rid in expired:

            self.pending.pop(rid, None)

            self.get_logger().warning(
                f'ACK TIMEOUT id={rid[:8]} '
                f'after {self.timeout_s:.1f}s'
            )


    # ================================================================
    # CLOSE ZENOH
    # ================================================================

    def close(self):

        if hasattr(self, 'session'):
            self.session.close()


# ====================================================================
# MAIN
# ====================================================================

def main(args=None):

    rclpy.init(args=args)

    node = None

    try:

        node = ImageSender()

        rclpy.spin(node)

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