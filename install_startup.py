"""
Run this once, from an elevated ("Run as Administrator") terminal:

    python install_startup.py

It will:
  1. Add "Camera Security" to your Start Menu with its own icon, so you can find
     it by typing its name into Windows Search and press Enter to open it.
  2. Register a Task Scheduler task that launches it automatically (hidden, no
     console window) whenever you log into Windows.

Both paths run the app with "highest privileges" (elevated) via Task Scheduler,
not a plain shortcut — BlockInput and the forced shutdown only work when the
process is elevated, and Task Scheduler is the only way to get that without a
UAC prompt on every login/launch for an administrator account. Registering the
task itself needs to be done from an elevated terminal, though — that's a
one-time setup step.

Use --no-autostart to only add the Start Menu entry and skip step 2.
To undo everything:  python install_startup.py --remove
"""
import os
import subprocess
import sys

APP_NAME = "Camera Security"
TASK_NAME = "Camera Security"
TASK_NAME_OPEN = "Camera Security (Open)"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _pythonw():
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return pythonw if os.path.exists(pythonw) else sys.executable


def _ensure_icon():
    icon_path = os.path.join(BASE_DIR, "data", "icon.ico")
    if os.path.exists(icon_path):
        return icon_path
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((16, 16, 240, 240), fill=(46, 134, 222, 255))
    img.save(icon_path, sizes=[(16, 16), (32, 32), (48, 48), (256, 256)])
    return icon_path


def _start_menu_path():
    return os.path.join(
        os.environ["APPDATA"], "Microsoft", "Windows", "Start Menu", "Programs", f"{APP_NAME}.lnk"
    )


def _register_task(name, hidden, onlogon):
    """Creates/overwrites a Task Scheduler task that runs main.py with highest
    privileges. onlogon=True triggers it at every login; onlogon=False registers
    a one-time trigger far in the past (so it never fires on its own) purely so
    the task exists and can be started on demand via `schtasks /run`."""
    script = os.path.join(BASE_DIR, "main.py")
    command = f'"{_pythonw()}" "{script}"' + (" --hidden" if hidden else "")
    args = ["schtasks", "/create", "/tn", name, "/tr", command, "/rl", "highest", "/f"]
    if onlogon:
        args += ["/sc", "onlogon"]
    else:
        args += ["/sc", "once", "/st", "00:00", "/sd", "01/01/1999"]
    subprocess.run(args, check=True)


def _create_start_menu_shortcut(icon):
    from win32com.client import Dispatch
    shell = Dispatch("WScript.Shell")
    shortcut = shell.CreateShortCut(_start_menu_path())
    shortcut.TargetPath = os.path.join(os.environ["WINDIR"], "System32", "schtasks.exe")
    shortcut.Arguments = f'/run /tn "{TASK_NAME_OPEN}"'
    shortcut.WorkingDirectory = BASE_DIR
    shortcut.IconLocation = icon
    shortcut.save()


def install(autostart=True):
    icon = _ensure_icon()

    _register_task(TASK_NAME_OPEN, hidden=False, onlogon=False)
    _create_start_menu_shortcut(icon)
    print(f"Added to Start Menu (searchable as \"{APP_NAME}\"):\n  {_start_menu_path()}")

    if autostart:
        _register_task(TASK_NAME, hidden=True, onlogon=True)
        print(f"Registered scheduled task (hidden, elevated) to launch at login: \"{TASK_NAME}\"")


def remove():
    if os.path.exists(_start_menu_path()):
        os.remove(_start_menu_path())
        print(f"Removed:\n  {_start_menu_path()}")
    else:
        print(f"Not found (already removed):\n  {_start_menu_path()}")

    for name in (TASK_NAME, TASK_NAME_OPEN):
        subprocess.run(["schtasks", "/delete", "/tn", name, "/f"], check=False)
        print(f"Removed scheduled task (if it existed): \"{name}\"")


if __name__ == "__main__":
    if "--remove" in sys.argv:
        remove()
    else:
        install(autostart="--no-autostart" not in sys.argv)
