import threading

import serial

import config
import crash_log

_COMMANDS = {"grant": b"G", "deny": b"D", "idle": b"I"}

_lock = threading.Lock()
_serial = None
_last_state = None


def _get_serial():
    global _serial
    if _serial is not None:
        return _serial
    try:
        _serial = serial.Serial(config.DOOR_INDICATOR_PORT, config.DOOR_INDICATOR_BAUD, timeout=1)
    except Exception:
        crash_log.log_exception("door_indicator.connect")
    return _serial


def set_state(state):
    """state: 'grant', 'deny', or 'idle'. Only writes to the serial port when the
    state actually changes, so recognition frames don't spam the ESP32."""
    global _last_state, _serial
    if state == _last_state:
        return

    with _lock:
        ser = _get_serial()
        if ser is None:
            return
        try:
            ser.write(_COMMANDS[state])
        except Exception:
            crash_log.log_exception("door_indicator.write")
            _serial = None
            return

    _last_state = state
