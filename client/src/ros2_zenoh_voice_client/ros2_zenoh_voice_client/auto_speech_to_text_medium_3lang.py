from collections import deque
import math
import queue
import re
import threading
import time
import unicodedata

import numpy as np
import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import sounddevice as sd
import webrtcvad

from faster_whisper import WhisperModel
from faster_whisper.vad import VadOptions, get_speech_timestamps


TEXT_TOPIC = '/robot_01/text/send'

SAMPLE_RATE = 16000
FRAME_MS = 30
BLOCK_SIZE = SAMPLE_RATE * FRAME_MS // 1000


class AutoSpeechToTextNode(Node):

    def __init__(self):

        super().__init__('auto_speech_to_text_node')

        # ==========================================
        # ROS 2 PARAMETERS
        # ==========================================

        # Whisper Medium - 3 languages
        self.declare_parameter('model', 'medium')
        self.declare_parameter('language', 'en')

        self.declare_parameter('device', 'cpu')
        self.declare_parameter('compute_type', 'int8')
        self.declare_parameter('cpu_threads', 4)

        self.declare_parameter('microphone', -1)

        # Recording
        self.declare_parameter('max_record_s', 15.0)
        self.declare_parameter('min_record_s', 0.1)
        self.declare_parameter('min_rms', 0.0015)

        # WebRTC VAD
        self.declare_parameter('vad_mode', 2)
        self.declare_parameter('start_speech_ms', 100)
        self.declare_parameter('silence_ms', 1000)
        self.declare_parameter('pre_roll_ms', 600)

        # Noise filtering
        self.declare_parameter('frame_min_rms', 0.008)
        self.declare_parameter('min_voiced_ratio', 0.15)

        # Whisper filtering
        self.declare_parameter('no_speech_threshold', 0.60)
        self.declare_parameter('log_prob_threshold', -1.0)

        # Silero VAD filtering
        self.declare_parameter('silero_threshold', 0.55)
        self.declare_parameter('silero_min_speech_ms', 200)

        # ==========================================
        # GET PARAMETERS
        # ==========================================

        model_name = str(
            self.get_parameter('model').value
        )

        selected_language = str(
            self.get_parameter('language').value
        )

        language_map = {
            'vi': 'vi',
            'en': 'en',
            'zh-TW': 'zh'
        }

        if selected_language not in language_map:
            raise ValueError(
                'language must be vi, en, or zh-TW'
            )

        self.language = language_map[selected_language]

        device = str(
            self.get_parameter('device').value
        )

        compute_type = str(
            self.get_parameter('compute_type').value
        )

        cpu_threads = max(
            1,
            int(self.get_parameter('cpu_threads').value)
        )

        mic_idx = int(
            self.get_parameter('microphone').value
        )

        mic = None if mic_idx < 0 else mic_idx

        self.max_record_s = float(
            self.get_parameter('max_record_s').value
        )

        self.min_record_s = float(
            self.get_parameter('min_record_s').value
        )

        self.min_rms = float(
            self.get_parameter('min_rms').value
        )

        vad_mode = int(
            self.get_parameter('vad_mode').value
        )

        start_ms = int(
            self.get_parameter('start_speech_ms').value
        )

        silence_ms = int(
            self.get_parameter('silence_ms').value
        )

        preroll_ms = int(
            self.get_parameter('pre_roll_ms').value
        )

        self.frame_min_rms = float(
            self.get_parameter('frame_min_rms').value
        )

        self.min_voiced_ratio = float(
            self.get_parameter('min_voiced_ratio').value
        )

        self.no_speech_threshold = float(
            self.get_parameter('no_speech_threshold').value
        )

        self.log_prob_threshold = float(
            self.get_parameter('log_prob_threshold').value
        )

        silero_threshold = float(
            self.get_parameter('silero_threshold').value
        )

        silero_min_speech_ms = int(
            self.get_parameter('silero_min_speech_ms').value
        )

        # ==========================================
        # VALIDATION
        # ==========================================

        if not 0 < self.min_record_s < self.max_record_s <= 120:
            raise ValueError(
                'Require 0 < min_record_s < max_record_s <= 120'
            )

        if self.min_rms < 0 or self.frame_min_rms < 0:
            raise ValueError(
                'RMS thresholds must be >= 0'
            )

        if vad_mode not in (0, 1, 2, 3):
            raise ValueError(
                'vad_mode must be 0, 1, 2 or 3'
            )

        if not (
            30 <= start_ms <= 1000
            and 30 <= silence_ms <= 5000
        ):
            raise ValueError(
                'Invalid start_speech_ms or silence_ms'
            )

        if not 0 < self.min_voiced_ratio <= 1:
            raise ValueError(
                'min_voiced_ratio must be in (0, 1]'
            )

        if not 0 < silero_threshold < 1:
            raise ValueError(
                'silero_threshold must be in (0, 1)'
            )

        if not 100 <= silero_min_speech_ms <= 2000:
            raise ValueError(
                'silero_min_speech_ms must be 100..2000'
            )

        # ==========================================
        # WEBRTC VAD
        # ==========================================

        self.start_frames = math.ceil(
            start_ms / FRAME_MS
        )

        self.silence_frames = math.ceil(
            silence_ms / FRAME_MS
        )

        self.preroll_frames = max(
            self.start_frames,
            math.ceil(preroll_ms / FRAME_MS)
        )

        self.max_frames = max(
            1,
            math.floor(
                self.max_record_s * 1000 / FRAME_MS
            )
        )

        self.vad = webrtcvad.Vad(vad_mode)

        # ==========================================
        # SILERO VAD
        # ==========================================

        # Protect the shared Silero model state
        self.silero_lock = threading.Lock()

        # Check before starting recording
        self.silero_start_options = VadOptions(
            threshold=silero_threshold,
            min_speech_duration_ms=180,
            min_silence_duration_ms=120,
            speech_pad_ms=50
        )

        # Check before sending audio to Whisper
        self.silero_full_options = VadOptions(
            threshold=silero_threshold,
            min_speech_duration_ms=silero_min_speech_ms,
            min_silence_duration_ms=200,
            speech_pad_ms=100
        )

        # ==========================================
        # THREAD CONTROL
        # ==========================================

        self.stop_event = threading.Event()

        self.audio_queue = queue.Queue(maxsize=150)
        self.audio_jobs = queue.Queue(maxsize=3)

        self.results = queue.Queue(maxsize=20)
        self.messages = queue.Queue(maxsize=30)

        self.dropped_frames = 0
        self.audio_warnings = 0

        self.counter_lock = threading.Lock()

        # ==========================================
        # ROS 2 PUBLISHER
        # ==========================================

        self.text_pub = self.create_publisher(
            String,
            TEXT_TOPIC,
            10
        )

        self.timer = self.create_timer(
            0.05,
            self.publish_results
        )

        # ==========================================
        # LOAD WHISPER MEDIUM
        # ==========================================

        self.get_logger().info(
            f'Loading Faster-Whisper: {model_name}'
        )

        self.model = WhisperModel(
            model_name,
            device=device,
            compute_type=compute_type,
            cpu_threads=cpu_threads,
            num_workers=1
        )

        # ==========================================
        # MICROPHONE
        # ==========================================

        self.stream = sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=1,
            blocksize=BLOCK_SIZE,
            dtype='int16',
            device=mic,
            callback=self.audio_callback
        )

        # ==========================================
        # THREADS
        # ==========================================

        self.vad_thread = threading.Thread(
            target=self.vad_worker,
            daemon=True
        )

        self.asr_thread = threading.Thread(
            target=self.asr_worker,
            daemon=True
        )

        self.vad_thread.start()
        self.asr_thread.start()

        try:
            self.stream.start()

        except Exception:
            self.stop_event.set()
            self.stream.close()
            raise

        self.get_logger().info(
            f'Selected language: {selected_language} '
            f'(Whisper: {self.language})'
        )

        self.get_logger().info(
            f'Text output: {TEXT_TOPIC}'
        )

        self.get_logger().info(
            'READY - WebRTC + Silero speech detection enabled.'
        )

    # ==============================================
    # LOGGING
    # ==============================================

    def notify(self, level, message):

        try:
            self.messages.put_nowait(
                (level, message)
            )

        except queue.Full:
            pass

    # ==============================================
    # AUDIO CALLBACK
    # ==============================================

    def audio_callback(
        self,
        indata,
        frames,
        time_info,
        status
    ):

        if self.stop_event.is_set():
            return

        if status or frames != BLOCK_SIZE:

            with self.counter_lock:
                self.audio_warnings += 1

        if frames != BLOCK_SIZE:
            return

        try:
            self.audio_queue.put_nowait(
                indata[:, 0].tobytes()
            )

        except queue.Full:

            with self.counter_lock:
                self.dropped_frames += 1

    # ==============================================
    # CONVERT AUDIO
    # ==============================================

    @staticmethod
    def to_float_audio(pcm_bytes):

        return (
            np.frombuffer(
                pcm_bytes,
                dtype=np.int16
            ).astype(np.float32) / 32768.0
        )

    # ==============================================
    # SILERO SPEECH DETECTION
    # ==============================================

    def speech_timestamps(self, audio, options):

        with self.silero_lock:

            return get_speech_timestamps(
                audio,
                options
            )

    # ==============================================
    # WEBRTC VAD WORKER
    # ==============================================

    def vad_worker(self):

        pre_roll = deque(
            maxlen=self.preroll_frames
        )

        speaking = False

        start_count = 0
        silence_count = 0
        voiced_count = 0

        speech_chunks = []

        while not self.stop_event.is_set():

            try:

                frame = self.audio_queue.get(
                    timeout=0.1
                )

            except queue.Empty:
                continue

            try:

                pcm = self.to_float_audio(frame)

                frame_rms = float(
                    np.sqrt(
                        np.mean(pcm * pcm)
                    )
                )

                voiced = (
                    frame_rms >= self.frame_min_rms
                    and self.vad.is_speech(
                        frame,
                        SAMPLE_RATE
                    )
                )

                # ======================================
                # STEP 1: WEBRTC DETECTS SPEECH
                # ======================================

                if not speaking:

                    pre_roll.append(frame)

                    start_count = (
                        start_count + 1
                        if voiced
                        else 0
                    )

                    if start_count >= self.start_frames:

                        # ==================================
                        # STEP 2: SILERO CONFIRMS SPEECH
                        # ==================================

                        candidate = self.to_float_audio(
                            b''.join(pre_roll)
                        )

                        confirmed = bool(
                            self.speech_timestamps(
                                candidate,
                                self.silero_start_options
                            )
                        )

                        # Ignore unconfirmed speech
                        if not confirmed:

                            start_count = 0
                            continue

                        # ==================================
                        # START RECORDING
                        # ==================================

                        speaking = True

                        speech_chunks = list(pre_roll)

                        voiced_count = start_count
                        silence_count = 0

                        pre_roll.clear()

                        self.notify(
                            'info',
                            'SPEECH DETECTED - recording...'
                        )

                # ======================================
                # RECORDING AUDIO
                # ======================================

                else:

                    speech_chunks.append(frame)

                    if voiced:

                        voiced_count += 1
                        silence_count = 0

                    else:

                        silence_count += 1

                    max_reached = (
                        len(speech_chunks)
                        >= self.max_frames
                    )

                    phrase_done = (
                        silence_count
                        >= self.silence_frames
                    )

                    # ==================================
                    # END OF SPEECH
                    # ==================================

                    if phrase_done or max_reached:

                        duration = (
                            len(speech_chunks)
                            * FRAME_MS / 1000
                        )

                        voiced_duration = (
                            voiced_count
                            * FRAME_MS / 1000
                        )

                        voiced_ratio = (
                            voiced_count
                            / max(1, len(speech_chunks))
                        )

                        if (
                            voiced_duration >= self.min_record_s
                            and voiced_ratio >= self.min_voiced_ratio
                        ):

                            try:

                                self.audio_jobs.put_nowait(
                                    b''.join(speech_chunks)
                                )

                                self.notify(
                                    'info',
                                    f'SPEECH ENDED - '
                                    f'{duration:.2f}s captured; '
                                    f'processing...'
                                )

                            except queue.Full:

                                self.notify(
                                    'warning',
                                    'ASR queue full; utterance skipped.'
                                )

                        else:

                            self.notify(
                                'info',
                                'Audio too short/noisy ignored '
                                f'(voiced={voiced_duration:.2f}s).'
                            )

                        # RESET
                        speaking = False

                        start_count = 0
                        silence_count = 0
                        voiced_count = 0

                        speech_chunks = []
                        pre_roll.clear()

            except Exception as exc:

                self.notify(
                    'error',
                    f'VAD error: {exc}'
                )

                speaking = False

                start_count = 0
                silence_count = 0
                voiced_count = 0

                speech_chunks = []
                pre_roll.clear()

            finally:

                self.audio_queue.task_done()

    # ==============================================
    # REPEATED HALLUCINATION FILTER
    # ==============================================

    @staticmethod
    def repeated_hallucination(text):

        tokens = re.findall(
            r'[^\W\d_]+',
            text.casefold(),
            flags=re.UNICODE
        )

        if len(tokens) < 4:
            return False

        for n in (1, 2, 3, 4):

            for i in range(
                len(tokens) - n + 1
            ):

                pattern = tokens[i:i + n]

                count = 1
                j = i + n

                while (
                    j + n <= len(tokens)
                    and tokens[j:j + n] == pattern
                ):

                    count += 1
                    j += n

                if count >= (
                    4 if n == 1 else 3
                ):
                    return True

        return False

    # ==============================================
    # COMMON HALLUCINATION FILTER
    # ==============================================

    @staticmethod
    def is_common_hallucination(text):

        normalized = unicodedata.normalize(
            'NFD',
            text.casefold()
        )

        normalized = ''.join(
            ch
            for ch in normalized
            if unicodedata.category(ch) != 'Mn'
        ).replace('đ', 'd')

        normalized = ' '.join(
            re.sub(
                r'[^a-z0-9\s]',
                ' ',
                normalized
            ).split()
        )

        promotion = (
            'dang ky kenh' in normalized
            or 'subscribe cho kenh' in normalized
        )

        outro = any(
            phrase in normalized
            for phrase in (
                'ung ho kenh',
                'kenh cua minh',
                'video',
                'khong bo lo',
                'xem nhung video',
                'nhung video moi nhat'
            )
        )

        return promotion and outro

    # ==============================================
    # WHISPER MEDIUM ASR WORKER
    # ==============================================

    def asr_worker(self):

        while not self.stop_event.is_set():

            try:

                pcm_bytes = self.audio_jobs.get(
                    timeout=0.1
                )

            except queue.Empty:
                continue

            try:

                audio = self.to_float_audio(
                    pcm_bytes
                )

                rms = float(
                    np.sqrt(
                        np.mean(audio * audio)
                    )
                )

                if rms < self.min_rms:

                    self.notify(
                        'info',
                        'Audio too quiet; skipped.'
                    )

                    continue

                # ======================================
                # SILERO FULL AUDIO VERIFICATION
                # ======================================

                speech_chunks = self.speech_timestamps(
                    audio,
                    self.silero_full_options
                )

                voiced_sec = sum(
                    chunk['end'] - chunk['start']
                    for chunk in speech_chunks
                ) / SAMPLE_RATE

                min_speech_sec = (
                    self.silero_full_options.min_speech_duration_ms
                    / 1000
                )

                if voiced_sec < min_speech_sec:

                    self.notify(
                        'info',
                        'Silero VAD rejected noise/silence; '
                        'no transcription.'
                    )

                    continue

                # ======================================
                # REMOVE SILENCE FROM AUDIO
                # ======================================

                clean_audio = np.concatenate([
                    audio[chunk['start']:chunk['end']]
                    for chunk in speech_chunks
                ])

                start = time.monotonic()

                # ======================================
                # WHISPER MEDIUM TRANSCRIPTION
                # ======================================

                segments, info = self.model.transcribe(
                    clean_audio,
                    language=self.language,
                    task='transcribe',
                    beam_size=5,
                    temperature=0.0,
                    vad_filter=False,
                    condition_on_previous_text=False,
                    no_speech_threshold=self.no_speech_threshold,
                    log_prob_threshold=self.log_prob_threshold,
                    compression_ratio_threshold=2.4
                )

                accepted = []

                # ======================================
                # FILTER SEGMENTS
                # ======================================

                for segment in segments:

                    no_speech = float(
                        segment.no_speech_prob
                    )

                    logprob = float(
                        segment.avg_logprob
                    )

                    if (
                        no_speech > self.no_speech_threshold
                        and logprob < -0.5
                    ):
                        continue

                    if logprob < self.log_prob_threshold:
                        continue

                    segment_text = (
                        segment.text.strip()
                    )

                    if self.is_common_hallucination(
                        segment_text
                    ):

                        self.notify(
                            'warning',
                            'Common ASR hallucination ignored.'
                        )

                        continue

                    accepted.append(
                        segment_text
                    )

                # ======================================
                # MERGE TRANSCRIPT
                # ======================================

                text = ' '.join(
                    accepted
                ).strip()

                # ======================================
                # FILTER COMMON HALLUCINATION
                # ======================================

                if (
                    text
                    and self.is_common_hallucination(text)
                ):

                    self.notify(
                        'warning',
                        'Common ASR hallucination ignored.'
                    )

                    continue

                # ======================================
                # FILTER REPETITIONS
                # ======================================

                if (
                    text
                    and self.repeated_hallucination(text)
                ):

                    self.notify(
                        'warning',
                        'Repeated ASR hallucination ignored.'
                    )

                    continue

                elapsed = (
                    time.monotonic() - start
                )

                # ======================================
                # SAVE RESULT
                # ======================================

                if text:

                    try:

                        self.results.put_nowait(
                            (text, elapsed)
                        )

                    except queue.Full:

                        self.notify(
                            'warning',
                            'Result queue full; transcript dropped.'
                        )

                else:

                    self.notify(
                        'info',
                        'No clear speech detected.'
                    )

            except Exception as exc:

                self.notify(
                    'error',
                    f'Faster-Whisper error: {exc}'
                )

            finally:

                self.audio_jobs.task_done()

    # ==============================================
    # ROS 2 PUBLISH RESULTS
    # ==============================================

    def publish_results(self):

        for _ in range(10):

            try:

                level, message = (
                    self.messages.get_nowait()
                )

            except queue.Empty:
                break

            if level == 'info':

                self.get_logger().info(
                    message
                )

            elif level == 'warning':

                self.get_logger().warning(
                    message
                )

            elif level == 'error':

                self.get_logger().error(
                    message
                )

        for _ in range(10):

            try:

                text, elapsed = (
                    self.results.get_nowait()
                )

            except queue.Empty:
                break

            self.text_pub.publish(
                String(data=text)
            )

            self.get_logger().info(
                f'TRANSCRIPT: {text!r} '
                f'(ASR: {elapsed:.2f}s)'
            )

        with self.counter_lock:

            warnings = self.audio_warnings
            dropped = self.dropped_frames

            self.audio_warnings = 0
            self.dropped_frames = 0

        if warnings:

            self.get_logger().warning(
                f'Audio warning(s): {warnings}'
            )

        if dropped:

            self.get_logger().warning(
                'Audio queue overflow: '
                f'{dropped} frame(s) lost'
            )

    # ==============================================
    # CLEAN SHUTDOWN
    # ==============================================

    def close(self):

        self.stop_event.set()

        try:

            self.stream.stop()
            self.stream.close()

        except Exception:
            pass

        for worker in (
            self.vad_thread,
            self.asr_thread
        ):

            worker.join(timeout=1.0)


# ==============================================
# MAIN
# ==============================================

def main(args=None):

    rclpy.init(args=args)

    node = None

    try:

        node = AutoSpeechToTextNode()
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