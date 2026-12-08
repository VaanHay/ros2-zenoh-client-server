"""ROS 2 push-to-talk English STT node (without VAD).

Subscribe: /robot_01/voice/record (std_msgs/Bool)  True=press, False=release.
Publish:   /robot_01/text/send (std_msgs/String)    Consumed by existing Zenoh TextSender.

Microphone records only while the button is held. Audio is kept in RAM.
"""

import queue
import threading
import time

import numpy as np
import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool, String
import sounddevice as sd
from faster_whisper import WhisperModel

CONTROL_TOPIC = '/robot_01/voice/record'
TEXT_TOPIC = '/robot_01/text/send'
SAMPLE_RATE = 16000
BLOCK_SIZE = 1024


class SpeechToTextNode(Node):
    def __init__(self):
        super().__init__('speech_to_text_node')
        self.declare_parameter('model', 'base.en')
        self.declare_parameter('device', 'cpu')
        self.declare_parameter('compute_type', 'int8')
        self.declare_parameter('cpu_threads', 2)
        self.declare_parameter('microphone', -1)
        self.declare_parameter('max_record_s', 15.0)
        self.declare_parameter('min_record_s', 0.25)
        self.declare_parameter('min_rms', 0.0015)

        model_name = str(self.get_parameter('model').value)
        device = str(self.get_parameter('device').value)
        compute_type = str(self.get_parameter('compute_type').value)
        cpu_threads = max(1, int(self.get_parameter('cpu_threads').value))
        mic_idx = int(self.get_parameter('microphone').value)
        self.mic = None if mic_idx < 0 else mic_idx
        self.max_record_s = float(self.get_parameter('max_record_s').value)
        self.min_record_s = float(self.get_parameter('min_record_s').value)
        self.min_rms = float(self.get_parameter('min_rms').value)
        if not (0 < self.min_record_s < self.max_record_s <= 120):
            raise ValueError('Require 0 < min_record_s < max_record_s <= 120')
        if self.min_rms < 0:
            raise ValueError('min_rms must be >= 0')
        self.max_samples = int(self.max_record_s * SAMPLE_RATE)

        self.lock = threading.Lock()
        self.recording = False
        self.frames = []
        self.samples_count = 0
        self.overruns = 0
        self.stop_event = threading.Event()

        self.audio_jobs = queue.Queue(maxsize=3)
        self.results = queue.Queue(maxsize=20)
        self.messages = queue.Queue(maxsize=30)

        self.text_pub = self.create_publisher(String, TEXT_TOPIC, 10)
        self.control_sub = self.create_subscription(
            Bool, CONTROL_TOPIC, self.on_control, 10
        )
        self.timer = self.create_timer(0.05, self.publish_results)

        self.get_logger().info(f'Loading Faster-Whisper: {model_name}')
        self.model = WhisperModel(
            model_name,
            device=device,
            compute_type=compute_type,
            cpu_threads=cpu_threads,
            num_workers=1,
        )

        # The PortAudio stream is created here but starts ONLY when button is pressed.
        self.stream = sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=1,
            blocksize=BLOCK_SIZE,
            dtype='float32',
            device=self.mic,
            callback=self.audio_callback,
        )
        self.asr_thread = threading.Thread(target=self.asr_worker, daemon=True)
        self.asr_thread.start()
        self.get_logger().info(f'PTT input: {CONTROL_TOPIC}')
        self.get_logger().info(f'Text output: {TEXT_TOPIC}')
        self.get_logger().info('READY - hold button to record, release to transcribe.')

    def notify(self, level, message):
        try:
            self.messages.put_nowait((level, message))
        except queue.Full:
            pass

    def audio_callback(self, indata, frames, time_info, status):
        # Called by audio device thread; keep callback quick.
        with self.lock:
            if status:
                self.overruns += 1
            if not self.recording:
                return
            remaining = self.max_samples - self.samples_count
            if remaining <= 0:
                return  # hard limit on RAM consumption
            chunk = indata[:remaining, 0].copy()
            self.frames.append(chunk)
            self.samples_count += len(chunk)

    def on_control(self, msg):
        if msg.data:
            self.start_recording()
        else:
            self.stop_recording()

    def start_recording(self):
        if self.recording:
            return
        with self.lock:
            self.frames = []
            self.samples_count = 0
            self.recording = True
        try:
            self.stream.start()
            self.get_logger().info('RECORDING... speak while holding the button.')
        except Exception as exc:
            with self.lock:
                self.recording = False
                self.frames = []
                self.samples_count = 0
            self.get_logger().error(f'Cannot start microphone: {exc}')

    def stop_recording(self):
        if not self.recording:
            return
        try:
            self.stream.stop()
        except Exception as exc:
            self.get_logger().warning(f'Cannot stop microphone: {exc}')
        with self.lock:
            self.recording = False
            frames = self.frames
            n_samples = self.samples_count
            self.frames = []
            self.samples_count = 0

        length = n_samples / SAMPLE_RATE
        if length < self.min_record_s:
            self.get_logger().info(f'Ignored short recording: {length:.2f}s')
            return
        if n_samples >= self.max_samples:
            self.get_logger().warning('Recording exceeded max_record_s; tail discarded.')
        try:
            audio = np.concatenate(frames).astype(np.float32, copy=False)
            self.audio_jobs.put_nowait(audio)
            self.get_logger().info(f'RELEASED - captured {length:.2f}s; recognizing...')
        except queue.Full:
            self.get_logger().warning('ASR queue full - recording skipped.')

    def asr_worker(self):
        while not self.stop_event.is_set():
            try:
                audio = self.audio_jobs.get(timeout=0.1)
            except queue.Empty:
                continue
            try:
                rms = float(np.sqrt(np.mean(audio ** 2)))
                if rms < self.min_rms:
                    self.notify('info', 'Recording too quiet; not transcribed.')
                    continue
                start = time.monotonic()
                segments, _ = self.model.transcribe(
                    audio,
                    language='en',
                    task='transcribe',
                    beam_size=3,
                    temperature=0.0,
                    vad_filter=False,  # Push-to-talk replaces VAD
                    condition_on_previous_text=False,
                )
                text = ' '.join(seg.text.strip() for seg in segments).strip()
                elapsed = time.monotonic() - start
                if text:
                    try:
                        self.results.put_nowait((text, elapsed))
                    except queue.Full:
                        self.notify('warning', 'Result queue full; transcript dropped.')
                else:
                    self.notify('info', 'No recognizable English speech.')
            except Exception as exc:
                self.notify('error', f'Faster-Whisper error: {exc}')
            finally:
                self.audio_jobs.task_done()

    def publish_results(self):
        for _ in range(10):
            try:
                level, message = self.messages.get_nowait()
            except queue.Empty:
                break
            getattr(self.get_logger(), level)(message)
        for _ in range(10):
            try:
                text, elapsed = self.results.get_nowait()
            except queue.Empty:
                break
            self.text_pub.publish(String(data=text))
            self.get_logger().info(f'TRANSCRIPT: {text!r} (ASR: {elapsed:.2f}s)')
        with self.lock:
            overruns = self.overruns
            self.overruns = 0
        if overruns:
            self.get_logger().warning(f'Audio warning(s): {overruns}')

    def close(self):
        self.stop_event.set()
        with self.lock:
            self.recording = False
        try:
            self.stream.close()
        except Exception:
            pass
        self.asr_thread.join(timeout=1.0)


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = SpeechToTextNode()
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
