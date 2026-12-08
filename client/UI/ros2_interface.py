"""ROS 2 bridge for Client GUI; nodes are launched separately."""

import json
from time import monotonic

from PyQt5.QtCore import QObject, pyqtSignal
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from sensor_msgs.msg import CompressedImage
from std_msgs.msg import String, Float32


# ==============================================
# ROS 2 TOPICS
# ==============================================

REQUEST_TOPIC = '/robot_01/request'
IMAGE_ACK_TOPIC = '/robot_01/image/ack'
TEXT_RESPONSE_TOPIC = '/robot_01/text/response'
AI_TEXT_TOPIC = '/robot_01/ai/text/received'
VOICE_TEXT_TOPIC = '/robot_01/text/send'
AUDIO_LEVEL_TOPIC = '/robot_01/voice/audio_level'
VIDEO_LOCAL_TOPIC = '/robot_01/camera/local/compressed'

SENDER_NODES = {
    'text': '/zenoh_text_sender',
    'image': '/zenoh_image_sender',
    'video': '/zenoh_video_sender',
}


# ==============================================
# QT SIGNALS
# ==============================================

class ROS2Signals(QObject):

    log_signal = pyqtSignal(str, str)
    sender_status_signal = pyqtSignal(dict)
    rtt_signal = pyqtSignal(float)
    voice_transcript_signal = pyqtSignal(str)
    video_fps_signal = pyqtSignal(float)
    mic_level_signal = pyqtSignal(float)


# ==============================================
# ROS 2 INTERFACE
# ==============================================

