import sys
import time
import traceback

from PyQt6.QtWidgets import QApplication, QMessageBox

import crash_log

# When launched from the Windows Startup folder, the GPU/DirectML driver stack
# is sometimes still initializing right after login, which can make the very
# first model load fail. Retry a few times before giving up.
_RECOGNIZER_INIT_ATTEMPTS = 5
_RECOGNIZER_INIT_RETRY_DELAY_SEC = 3


def _log_uncaught(exc_type, exc_value, exc_tb):
    with open(crash_log._LOG_PATH, "a", encoding="utf-8") as f:
        f.write("\n[main thread, uncaught]\n")
        traceback.print_exception(exc_type, exc_value, exc_tb, file=f)


def main():
    sys.excepthook = _log_uncaught

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    from recognizer import Recognizer

    recognizer = None
    last_error = None
    for attempt in range(1, _RECOGNIZER_INIT_ATTEMPTS + 1):
        try:
            recognizer = Recognizer()
            break
        except Exception as e:
            last_error = e
            crash_log.log_exception(f"Recognizer init attempt {attempt}/{_RECOGNIZER_INIT_ATTEMPTS}")
            if attempt < _RECOGNIZER_INIT_ATTEMPTS:
                time.sleep(_RECOGNIZER_INIT_RETRY_DELAY_SEC)

    if recognizer is None:
        QMessageBox.critical(
            None, "Startup error",
            f"Could not load the face recognition model after {_RECOGNIZER_INIT_ATTEMPTS} attempts:\n{last_error}\n\n"
            "The first run needs an internet connection to download the model."
        )
        sys.exit(1)

    from main_window import MainWindow
    window = MainWindow(recognizer)
    if "--hidden" not in sys.argv:
        window.show()
    window.start_monitoring()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
