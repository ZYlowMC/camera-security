import os
import traceback
from datetime import datetime

import config

_LOG_PATH = os.path.join(config.DATA_DIR, "crash.log")


def log_exception(context):
    """Appends the current exception's traceback to data/crash.log with a timestamp.
    Call this from inside an `except Exception:` block. The app runs via pythonw.exe
    (no console window), so without this, tracebacks from background threads vanish
    and the app just disappears with no trace of why."""
    with open(_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(f"\n[{datetime.now().isoformat(timespec='seconds')}] {context}\n")
        traceback.print_exc(file=f)


def log_message(message):
    """Appends a plain, non-exception message to data/crash.log with a timestamp —
    for failures the OS reports via a return code/error rather than a raised
    exception (e.g. a Win32 API call returning FALSE)."""
    with open(_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(f"\n[{datetime.now().isoformat(timespec='seconds')}] {message}\n")
