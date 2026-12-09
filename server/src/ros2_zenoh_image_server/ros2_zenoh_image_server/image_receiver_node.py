"""Server A: legacy Demo 04 Zenoh wire protocol -> save/show image + ROS 2 topic + ACK."""
import json
import os
import queue
import subprocess
import time
import uuid
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import CompressedImage
import zenoh

IMAGE_KEY = 'nvidia/nodes/server/inbox/image'
ACK_KEY = 'nvidia/nodes/client/inbox/image_ack'
ROS_TOPIC = '/robot_01/camera/image/compressed'
MAX_IMAGE_BYTES = 25 * 1024 * 1024
MAX_META_BYTES = 65536


def open_zenoh(endpoint, config_file):
    if config_file:
        return zenoh.open(zenoh.Config.from_file(str(Path(config_file).expanduser())))
    cfg = zenoh.Config.from_json5(json.dumps({
        'mode': 'client',
        'connect': {'endpoints': [endpoint]},
        'scouting': {'multicast': {'enabled': False}},
    }))
    return zenoh.open(cfg)


class ImageReceiver(Node):
    def __init__(self):
        super().__init__('zenoh_image_receiver')
        self.declare_parameter('endpoint', 'tcp/100.102.129.71:7447')
        self.declare_parameter('config_file', '')
        self.declare_parameter('save_dir',
                               str(Path.home() / 'nvidia_communication_ros2_server' / 'received_images'))
        self.declare_parameter('display', True)
        self.save_dir = Path(str(self.get_parameter('save_dir').value)).expanduser()
        self.save_dir.mkdir(parents=True, exist_ok=True)
        self.display = bool(self.get_parameter('display').value)
        self.inbox = queue.Queue(maxsize=16)
        qos = QoSProfile(history=HistoryPolicy.KEEP_LAST, depth=2,
                         reliability=ReliabilityPolicy.BEST_EFFORT)
        self.ros_pub = self.create_publisher(CompressedImage, ROS_TOPIC, qos)
        self.session = open_zenoh(
            str(self.get_parameter('endpoint').value),
            str(self.get_parameter('config_file').value))
        self.ack_pub = self.session.declare_publisher(
            ACK_KEY, congestion_control=zenoh.CongestionControl.BLOCK)
        self.image_sub = self.session.declare_subscriber(IMAGE_KEY, self.on_image)
        self.timer = self.create_timer(0.01, self.drain)
        self.get_logger().info(f'Listening Zenoh: {IMAGE_KEY}')
        self.get_logger().info(f'ACK Zenoh: {ACK_KEY}')
        self.get_logger().info(f'Publishing ROS 2: {ROS_TOPIC}')
        self.get_logger().info(f'Saving to: {self.save_dir}')

    def on_image(self, sample):
        try:
            self.inbox.put_nowait(sample.payload.to_bytes())
        except queue.Full:
            self.get_logger().error('Incoming image queue full; image dropped')
        except Exception as exc:
            self.get_logger().error(f'Zenoh callback error: {exc}')

    def drain(self):
        # Avoid doing I/O or opening windows on Zenoh's callback thread.
        for _ in range(4):
            try:
                raw = self.inbox.get_nowait()
            except queue.Empty:
                break
            self.process_packet(raw)

    def process_packet(self, raw):
        started_ns = time.perf_counter_ns()
        try:
            if len(raw) < 5:
                raise ValueError('Packet too short')
            meta_len = int.from_bytes(raw[:4], 'big')
            if not 0 < meta_len <= MAX_META_BYTES or 4 + meta_len >= len(raw):
                raise ValueError('Invalid metadata length')
            meta = json.loads(raw[4:4 + meta_len].decode('utf-8'))
            data = raw[4 + meta_len:]
            if not 0 < len(data) <= MAX_IMAGE_BYTES:
                raise ValueError('Invalid image size')
            is_png = data.startswith(b'\x89PNG\r\n\x1a\n')
            is_jpeg = data.startswith(b'\xff\xd8')
            if not (is_png or is_jpeg):
                raise ValueError('Payload is not a JPEG/PNG image')
            frame = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
            if frame is None:
                raise ValueError('Cannot decode image')
            height, width = frame.shape[:2]

            rid = str(meta.get('request_id', ''))
            if not rid:
                raise ValueError('Missing request_id')
            ext = '.png' if is_png else '.jpg'
            original = Path(str(meta.get('filename', 'image' + ext))).name
            # Prevent filename collisions and path traversal.
            filename = f'{datetime.now():%Y%m%d_%H%M%S_%f}_{uuid.uuid4().hex[:8]}_{original}'
            output_path = self.save_dir / filename
            output_path.write_bytes(data)

            ros_msg = CompressedImage()
            ros_msg.header.stamp = self.get_clock().now().to_msg()
            ros_msg.header.frame_id = 'camera_color_optical_frame'
            ros_msg.format = 'png' if is_png else 'jpeg'
            ros_msg.data = data
            self.ros_pub.publish(ros_msg)

            processing_ms = (time.perf_counter_ns() - started_ns) / 1e6
            ack = {
                'request_id': rid,
                'status': 'ok',
                'width': width,
                'height': height,
                'processing_ms': round(processing_ms, 3),
                'filename': filename,
            }
            self.ack_pub.put(json.dumps(ack).encode('utf-8'))
            self.get_logger().info(
                f'RECEIVED file={filename} bytes={len(data)} '
                f'{width}x{height} processing={processing_ms:.3f}ms ACK sent')

            if self.display:
                if os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY'):
                    try:
                        subprocess.Popen(['xdg-open', str(output_path)],
                                         stdout=subprocess.DEVNULL,
                                         stderr=subprocess.DEVNULL,
                                         start_new_session=True)
                    except Exception as exc:
                        self.get_logger().warning(f'Could not launch image viewer: {exc}')
                else:
                    self.get_logger().warning('No GUI display found; image saved to disk')
        except Exception as exc:
            self.get_logger().error(f'Invalid packet/image: {exc}')

    def close(self):
        if hasattr(self, 'session'):
            self.session.close()


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = ImageReceiver()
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