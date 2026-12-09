"""ROS 2 Node: Zenoh JPEG -> ROS 2 CompressedImage. No OpenCV GUI blocking."""
from collections import deque
import json
import struct
import threading
import time

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from sensor_msgs.msg import CompressedImage
import zenoh

MAGIC = b'RZV1'
HEADER = struct.Struct('!4sIQ')
DEFAULT_KEY = 'nvidia/robot_01/ros2_native/video/jpeg'


def open_session(endpoint):
    config = zenoh.Config.from_json5(json.dumps({
        'mode': 'client',
        'connect': {'endpoints': [endpoint]},
        'scouting': {'multicast': {'enabled': False}},
    }))
    return zenoh.open(config)


class VideoReceiver(Node):
    def __init__(self):
        super().__init__('zenoh_video_receiver')
        self.declare_parameter('endpoint', 'tcp/100.102.129.71:7447')
        self.declare_parameter('key', DEFAULT_KEY)
        self.declare_parameter('topic', '/robot_01/camera/video/compressed')
        self.endpoint = str(self.get_parameter('endpoint').value)
        self.key = str(self.get_parameter('key').value)
        self.topic = str(self.get_parameter('topic').value)
        qos = QoSProfile(history=HistoryPolicy.KEEP_LAST, depth=2,
                         reliability=ReliabilityPolicy.BEST_EFFORT)
        self.ros_pub = self.create_publisher(CompressedImage, self.topic, qos)
        self.queue = deque(maxlen=8)
        self.lock = threading.Lock()
        self.rx_count = 0
        self.rx_bytes = 0
        self.published = 0
        self.skipped_sequence = 0
        self.queue_dropped = 0
        self.last_seq = None
        self.report = time.monotonic()
        self.z_session = open_session(self.endpoint)
        self.z_sub = self.z_session.declare_subscriber(self.key, self.on_zenoh)
        self.drain_timer = self.create_timer(0.005, self.drain)
        self.report_timer = self.create_timer(5.0, self.log_stats)
        self.get_logger().info(f'Listening Zenoh key {self.key}')
        self.get_logger().info(f'Publishing ROS 2 {self.topic} (sensor_msgs/CompressedImage)')

    def on_zenoh(self, sample):
        try:
            raw = sample.payload.to_bytes()
            if len(raw) < HEADER.size:
                return
            magic, seq, source_stamp_ns = HEADER.unpack_from(raw)
            if magic != MAGIC:
                return
            jpeg = raw[HEADER.size:]
            with self.lock:
                self.rx_count += 1
                self.rx_bytes += len(jpeg)
                if self.last_seq is not None:
                    delta = (seq - self.last_seq) & 0xFFFFFFFF
                    if 1 < delta < 0x80000000:
                        self.skipped_sequence += delta - 1
                self.last_seq = seq
                if len(self.queue) == self.queue.maxlen:
                    self.queue_dropped += 1
                self.queue.append((seq, source_stamp_ns, jpeg))
        except Exception as exc:
            self.get_logger().warning(f'Zenoh callback error: {exc}')

    def drain(self):
        # Copy queue under lock; ROS publishing happens outside Zenoh callback.
        with self.lock:
            pending = list(self.queue)
            self.queue.clear()
        for seq, source_ns, jpeg in pending:
            msg = CompressedImage()
            # Demo uses server receive time; SLAM later needs source timestamp + time sync.
            msg.header.stamp = self.get_clock().now().to_msg()
            msg.header.frame_id = 'camera_color_optical_frame'
            msg.format = 'jpeg'
            msg.data = jpeg
            self.ros_pub.publish(msg)
            self.published += 1

    def log_stats(self):
        elapsed = max(1e-9, time.monotonic() - self.report)
        with self.lock:
            rx, size, skipped, dropped = (
                self.rx_count, self.rx_bytes, self.skipped_sequence, self.queue_dropped)
            self.rx_count = 0
            self.rx_bytes = 0
        self.get_logger().info(
            f'RX={rx/elapsed:.1f} FPS ROS_PUB={self.published/elapsed:.1f} FPS '
            f'Mbps={size*8/elapsed/1e6:.2f} seq_gaps_total={skipped} '
            f'queue_drop_total={dropped}')
        self.published = 0
        self.report = time.monotonic()

    def close(self):
        self.z_session.close()


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = VideoReceiver()
        rclpy.spin(node)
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
