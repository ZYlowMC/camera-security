import cv2
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit,
                              QMessageBox, QPushButton, QVBoxLayout)

import config
import face_db
from camera_opener import CameraOpener


class EnrollmentDialog(QDialog):
    """Live webcam capture flow for enrolling a new person's face."""

    def __init__(self, recognizer, parent=None):
        super().__init__(parent)
        self.recognizer = recognizer
        self.setWindowTitle("Add Person")
        self.resize(560, 520)

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Enter their name")

        self.video_label = QLabel("Opening camera...")
        self.video_label.setMinimumSize(480, 360)
        self.video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.video_label.setStyleSheet("background-color: black; color: white;")

        self.status_label = QLabel(f"Captured 0 / {config.ENROLL_SHOTS_REQUIRED}")

        self.capture_btn = QPushButton("Capture Shot")
        self.capture_btn.setEnabled(False)
        self.capture_btn.clicked.connect(self.capture_shot)

        self.done_btn = QPushButton("Save")
        self.done_btn.setEnabled(False)
        self.done_btn.clicked.connect(self.save_and_close)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)

        btn_row = QHBoxLayout()
        btn_row.addWidget(self.capture_btn)
        btn_row.addWidget(self.done_btn)
        btn_row.addWidget(cancel_btn)

        layout = QVBoxLayout()
        layout.addWidget(QLabel("Name:"))
        layout.addWidget(self.name_edit)
        layout.addWidget(self.video_label)
        layout.addWidget(self.status_label)
        layout.addLayout(btn_row)
        self.setLayout(layout)

        self.embeddings = []
        self.current_embedding = None
        self.cap = None
        self._closed = False

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_frame)

        # Opening the camera can take a couple of seconds on Windows — do it on a
        # background thread so the dialog appears immediately instead of freezing.
        self.opener = CameraOpener(config.CAMERA_INDEX, config.HQ_FRAME_WIDTH, config.HQ_FRAME_HEIGHT, self)
        self.opener.ready.connect(self._on_camera_ready)
        self.opener.start()

    def _on_camera_ready(self, cap):
        if self._closed:
            if cap is not None:
                cap.release()
            return
        if cap is None:
            QMessageBox.critical(self, "Camera error", "Could not open the webcam.")
            self.reject()
            return
        self.cap = cap
        self.video_label.setText("")
        self.capture_btn.setEnabled(True)
        self.timer.start(66)  # ~15 fps

    def update_frame(self):
        ok, frame = self.cap.read()
        if not ok:
            return
        faces = self.recognizer.detect(frame)
        self.current_embedding = None
        display = frame.copy()
        if faces:
            face = max(
                faces,
                key=lambda f: (f["bbox"][2] - f["bbox"][0]) * (f["bbox"][3] - f["bbox"][1]),
            )
            x1, y1, x2, y2 = face["bbox"]
            cv2.rectangle(display, (x1, y1), (x2, y2), (0, 200, 0), 2)
            self.current_embedding = face["embedding"]

        rgb = cv2.cvtColor(display, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        img = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888)
        self.video_label.setPixmap(QPixmap.fromImage(img).scaled(
            self.video_label.width(), self.video_label.height(),
            Qt.AspectRatioMode.KeepAspectRatio))

    def capture_shot(self):
        if self.current_embedding is None:
            QMessageBox.warning(self, "No face detected", "Make sure a face is clearly visible.")
            return
        self.embeddings.append(self.current_embedding)
        self.status_label.setText(f"Captured {len(self.embeddings)} / {config.ENROLL_SHOTS_REQUIRED}")
        if len(self.embeddings) >= config.ENROLL_SHOTS_REQUIRED:
            self.done_btn.setEnabled(True)
            self.capture_btn.setEnabled(False)

    def save_and_close(self):
        name = self.name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "Name required", "Please enter a name before saving.")
            return
        face_db.add_embeddings(name, self.embeddings)
        self.accept()

    def _release_camera(self):
        self._closed = True
        self.timer.stop()
        if self.cap:
            self.cap.release()
            self.cap = None

    def reject(self):
        self._release_camera()
        super().reject()

    def accept(self):
        self._release_camera()
        super().accept()
