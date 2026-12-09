"""ROS 2 bridge for Server GUI only. Server receiver nodes run via Launch."""

import threading
import time

from PyQt5.QtCore import QObject, pyqtSignal
from rclpy.node import Node
from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import CompressedImage
from std_msgs.msg import String

TEXT_TOPIC = "/robot_01/text/received"
IMAGE_TOPIC = "/robot_01/camera/image/compressed"
VIDEO_TOPIC = "/robot_01/camera/video/compressed"


class ROS2Signals(QObject):
    text_received = pyqtSignal(str)
    image_received = pyqtSignal(bytes)
    video_fps_changed = pyqtSignal(float)
    receiver_status_changed = pyqtSignal(str, bool)


class ROS2Interface(Node):
    def __init__(self):
        super().__init__("server_gui_node")
        self.signals = ROS2Signals()
        self._video_lock = threading.Lock()
        self._latest_video = None
        self._video_count = 0
        self._fps_start = time.monotonic()
        self._statuses = {}

        sensor_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=2,
            reliability=ReliabilityPolicy.BEST_EFFORT,
        )
        self.create_subscription(String, TEXT_TOPIC, self._on_text, 10)
        self.create_subscription(
            CompressedImage, IMAGE_TOPIC, self._on_image, sensor_qos
        )
        self.create_subscription(
            CompressedImage, VIDEO_TOPIC, self._on_video, sensor_qos
        )
        self.create_timer(1.0, self._report_fps)
        self.create_timer(1.0, self.check_receivers)
        self.get_logger().info("Server GUI subscribed to ROS 2 topics")

    def _on_text(self, msg):
        self.signals.text_received.emit(msg.data)

    def _on_image(self, msg):
        if msg.data:
            self.signals.image_received.emit(bytes(msg.data))

    def _on_video(self, msg):
        if not msg.data:
            return
        # Only the GUI preview keeps the latest frame. Other ROS nodes are unaffected.
        with self._video_lock:
            self._latest_video = bytes(msg.data)
        self._video_count += 1

    def take_latest_video(self):
        """Called by the GUI's 30 Hz display timer; returns newest JPEG only."""
        with self._video_lock:
            frame = self._latest_video
            self._latest_video = None
        return frame

    def clear_video_preview(self):
        with self._video_lock:
            self._latest_video = None

    def _report_fps(self):
        now = time.monotonic()
        duration = max(now - self._fps_start, 1e-9)
        self.signals.video_fps_changed.emit(self._video_count / duration)
        self._video_count = 0
        self._fps_start = now

    def check_receivers(self):
        # Presence of publishers in the ROS graph, not confirmation of live data.
        for kind, topic in (
            ("text", TEXT_TOPIC),
            ("image", IMAGE_TOPIC),
            ("video", VIDEO_TOPIC),
        ):
            try:
                available = bool(self.get_publishers_info_by_topic(topic))
            except Exception:
                available = False
            if self._statuses.get(kind) != available:
                self._statuses[kind] = available
                self.signals.receiver_status_changed.emit(kind, available)

    def close(self):
        """Release only GUI-owned preview data; Launch nodes are untouched."""
        self.clear_video_preview()