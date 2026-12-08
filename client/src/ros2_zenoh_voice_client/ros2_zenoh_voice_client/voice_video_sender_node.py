"""Voice-controlled copy of original ROS 2 Zenoh JPEG VideoSender.

Existing RZV1 wire format, key, JPEG encoding, seq, local ROS publication,
filed camera settings, input_topic, FPS and stats are retained.
VOICE addition: Bool topic gates capture/publish. No shell subprocesses.
"""
import json
import struct
import time

import cv2
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from sensor_msgs.msg import CompressedImage
from std_msgs.msg import Bool  # VOICE ADDITION
import zenoh

KEY_DEFAULT = 'nvidia/robot_01/ros2_native/video/jpeg'
HEADER = struct.Struct('!4sIQ')
MAGIC = b'RZV1'
VOICE_VIDEO_TOPIC = '/robot_01/voice/video/enable'  # VOICE ADDITION


def open_session(endpoint):
    config = zenoh.Config.from_json5(json.dumps({
        'mode': 'client',
        'connect': {'endpoints': [endpoint]},
        'scouting': {'multicast': {'enabled': False}},
    }))
    return zenoh.open(config)


class VideoSender(Node):
    def __init__(self):
        super().__init__('zenoh_voice_video_sender')
        self.declare_parameter('endpoint', 'tcp/100.102.129.71:7447')
        self.declare_parameter('key', KEY_DEFAULT)
        self.declare_parameter('camera', 4)
        self.declare_parameter('width', 640)
        self.declare_parameter('height', 480)
        self.declare_parameter('fps', 30.0)
        self.declare_parameter('quality', 70)
        self.declare_parameter('duration', 600.0)  # 0 = unlimited (original)
        self.declare_parameter('input_topic', '')

        self.endpoint = str(self.get_parameter('endpoint').value)
        self.key = str(self.get_parameter('key').value)
        self.fps = float(self.get_parameter('fps').value)
        self.quality = int(self.get_parameter('quality').value)
        self.duration = float(self.get_parameter('duration').value)
        self.input_topic = str(self.get_parameter('input_topic').value)
        if not (0 < self.fps <= 120 and 1 <= self.quality <= 100 and self.duration >= 0):
            raise ValueError('fps must be 1..120, quality 1..100 and duration >= 0')

        qos = QoSProfile(history=HistoryPolicy.KEEP_LAST, depth=2,
                         reliability=ReliabilityPolicy.BEST_EFFORT)
        self.local_pub = self.create_publisher(
            CompressedImage, '/robot_01/camera/local/compressed', qos)

        self.z_session = open_session(self.endpoint)
        self.z_pub = self.z_session.declare_publisher(self.key)
        self.camera = None
        self.seq = 0
        self.start = time.monotonic()
        self.report = self.start
        self.report_frames = 0
        self.report_bytes = 0
        self.report_encode_ms = 0.0
        self.finished = False
        self.last_input_publish = 0.0

        # VOICE ADDITION: sender starts paused; duplicate START/STOP are harmless.
        self.streaming_enabled = False
        self.voice_sub = self.create_subscription(
            Bool, VOICE_VIDEO_TOPIC, self.on_voice_video, 10)

        if self.input_topic:
            self.sub = self.create_subscription(
                CompressedImage, self.input_topic, self.on_ros_image, qos)
            self.get_logger().info(f'Using ROS 2 input: {self.input_topic}')
        else:
            idx = int(self.get_parameter('camera').value)
            self.camera = cv2.VideoCapture(idx, cv2.CAP_V4L2)
            if not self.camera.isOpened():
                raise RuntimeError(f'Cannot open camera /dev/video{idx}; close old video clients')
            self.camera.set(cv2.CAP_PROP_FRAME_WIDTH,
                            int(self.get_parameter('width').value))
            self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT,
                            int(self.get_parameter('height').value))
            self.camera.set(cv2.CAP_PROP_FPS, self.fps)
            self.camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            self.timer = self.create_timer(1.0/self.fps, self.capture_once)
            self.get_logger().info(f'Camera /dev/video{idx} -> JPEG Q={self.quality}')

        self.report_timer = self.create_timer(5.0, self.log_stats)
        self.get_logger().info(f'Zenoh {self.endpoint} | key={self.key} | target={self.fps:.1f} FPS')
        self.get_logger().info(f'VOICE control: {VOICE_VIDEO_TOPIC} (starts OFF)')

    # VOICE ADDITION
    def on_voice_video(self, msg):
        target = bool(msg.data)
        if target == self.streaming_enabled:
            self.get_logger().info('VIDEO already ON' if target else 'VIDEO already OFF')
            return
        self.streaming_enabled = target
        if target:
            self.start = time.monotonic()  # duration counts from START, not idle boot time
            self.finished = False
            self.last_input_publish = 0.0
            self.get_logger().info('VOICE VIDEO_START')
        else:
            self.get_logger().info('VOICE VIDEO_STOP')

    def capture_once(self):
        if not self.streaming_enabled:  # VOICE ADDITION
            return
        if self.check_duration():
            return
        ok, frame = self.camera.read()
        if not ok:
            self.get_logger().warning('Camera did not return a frame')
            return
        capture_ns = time.time_ns()
        begin = time.perf_counter()
        ok, buffer = cv2.imencode('.jpg', frame,
                                  [int(cv2.IMWRITE_JPEG_QUALITY), self.quality])
        if ok:
            self.send_jpeg(buffer.tobytes(), capture_ns,
                           (time.perf_counter()-begin)*1000)

    def on_ros_image(self, msg):
        if not self.streaming_enabled:  # VOICE ADDITION
            return
        if self.check_duration():
            return
        now = time.monotonic()
        if now - self.last_input_publish < 1.0/self.fps - 0.001:
            return
        self.last_input_publish = now
        if 'jpeg' not in msg.format.lower() and 'jpg' not in msg.format.lower():
            self.get_logger().warning('input_topic must provide JPEG CompressedImage')
            return
        stamp_ns = int(msg.header.stamp.sec)*1_000_000_000 + int(msg.header.stamp.nanosec)
        self.send_jpeg(bytes(msg.data), stamp_ns if stamp_ns > 0 else time.time_ns(), 0.0)

    def send_jpeg(self, jpeg, capture_ns, encode_ms):
        self.seq = (self.seq + 1) & 0xFFFFFFFF
        message = HEADER.pack(MAGIC, self.seq, capture_ns) + jpeg
        try:
            self.z_pub.put(message)
        except Exception as exc:
            self.get_logger().error(f'Zenoh put failed: {exc}')
            return
        ros_msg = CompressedImage()
        ros_msg.header.stamp = self.get_clock().now().to_msg()
        ros_msg.header.frame_id = 'camera_color_optical_frame'
        ros_msg.format = 'jpeg'
        ros_msg.data = jpeg
        self.local_pub.publish(ros_msg)
        self.report_frames += 1
        self.report_bytes += len(jpeg)
        self.report_encode_ms += encode_ms

    def check_duration(self):
        if self.duration and time.monotonic()-self.start >= self.duration:
            self.finished = True
        return self.finished

    def log_stats(self):
        elapsed = time.monotonic()-self.report
        n = self.report_frames
        if elapsed > 0:
            self.get_logger().info(
                f'SENT fps={n/elapsed:.1f} Mbps={self.report_bytes*8/elapsed/1e6:.2f} '
                f'jpeg_encode_ms={self.report_encode_ms/max(1,n):.2f} '
                f'total_seq={self.seq}')
        self.report = time.monotonic()
        self.report_frames = 0
        self.report_bytes = 0
        self.report_encode_ms = 0.0
        if self.streaming_enabled:  # VOICE ADDITION: do not time out while idle
            self.check_duration()

    def close(self):
        if self.camera is not None:
            self.camera.release()
        if hasattr(self, 'z_session'):
            self.z_session.close()


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = VideoSender()
        while rclpy.ok() and not node.finished:
            rclpy.spin_once(node, timeout_sec=0.1)
        if node:
            node.log_stats()
    except KeyboardInterrupt:
        pass
    finally:
        if node:
            node.close()
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
