"""Server monitoring GUI. Start router/receivers using server.launch.py separately."""

import ctypes as C
import ctypes.util
import os

import re

import subprocess

import time

import uuid

import shutil

import socket

import sys

import threading

from pathlib import Path

from datetime import datetime

import rclpy

from PyQt5 import uic

from PyQt5.QtCore import QTimer, Qt, QBuffer, QByteArray, QIODevice, QRectF, QEvent, QProcess

from PyQt5.QtGui import QImageReader, QPixmap, QImage, QPainter, QPainterPath, QRegion, QWindow

from PyQt5.QtWidgets import QApplication, QMainWindow, QWidget, QVBoxLayout

import icons_rc

from ros2_interface import ROS2Interface

ROUTER_HOST = "100.102.129.71"

ROUTER_PORT = 7447

COLOR_OK = "#16803c"

COLOR_WARN = "#b8860b"

COLOR_ERROR = "#d92d20"

OPENCLAW_URL = "http://127.0.0.1:18789/"

def find_chrome_window(xprop, process_id, window_class):

    """Find only the top-level X11 window belonging to our Chrome App."""

    def read_properties(*args):

        try:

            result = subprocess.run(

                [xprop, *args], capture_output=True, text=True, timeout=0.35,

                env={**os.environ, "LC_ALL": "C"},

            )

            return result.stdout if result.returncode == 0 else ""

        except (OSError, subprocess.TimeoutExpired):

            return ""

    clients = read_properties("-root", "_NET_CLIENT_LIST")

    for xid in reversed(re.findall(r"0x[0-9a-fA-F]+", clients)):

        props = read_properties(

            "-id", xid, "WM_CLASS", "_NET_WM_PID", "_NET_WM_WINDOW_TYPE"

        )

        pid = re.search(r"_NET_WM_PID\(CARDINAL\)\s*=\s*(\d+)", props)

        cls = re.search(r"^WM_CLASS.*$", props, re.MULTILINE)

        type_line = re.search(r"^_NET_WM_WINDOW_TYPE.*$", props, re.MULTILINE)

        matches_class = bool(cls and window_class.lower() in cls.group().lower())

        matches_pid = bool(pid and int(pid.group(1)) == process_id)

        if not (matches_class or matches_pid):

            continue

        if type_line and "=" in type_line.group() and "_NET_WM_WINDOW_TYPE_NORMAL" not in type_line.group():

            continue

        return int(xid, 16)

    return None

