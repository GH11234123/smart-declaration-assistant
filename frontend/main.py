"""Application entry point."""

import sys
import os
from pathlib import Path

from PyQt5.QtWidgets import QApplication, QMessageBox
from PyQt5.QtCore import QProcess, QTimer
from PyQt5.QtGui import QFont

from main_window import MainWindow


BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
BACKEND_SCRIPT = BACKEND_DIR / "main.py"


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setFont(QFont("Microsoft YaHei", 10))

    # Start backend server as a child process
    backend_process = QProcess()
    backend_process.setWorkingDirectory(str(BACKEND_DIR))
    backend_process.start(sys.executable, [str(BACKEND_SCRIPT)])

    window = MainWindow()

    # Wait for backend to be ready before showing
    def check_backend():
        from api.client import api
        if api.health_check():
            window.show()
            window._check_backend_health()
        else:
            QTimer.singleShot(500, check_backend)

    # If backend fails to start within 10 seconds, show window anyway
    def fallback_show():
        window.show()
        window._check_backend_health()

    QTimer.singleShot(10000, fallback_show)
    QTimer.singleShot(300, check_backend)

    # Kill backend on exit
    def cleanup():
        if backend_process.state() != QProcess.NotRunning:
            backend_process.terminate()
            backend_process.waitForFinished(3000)
            if backend_process.state() != QProcess.NotRunning:
                backend_process.kill()

    app.aboutToQuit.connect(cleanup)

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
