"""Independent ROS 2 subscriber + OpenCV video display, isolated from receiver."""
import time

import cv2
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from sensor_msgs.msg import CompressedImage


class VideoViewer(Node):
    def __init__(self):
        super().__init__('ros2_video_viewer')
        self.declare_parameter('topic', '/robot_01/camera/video/compressed')
        self.topic = str(self.get_parameter('topic').value)
        qos = QoSProfile(history=HistoryPolicy.KEEP_LAST, depth=1,
                         reliability=ReliabilityPolicy.BEST_EFFORT)
        self.latest = None
        self.closed = False
        self.new_count = 0
        self.displayed = 0
        self.report = time.monotonic()
        self.sub = self.create_subscription(CompressedImage, self.topic, self.on_frame, qos)
        self.draw_timer = self.create_timer(1/60, self.show_latest)
        self.report_timer = self.create_timer(5.0, self.log_stats)
        self.get_logger().info(f'Viewing ROS 2 topic: {self.topic} (press q in the video window)')

    def on_frame(self, msg):
        self.latest = bytes(msg.data)
        self.new_count += 1

    def show_latest(self):
        if self.latest is None:
            return
        jpeg = self.latest
        self.latest = None
        frame = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
        if frame is None:
            return
        cv2.imshow('ROS 2 Video - Server A', frame)
        self.displayed += 1
        if cv2.waitKey(1) & 0xFF == ord('q'):
            self.closed = True

    def log_stats(self):
        elapsed = max(1e-9, time.monotonic()-self.report)
        self.get_logger().info(
            f'ROS2_SUB={self.new_count/elapsed:.1f} FPS '
            f'DISPLAY={self.displayed/elapsed:.1f} FPS')
        self.new_count = 0
        self.displayed = 0
        self.report = time.monotonic()


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = VideoViewer()
        while rclpy.ok() and not node.closed:
            rclpy.spin_once(node, timeout_sec=0.1)
    except KeyboardInterrupt:
        pass
    finally:
        cv2.destroyAllWindows()
        if node:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
