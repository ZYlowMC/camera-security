import threading
import time

import cv2
from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtGui import QImage

import config
import crash_log


class CameraStream(QThread):
    """
    Continuously captures frames from the webcam for a smooth live preview, completely
    independent of how often face recognition runs (that's RecognitionWorker's job) so
    slow recognition never freezes the video feed.

    All the per-frame image work (drawing detection boxes, BGR->RGB conversion, building
    the QImage) happens here on the background thread. frame_ready emits a ready-to-display
    QImage so the GUI thread only has to scale it and set it on a label — kept deliberately
    cheap so it never delays processing of clicks/other UI events.

    Resolution can be switched live via set_quality() between a high quality mode
    (while the window is open) and a low quality mode (while backgrounded), without
    restarting the capture.
    """

    frame_ready = pyqtSignal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._running = False
        self._lock = threading.Lock()
        self._latest_frame = None
        self._pending_size = (config.HQ_FRAME_WIDTH, config.HQ_FRAME_HEIGHT)
        self._detections = []

    def set_quality(self, high):
        size = (config.HQ_FRAME_WIDTH, config.HQ_FRAME_HEIGHT) if high else \
               (config.LQ_FRAME_WIDTH, config.LQ_FRAME_HEIGHT)
        with self._lock:
            self._pending_size = size

    def set_detections(self, detections):
        with self._lock:
            self._detections = detections

    def get_latest_frame(self):
        with self._lock:
            return None if self._latest_frame is None else self._latest_frame.copy()

    def _apply_pending_size(self, cap):
        with self._lock:
            size, self._pending_size = self._pending_size, None
        if size:
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, size[0])
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, size[1])

    def _compose_display_image(self, frame):
        with self._lock:
            detections = self._detections
        display = frame.copy()
        for det in detections:
            x1, y1, x2, y2 = det["bbox"]
            if det.get("blurry"):
                label, color = "...", (0, 200, 220)
            elif det["name"]:
                label, color = det["name"], (0, 200, 0)
            else:
                label, color = "Unknown", (0, 0, 220)
            cv2.rectangle(display, (x1, y1), (x2, y2), color, 2)
            cv2.putText(display, label, (x1, max(0, y1 - 8)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

        rgb = cv2.cvtColor(display, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        # .copy() detaches the QImage from the numpy buffer, which is about to be
        # reused/discarded by this thread's next loop iteration.
        return QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888).copy()

    def run(self):
        cap = cv2.VideoCapture(config.CAMERA_INDEX)
        self._apply_pending_size(cap)
        self._running = True
        min_frame_time = 1.0 / config.CAPTURE_FPS_CAP

        while self._running:
            start = time.time()
            try:
                self._apply_pending_size(cap)

                ok, frame = cap.read()
                if not ok:
                    time.sleep(0.1)
                    continue

                with self._lock:
                    self._latest_frame = frame

                self.frame_ready.emit(self._compose_display_image(frame))
            except Exception:
                # Never let a transient camera/frame error escape run() — PyQt6 aborts
                # the whole app if an exception escapes a QThread, with no visible trace
                # since this runs under pythonw.exe (no console).
                crash_log.log_exception("CameraStream.run")
                time.sleep(0.5)
                continue

            elapsed = time.time() - start
            if elapsed < min_frame_time:
                time.sleep(min_frame_time - elapsed)

        cap.release()

    def stop(self):
        # Non-blocking: the underlying cv2.VideoCapture can take a couple of seconds
        # to release the device on Windows. Callers should connect to `finished`
        # instead of waiting here, so the GUI thread never freezes waiting for it.
        self._running = False
