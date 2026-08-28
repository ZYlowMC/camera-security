import cv2
from PyQt6.QtCore import QThread, pyqtSignal


class CameraOpener(QThread):
    """
    Opens the webcam on a background thread. cv2.VideoCapture(...) can block for
    1-3+ seconds on Windows depending on the camera driver — doing that directly in
    a dialog's __init__ would freeze the whole window for that long.
    """

    ready = pyqtSignal(object)  # emits the opened cv2.VideoCapture, or None on failure

    def __init__(self, camera_index, width, height, parent=None):
        super().__init__(parent)
        self.camera_index = camera_index
        self.width = width
        self.height = height

    def run(self):
        cap = cv2.VideoCapture(self.camera_index)
        if cap.isOpened():
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
            self.ready.emit(cap)
        else:
            self.ready.emit(None)