class ROS2Interface(Node):

    def __init__(self):
        super().__init__('client_gui_node')

        self.signals = ROS2Signals()

        # ======================================
        # Request Publisher
        # ======================================

        self.request_pub = self.create_publisher(
            String,
            REQUEST_TOPIC,
            10
        )

        # ======================================
        # Image ACK Subscriber
        # ======================================

        self.image_ack_sub = self.create_subscription(
            String,
            IMAGE_ACK_TOPIC,
            self.on_image_ack,
            10
        )

        # ======================================
        # Text Response Subscriber (ACK)
        # ======================================

        self.text_response_sub = self.create_subscription(
            String,
            TEXT_RESPONSE_TOPIC,
            self.on_text_response,
            10
        )

        # ======================================
        # AI Text Subscriber (NEW)
        # ======================================

        self.ai_text_sub = self.create_subscription(
            String,
            AI_TEXT_TOPIC,
            self.on_ai_text,
            10
        )

        # ======================================
        # Voice Text Subscriber
        # ======================================

        # Display recognized speech only;
        # never publish it again from GUI.

        self.voice_text_sub = self.create_subscription(
            String,
            VOICE_TEXT_TOPIC,
            self.on_voice_text,
            10
        )

        # ======================================
        # Sender Status
        # ======================================

        self.status_timer = self.create_timer(
            2.0,
            self.check_sender_status
        )

        self.last_sender_status = None

        # ======================================
        # Video FPS Monitoring
        # ======================================

        self.video_frame_count = 0
        self.video_fps_start = monotonic()

        video_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=2,
            reliability=ReliabilityPolicy.BEST_EFFORT
        )

        self.video_fps_sub = self.create_subscription(
            CompressedImage,
            VIDEO_LOCAL_TOPIC,
            self.on_video_frame,
            video_qos
        )

        self.video_fps_timer = self.create_timer(
            1.0,
            self.calculate_video_fps
        )

        # ======================================
        # Microphone Audio Level
        # ======================================

        audio_level_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
            reliability=ReliabilityPolicy.BEST_EFFORT
        )

        self.audio_level_sub = self.create_subscription(
            Float32,
            AUDIO_LEVEL_TOPIC,
            self.on_audio_level,
            audio_level_qos
        )

    # ==========================================
    # GUI Log
    # ==========================================

    def set_log_callback(self, callback):
        self.signals.log_signal.connect(callback)

    def log(self, level, message):
        self.signals.log_signal.emit(level, message)

    # ==========================================
    # Sender Status
    # ==========================================

    def check_sender_status(self):

        names = {
            (
                '/' + '/'.join(
                    part for part in (namespace, name) if part
                ).strip('/')
            )
            for name, namespace
            in self.get_node_names_and_namespaces()
        }

        status = {
            key: node_name in names
            for key, node_name in SENDER_NODES.items()
        }

        if status != self.last_sender_status:
            self.last_sender_status = status
            self.signals.sender_status_signal.emit(status)

    # ==========================================
    # Publish Request
    # ==========================================

    def publish_request(self, command, text=None, language=None):

        data = {'command': command}

        if text is not None:
            data['text'] = text

        if language is not None:
            data['language'] = language

        if self.request_pub.get_subscription_count() == 0:
            self.log(
                'WARN',
                'No node subscribed to /robot_01/request'
            )
            return False

        self.request_pub.publish(
            String(
                data=json.dumps(data, ensure_ascii=False)
            )
        )

        return True

    # ==========================================
    # Client Commands
    # ==========================================

    def send_text(self, text):
        return self.publish_request('SEND_TEXT', text)

    def send_image(self):
        return self.publish_request('SEND_IMAGE')

    def start_video(self):
        return self.publish_request('VIDEO_ON')

    def stop_video(self):
        return self.publish_request('VIDEO_OFF')

    def start_voice(self, language='vi'):
        return self.publish_request(
            'VOICE_ON',
            language=language
        )

    def stop_voice(self):
        return self.publish_request('VOICE_OFF')

    # ==========================================
    # Voice Transcript
    # ==========================================

    def on_voice_text(self, msg):

        text = msg.data.strip()

        if text:
            self.signals.voice_transcript_signal.emit(text)

    # ==========================================
    # Microphone Audio Level
    # ==========================================

    def on_audio_level(self, msg):

        level = float(msg.data)

        if 0.0 <= level <= 100.0:
            self.signals.mic_level_signal.emit(level)

    # ==========================================
    # Video FPS
    # ==========================================

    def on_video_frame(self, msg):

        # Count frames only;
        # no decoding, display or retransmission.

        self.video_frame_count += 1

    def calculate_video_fps(self):

        now = monotonic()
        elapsed = now - self.video_fps_start

        if elapsed <= 0:
            return

        fps = self.video_frame_count / elapsed

        self.video_frame_count = 0
        self.video_fps_start = now

        self.signals.video_fps_signal.emit(fps)

    # ==========================================
    # RTT Signal
    # ==========================================

    def _emit_rtt(self, value):

        try:
            rtt = float(value)

            if 0 <= rtt < float('inf'):
                self.signals.rtt_signal.emit(rtt)

        except (TypeError, ValueError):
            pass

    # ==========================================
    # Image ACK
    # ==========================================

    def on_image_ack(self, msg):

        try:
            ack = json.loads(msg.data)

            if not isinstance(ack, dict):
                raise ValueError('ACK is not a JSON object')

        except (ValueError, TypeError) as exc:
            self.log('WARN', f'Invalid Image ACK: {exc}')
            return

        status = str(ack.get('status', '')).lower()

        filename = ack.get(
            'client_filename',
            ack.get('filename', '?')
        )

        rtt = ack.get('rtt_ms')

        rtt_text = (
            f' | RTT={rtt} ms'
            if rtt is not None
            else ''
        )

        if status in (
            'error',
            'failed',
            'failure',
            'rejected',
            'timeout'
        ):

            self.log(
                'ERROR',
                f'Image ACK: {status} | {filename}{rtt_text}'
            )

        else:

            self._emit_rtt(rtt)

            self.log(
                'ACK',
                f'Image received: {filename}{rtt_text}'
                f' | status={status or "unknown"}'
            )

    # ==========================================
    # Text Response (ACK)
    # ==========================================

    def on_text_response(self, msg):

        try:
            response = json.loads(msg.data)

            if not isinstance(response, dict):
                raise ValueError(
                    'Response is not a JSON object'
                )

        except (ValueError, TypeError) as exc:

            self.log(
                'WARN',
                f'Invalid Text Response: {exc}'
            )

            return

        status = str(response.get('status', 'unknown'))
        result = response.get('result', '')
        rtt = response.get('rtt_ms')

        rtt_text = (
            f' | RTT={rtt} ms'
            if rtt is not None
            else ''
        )

        self._emit_rtt(rtt)

        self.log(
            'TEXT',
            f'Response ({status}): {result}{rtt_text}'
        )

    # ==========================================
    # AI Text Response (NEW)
    # ==========================================

    def on_ai_text(self, msg):

        text = msg.data

        if not text.strip():
            return

        # Display AI response in Command Status.
        self.log('AI', text)