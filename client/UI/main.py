"""Client PyQt5 GUI: commands and monitoring, independent from Sender nodes."""

import socket
import sys
import threading
from datetime import datetime
from pathlib import Path
from time import perf_counter

import rclpy
from rclpy.executors import SingleThreadedExecutor
from PyQt5 import uic
from PyQt5.QtCore import QObject, QTimer, pyqtSignal
from PyQt5.QtWidgets import QApplication, QMainWindow

import icons_rc
from ros2_interface import ROS2Interface

DEFAULT_ENDPOINT = 'tcp/100.102.129.71:7447'
VOICE_LANGUAGES = {'English': 'en', 'Vietnamese': 'vi', 'Taiwan': 'tw'}


class NetworkSignals(QObject):
    connection_checked = pyqtSignal(str, bool, float)


class ClientGUI(QMainWindow):
    def __init__(self, ros_node: ROS2Interface):
        super().__init__()
        uic.loadUi(str(Path(__file__).resolve().parent / 'client.ui'), self)

        self.ros_node = ros_node
        self.network_signals = NetworkSignals(self)
        self.network_signals.connection_checked.connect(self.on_connection_checked)

        self.network_check_running = False
        self.manual_connection_test = False
        self.manual_status_check = False
        self.last_network_endpoint = None
        self.last_network_ok = None

        self.sender_statuses = {
            'text': False,
            'image': False,
            'video': False,
        }

        self.textCommandLog.clear()
        self.textCommandLog.document().setMaximumBlockCount(300)
        self.btnClearCommandLog.clicked.connect(self.textCommandLog.clear)

        self.ros_node.set_log_callback(self.append_log)
        self.ros_node.signals.sender_status_signal.connect(self.update_sender_status)
        self.ros_node.signals.voice_transcript_signal.connect(self.on_voice_transcript)
        self.ros_node.signals.video_fps_signal.connect(self.update_video_fps)

        # Remove sample transcript from the .ui file at startup.
        self.textTranscript.clear()
        self.textTranscript.document().setMaximumBlockCount(200)
        self.btnClearTranscript.clicked.connect(self.textTranscript.clear)

        self.btnSendText.clicked.connect(self.on_send_text_clicked)
        self.btnSendImage.clicked.connect(self.on_send_image_clicked)
        self.btnVideoStart.clicked.connect(self.on_video_start_clicked)
        self.btnVideoStop.clicked.connect(self.on_video_stop_clicked)

        # Voice commands use the existing ROS 2 request publisher.
        self.btnStartListening.clicked.connect(self.on_voice_start_clicked)
        self.btnStopListening.clicked.connect(self.on_voice_stop_clicked)
        self.set_voice_status(False)
        self.comboLanguage.setEnabled(True)

        # Microphone audio level: reset when no fresh samples arrive.
        self.micLevelBar.setValue(0)
        self.mic_level_timer = QTimer(self)
        self.mic_level_timer.setSingleShot(True)
        self.mic_level_timer.setInterval(500)
        self.mic_level_timer.timeout.connect(self.reset_mic_level)
        self.ros_node.signals.mic_level_signal.connect(self.update_mic_level)

        # Reuse existing widgets from client.ui.
        self.routerPanelTitle.setText('Router and Senders')
        self.lblTextName.setText('Text Sender')
        self.lblImageName.setText('Image Sender')
        self.lblVideoName.setText('Video Sender')

        self.editEndpoint.setText(DEFAULT_ENDPOINT)

        self.lblRttValue.setText('-- ms')
        self.lblRttValue.setToolTip(
            'TCP connection time to Zenoh Router'
        )

        self.update_sender_status({
            'text': False,
            'image': False,
            'video': False,
        })

        self.show_connection(False, waiting=True)

        self.btnCheckStatus.clicked.connect(
            lambda: self.refresh_status(manual=True)
        )
        self.btnTestConnection.clicked.connect(
            lambda: self.check_connection_async(manual=True)
        )

        self.btnCopyEndpoint.clicked.connect(self.copy_endpoint)

        self.connection_timer = QTimer(self)
        self.connection_timer.timeout.connect(self.check_connection_async)
        self.connection_timer.start(3000)

        # Footer: actual local video FPS and Client system time.
        self.lblFooterFps.setText('FPS (Video) : --')
        self.lblFooterFps.setToolTip(
            'Measured local video frame rate at Client, not Server FPS'
        )
        self.update_system_clock()
        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self.update_system_clock)
        self.clock_timer.start(1000)

        QTimer.singleShot(150, self.refresh_status)

        self.append_log(
            'INFO',
            'GUI ready. Sender nodes run independently.'
        )

    # ==============================================
    # Status display
    # ==============================================

    @staticmethod
    def set_status(label, value, color):
        label.setText(f'● {value}')
        label.setStyleSheet(
            f'color: {color}; background: transparent;'
        )

    # ==============================================
    # Sender status
    # ==============================================

    def update_sender_status(self, statuses):
        self.sender_statuses = statuses.copy()
        self.refresh_sender_display()

    def refresh_sender_display(self):
        router_connected = (
            self.last_network_ok is True
            and self.last_network_endpoint == self.editEndpoint.text().strip()
        )

        for key, label in (
            ('text', self.statusTextReceiver),
            ('image', self.statusImageReceiver),
            ('video', self.statusVideoReceiver),
        ):
            node_running = self.sender_statuses.get(key, False)

            if not node_running:
                status = 'Offline'
                color = '#dc2626'

            elif not router_connected:
                status = 'Waiting'
                color = '#b45309'

            else:
                status = 'Online'
                color = '#15803d'

            self.set_status(label, status, color)

    # ==============================================
    # Router connection status
    # ==============================================

    def show_connection(self, connected, waiting=False):
        word = (
            'Connecting'
            if waiting
            else ('Connected' if connected else 'Disconnected')
        )

        color = (
            '#b45309'
            if waiting
            else ('#15803d' if connected else '#dc2626')
        )

        self.set_status(
            self.statusZenohRouter,
            word,
            color
        )

        background = (
            '#ecfdf5'
            if connected
            else ('#fff7ed' if waiting else '#fef2f2')
        )

        self.lblConnectionStatus.setText(f'● {word}')
        self.lblConnectionStatus.setStyleSheet(
            f'color: {color}; background: {background};'
            'border-radius: 7px; padding: 7px 8px;'
        )

        self.lblConnectionStatus.setToolTip(
            'TCP access to Zenoh Router only; not a Receiver heartbeat'
        )

    # ==============================================
    # TCP connection time
    # ==============================================

    def update_tcp_latency(self, latency):
        if latency < 0:
            self.lblRttValue.setText('-- ms')
        else:
            self.lblRttValue.setText(f'{latency:.1f} ms')

    # ==============================================
    # Copy Endpoint
    # ==============================================

    def copy_endpoint(self):
        endpoint = self.editEndpoint.text().strip()

        if not endpoint:
            return

        QApplication.clipboard().setText(endpoint)

        self.append_log(
            'INFO',
            f'Endpoint copied: {endpoint}'
        )

    # ==============================================
    # Refresh status
    # ==============================================

    def refresh_status(self, manual=False):
        if manual:
            if self.manual_status_check:
                return
            self.manual_status_check = True
            self.append_log('INFO', 'Checking system status...')

        self.ros_node.check_sender_status()

        if manual and self.ros_node.last_sender_status is not None:
            self.update_sender_status(self.ros_node.last_sender_status)

        self.check_connection_async()

    def log_system_status(self):
        for name, label in (
            ('Zenoh Router', self.statusZenohRouter),
            ('Text Sender', self.statusTextReceiver),
            ('Image Sender', self.statusImageReceiver),
            ('Video Sender', self.statusVideoReceiver),
        ):
            status = label.text().lstrip('● ').strip()
            self.append_log('STATUS', f'{name}: {status}')

    # ==============================================
    # Network monitoring
    # ==============================================

    def check_connection_async(self, manual=False):
        if manual:
            self.manual_connection_test = True
            self.append_log('NET', 'Testing server connection...')

        if self.network_check_running:
            return

        endpoint = self.editEndpoint.text().strip()

        self.network_check_running = True

        threading.Thread(
            target=self._test_endpoint,
            args=(endpoint,),
            daemon=True
        ).start()

    def _test_endpoint(self, endpoint):
        ok = False
        latency = -1.0

        try:
            if not endpoint.startswith('tcp/'):
                raise ValueError(
                    'Endpoint must have form tcp/host:port'
                )

            host_port = endpoint[4:]
            host, port_text = host_port.rsplit(':', 1)

            if not host:
                raise ValueError('Host is empty')

            port = int(port_text)
            start_time = perf_counter()

            with socket.create_connection(
                (host, port),
                timeout=1.0
            ):
                latency = (perf_counter() - start_time) * 1000.0
                ok = True

        except (OSError, ValueError, OverflowError):
            pass

        self.network_signals.connection_checked.emit(
            endpoint, ok, latency
        )

    def on_connection_checked(self, endpoint, ok, latency):
        self.network_check_running = False

        manual = self.manual_connection_test
        self.manual_connection_test = False
        manual_status = self.manual_status_check
        self.manual_status_check = False

        # Ignore stale results when endpoint changes.
        if endpoint != self.editEndpoint.text().strip():
            self.last_network_ok = None
            self.last_network_endpoint = None
            self.show_connection(False, waiting=True)
            self.update_tcp_latency(-1.0)
            self.refresh_sender_display()
            if manual_status:
                self.append_log('WARN', 'System status check cancelled: endpoint changed')
            return

        # Detect connection changes before updating.
        changed = (
            endpoint != self.last_network_endpoint
            or ok != self.last_network_ok
        )

        # Save current Router connection status.
        self.last_network_endpoint = endpoint
        self.last_network_ok = ok

        # Update Router and Sender displays.
        self.show_connection(ok)
        self.update_tcp_latency(latency if ok else -1.0)
        self.refresh_sender_display()

        # Log status changes and manual test results.
        if changed or manual:
            if ok:
                self.append_log(
                    'NET',
                    f'Zenoh Router connected: {endpoint} | TCP={latency:.1f} ms'
                )
            else:
                self.append_log(
                    'WARN',
                    f'Zenoh Router unreachable: {endpoint}'
                )

        if manual_status:
            self.log_system_status()

    # ==============================================
    # Send Text
    # ==============================================

    def on_send_text_clicked(self):
        text = self.editTextMessage.text().strip()

        if not text:
            self.append_log('WARN', 'Text message is empty')
            return

        try:
            published = self.ros_node.send_text(text)

        except Exception as exc:
            self.append_log(
                'ERROR',
                f'Text publish failed: {exc}'
            )
            return

        if published:
            self.append_log('PUB', f'SEND_TEXT: "{text}"')
            self.editTextMessage.clear()

    # ==============================================
    # Send Image
    # ==============================================

    def on_send_image_clicked(self):
        try:
            if self.ros_node.send_image():
                self.append_log('PUB', 'SEND_IMAGE requested')

        except Exception as exc:
            self.append_log(
                'ERROR',
                f'Image request failed: {exc}'
            )

    # ==============================================
    # Start Video
    # ==============================================

    def on_video_start_clicked(self):
        try:
            if self.ros_node.start_video():
                self.append_log('PUB', 'VIDEO_ON requested')

        except Exception as exc:
            self.append_log(
                'ERROR',
                f'Video request failed: {exc}'
            )

    # ==============================================
    # Stop Video
    # ==============================================

    def on_video_stop_clicked(self):
        try:
            if self.ros_node.stop_video():
                self.append_log('PUB', 'VIDEO_OFF requested')

        except Exception as exc:
            self.append_log(
                'ERROR',
                f'Video request failed: {exc}'
            )

    # ==============================================
    # Voice ON / OFF (node stays alive)
    # ==============================================

    def set_voice_status(self, listening):
        if listening:
            self.lblMicStatus.setText('● Listening')
            self.lblMicStatus.setStyleSheet(
                'color: #008020; background: #dff7e3; '
                'border-radius: 7px; padding: 7px 12px;'
            )
        else:
            self.lblMicStatus.setText('● Listening')
            self.lblMicStatus.setStyleSheet(
                'color: #64748b; background: #e5e7eb; '
                'border-radius: 7px; padding: 7px 12px;'
            )

    def on_voice_start_clicked(self):
        if not self.comboLanguage.isEnabled():
            return

        choice = self.comboLanguage.currentText().strip()
        language = VOICE_LANGUAGES.get(choice)
        if language is None:
            self.append_log('WARN', f'Unsupported Voice language: {choice}')
            return

        try:
            if self.ros_node.start_voice(language):
                self.set_voice_status(True)
                self.comboLanguage.setEnabled(False)
                self.append_log('VOICE', 'Listening started')
        except Exception as exc:
            self.append_log('ERROR', f'Voice ON request failed: {exc}')

    def on_voice_stop_clicked(self):
        try:
            if self.ros_node.stop_voice():
                self.set_voice_status(False)
                self.reset_mic_level()
                self.comboLanguage.setEnabled(True)
                self.append_log('VOICE', 'Listening stopped')
        except Exception as exc:
            self.append_log('ERROR', f'Voice OFF request failed: {exc}')

    # ==============================================
    # Microphone audio level display
    # ==============================================

    def update_mic_level(self, level):
        self.micLevelBar.setValue(max(0, min(100, int(level))))
        self.mic_level_timer.start()

    def reset_mic_level(self):
        self.mic_level_timer.stop()
        self.micLevelBar.setValue(0)

    # ==============================================
    # Voice transcript display (no second send)
    # ==============================================

    def on_voice_transcript(self, text):
        stamp = datetime.now().strftime('%H:%M:%S')
        self.textTranscript.appendPlainText(f'[{stamp}]  {text}')
        self.append_log('VOICE', 'Text ready')

    # ==============================================
    # Command log
    # ==============================================

    def append_log(self, level: str, message: str):
        stamp = datetime.now().strftime('%H:%M:%S')

        self.textCommandLog.appendPlainText(
            f'[{stamp}] [{level}] {message}'
        )

    # ==============================================
    # Footer: Video FPS and System Clock
    # ==============================================

    def update_video_fps(self, fps):
        self.lblFooterFps.setText(f'FPS (Video) : {fps:.1f}')

    def update_system_clock(self):
        self.lblFooterClock.setText(
            datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        )

    # ==============================================
    # Close GUI
    # ==============================================

    def closeEvent(self, event):
        self.connection_timer.stop()
        self.clock_timer.stop()
        self.mic_level_timer.stop()

        # GUI never shuts down Sender processes.
        event.accept()


def main():
    app = QApplication(sys.argv)
    rclpy.init()

    ros_node = None
    executor = None
    ros_thread = None

    try:
        ros_node = ROS2Interface()

        executor = SingleThreadedExecutor()
        executor.add_node(ros_node)

        ros_thread = threading.Thread(
            target=executor.spin,
            daemon=True
        )
        ros_thread.start()

        window = ClientGUI(ros_node)
        window.show()

        return app.exec_()

    finally:
        if executor is not None:
            executor.shutdown()

        if ros_thread is not None:
            ros_thread.join()

        if ros_node is not None:
            if executor is not None:
                executor.remove_node(ros_node)
            ros_node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    sys.exit(main())