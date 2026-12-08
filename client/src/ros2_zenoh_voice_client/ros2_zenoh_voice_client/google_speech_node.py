import json
import queue
import threading
import time
from collections import deque

import numpy as np
import onnxruntime as ort
import rclpy
from huggingface_hub import hf_hub_download
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from speech_recognition import AudioData, Microphone, Recognizer
from std_msgs.msg import String
from std_msgs.msg import Float32
from transformers import WhisperFeatureExtractor

REQUEST_TOPIC = "/robot_01/request"
AUDIO_LEVEL_TOPIC = "/robot_01/voice/audio_level"


class GoogleSpeechNode(Node):
    SAMPLE_RATE = 16000
    SAMPLE_WIDTH = 2  # PCM 16-bit mono

    def __init__(self):
        super().__init__('google_speech_node')

        # ==========================================
        # ROS 2 PUBLISHER
        # ==========================================

        self.text_pub = self.create_publisher(
            String,
            '/robot_01/text/send',
            10
        )

        # Audio level for the GUI (independent of speech recognition).
        audio_level_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
            reliability=ReliabilityPolicy.BEST_EFFORT
        )
        self.audio_level_pub = self.create_publisher(
            Float32, AUDIO_LEVEL_TOPIC, audio_level_qos
        )

        # ==========================================
        # PARAMETERS
        # ==========================================

        self.declare_parameter('language', 'vi')

        # Silence before checking Smart Turn
        self.declare_parameter('pause_threshold', 0.85)

        # Smart Turn completion probability threshold
        self.declare_parameter('eot_threshold', 0.70)

        # Maximum silence when turn is incomplete
        self.declare_parameter('max_silence_seconds', 2.5)

        # Maximum accumulated turn duration
        self.declare_parameter('max_turn_seconds', 30.0)

        # Optional local ONNX model
        self.declare_parameter('model_path', '')

        # ==========================================
        # LANGUAGE CONFIGURATION
        # ==========================================

        choice = str(
            self.get_parameter('language').value
        ).strip().lower()

        self.language_map = {
            'vi': ('vi-VN', 'Vietnamese'),
            'en': ('en-US', 'English'),
            'tw': ('zh-TW', 'Chinese (Taiwan)')
        }

        if choice not in self.language_map:
            raise ValueError(
                'Language is required: vi, en, tw'
            )

        self.language, language_name = self.language_map[choice]

        self.pause_threshold = float(
            self.get_parameter('pause_threshold').value
        )

        self.eot_threshold = float(
            self.get_parameter('eot_threshold').value
        )

        self.max_silence = float(
            self.get_parameter('max_silence_seconds').value
        )

        self.max_turn = float(
            self.get_parameter('max_turn_seconds').value
        )

        if not (0.0 < self.eot_threshold <= 1.0):
            raise ValueError('Invalid eot_threshold')

        if not (0 < self.pause_threshold < self.max_silence):
            raise ValueError('Invalid silence parameters')

        if self.max_turn <= 0:
            raise ValueError('Invalid duration parameters')

        self.get_logger().info(
            f'LANGUAGE: {language_name} ({self.language})'
        )

        # ==========================================
        # LOAD SMART TURN V3.2
        # ==========================================

        self.get_logger().info(
            'LOADING: Smart Turn v3.2 (ONNX CPU)'
        )

        model_path = str(
            self.get_parameter('model_path').value
        ).strip()

        if not model_path:
            model_path = hf_hub_download(
                repo_id='pipecat-ai/smart-turn-v3',
                filename='smart-turn-v3.2-cpu.onnx'
            )

        options = ort.SessionOptions()
        options.intra_op_num_threads = 1

        self.smart_session = ort.InferenceSession(
            model_path,
            sess_options=options,
            providers=['CPUExecutionProvider']
        )

        self.feature_extractor = WhisperFeatureExtractor(
            chunk_length=8
        )

        self.get_logger().info(
            'SMART TURN: MODEL READY'
        )

        # ==========================================
        # SPEECH RECOGNITION
        # ==========================================

        self.recognizer = Recognizer()
        self.google_recognizer = Recognizer()

        # Microphone is opened only while VOICE_ON is active.
        self.energy_threshold = 0.0

        # ==========================================
        # VOICE ON / OFF CONTROL
        # ==========================================

        self.voice_enabled = threading.Event()
        self.voice_lock = threading.Lock()
        self.voice_generation = 0

        self.request_sub = self.create_subscription(
            String, REQUEST_TOPIC, self.on_request, 10
        )

        # ==========================================
        # BACKGROUND WORKERS
        # ==========================================

        self.stop_event = threading.Event()
        self.google_queue = queue.Queue()

        self.google_thread = threading.Thread(
            target=self.google_worker,
            daemon=True,
            name='google_stt_worker'
        )

        self.audio_thread = threading.Thread(
            target=self.audio_worker,
            daemon=True,
            name='audio_capture_worker'
        )

        self.google_thread.start()
        self.audio_thread.start()

        self.get_logger().info(
            f'VOICE OFF: waiting for VOICE_ON on {REQUEST_TOPIC}'
        )

    # ==============================================
    # ROS 2 REQUEST CONTROL (LIKE VIDEO SENDER)
    # ==============================================

    def on_request(self, msg):
        try:
            request = json.loads(msg.data)
        except (json.JSONDecodeError, TypeError):
            return
        if not isinstance(request, dict):
            return

        command = request.get('command')

        # Language can be selected while Voice is OFF.
        # VOICE_ON can optionally carry the selected language.
        if command in ('VOICE_LANGUAGE', 'VOICE_ON'):
            choice = request.get('language')

            if choice is not None:
                if not isinstance(choice, str):
                    self.get_logger().warning(
                        'Invalid Voice language: vi, en, tw'
                    )
                    return
                choice = choice.strip().lower()
                if choice not in self.language_map:
                    self.get_logger().warning(
                        'Invalid Voice language: vi, en, tw'
                    )
                    return
            elif command == 'VOICE_LANGUAGE':
                self.get_logger().warning(
                    'VOICE_LANGUAGE requires language: vi, en, tw'
                )
                return

            with self.voice_lock:
                if self.voice_enabled.is_set():
                    self.get_logger().warning(
                        'Voice is ON: send VOICE_OFF before changing language'
                    )
                    return

                if choice is not None:
                    self.language, language_name = self.language_map[choice]
                    self.get_logger().info(
                        f'LANGUAGE: {language_name} ({self.language})'
                    )

                if command == 'VOICE_ON':
                    self.voice_generation += 1
                    self.voice_enabled.set()

            if command == 'VOICE_ON':
                self.get_logger().info(
                    f'VOICE_ON: listening requested ({self.language})'
                )

        elif command == 'VOICE_OFF':
            with self.voice_lock:
                if not self.voice_enabled.is_set():
                    return
                self.voice_enabled.clear()
                self.voice_generation += 1
                self.publish_audio_level(0.0)
            self.get_logger().info(
                'VOICE_OFF: listening stopped (node alive)'
            )

    def session_active(self, generation):
        with self.voice_lock:
            return (
                not self.stop_event.is_set()
                and self.voice_enabled.is_set()
                and generation == self.voice_generation
            )

    # ==============================================
    # SMART TURN INFERENCE
    # ==============================================

    def smart_turn_probability(self, pcm_bytes):

        # Use the last 8 seconds of audio
        last_bytes = pcm_bytes[
            -8 * self.SAMPLE_RATE * self.SAMPLE_WIDTH:
        ]

        samples = (
            np.frombuffer(
                last_bytes,
                dtype='<i2'
            ).astype(np.float32) / 32768.0
        )

        target = 8 * self.SAMPLE_RATE

        # Left padding
        if samples.size < target:

            samples = np.pad(
                samples,
                (target - samples.size, 0)
            )

        # Whisper feature extraction
        extracted = self.feature_extractor(
            samples,
            sampling_rate=self.SAMPLE_RATE,
            return_tensors='np',
            padding='max_length',
            max_length=target,
            truncation=True,
            do_normalize=True
        )

        features = np.asarray(
            extracted.input_features,
            dtype=np.float32
        )

        if features.shape != (1, 80, 800):
            raise RuntimeError(
                f'Unexpected Smart Turn input shape: '
                f'{features.shape}'
            )

        # ONNX inference
        result = self.smart_session.run(
            None,
            {'input_features': features}
        )

        probability = float(
            np.asarray(result[0]).reshape(-1)[0]
        )

        return probability

    # ==============================================
    # CONTINUOUS MICROPHONE LISTENING
    # ==============================================

    def audio_worker(self):
        while not self.stop_event.is_set():
            if not self.voice_enabled.wait(timeout=0.2):
                continue
            with self.voice_lock:
                generation = self.voice_generation
            if self.session_active(generation):
                self.listen_session(generation)

    def listen_session(self, generation):
        frame_seconds = 512 / self.SAMPLE_RATE

        # Keep audio before speech starts
        preroll = deque(
            maxlen=max(1, round(0.32 / frame_seconds))
        )

        recording = False
        turn_audio = bytearray()

        last_voice_at = 0.0
   
        checked_this_pause = False

        try:
            microphone = Microphone(
                sample_rate=self.SAMPLE_RATE,
                chunk_size=512
            )
            with microphone as source:
                if not self.session_active(generation):
                    return

                self.get_logger().info('CALIBRATING: Ambient noise (1.5s)')
                self.recognizer.adjust_for_ambient_noise(source, duration=1.5)
                self.recognizer.energy_threshold += 150
                self.energy_threshold = float(self.recognizer.energy_threshold)
                if not self.session_active(generation):
                    return
                self.get_logger().info(
                    f'READY: LISTENING ({self.language}) | '
                    f'ENERGY THRESHOLD: {self.energy_threshold:.1f}'
                )

                next_audio_level_at = time.monotonic()

                while self.session_active(generation):

                    chunk = source.stream.read(
                        source.CHUNK
                    )

                    if not chunk or not self.session_active(generation):
                        continue

                    now = time.monotonic()

                    pcm = np.frombuffer(
                        chunk,
                        dtype='<i2'
                    ).astype(np.float32)

                    rms = float(
                        np.sqrt(np.mean(pcm * pcm))
                    )

                    voiced = rms > self.energy_threshold

                    # Reuse RMS; update the GUI at approximately 20 Hz.
                    if now >= next_audio_level_at:
                        level = min(
                            100.0,
                            max(0.0, 50.0 * rms / max(self.energy_threshold, 1.0))
                        )
                        next_audio_level_at += 0.05
                        if next_audio_level_at <= now:
                            next_audio_level_at = now + 0.05

                        with self.voice_lock:
                            if (
                                not self.stop_event.is_set()
                                and self.voice_enabled.is_set()
                                and generation == self.voice_generation
                            ):
                                self.publish_audio_level(level)


                    # ==================================
                    # WAIT FOR SPEECH
                    # ==================================

                    if not recording:

                        if voiced:

                            recording = True

                            turn_audio = bytearray(
                                b''.join(preroll)
                            )

                            turn_audio.extend(chunk)
                            preroll.clear()

                            last_voice_at = now
                            checked_this_pause = False

                            self.get_logger().info(
                                'STATUS: RECORDING STARTED'
                            )

                        else:

                            preroll.append(chunk)

                        continue

                    # ==================================
                    # RECORD AUDIO
                    # ==================================

                    turn_audio.extend(chunk)

                    if voiced:

                        last_voice_at = now

                        checked_this_pause = False

                        continue

                    silence = now - last_voice_at


                    # ==================================
                    # END-OF-TURN DETECTION
                    # ==================================

                    if (
                        silence >= self.pause_threshold
                        and not checked_this_pause
                    ):

                        checked_this_pause = True

                        try:

                            start = time.monotonic()

                            probability = (
                                self.smart_turn_probability(
                                    bytes(turn_audio)
                                )
                            )

                            inference_ms = (
                                time.monotonic() - start
                            ) * 1000

                            complete = (
                                probability >= self.eot_threshold
                            )

                            verdict = (
                                'COMPLETE'
                                if complete
                                else 'INCOMPLETE'
                            )

                            self.get_logger().info(
                                f'SMART TURN: {verdict} | '
                                f'probability={probability:.3f} | '
                                f'inference={inference_ms:.0f}ms'
                            )

                            if complete:

                                self.finish_turn(
                                    turn_audio,
                                    reason='SMART_TURN',
                                    generation=generation
                                )

                                recording = False
                                turn_audio = bytearray()
                                preroll.clear()

                                continue

                            self.get_logger().info(
                                'STATUS: WAITING FOR MORE SPEECH'
                            )

                        except Exception as exc:

                            self.get_logger().error(
                                f'SMART TURN ERROR: {exc}'
                            )

                    # ==================================
                    # SILENCE TIMEOUT
                    # ==================================

                    if silence >= self.max_silence:

                        self.finish_turn(
                            turn_audio,
                            reason='SILENCE_TIMEOUT',
                            generation=generation
                        )

                        recording = False
                        turn_audio = bytearray()
                        preroll.clear()

                    # ==================================
                    # MAXIMUM TURN DURATION
                    # ==================================

                    elif (
                        len(turn_audio)
                        >= self.max_turn
                        * self.SAMPLE_RATE
                        * self.SAMPLE_WIDTH
                        and silence >= self.pause_threshold
                    ):

                        self.finish_turn(
                            turn_audio,
                            reason='MAX_TURN_DURATION',
                            generation=generation
                        )

                        recording = False
                        turn_audio = bytearray()
                        preroll.clear()

        except Exception as exc:

            if self.session_active(generation):
                self.get_logger().error(f'MICROPHONE ERROR: {exc}')
                # Avoid retrying a broken microphone in a tight loop.
                with self.voice_lock:
                    if self.voice_generation == generation:
                        self.voice_enabled.clear()
                        self.voice_generation += 1
                        self.publish_audio_level(0.0)

    # ==============================================
    # AUDIO LEVEL MONITORING
    # ==============================================

    def publish_audio_level(self, level):
        # A monitoring failure must not interrupt the speech pipeline.
        try:
            self.audio_level_pub.publish(Float32(data=float(level)))
        except Exception as exc:
            self.get_logger().warning(
                f'Audio level publish failed: {exc}',
                throttle_duration_sec=5.0
            )

    # ==============================================
    # FINALIZE SPEECH TURN
    # ==============================================

    def finish_turn(self, turn_audio, reason, generation):

        if not turn_audio or not self.session_active(generation):
            return

        duration = (
            len(turn_audio)
            / (self.SAMPLE_RATE * self.SAMPLE_WIDTH)
        )

        self.get_logger().info(
            f'STATUS: RECORDING FINISHED '
            f'({duration:.2f}s, {reason})'
        )

        # Send audio to Google processing worker
        self.google_queue.put(
            (generation, bytes(turn_audio))
        )

        self.get_logger().info(
            f'STATUS: LISTENING ({self.language})'
        )

    # ==============================================
    # GOOGLE SPEECH RECOGNITION
    # ==============================================

    def google_worker(self):

        while not self.stop_event.is_set():

            try:

                generation, pcm_bytes = self.google_queue.get(
                    timeout=0.2
                )

            except queue.Empty:
                continue

            try:
                if not self.session_active(generation):
                    continue

                self.get_logger().info(
                    f'STATUS: GOOGLE PROCESSING '
                    f'({self.language})'
                )

                start = time.monotonic()

                audio = AudioData(
                    pcm_bytes,
                    self.SAMPLE_RATE,
                    self.SAMPLE_WIDTH
                )

                text = self.google_recognizer.recognize_google(
                    audio,
                    language=self.language
                )

                elapsed = time.monotonic() - start

                self.get_logger().info(
                    f'STATUS: COMPLETED ({elapsed:.2f}s)'
                )

                self.get_logger().info(
                    f'TRANSCRIPT [{self.language}]: {text}'
                )

                # Do not publish stale speech after VOICE_OFF / new VOICE_ON.
                if not self.session_active(generation):
                    continue

                # ==================================
                # ROS 2 PUBLISH
                # ==================================

                self.text_pub.publish(
                    String(data=text)
                )

            except Exception as exc:

                import speech_recognition as sr

                if isinstance(exc, sr.UnknownValueError):

                    self.get_logger().warning(
                        'STATUS: NO RESULT'
                    )

                elif isinstance(exc, sr.RequestError):

                    self.get_logger().error(
                        f'STATUS: GOOGLE API ERROR - {exc}'
                    )

                else:

                    self.get_logger().error(
                        f'STATUS: ERROR - {exc}'
                    )

            finally:

                self.google_queue.task_done()

    # ==============================================
    # SHUTDOWN
    # ==============================================

    def destroy_node(self):

        if hasattr(self, 'stop_event'):

            self.stop_event.set()
            if hasattr(self, 'voice_enabled'):
                self.voice_enabled.clear()

            if hasattr(self, 'audio_thread'):

                self.audio_thread.join(
                    timeout=1.0
                )

            if hasattr(self, 'google_thread'):

                self.google_thread.join(
                    timeout=1.0
                )

        super().destroy_node()


# ==============================================
# MAIN
# ==============================================

def main(args=None):

    rclpy.init(args=args)

    node = None

    try:

        node = GoogleSpeechNode()

        rclpy.spin(node)

    except KeyboardInterrupt:

        pass

    finally:

        if node is not None:

            node.destroy_node()

        if rclpy.ok():

            rclpy.shutdown()


if __name__ == '__main__':
    main()