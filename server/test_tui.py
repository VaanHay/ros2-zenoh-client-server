import sys
import shutil

from PyQt5.QtCore import Qt, QProcess, QTimer
from PyQt5.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QLabel
)


class TUITest(QWidget):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("OpenClaw TUI Test")
        self.resize(1000, 750)

        layout = QVBoxLayout(self)

        self.status = QLabel("Starting OpenClaw TUI...")
        layout.addWidget(self.status)

        # ==========================================
        # TERMINAL CONTAINER
        # ==========================================

        self.terminal = QWidget()
        self.terminal.setAttribute(Qt.WA_NativeWindow)
        self.terminal.setStyleSheet(
            "background-color: #101010;"
        )

        layout.addWidget(self.terminal, 1)

        # ==========================================
        # TERMINAL PROCESS
        # ==========================================

        self.process = QProcess(self)

        self.process.started.connect(
            lambda: self.status.setText("TUI process started")
        )

        self.process.finished.connect(
            lambda *_: self.status.setText("TUI stopped")
        )

        self.process.errorOccurred.connect(
            lambda _: self.status.setText(
                self.process.errorString()
            )
        )

        QTimer.singleShot(300, self.start_tui)

    # ==========================================
    # START OPENCLAW TUI
    # ==========================================

    def start_tui(self):

        xterm_path = shutil.which("xterm")
        openclaw_path = shutil.which("openclaw")

        if not xterm_path:
            self.status.setText("xterm not found")
            return

        if not openclaw_path:
            self.status.setText("OpenClaw not found")
            return

        if QApplication.platformName() != "xcb":
            self.status.setText("X11/xcb is required")
            return

        window_id = str(int(self.terminal.winId()))

        self.process.start(
            xterm_path,
            [
                "-into", window_id,
                "-bg", "#101010",
                "-fg", "#eeeeee",
                "-fa", "DejaVu Sans Mono",
                "-fs", "10",
                "-u8",
                "-tn", "xterm-256color",
                "-e",
                openclaw_path,
                "tui",
                "--session", "agent:main:main"
            ]
        )

    # ==========================================
    # CLOSE TERMINAL
    # ==========================================

    def closeEvent(self, event):

        if self.process.state() != QProcess.NotRunning:

            self.process.terminate()

            if not self.process.waitForFinished(1500):
                self.process.kill()
                self.process.waitForFinished(500)

        event.accept()


if __name__ == "__main__":

    app = QApplication(sys.argv)

    window = TUITest()
    window.show()

    sys.exit(app.exec_())
