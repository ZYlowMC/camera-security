import time
from datetime import datetime

import cv2
from PyQt6.QtCore import QThread

import config
import crash_log
import door_indicator
import face_db
import permissions
import process_utils
import snapshot
from notifier import notify_unknown


def _is_too_blurry(frame, bbox):
    """
    Sharpness of a face crop via Laplacian variance — a fast head movement smears
    the face into a low-detail blur, which would otherwise degrade the embedding
    enough to drop a known person below MATCH_THRESHOLD and misread them as
    "unknown". Crops below config.BLUR_VARIANCE_THRESHOLD are skipped instead of
    matched, so a momentary blur reads as no reliable data rather than "unknown".
    """
    x1, y1, x2, y2 = bbox
    crop = frame[max(0, y1):y2, max(0, x1):x2]
    if crop.size == 0:
        return True
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    return cv2.Laplacian(gray, cv2.CV_64F).var() < config.BLUR_VARIANCE_THRESHOLD


class RecognitionWorker(QThread):
    """
    Periodically grabs the latest frame from a CameraStream and runs face recognition
    on it. Runs on its own thread, separate from the camera's capture loop, so a slow
    recognition pass never blocks or stutters the live preview. Detections are pushed
    straight into the CameraStream (which draws them) rather than back to the GUI, so
    the GUI thread never touches raw recognition results.
    """

    def __init__(self, camera_stream, recognizer, session_logger, parent=None):
        super().__init__(parent)
        self.camera_stream = camera_stream
        self.recognizer = recognizer
        self.logger = session_logger
        self._running = False
        self._unknown_streak = 0
        self._unknown_alone_start = None
        self._no_one_start = None
        self._input_blocked = False

    def _confirm_unknown(self, seen, seen_bbox):
        """
        Requires an unmatched face to appear in config.UNKNOWN_CONFIRM_FRAMES
        consecutive recognition frames before letting "unknown" through to the
        session logger/alerting. A single blurry frame — e.g. from fast head
        movement — would otherwise instantly log and alert as an unknown visitor.
        """
        if "unknown" not in seen:
            self._unknown_streak = 0
            return seen, seen_bbox

        self._unknown_streak += 1
        if self._unknown_streak <= config.UNKNOWN_CONFIRM_FRAMES:
            seen = {k: v for k, v in seen.items() if k != "unknown"}
            seen_bbox = {k: v for k, v in seen_bbox.items() if k != "unknown"}
        return seen, seen_bbox

    def _check_unknown_shutdown(self, seen):
        """
        Tracks how long a confirmed unknown visitor has been alone in front of the
        camera. A known person present in the same frame means someone is
        supervising, so it resets the countdown to zero. Alone for
        config.UNKNOWN_SHUTDOWN_SEC straight triggers a forced PC shutdown.
        """
        known_present = any(key != "unknown" for key in seen)
        if "unknown" not in seen or known_present:
            self._unknown_alone_start = None
            return

        if self._unknown_alone_start is None:
            self._unknown_alone_start = time.time()
        elif time.time() - self._unknown_alone_start >= config.UNKNOWN_SHUTDOWN_SEC:
            self._unknown_alone_start = None
            process_utils.shutdown_pc()

    def _check_no_one_present(self, faces_present):
        """
        Tracks how long the camera has gone with literally no face detected — known,
        unknown, or too blurry to match. Anyone appearing in frame resets the countdown
        and immediately restores input. Empty for config.NO_ONE_LOCKOUT_SEC straight
        blocks mouse/keyboard input system-wide, so covering/blocking the camera can't
        be used to work the PC unmonitored.
        """
        if faces_present:
            self._no_one_start = None
            if self._input_blocked:
                process_utils.block_input(False)
                self._input_blocked = False
            return

        if self._no_one_start is None:
            self._no_one_start = time.time()
        elif not self._input_blocked and time.time() - self._no_one_start >= config.NO_ONE_LOCKOUT_SEC:
            process_utils.block_input(True)
            self._input_blocked = True

    def run(self):
        self._running = True
        try:
            while self._running:
                start = time.time()
                try:
                    frame = self.camera_stream.get_latest_frame()
                    faces = self.recognizer.detect(frame) if frame is not None else []
                    self._check_no_one_present(bool(faces))

                    if frame is not None:
                        detections = []
                        seen = {}
                        seen_bbox = {}
                        for face in faces:
                            if _is_too_blurry(frame, face["bbox"]):
                                detections.append({"bbox": face["bbox"], "name": None, "score": None, "blurry": True})
                                continue

                            name, score = face_db.match(face["embedding"])
                            detections.append({"bbox": face["bbox"], "name": name, "score": score, "blurry": False})
                            key = name or "unknown"
                            if key not in seen or score > seen[key]:
                                seen[key] = score
                                seen_bbox[key] = face["bbox"]

                        seen, seen_bbox = self._confirm_unknown(seen, seen_bbox)
                        self._check_unknown_shutdown(seen)

                        if any(key != "unknown" for key in seen):
                            door_indicator.set_state("grant")
                        elif "unknown" in seen:
                            door_indicator.set_state("deny")
                        else:
                            door_indicator.set_state("idle")

                        newly_started, _closed = self.logger.update(seen)
                        admin_present = permissions.get_admin() in seen
                        if "unknown" in newly_started and not admin_present:
                            notify_unknown(datetime.now().strftime("%H:%M:%S"))
                            photo_path = snapshot.save_face(frame, seen_bbox["unknown"])
                            self.logger.attach_photo("unknown", photo_path)

                        self.camera_stream.set_detections(detections)
                except Exception:
                    # Never let a transient recognition/logging error escape run() — PyQt6
                    # aborts the whole app if an exception escapes a QThread, with no
                    # visible trace since this runs under pythonw.exe (no console).
                    crash_log.log_exception("RecognitionWorker.run")

                elapsed = time.time() - start
                remaining = config.DETECT_INTERVAL_SEC - elapsed
                if remaining > 0:
                    time.sleep(remaining)
        finally:
            # Guarantees input is never left blocked once this thread stops, whatever
            # the reason — normal stop() or an unexpected exit.
            if self._input_blocked:
                process_utils.block_input(False)
                self._input_blocked = False

    def stop(self):
        self._running = False
