import os

from PyQt6.QtCore import QEvent, Qt, QTimer
from PyQt6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QMainWindow,
                              QMenu, QPushButton, QSystemTrayIcon, QVBoxLayout,
                              QWidget)

import config
import process_utils
from camera_stream import CameraStream
from enforcement_worker import EnforcementWorker
from enrollment_dialog import EnrollmentDialog
from log_dialog import LogViewerDialog
from logger import SessionLogger
from manage_people_dialog import ManagePeopleDialog
from permissions_dialog import PermissionsDialog
from pin_dialog import require_pin
from recognition_worker import RecognitionWorker

_WATCHDOG_SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "watchdog.py")


def make_icon():
    """Generates a small icon in-memory so the app doesn't depend on an external asset file."""
    pix = QPixmap(64, 64)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setBrush(QColor("#2e86de"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(4, 4, 56, 56)
    painter.end()
    return QIcon(pix)


class MainWindow(QMainWindow):
    def __init__(self, recognizer):
        super().__init__()
        self.recognizer = recognizer
        self.session_logger = SessionLogger()
        self.camera_stream = None
        self.recognition_worker = None
        self.enforcement_worker = None
        self._pending_threads = []  # keeps stopping QThreads referenced until they truly finish

        self.setWindowTitle("Camera Security")
        self.resize(720, 600)
        self.setWindowIcon(make_icon())

        self.video_label = QLabel("Camera stopped")
        self.video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.video_label.setMinimumSize(640, 480)
        self.video_label.setStyleSheet("background-color: black; color: white;")

        self.toggle_btn = QPushButton("Start Monitoring")
        self.toggle_btn.clicked.connect(self.toggle_monitoring)

        add_btn = QPushButton("Add Person")
        add_btn.clicked.connect(self.open_add_person)

        manage_btn = QPushButton("Manage People")
        manage_btn.clicked.connect(self.open_manage_people)

        permissions_btn = QPushButton("Manage Permissions")
        permissions_btn.clicked.connect(self.open_manage_permissions)

        log_btn = QPushButton("View Log")
        log_btn.clicked.connect(self.open_log_viewer)

        btn_row = QHBoxLayout()
        btn_row.addWidget(self.toggle_btn)
        btn_row.addWidget(add_btn)
        btn_row.addWidget(manage_btn)
        btn_row.addWidget(permissions_btn)
        btn_row.addWidget(log_btn)

        layout = QVBoxLayout()
        layout.addWidget(self.video_label)
        layout.addLayout(btn_row)

        central = QWidget()
        central.setLayout(layout)
        self.setCentralWidget(central)

        self._setup_tray()

        self._watchdog_timer = QTimer(self)
        self._watchdog_timer.timeout.connect(self._ensure_watchdog)
        self._watchdog_timer.start(config.WATCHDOG_CHECK_INTERVAL_SEC * 1000)
        self._ensure_watchdog()

    def _ensure_watchdog(self):
        if not process_utils.is_script_running("watchdog.py"):
            process_utils.launch_hidden_script(_WATCHDOG_SCRIPT)

    def _setup_tray(self):
        self.tray = QSystemTrayIcon(make_icon(), self)
        menu = QMenu()

        open_action = QAction("Open", self)
        open_action.triggered.connect(self.show_normal)
        menu.addAction(open_action)

        self.toggle_action = QAction("Start Monitoring", self)
        self.toggle_action.triggered.connect(self.toggle_monitoring)
        menu.addAction(self.toggle_action)

        quit_action = QAction("Quit", self)
        quit_action.triggered.connect(self.quit_app)
        menu.addAction(quit_action)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.setToolTip("Camera Security")
        self.tray.show()

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.show_normal()

    def show_normal(self):
        self.showNormal()
        self.activateWindow()
        self._apply_quality()

    def quit_app(self):
        if not require_pin(self):
            return
        self._watchdog_timer.stop()
        process_utils.stop_script("watchdog.py")
        self.stop_monitoring(on_stopped=QApplication.quit)

    def toggle_monitoring(self):
        if self.camera_stream is None:
            self.start_monitoring()
        else:
            if not require_pin(self):
                return
            self.stop_monitoring()

    def start_monitoring(self):
        self.camera_stream = CameraStream()
        self.camera_stream.set_quality(high=self._is_foreground())
        self.camera_stream.frame_ready.connect(self.on_frame)

        self.recognition_worker = RecognitionWorker(
            self.camera_stream, self.recognizer, self.session_logger)

        self.enforcement_worker = EnforcementWorker(self.session_logger)

        self.camera_stream.start()
        self.recognition_worker.start()
        self.enforcement_worker.start()
        self.toggle_btn.setText("Stop Monitoring")
        self.toggle_action.setText("Stop Monitoring")

    def stop_monitoring(self, on_stopped=None):
        """
        Signals all three worker threads to stop and returns immediately — it does
        NOT block waiting for them (releasing the camera can take a couple of
        seconds on Windows, and blocking the GUI thread for that would freeze the
        whole window). Threads are kept referenced in _pending_threads until their
        `finished` signal fires, so Qt never garbage-collects a QThread mid-run.
        """
        if not self.camera_stream:
            if on_stopped:
                on_stopped()
            return

        self.toggle_btn.setEnabled(False)
        self.toggle_btn.setText("Stopping...")
        self.toggle_action.setEnabled(False)

        workers = [self.enforcement_worker, self.recognition_worker, self.camera_stream]
        self.camera_stream.frame_ready.disconnect(self.on_frame)
        self.camera_stream = None
        self.recognition_worker = None
        self.enforcement_worker = None

        self._pending_threads.extend(workers)
        still_running = set(id(w) for w in workers)

        def on_worker_finished(worker):
            still_running.discard(id(worker))
            self._pending_threads = [t for t in self._pending_threads if t.isRunning()]
            if still_running:
                return
            self.session_logger.close_all()
            self.toggle_btn.setEnabled(True)
            self.toggle_btn.setText("Start Monitoring")
            self.toggle_action.setEnabled(True)
            self.toggle_action.setText("Start Monitoring")
            self.video_label.setText("Camera stopped")
            self.video_label.setPixmap(QPixmap())
            if on_stopped:
                on_stopped()

        for worker in workers:
            worker.finished.connect(lambda worker=worker: on_worker_finished(worker))
            worker.stop()

    def _is_foreground(self):
        return self.isVisible() and not self.isMinimized()

    def _apply_quality(self):
        if self.camera_stream:
            self.camera_stream.set_quality(high=self._is_foreground())

    def on_frame(self, qimage):
        self.video_label.setPixmap(QPixmap.fromImage(qimage).scaled(
            self.video_label.width(), self.video_label.height(),
            Qt.AspectRatioMode.KeepAspectRatio))

    def open_add_person(self):
        if not require_pin(self):
            return

        was_running = self.camera_stream is not None

        def proceed():
            dlg = EnrollmentDialog(self.recognizer, self)
            dlg.exec()
            if was_running:
                self.start_monitoring()

        if was_running:
            self.stop_monitoring(on_stopped=proceed)
        else:
            proceed()

    def open_manage_people(self):
        if not require_pin(self):
            return
        dlg = ManagePeopleDialog(self)
        dlg.exec()

    def open_manage_permissions(self):
        if not require_pin(self):
            return
        dlg = PermissionsDialog(self)
        dlg.exec()

    def open_log_viewer(self):
        dlg = LogViewerDialog(self.session_logger, self)
        dlg.exec()

    def closeEvent(self, event):
        event.ignore()
        self.hide()
        self._apply_quality()
        self.tray.showMessage(
            "Camera Security",
            "Still running in the background. Double-click the tray icon to reopen.",
            QSystemTrayIcon.MessageIcon.Information,
            3000,
        )

    def changeEvent(self, event):
        if event.type() == QEvent.Type.WindowStateChange:
            self._apply_quality()
        super().changeEvent(event)
