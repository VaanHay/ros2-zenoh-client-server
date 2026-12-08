"""ROS 2 Node 1: Vietnamese/English Voice Command Recognition."""

import json
import re
import time
import unicodedata

import rclpy
from rclpy.node import Node
from std_msgs.msg import String


# ============================================================
# ROS 2 TOPICS
# ============================================================

TRANSCRIPT_TOPIC = '/robot_01/text/send'
COMMAND_TOPIC = '/robot_01/command/request'


# ============================================================
# TEXT COMMAND
# ============================================================

# Explicit text commands have priority over image/video commands.
# Example: "Send text start video" -> TEXT, not VIDEO_START.

TEXT_COMMAND = re.compile(
    r'^\s*(?:(?:please|pls|hãy|hay|vui lòng|làm ơn|'
    r'bạn hãy|bạn có thể|can you|could you)\s+)*'
    r'(?:send|transmit|gửi|gui)\s+'
    r'(?:(?:me|a|the|một)\s+)*'
    r'(?:text|message|tin nhắn|tin nhan|văn bản|van ban)\b'
    r'(?:\s+(?:saying|that says|with content|'
    r'nội dung|noi dung|rằng|rang|là|la))?'
    r'\s*[:：,，\-]?\s*(.*)$',
    re.IGNORECASE,
)


# ============================================================
# COMMAND PATTERNS
# ============================================================

PREFIX = (
    r'(?:(?:please|pls|hay|vui long|lam on|'
    r'ban hay|ban co the|giup toi|can you|could you|'
    r'would you|i want to|toi muon)\s+)*'
)

VIDEO = r'(?:video|camera|webcam|stream|streaming|livestream)'

VIDEO_FILLER = (
    r'(?:(?:the|a|my|che do|viec|luong|'
    r'truyen|phat|gui|live|truc tiep)\s+){0,4}'
)

IMAGE = r'(?:image|picture|photo|snapshot|hinh anh|anh)'

IMAGE_FILLER = (
    r'(?:(?:a|an|the|me|my|mot|buc|tam|'
    r'cho|toi|hinh)\s+){0,4}'
)


VIDEO_START = re.compile(
    rf'^{PREFIX}'
    rf'(?:start|begin|enable|open|turn on|switch on|'
    rf'stream|send|bat dau|bat|mo|kich hoat|'
    rf'truyen|phat|gui)\s+'
    rf'{VIDEO_FILLER}{VIDEO}\b'
)

VIDEO_STOP = re.compile(
    rf'^{PREFIX}'
    rf'(?:stop|end|disable|close|turn off|switch off|'
    rf'dung|ngung|tat|ket thuc)\s+'
    rf'{VIDEO_FILLER}{VIDEO}\b'
)

IMAGE_SEND = re.compile(
    rf'^{PREFIX}'
    rf'(?:send|take|capture|snap|gui|chup|lay)\s+'
    rf'{IMAGE_FILLER}{IMAGE}\b'
)


# ============================================================
# SAFETY CHECKS
# ============================================================

NEGATIVE = re.compile(
    r"\b(?:do not|don['’]?t|dont|never|not|"
    r"không|khong|đừng|chớ|chưa|chua)\b",
    re.IGNORECASE,
)

VERB = re.compile(
    r'\b(?:start|begin|enable|open|turn on|switch on|'
    r'send|take|capture|snap|stop|end|disable|'
    r'close|turn off|switch off|bat|mo|gui|chup|'
    r'dung|ngung|tat|truyen|phat)\b'
)

OBJECT = re.compile(
    r'\b(?:video|camera|webcam|stream|streaming|'
    r'livestream|image|picture|photo|snapshot|'
    r'anh|hinh)\b'
)

START_WORD = re.compile(
    r'\b(?:start|begin|enable|open|turn on|switch on|'
    r'bat dau|bat|mo|kich hoat)\b'
)

STOP_WORD = re.compile(
    r'\b(?:stop|end|disable|close|turn off|switch off|'
    r'dung|ngung|tat|ket thuc)\b'
)


# ============================================================
# TEXT NORMALIZATION
# ============================================================

def normalize(text):

    text = text.casefold().replace('đ', 'd')

    text = ''.join(
        char
        for char in unicodedata.normalize('NFD', text)
        if unicodedata.category(char) != 'Mn'
    )

    text = re.sub(r'[^a-z0-9]+', ' ', text)

    return ' '.join(text.split())


# ============================================================
# INTENT RECOGNITION
# ============================================================

def classify_transcript(text):

    original = text.strip()

    if not original:
        return 'EMPTY', ''

    # 1. Explicit text command
    match = TEXT_COMMAND.match(original)

    if match:
        payload = match.group(1).strip().strip('"\'“”‘’ ')

        if payload:
            return 'TEXT', payload

        return 'UNKNOWN', ''

    # 2. Normalize Vietnamese/English
    normalized = normalize(original)

    # 3. Detect commands
    start = bool(VIDEO_START.search(normalized))
    stop = bool(VIDEO_STOP.search(normalized))
    image = bool(IMAGE_SEND.search(normalized))

    # 4. Reject negative commands
    if (
        NEGATIVE.search(original)
        and VERB.search(normalized)
        and OBJECT.search(normalized)
    ):
        return 'UNKNOWN', ''

    # 5. Reject conflicting video commands
    if (
        (start or stop)
        and START_WORD.search(normalized)
        and STOP_WORD.search(normalized)
    ):
        return 'UNKNOWN', ''

    # 6. Reject combined image/video actions
    if (
        image
        and re.search(
            r'\b(?:video|camera|webcam|stream|streaming)\b',
            normalized
        )
        and (
            START_WORD.search(normalized)
            or STOP_WORD.search(normalized)
        )
    ):
        return 'UNKNOWN', ''

    # 7. Classification
    if stop:
        return 'VIDEO_STOP', ''

    if start:
        return 'VIDEO_START', ''

    if image:
        return 'IMAGE_SEND', ''

    # 8. Default: ordinary speech -> text
    return 'TEXT', original


# ============================================================
# ROS 2 NODE
# ============================================================

class VoiceCommandRecognition(Node):

    def __init__(self):

        super().__init__('voice_command_recognition_node')

        self.command_pub = self.create_publisher(
            String,
            COMMAND_TOPIC,
            10
        )

        self.transcript_sub = self.create_subscription(
            String,
            TRANSCRIPT_TOPIC,
            self.on_transcript,
            10
        )

        self.get_logger().info(
            f'STT input: {TRANSCRIPT_TOPIC}'
        )

        self.get_logger().info(
            f'Command output: {COMMAND_TOPIC}'
        )

        self.get_logger().info(
            'Voice Command Recognition READY'
        )

    def on_transcript(self, msg):

        intent, payload = classify_transcript(msg.data)

        if intent == 'EMPTY':
            return

        command = {
            'id': str(time.time_ns()),
            'intent': intent,
            'payload': payload,
            'transcript': msg.data.strip(),
        }

        command_json = json.dumps(
            command,
            ensure_ascii=False
        )

        self.command_pub.publish(
            String(data=command_json)
        )

        self.get_logger().info(
            f'Recognized: {intent} | payload={payload!r}'
        )


# ============================================================
# MAIN
# ============================================================

def main(args=None):

    rclpy.init(args=args)

    node = VoiceCommandRecognition()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()