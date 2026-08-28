import time

from PyQt6.QtCore import QThread

import config
import crash_log
import permissions
import process_utils
from notifier import notify_blocked_app

_STOP_CHECK_INTERVAL = 0.1  # how finely we slice the sleep so stop() takes effect quickly


class EnforcementWorker(QThread):
    """
    Periodically checks who's currently recognized in front of the camera and
    force-closes any app that's on their blocklist. Runs independently of the
    recognition/preview threads.
    """

    def __init__(self, session_logger, parent=None):
        super().__init__(parent)
        self.session_logger = session_logger
        self._running = False

    def run(self):
        self._running = True
        while self._running:
            try:
                active_names = {name for name, _since in self.session_logger.active_sessions()
                                 if name != "unknown"}

                admin = permissions.get_admin()
                if not admin or admin not in active_names:
                    to_check = set()
                    for name in active_names:
                        for app in permissions.get_blocked_apps(name):
                            to_check.add((name, app))

                    for name, app in to_check:
                        if process_utils.kill_process_by_name(app):
                            notify_blocked_app(name, app)
            except Exception:
                # Never let a transient error escape run() — PyQt6 aborts the whole
                # app if an exception escapes a QThread, with no visible trace since
                # this runs under pythonw.exe (no console).
                crash_log.log_exception("EnforcementWorker.run")

            # Sleep in small slices instead of one long sleep, so stop() takes effect
            # almost immediately instead of up to a full ENFORCEMENT_INTERVAL_SEC later.
            slept = 0.0
            while self._running and slept < config.ENFORCEMENT_INTERVAL_SEC:
                time.sleep(_STOP_CHECK_INTERVAL)
                slept += _STOP_CHECK_INTERVAL

    def stop(self):
        self._running = False