class X11Embed:
    """Manage a foreign X11 window without a Qt foreign-window wrapper."""
    def __init__(self):
        self.x = C.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
        P, W, I = C.c_void_p, C.c_ulong, C.c_int
        def bind(name, args, result=I):
            f = getattr(self.x, name)
            f.argtypes, f.restype = args, result
        bind("XOpenDisplay", [C.c_char_p], P)
        bind("XCloseDisplay", [P])
        bind("XDefaultScreen", [P])
        bind("XWithdrawWindow", [P, W, I])
        bind("XReparentWindow", [P, W, W, I, I])
        bind("XMoveResizeWindow", [P, W, I, I, C.c_uint, C.c_uint])
        bind("XMapWindow", [P, W])
        bind("XUnmapWindow", [P, W])
        bind("XSetWindowBorderWidth", [P, W, C.c_uint])
        bind("XSync", [P, I])
        bind("XQueryTree", [P, W, C.POINTER(W), C.POINTER(W), C.POINTER(C.POINTER(W)), C.POINTER(C.c_uint)])
        bind("XGetGeometry", [P, W, C.POINTER(W), C.POINTER(I), C.POINTER(I)] + [C.POINTER(C.c_uint)] * 4)
        bind("XFree", [P])
        bind("XSetErrorHandler", [P], P)
        bind("XSetInputFocus", [P, W, I, W])
        self.display = self.x.XOpenDisplay(None)
        if not self.display:
            raise RuntimeError("Cannot open X11 display")

    def run(self, action):
        errors = []
        callback = C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_void_p)(lambda d, e: errors.append(True) or 0)
        old = self.x.XSetErrorHandler(C.cast(callback, C.c_void_p))
        try:
            result = action(self.display)
            self.x.XSync(self.display, 0)
            if errors:
                raise RuntimeError("X11 window operation failed")
            return result
        finally:
            self.x.XSetErrorHandler(old)

    def withdraw(self, wid):
        self.run(lambda d: self.x.XWithdrawWindow(d, wid, self.x.XDefaultScreen(d)))

    def parent(self, wid):
        def query(d):
            root, parent = C.c_ulong(), C.c_ulong()
            children = C.POINTER(C.c_ulong)()
            count = C.c_uint()
            ok = self.x.XQueryTree(d, wid, C.byref(root), C.byref(parent), C.byref(children), C.byref(count))
            if children:
                self.x.XFree(children)
            if not ok:
                raise RuntimeError("Cannot query X11 parent")
            return parent.value
        return self.run(query)

    def fit(self, wid, host):
        def resize(d):
            root = C.c_ulong()
            x, y = C.c_int(), C.c_int()
            w, h, border, depth = (C.c_uint() for _ in range(4))
            if not self.x.XGetGeometry(d, host, C.byref(root), C.byref(x), C.byref(y), C.byref(w), C.byref(h), C.byref(border), C.byref(depth)):
                raise RuntimeError("Cannot read browser host geometry")
            self.x.XMoveResizeWindow(d, wid, 0, 0, max(1, w.value), max(1, h.value))
        self.run(resize)

    def attach(self, wid, host):
        def attach_window(d):
            self.x.XUnmapWindow(d, wid)
            self.x.XReparentWindow(d, wid, host, 0, 0)
            self.x.XSetWindowBorderWidth(d, wid, 0)
        self.run(attach_window)
        self.fit(wid, host)
        self.run(lambda d: self.x.XMapWindow(d, wid))

    def focus(self, wid):
        self.run(lambda d: self.x.XSetInputFocus(d, wid, 1, 0))

    def close(self):
        if self.display:
            self.x.XCloseDisplay(self.display)
            self.display = None

