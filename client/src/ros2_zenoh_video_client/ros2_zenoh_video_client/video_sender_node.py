"""
ROS 2 Node: Capture JPEG frames and publish to Zenoh.
Supports ROS 2 input topic.
Receives VIDEO_ON / VIDEO_OFF from /robot_01/request; node stays alive.
"""

import json
import struct
import time

import cv2
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from sensor_msgs.msg import CompressedImage
from std_msgs.msg import String
import zenoh


KEY_DEFAULT = 'nvidia/robot_01/ros2_native/video/jpeg'
REQUEST_TOPIC = '/robot_01/request'

# Header: magic, unsigned sequence, source wall-clock ns
HEADER = struct.Struct('!4sIQ')
MAGIC = b'RZV1'


def open_session(endpoint):

    config = zenoh.Config.from_json5(json.dumps({
        'mode': 'client',
        'connect': {
            'endpoints': [endpoint]
        },
        'scouting': {
            'multicast': {
                'enabled': False
            }
        },
    }))

    return zenoh.open(config)


class VideoSender(Node):

    def __init__(self):
        super().__init__('zenoh_video_sender')

        # ============================================================
        # ROS 2 PARAMETERS
        # ============================================================

        self.declare_parameter(
            'endpoint',
            'tcp/100.102.129.71:7447'
        )

        self.declare_parameter(
            'key',
            KEY_DEFAULT
        )

        self.declare_parameter('camera', 4)
        self.declare_parameter('width', 640)
        self.declare_parameter('height', 480)
        self.declare_parameter('fps', 30.0)
        self.declare_parameter('quality', 70)

        # Unlimited streaming: 0.0 = no time limit
        self.declare_parameter('duration', 0.0)

        self.declare_parameter(
            'input_topic',
            ''
        )

        # ============================================================
        # GET PARAMETERS
        # ============================================================

        self.endpoint = str(
            self.get_parameter('endpoint').value
        )

        self.key = str(
            self.get_parameter('key').value
        )

        self.fps = float(
            self.get_parameter('fps').value
        )

        self.quality = int(
            self.get_parameter('quality').value
        )

        self.duration = float(
            self.get_parameter('duration').value
        )

        self.input_topic = str(
            self.get_parameter('input_topic').value
        )

        # ============================================================
        # VALIDATE PARAMETERS
        # ============================================================

        if not (
            0 < self.fps <= 120
            and 1 <= self.quality <= 100
            and self.duration >= 0
        ):
            raise ValueError(
                'fps must be 1..120, '
                'quality 1..100 and '
                'duration >= 0'
            )

        # ============================================================
        # ROS 2 LOCAL PUBLISHER
        # ============================================================

        qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=2,
            reliability=ReliabilityPolicy.BEST_EFFORT
        )

        self.local_pub = self.create_publisher(
            CompressedImage,
            '/robot_01/camera/local/compressed',
            qos
        )

        # ============================================================
        # ZENOH CONNECTION
        # ============================================================

        self.z_session = open_session(
            self.endpoint
        )

        self.z_pub = self.z_session.declare_publisher(
            self.key
        )

        # ============================================================
        # INITIALIZATION
        # ============================================================

        self.camera = None

        self.seq = 0

        self.start = time.monotonic()
        self.report = self.start

        self.report_frames = 0
        self.report_bytes = 0
        self.report_encode_ms = 0.0

        # Node stays alive; streaming starts ON.
        self.video_enabled = True
        self.stream_started_at = time.monotonic()
        self.last_input_publish = 0.0

        self.request_sub = self.create_subscription(
            String, REQUEST_TOPIC, self.on_request, 10
        )

        # ============================================================
        # VIDEO SOURCE
        # ============================================================

        if self.input_topic:

            # Receive JPEG frames from ROS 2 topic
            self.sub = self.create_subscription(
                CompressedImage,
                self.input_topic,
                self.on_ros_image,
                qos
            )

            self.get_logger().info(
                f'Using ROS 2 input: {self.input_topic}'
            )

        else:

            # Open local camera
            idx = int(
                self.get_parameter('camera').value
            )

            self.camera = cv2.VideoCapture(
                idx,
                cv2.CAP_V4L2
            )

            if not self.camera.isOpened():
                raise RuntimeError(
                    f'Cannot open camera /dev/video{idx}; '
                    'close old video clients'
                )

            # Camera configuration
            self.camera.set(
                cv2.CAP_PROP_FRAME_WIDTH,
                int(self.get_parameter('width').value)
            )

            self.camera.set(
                cv2.CAP_PROP_FRAME_HEIGHT,
                int(self.get_parameter('height').value)
            )

            self.camera.set(
                cv2.CAP_PROP_FPS,
                self.fps
            )

            self.camera.set(
                cv2.CAP_PROP_BUFFERSIZE,
                1
            )

            # Capture timer
            self.timer = self.create_timer(
                1.0 / self.fps,
                self.capture_once
            )

            self.get_logger().info(
                f'Camera /dev/video{idx} '
                f'-> JPEG Q={self.quality}'
            )

        # ============================================================
        # REPORT TIMER
        # ============================================================

        self.report_timer = self.create_timer(
            5.0,
            self.log_stats
        )

        self.get_logger().info(
            f'Zenoh {self.endpoint} | '
            f'key={self.key} | '
            f'target={self.fps:.1f} FPS'
        )

        self.get_logger().info(
            f'Video STREAMING (ON). Control: {REQUEST_TOPIC} | VIDEO_ON / VIDEO_OFF'
        )

    # ================================================================
    # ROS 2 REQUEST CONTROL
    # ================================================================

    def on_request(self, msg):
        try:
            request = json.loads(msg.data)
        except (json.JSONDecodeError, TypeError):
            return
        if not isinstance(request, dict):
            return

        command = request.get('command')
        if command == 'VIDEO_ON':
            if not self.video_enabled:
                self.video_enabled = True
                self.stream_started_at = time.monotonic()
                self.last_input_publish = 0.0
                self.get_logger().info('VIDEO_ON: streaming started')
        elif command == 'VIDEO_OFF':
            if self.video_enabled:
                self.video_enabled = False
                self.stream_started_at = None
                self.get_logger().info('VIDEO_OFF: streaming stopped (node alive)')

    # ================================================================
    # CAPTURE CAMERA FRAME
    # ================================================================

    def capture_once(self):

        if not self.video_enabled or self.check_duration():
            return

        ok, frame = self.camera.read()

        if not ok:
            self.get_logger().warning(
                'Camera did not return a frame'
            )
            return

        capture_ns = time.time_ns()

        begin = time.perf_counter()

        ok, buffer = cv2.imencode(
            '.jpg',
            frame,
            [
                int(cv2.IMWRITE_JPEG_QUALITY),
                self.quality
            ]
        )

        if ok:

            encode_ms = (
                time.perf_counter() - begin
            ) * 1000

            self.send_jpeg(
                buffer.tobytes(),
                capture_ns,
                encode_ms
            )

    # ================================================================
    # ROS 2 IMAGE CALLBACK
    # ================================================================

    def on_ros_image(self, msg):

        if not self.video_enabled or self.check_duration():
            return

        now = time.monotonic()

        if (
            now - self.last_input_publish
            < 1.0 / self.fps - 0.001
        ):
            return

        self.last_input_publish = now

        if (
            'jpeg' not in msg.format.lower()
            and 'jpg' not in msg.format.lower()
        ):
            self.get_logger().warning(
                'input_topic must provide JPEG CompressedImage'
            )
            return

        stamp_ns = (
            int(msg.header.stamp.sec) * 1_000_000_000
            + int(msg.header.stamp.nanosec)
        )

        if stamp_ns <= 0:
            stamp_ns = time.time_ns()

        self.send_jpeg(
            bytes(msg.data),
            stamp_ns,
            0.0
        )

    # ================================================================
    # SEND JPEG THROUGH ZENOH
    # ================================================================

    def send_jpeg(self, jpeg, capture_ns, encode_ms):

        self.seq = (
            self.seq + 1
        ) & 0xFFFFFFFF

        # Protocol:
        # [MAGIC][SEQUENCE][TIMESTAMP][JPEG DATA]

        message = (
            HEADER.pack(
                MAGIC,
                self.seq,
                capture_ns
            )
            + jpeg
        )

        try:

            self.z_pub.put(message)

        except Exception as exc:

            self.get_logger().error(
                f'Zenoh put failed: {exc}'
            )

            return

        # ============================================================
        # ROS 2 LOCAL IMAGE PUBLISH
        # ============================================================

        ros_msg = CompressedImage()

        ros_msg.header.stamp = (
            self.get_clock().now().to_msg()
        )

        ros_msg.header.frame_id = (
            'camera_color_optical_frame'
        )

        ros_msg.format = 'jpeg'
        ros_msg.data = jpeg

        self.local_pub.publish(
            ros_msg
        )

        # ============================================================
        # UPDATE STATISTICS
        # ============================================================

        self.report_frames += 1
        self.report_bytes += len(jpeg)
        self.report_encode_ms += encode_ms

    # ================================================================
    # CHECK STREAMING DURATION
    # ================================================================

    def check_duration(self):

        if (
            self.video_enabled
            and self.duration > 0
            and self.stream_started_at is not None
            and time.monotonic() - self.stream_started_at >= self.duration
        ):
            self.video_enabled = False
            self.stream_started_at = None
            self.get_logger().info('Video duration reached: stream OFF (node alive)')
            return True
        return False

    # ================================================================
    # REPORT STREAMING STATISTICS
    # ================================================================

    def log_stats(self):

        elapsed = (
            time.monotonic() - self.report
        )

        n = self.report_frames

        if elapsed > 0:

            self.get_logger().info(
                f'SENT fps={n / elapsed:.1f} '
                f'Mbps={self.report_bytes * 8 / elapsed / 1e6:.2f} '
                f'jpeg_encode_ms={self.report_encode_ms / max(1, n):.2f} '
                f'total_seq={self.seq}'
            )

        self.report = time.monotonic()

        self.report_frames = 0
        self.report_bytes = 0
        self.report_encode_ms = 0.0

        self.check_duration()

    # ================================================================
    # CLOSE CAMERA AND ZENOH
    # ================================================================

    def close(self):

        if self.camera is not None:
            self.camera.release()

        if hasattr(self, 'z_session'):
            self.z_session.close()


# ====================================================================
# MAIN
# ====================================================================

def main(args=None):

    rclpy.init(args=args)

    node = None

    try:

        node = VideoSender()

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