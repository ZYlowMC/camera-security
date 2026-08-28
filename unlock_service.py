"""
unlock_service.py - Windows service that recognizes the Camera Security
administrator's face at the Windows lock/logon screen, so the matching
credential provider (see credential_provider/) can sign them in automatically.

Runs as LocalSystem so it's alive before anyone logs in - unlike main.py, which
only starts after a user session begins via its own Task Scheduler trigger. It
only owns the webcam while nobody is signed into the console (checked via
WTSEnumerateSessions rather than SERVICE_ACCEPT_SESSIONCHANGE, since polling is
simpler and reliable across Windows versions). Once any session is Active it
releases the camera and goes dormant, so it never fights main.py for the device.

Tradeoff this implies: a plain Win+L lock during an already-active session does
NOT get auto-unlock, only a fresh boot or a full sign-out/sign-in cycle -
because Win+L doesn't change the session's WTS state to non-Active, so the
service correctly leaves the camera alone rather than stealing it from main.py.

The credential provider (a native COM DLL running as SYSTEM inside LogonUI.exe)
connects to config.FACE_UNLOCK_PIPE_NAME and reads a single byte: '1' if the
administrator has been continuously recognized for config.FACE_UNLOCK_HOLD_SEC,
else '0'. It never receives a password over the pipe - it decrypts that itself
via DPAPI, from the file enroll_unlock_credential.py writes.

Install/uninstall (see install_face_unlock.ps1 for the full setup):
    <venv>\\Scripts\\python.exe unlock_service.py install
    <venv>\\Scripts\\python.exe unlock_service.py start
    <venv>\\Scripts\\python.exe unlock_service.py stop
    <venv>\\Scripts\\python.exe unlock_service.py remove
"""
import threading
import time

import pywintypes
import servicemanager
import win32event
import win32file
import win32pipe
import win32security
import win32service
import win32serviceutil
import win32ts

import config
import crash_log
import face_db
import permissions


class _RecognitionState:
    """Thread-safe holder for whether the admin is currently, continuously recognized."""

    def __init__(self):
        self._lock = threading.Lock()
        self._match_since = None   # time.time() the current continuous match streak started, or None
        self._last_update = 0.0    # time.time() of the last loop iteration that touched this state

    def report_match(self, is_admin_match):
        now = time.time()
        with self._lock:
            if is_admin_match:
                if self._match_since is None:
                    self._match_since = now
            else:
                self._match_since = None
            self._last_update = now

    def is_unlock_ready(self):
        """True only if the admin has been continuously recognized for
        FACE_UNLOCK_HOLD_SEC *and* the recognition loop is still actively updating
        this state. A stale state (loop stuck/crashed) reports False - fail closed
        rather than trusting a frozen "recognized" value forever."""
        now = time.time()
        with self._lock:
            if now - self._last_update > config.FACE_UNLOCK_STATE_STALE_SEC:
                return False
            return self._match_since is not None and now - self._match_since >= config.FACE_UNLOCK_HOLD_SEC


def _any_session_active():
    """True if any Windows session on this machine is currently signed in (locked or
    not) - meaning main.py owns the camera and this service should stay dormant."""
    try:
        return any(s["State"] == win32ts.WTSActive for s in win32ts.WTSEnumerateSessions())
    except Exception:
        crash_log.log_exception("unlock_service._any_session_active")
        return True  # fail safe: assume someone's logged in rather than risk fighting main.py for the camera


def _pipe_security_attributes():
    sd = win32security.ConvertStringSecurityDescriptorToSecurityDescriptor(
        config.FACE_UNLOCK_PIPE_SDDL, win32security.SDDL_REVISION_1)
    sa = win32security.SECURITY_ATTRIBUTES()
    sa.SECURITY_DESCRIPTOR = sd
    return sa


def _pipe_server_loop(state, stop_event):
    """Serves a single '1'/'0' status byte to whoever connects, one client at a time."""
    sa = _pipe_security_attributes()
    while not stop_event.is_set():
        handle = None
        try:
            handle = win32pipe.CreateNamedPipe(
                config.FACE_UNLOCK_PIPE_NAME,
                win32pipe.PIPE_ACCESS_OUTBOUND,
                win32pipe.PIPE_TYPE_BYTE | win32pipe.PIPE_READMODE_BYTE | win32pipe.PIPE_WAIT,
                1, 64, 64, 0, sa,
            )
            win32pipe.ConnectNamedPipe(handle, None)
            status = b"1" if state.is_unlock_ready() else b"0"
            win32file.WriteFile(handle, status)
        except pywintypes.error:
            crash_log.log_exception("unlock_service._pipe_server_loop")
            time.sleep(1)
        except Exception:
            crash_log.log_exception("unlock_service._pipe_server_loop")
            time.sleep(1)
        finally:
            if handle is not None:
                try:
                    win32pipe.DisconnectNamedPipe(handle)
                    win32file.CloseHandle(handle)
                except Exception:
                    pass


def _recognition_loop(state, stop_event):
    import cv2

    from recognizer import Recognizer

    recognizer = None
    cap = None
    try:
        while not stop_event.is_set():
            if _any_session_active():
                # Someone's already signed in - main.py owns the camera. Stay dormant.
                if cap is not None:
                    cap.release()
                    cap = None
                state.report_match(False)
                time.sleep(config.FACE_UNLOCK_POLL_SEC * 5)
                continue

            if recognizer is None:
                try:
                    recognizer = Recognizer()
                except Exception:
                    crash_log.log_exception("unlock_service: Recognizer init")
                    time.sleep(3)
                    continue

            if cap is None:
                cap = cv2.VideoCapture(config.CAMERA_INDEX)

            ok, frame = cap.read()
            if not ok or frame is None:
                state.report_match(False)
                time.sleep(config.FACE_UNLOCK_POLL_SEC)
                continue

            admin_name = permissions.get_admin()
            is_match = False
            if admin_name:
                for face in recognizer.detect(frame):
                    name, _score = face_db.match(face["embedding"])
                    if name == admin_name:
                        is_match = True
                        break
            state.report_match(is_match)
            time.sleep(config.FACE_UNLOCK_POLL_SEC)
    except Exception:
        crash_log.log_exception("unlock_service._recognition_loop")
    finally:
        if cap is not None:
            cap.release()


class CameraSecurityUnlockService(win32serviceutil.ServiceFramework):
    _svc_name_ = "CameraSecurityUnlock"
    _svc_display_name_ = "Camera Security Face Unlock"
    _svc_description_ = (
        "Recognizes the Camera Security administrator's face at the Windows lock/"
        "logon screen so the matching credential provider can sign them in "
        "automatically. Part of the Camera Security app."
    )

    def __init__(self, args):
        win32serviceutil.ServiceFramework.__init__(self, args)
        self.stop_event = win32event.CreateEvent(None, 0, 0, None)
        self._threads_stop = threading.Event()

    def SvcStop(self):
        self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
        self._threads_stop.set()
        win32event.SetEvent(self.stop_event)

    def SvcDoRun(self):
        servicemanager.LogMsg(servicemanager.EVENTLOG_INFORMATION_TYPE, 0,
                               (self._svc_name_, "starting"))
        state = _RecognitionState()
        threads = [
            threading.Thread(target=_recognition_loop, args=(state, self._threads_stop), daemon=True),
            threading.Thread(target=_pipe_server_loop, args=(state, self._threads_stop), daemon=True),
        ]
        for t in threads:
            t.start()
        win32event.WaitForSingleObject(self.stop_event, win32event.INFINITE)


if __name__ == "__main__":
    win32serviceutil.HandleCommandLine(CameraSecurityUnlockService)