class ServerGUI(QMainWindow):

    def __init__(self):

        super().__init__()

        ui_path = Path(__file__).resolve().parent / "server.ui"

        uic.loadUi(str(ui_path), self)

        self.closing = False

        self.latest_image_pixmap = None

        self.latest_video_pixmap = None

        self.video_viewing = True

        self.ros_node = None

        self.ros_thread = None

        self._last_router_status = None

        self.init_ai_browser()

        self.textReceivedMessages.clear()

        self.textReceiveLog.clear()

        self.textReceivedMessages.document().setMaximumBlockCount(300)

        self.textReceiveLog.document().setMaximumBlockCount(300)

        self.btnClearMessages.clicked.connect(self.textReceivedMessages.clear)

        self.btnClearReceiveLog.clicked.connect(self.textReceiveLog.clear)

        self.set_router_status("Waiting", COLOR_WARN)

        self.set_receiver_status("Waiting", COLOR_WARN)

        self.set_video_status("Waiting", COLOR_WARN)

        self.statusImageReceiver.setText("●  Waiting")

        self.statusImageReceiver.setStyleSheet(f"color: {COLOR_WARN};")

        self.lblFooterFps.setText("FPS : --")

        self.lblFooterFps.setStyleSheet(

            self.lblFooterFps.styleSheet() + "\ncolor: #8a5a00;"

        )

        # The UI now provides only the video View button.

        self.btnToggleVideoView.setCheckable(True)

        self.btnToggleVideoView.setChecked(True)

        self.btnToggleVideoView.setText("View")

        self.btnToggleVideoView.toggled.connect(self.toggle_video_view)

        self.btnCheckStatus.clicked.connect(self.refresh_status)

        # GUI preview only: pull the newest frame at up to 30 FPS.

        self.video_display_timer = QTimer(self)

        self.video_display_timer.timeout.connect(self.refresh_video_frame)

        self.video_display_timer.start(33)

        # Only monitors a router launched elsewhere; never starts it.

        self.monitor_timer = QTimer(self)

        self.monitor_timer.timeout.connect(self.monitor_server)

        self.monitor_timer.start(1000)

        # Server system clock.

        self.update_system_clock()

        self.clock_timer = QTimer(self)

        self.clock_timer.timeout.connect(self.update_system_clock)

        self.clock_timer.start(1000)

        self.start_gui_ros_interface()

        self.monitor_server()

        self.add_log("GUI monitoring started (server nodes managed by Launch)")

    # ==============================================

    # OpenClaw Web UI: Chrome App Mode embedded via X11

    # ==============================================

    def init_ai_browser(self):

        self.ai_x11 = None
        self.ai_xid = None
        self.ai_embed_generation = 0
        self.ai_fit_timer = QTimer(self)
        self.ai_fit_timer.setInterval(250)
        self.ai_fit_timer.timeout.connect(self.sync_ai_browser_geometry)
        self.ai_restart_pending = False

        self.ai_stopping = False

        self.ai_browser_window = None

        self.ai_browser_container = None

        self.ai_window_class = ""

        self.ai_find_deadline = 0.0

        self.ai_stop_message = None

        self.aiBrowserHost.setAttribute(Qt.WA_NativeWindow, True)

        self.aiBrowserHost.hide()

        self.aiBrowserHost.installEventFilter(self)

        self.ai_host_layout = QVBoxLayout(self.aiBrowserHost)

        self.ai_host_layout.setContentsMargins(0, 0, 0, 0)

        self.ai_host_layout.setSpacing(0)

        self.ai_process = QProcess(self)

        self.ai_process.setProcessChannelMode(QProcess.ForwardedChannels)

        self.ai_process.started.connect(self.on_ai_browser_started)

        self.ai_process.finished.connect(self.on_ai_browser_finished)

        self.ai_process.errorOccurred.connect(self.on_ai_browser_error)

        self.ai_find_timer = QTimer(self)

        self.ai_find_timer.setInterval(50)
        self.ai_find_timer.setTimerType(Qt.PreciseTimer)

        self.ai_find_timer.timeout.connect(self.find_ai_browser)

        self.ai_kill_timer = QTimer(self)

        self.ai_kill_timer.setSingleShot(True)

        self.ai_kill_timer.timeout.connect(self.force_stop_ai_browser)

        self.btnAIConnect.clicked.connect(self.start_ai_browser)

        self.btnAIRestart.clicked.connect(self.restart_ai_browser)

        self.btnAIStop.clicked.connect(self.stop_ai_browser)

        self.set_ai_buttons(False)

        self.set_ai_status("Ready | Press Connect", COLOR_WARN)

    def set_ai_status(self, text, color):

        self.aiChatStatus.setText(text)

        self.aiChatStatus.setStyleSheet(f"color: {color}; font-size: 12px;")

    def set_ai_buttons(self, active):

        self.btnAIConnect.setEnabled(not active)

        self.btnAIRestart.setEnabled(active)

        self.btnAIStop.setEnabled(active)

    def start_ai_browser(self):

        if self.closing or self.ai_process.state() != QProcess.NotRunning:

            return

        chrome = shutil.which("google-chrome") or shutil.which("google-chrome-stable")

        self.ai_xprop = shutil.which("xprop")

        self.ai_xwininfo = shutil.which("xwininfo")

        if not chrome or not self.ai_xprop or not self.ai_xwininfo:

            self.set_ai_status("Chrome, xprop or xwininfo not found in PATH", COLOR_ERROR)

            return

        if QApplication.platformName() != "xcb":

            self.set_ai_status("X11/xcb is required", COLOR_ERROR)

            return

        # Dedicated persistent Chrome profile: do not reuse or close the

        # user's normal Chrome windows. No gateway secret is passed in argv.

        profile = Path.home() / ".local/share/robot-server-gui/chrome-profile"

        try:

            profile.mkdir(mode=0o700, parents=True, exist_ok=True)

        except OSError as exc:

            self.set_ai_status(f"Chrome profile error: {exc}", COLOR_ERROR)

            return

        self.ai_window_class = "OpenClawServerGUI-" + uuid.uuid4().hex

        self.ai_stopping = False

        self.ai_stop_message = None

        self.set_ai_buttons(True)

        self.aiBrowserPlaceholder.setText("Opening OpenClaw Web UI...")

        self.set_ai_status("Starting Chrome App Mode...", COLOR_WARN)

        # Request an off-screen startup position, outside all monitors.
        # Some window managers clamp this request; rapid discovery still helps.
        screens = QApplication.screens()
        right = max((screen.geometry().right() for screen in screens), default=1920)
        bottom = max((screen.geometry().bottom() for screen in screens), default=1080)
        startup_x = right + 256
        startup_y = bottom + 256

        # Match the intended panel size from the beginning.
        width = max(320, self.aiBrowserContainer.width() - 2)
        height = max(240, self.aiBrowserContainer.height() - 2)

        self.ai_process.start(chrome, [

            "--ozone-platform=x11",
            f"--window-position={startup_x},{startup_y}",
            f"--window-size={width},{height}",

            "--user-data-dir=" + str(profile),

            "--class=" + self.ai_window_class,

            "--no-first-run",

            "--no-default-browser-check",

            "--disable-background-mode",

            "--app=" + OPENCLAW_URL,

        ])

    def on_ai_browser_started(self):

        if self.closing or self.ai_stopping:

            return

        self.ai_find_deadline = time.monotonic() + 25.0

        self.ai_find_timer.start()
        self.find_ai_browser()

    def find_ai_browser(self):

        if self.closing or self.ai_stopping:

            self.ai_find_timer.stop()

            return

        if self.ai_process.state() != QProcess.Running:

            return

        if time.monotonic() >= self.ai_find_deadline:

            self.ai_stop_message = "Chrome window not found | Press Connect to retry"

            self.request_ai_browser_stop()

            return

        window_id = find_chrome_window(

            self.ai_xprop, int(self.ai_process.processId()), self.ai_window_class

        )

        if window_id is None:

            return

        self.ai_find_timer.stop()

        # Withdraw immediately, before changing the visible GUI panel.
        print(f"[AI] Chrome XID={window_id:#x}", flush=True)
        # Withdraw from the window manager before reparenting into Qt.
        try:
            self.ai_x11 = X11Embed()
            self.ai_xid = window_id
            self.ai_embed_generation += 1
            generation = self.ai_embed_generation
            self.ai_x11.withdraw(window_id)
            self.set_ai_status("Embedding Chrome into GUI...", COLOR_WARN)
            self.finish_ai_embedding(generation, time.monotonic() + 4.0)
        except Exception as exc:
            self.ai_embedding_failed(exc)

    def finish_ai_embedding(self, generation, deadline):
        if self.closing or self.ai_stopping or generation != self.ai_embed_generation:
            return
        try:
            result = subprocess.run(
                [self.ai_xprop, "-root", "_NET_CLIENT_LIST"],
                capture_output=True, text=True, timeout=0.5,
            )
            if result.returncode != 0:
                raise RuntimeError("Cannot read window manager client list")
            managed = {int(x, 16) for x in re.findall(r"0x[0-9a-fA-F]+", result.stdout)}
            if self.ai_xid in managed:
                if time.monotonic() >= deadline:
                    raise RuntimeError("Window manager did not release Chrome")
                QTimer.singleShot(30, lambda: self.finish_ai_embedding(generation, deadline))
                return
            self.aiBrowserPlaceholder.hide()
            self.aiBrowserHost.show()
            self.ai_host_layout.activate()
            host = int(self.aiBrowserHost.winId())
            self.ai_x11.attach(self.ai_xid, host)
            if self.ai_x11.parent(self.ai_xid) != host:
                raise RuntimeError("Chrome is not a child of aiBrowserHost")
            self.ai_fit_timer.start()
            self.set_ai_status("Web UI embedded", COLOR_OK)
            print(f"[AI] Embedded {self.ai_xid:#x} into {host:#x}", flush=True)
        except Exception as exc:
            self.ai_embedding_failed(exc)

    def ai_embedding_failed(self, exc):
        self.ai_fit_timer.stop()
        self.ai_stop_message = f"Embedding failed: {exc}"
        print("[AI] " + self.ai_stop_message, flush=True)
        self.request_ai_browser_stop()

    def sync_ai_browser_geometry(self):
        if self.closing or self.ai_stopping or not self.ai_x11 or not self.ai_xid:
            return
        if not self.ai_fit_timer.isActive():
            return
        try:
            host = int(self.aiBrowserHost.winId())
            if self.ai_x11.parent(self.ai_xid) != host:
                raise RuntimeError("Chrome detached from GUI")
            self.ai_x11.fit(self.ai_xid, host)
        except Exception as exc:
            self.ai_embedding_failed(exc)

    def eventFilter(self, watched, event):
        if watched is getattr(self, "aiBrowserHost", None):
            if event.type() in (QEvent.Resize, QEvent.Show):
                QTimer.singleShot(0, self.sync_ai_browser_geometry)
            elif event.type() in (QEvent.Enter, QEvent.MouseButtonPress):
                if self.ai_fit_timer.isActive() and self.ai_x11 and self.ai_xid:
                    try:
                        self.ai_x11.focus(self.ai_xid)
                    except RuntimeError:
                        pass
        return super().eventFilter(watched, event)

    def restart_ai_browser(self):

        if self.closing:

            return

        if self.ai_process.state() == QProcess.NotRunning:

            self.start_ai_browser()

            return

        self.ai_restart_pending = True

        self.request_ai_browser_stop()

    def stop_ai_browser(self):

        self.ai_restart_pending = False

        self.request_ai_browser_stop()

    def request_ai_browser_stop(self):

        if self.ai_process.state() == QProcess.NotRunning:

            return

        self.ai_stopping = True
        self.ai_fit_timer.stop()

        self.ai_find_timer.stop()

        self.btnAIConnect.setEnabled(False)

        self.btnAIRestart.setEnabled(False)

        self.btnAIStop.setEnabled(False)

        self.set_ai_status("Closing Chrome App...", COLOR_WARN)

        # Terminate only the Chrome process launched with our private profile.

        self.ai_process.terminate()

        self.ai_kill_timer.start(2500)

    def force_stop_ai_browser(self):

        if self.ai_process.state() != QProcess.NotRunning:

            self.ai_process.kill()

    def release_ai_browser(self):

        self.ai_fit_timer.stop()
        self.ai_embed_generation += 1
        self.ai_xid = None
        if self.ai_x11 is not None:
            self.ai_x11.close()
            self.ai_x11 = None
        self.aiBrowserHost.hide()

        self.aiBrowserPlaceholder.setText(

            "Being2 | OpenClaw Web UI\nPress Connect to open the dashboard."

        )

        self.aiBrowserPlaceholder.show()

    def on_ai_browser_finished(self, exit_code, exit_status):

        self.ai_find_timer.stop()

        self.ai_kill_timer.stop()

        requested_stop = self.ai_stopping

        self.ai_stopping = False

        self.release_ai_browser()

        if self.closing:

            return

        self.set_ai_buttons(False)

        if self.ai_restart_pending:

            self.ai_restart_pending = False

            QTimer.singleShot(0, self.start_ai_browser)

        elif self.ai_stop_message:

            self.set_ai_status(self.ai_stop_message, COLOR_ERROR)

        elif requested_stop:

            self.set_ai_status("Web UI stopped | Press Connect", COLOR_WARN)

        else:

            self.set_ai_status(

                f"Chrome exited ({exit_code}) | Press Connect", COLOR_WARN

            )

    def on_ai_browser_error(self, error):

        if self.closing or self.ai_stopping:

            return

        if error == QProcess.FailedToStart:

            self.ai_find_timer.stop()

            self.release_ai_browser()

            self.set_ai_buttons(False)

        self.set_ai_status(

            "Chrome error: " + self.ai_process.errorString(), COLOR_ERROR

        )

    def close_ai_browser(self):

        self.ai_restart_pending = False

        self.ai_stopping = True
        self.ai_fit_timer.stop()

        self.ai_find_timer.stop()

        self.ai_kill_timer.stop()

        if self.ai_process.state() != QProcess.NotRunning:

            self.ai_process.terminate()

            if not self.ai_process.waitForFinished(2500):

                self.ai_process.kill()

                self.ai_process.waitForFinished(500)

        self.release_ai_browser()

    def update_system_clock(self):

        self.lblFooterClock.setText(

            datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        )

    def add_log(self, message):

        timestamp = datetime.now().strftime("%H:%M:%S")

        line = f"[{timestamp}] {message}"

        self.textReceiveLog.appendPlainText(line)

        print(line, flush=True)

    def set_router_status(self, status, color):

        self.statusZenohRouter.setText(f"●  {status}")

        self.statusZenohRouter.setStyleSheet(f"color: {color};")

    def set_receiver_status(self, status, color):

        self.statusTextReceiver.setText(f"●  {status}")

        self.statusTextReceiver.setStyleSheet(f"color: {color};")

    def set_video_status(self, status, color):

        self.statusVideoReceiver.setText(f"●  {status}")

        self.statusVideoReceiver.setStyleSheet(f"color: {color};")

    def on_receiver_status_changed(self, kind, available):

        if self.closing:

            return

        state = "Running" if available else "Waiting"

        color = COLOR_OK if available else COLOR_ERROR

        if kind == "text":

            old = self.statusTextReceiver.text()

            self.set_receiver_status(state, color)

        elif kind == "image":

            old = self.statusImageReceiver.text()

            self.statusImageReceiver.setText(f"●  {state}")

            self.statusImageReceiver.setStyleSheet(f"color: {color};")

        elif kind == "video":

            old = self.statusVideoReceiver.text()

            self.set_video_status(state, color)

            if not available:

                self.lblFooterFps.setText("FPS : 0.0")

        else:

            return

        if old != f"●  {state}":

            self.add_log(f"{kind.capitalize()} Receiver: {state}")

    def toggle_video_view(self, enabled):

        self.video_viewing = bool(enabled)

        self.btnToggleVideoView.setText("View")

        if self.ros_node is not None:

            if not enabled:

                self.ros_node.clear_video_preview()

        if enabled:

            if self.latest_video_pixmap is None:

                self.lblVideoPreview.setText("Waiting for camera stream")

            else:

                self.update_video_preview()

        else:

            self.latest_video_pixmap = None

            self.lblVideoPreview.clear()

            self.lblVideoPreview.setText("Video preview hidden")

        self.add_log("Video View: " + ("ON" if enabled else "OFF"))

    def refresh_video_frame(self):

        """GUI timer renders only the newest frame, without a Qt signal per frame."""

        if self.closing or not self.video_viewing or self.ros_node is None:

            return

        jpeg = self.ros_node.take_latest_video()

        if jpeg is None:

            return

        image = QImage.fromData(jpeg, "JPEG")

        if image.isNull():

            return

        self.latest_video_pixmap = QPixmap.fromImage(image)

        self.update_video_preview()

    def rounded_preview_pixmap(self, source, label):

        width, height = label.width(), label.height()

        if width <= 0 or height <= 0:

            return QPixmap()

        scaled = source.scaled(

            width, height, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation

        )

        result = QPixmap(width, height)

        result.fill(Qt.transparent)

        painter = QPainter(result)

        painter.setRenderHint(QPainter.Antialiasing, True)

        path = QPainterPath()

        path.addRoundedRect(QRectF(0, 0, width, height), 6, 6)

        painter.setClipPath(path)

        painter.drawPixmap(

            (width - scaled.width()) // 2,

            (height - scaled.height()) // 2,

            scaled,

        )

        painter.end()

        return result

    def update_video_preview(self):

        if not self.video_viewing or self.latest_video_pixmap is None:

            return

        self.lblVideoPreview.setScaledContents(False)

        self.lblVideoPreview.setPixmap(

            self.rounded_preview_pixmap(

                self.latest_video_pixmap, self.lblVideoPreview

            )

        )

    def update_video_fps(self, fps):

        if not self.closing:

            # ROS 2 frames arriving at the GUI, not display-refresh FPS.

            self.lblFooterFps.setText(f"FPS : {fps:.1f}")

    def router_available(self):

        try:

            with socket.create_connection(

                (ROUTER_HOST, ROUTER_PORT), timeout=0.2

            ):

                return True

        except OSError:

            return False

    def monitor_server(self):

        if self.closing:

            return

        available = self.router_available()

        self.set_router_status(

            "Running" if available else "Disconnected",

            COLOR_OK if available else COLOR_ERROR,

        )

        if available != self._last_router_status:

            self._last_router_status = available

            self.add_log("Router: " + ("Connected" if available else "Disconnected"))

    # ==============================================

    # Manual Check Status

    # ==============================================

    def refresh_status(self):

        if self.closing:

            return

        self.add_log("[INFO] Checking system status...")

        # Check Zenoh Router

        self.monitor_server()

        # Check ROS 2 Receivers

        if self.ros_node is not None:

            self.ros_node.check_receivers()

            for kind, available in self.ros_node._statuses.copy().items():

                self.on_receiver_status_changed(kind, available)

        else:

            self.add_log("[WARN] ROS 2 interface unavailable")

            return

        # Display system status

        for name, label in (

            ("Zenoh Router", self.statusZenohRouter),

            ("Text Receiver", self.statusTextReceiver),

            ("Image Receiver", self.statusImageReceiver),

            ("Video Receiver", self.statusVideoReceiver),

        ):

            status = label.text().lstrip("● ").strip()

            self.add_log(f"[STATUS] {name}: {status}")

    def start_gui_ros_interface(self):

        try:

            self.ros_node = ROS2Interface()

            signals = self.ros_node.signals

            signals.text_received.connect(self.display_received_text)

            signals.image_received.connect(self.display_received_image)

            signals.video_fps_changed.connect(self.update_video_fps)

            signals.receiver_status_changed.connect(self.on_receiver_status_changed)

            self.ros_thread = threading.Thread(target=self.spin_ros, daemon=True)

            self.ros_thread.start()

        except Exception as exc:

            self.add_log(f"ERROR starting GUI ROS interface: {exc}")

            self.set_receiver_status("Error", COLOR_ERROR)

    def display_received_image(self, image_bytes):

        if self.closing:

            return

        image_buffer = QBuffer()

        image_buffer.setData(QByteArray(image_bytes))

        image_buffer.open(QIODevice.ReadOnly)

        reader = QImageReader(image_buffer)

        reader.setAutoTransform(True)

        image = reader.read()

        image_buffer.close()

        if image.isNull():

            self.add_log("ERROR: Received image cannot be decoded")

            return

        self.latest_image_pixmap = QPixmap.fromImage(image)

        self.lblImagePreview.setText("")

        self.lblImagePreview.setScaledContents(False)

        self.update_image_preview()

        self.add_log("Image Received")

    def update_image_preview(self):

        if self.latest_image_pixmap is None:

            return

        self.lblImagePreview.setPixmap(

            self.rounded_preview_pixmap(

                self.latest_image_pixmap, self.lblImagePreview

            )

        )

    def resizeEvent(self, event):

        super().resizeEvent(event)

        if hasattr(self, "aiChatPanel"):

            self.aiChatPanel.setGeometry(

                1132, 20,

                max(1, self.centralwidget.width() - 1152),

                max(1, self.centralwidget.height() - 26)

            )

        if hasattr(self, "lblImagePreview") and hasattr(self, "latest_image_pixmap"):

            self.update_image_preview()

        if hasattr(self, "lblVideoPreview") and hasattr(self, "video_viewing"):

            self.update_video_preview()

    def display_received_text(self, text):

        timestamp = datetime.now().strftime("%H:%M:%S")

        self.textReceivedMessages.appendPlainText(

            f"[{timestamp}] Received Text: {text}"

        )

    def spin_ros(self):

        try:

            rclpy.spin(self.ros_node)

        except Exception as exc:

            if not self.closing:

                print(f"ROS 2 GUI spin error: {exc}", flush=True)

    def closeEvent(self, event):

        self.closing = True

        self.close_ai_browser()

        self.monitor_timer.stop()

        self.clock_timer.stop()

        self.video_display_timer.stop()

        self.btnToggleVideoView.setEnabled(False)

        # Shutdown only the GUI's own ROS node. Never terminate server Launch.

        if rclpy.ok():

            rclpy.shutdown()

        if self.ros_thread is not None:

            self.ros_thread.join(timeout=3)

        if self.ros_node is not None:

            self.ros_node.close()

            self.ros_node.destroy_node()

        event.accept()

def main():

    app = QApplication(sys.argv)

    rclpy.init()

    window = ServerGUI()

    window.show()

    exit_code = app.exec_()

    if rclpy.ok():

        rclpy.shutdown()

    sys.exit(exit_code)

if __name__ == "__main__":

    main()