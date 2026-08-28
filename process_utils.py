import ctypes
import os
import subprocess
import sys
import threading

import psutil
import win32gui
import win32process

import crash_log


def get_foreground_process_name():
    """Returns the process name (e.g. 'chrome.exe') owning the currently focused window, or None."""
    try:
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd:
            return None
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        if not pid:
            return None
        return psutil.Process(pid).name()
    except Exception:
        return None


def list_running_process_names():
    """Unique, sorted list of currently running process names (e.g. 'Minecraft.exe')."""
    names = set()
    for proc in psutil.process_iter(["name"]):
        name = proc.info.get("name")
        if name:
            names.add(name)
    return sorted(names, key=str.lower)


def kill_process_by_name(process_name):
    """Terminates every running process matching this name (case-insensitive). Returns count killed."""
    target = process_name.lower()
    killed = 0
    for proc in psutil.process_iter(["name"]):
        name = proc.info.get("name")
        if name and name.lower() == target:
            try:
                proc.terminate()
                killed += 1
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
    return killed


def _pythonw():
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return pythonw if os.path.exists(pythonw) else sys.executable


def is_script_running(script_name):
    """True if any running process's command line mentions script_name (e.g. 'watchdog.py')."""
    for proc in psutil.process_iter(["cmdline"]):
        cmdline = proc.info.get("cmdline") or []
        if any(script_name in arg for arg in cmdline):
            return True
    return False


def launch_hidden_script(script_path, args=None):
    """Launches another Python script with no console window (via pythonw.exe).
    Best-effort — failures are swallowed."""
    try:
        subprocess.Popen([_pythonw(), script_path, *(args or [])],
                          cwd=os.path.dirname(script_path))
    except Exception:
        pass


def run_scheduled_task(name):
    """Triggers an existing Task Scheduler task by name. Used to (re)launch main.py
    through its registered "highest privileges" task instead of a plain subprocess —
    a plain launch would run non-elevated and BlockInput/shutdown would silently fail
    (see block_input's docstring). For an administrator account, Task Scheduler runs
    a "highest privileges" task elevated with no UAC prompt. Best-effort — failures
    are swallowed."""
    try:
        subprocess.run(["schtasks", "/run", "/tn", name], check=False)
    except Exception:
        pass


def stop_script(script_name):
    """Terminates every running process whose command line mentions script_name."""
    for proc in psutil.process_iter(["cmdline"]):
        cmdline = proc.info.get("cmdline") or []
        if any(script_name in arg for arg in cmdline):
            try:
                proc.terminate()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass


_user32 = ctypes.WinDLL("user32", use_last_error=True)
_user32.BlockInput.argtypes = [ctypes.c_int]
_user32.BlockInput.restype = ctypes.c_int


def block_input(block):
    """Enables/disables all mouse and keyboard input system-wide. Used when nobody's
    in view of the camera, so someone can't work around detection by covering/blocking
    the camera and then using the PC unmonitored. Ctrl+Alt+Del always still works (the
    OS never lets BlockInput swallow the secure attention sequence), so there's always
    a way back to the login/Task Manager screen even while blocked.

    Returns True if the OS call actually succeeded. BlockInput fails silently (no
    exception, just a zero return) rather than raising — most commonly because the
    process isn't running on the active input desktop (e.g. a UAC prompt or the lock
    screen currently owns it) or because another process already holds the block. On
    failure this logs the Win32 error code to data/crash.log instead of swallowing it,
    so a failure is actually visible instead of just silently not blocking input."""
    ok = bool(_user32.BlockInput(ctypes.c_int(1 if block else 0)))
    if not ok:
        crash_log.log_message(
            f"BlockInput({block}) failed, GetLastError={ctypes.get_last_error()}")
    return ok


def _run_shutdown(force):
    try:
        args = ["shutdown", "/s", "/t", "0"]
        if force:
            args.append("/f")
        subprocess.run(args, check=False)
    except Exception:
        pass


def shutdown_pc():
    """Shuts down the PC immediately, not forced first (apps can block it, e.g. to save
    unsaved work). Schedules a forced follow-up 5 seconds later in case the first one
    gets cancelled or blocked (e.g. via `shutdown /a` or an app refusing to close).
    Best-effort — failures are swallowed."""
    _run_shutdown(force=False)
    threading.Timer(5.0, _run_shutdown, kwargs={"force": True}).start()
