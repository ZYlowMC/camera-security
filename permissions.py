import hashlib
import os
import pickle
import secrets
import threading

import config

_lock = threading.Lock()


def _load():
    if os.path.exists(config.PERMISSIONS_PATH):
        with open(config.PERMISSIONS_PATH, "rb") as f:
            data = pickle.load(f)
        data.setdefault("admin", None)
        return data
    return {"blocklists": {}, "pin_hash": None, "pin_salt": None, "admin": None}


def _save(data):
    with open(config.PERMISSIONS_PATH, "wb") as f:
        pickle.dump(data, f)


def get_blocked_apps(name):
    with _lock:
        return list(_load()["blocklists"].get(name, []))


def add_blocked_app(name, process_name):
    process_name = process_name.strip()
    with _lock:
        data = _load()
        apps = data["blocklists"].setdefault(name, [])
        if process_name.lower() not in (a.lower() for a in apps):
            apps.append(process_name)
        _save(data)


def remove_blocked_app(name, process_name):
    with _lock:
        data = _load()
        apps = data["blocklists"].get(name, [])
        data["blocklists"][name] = [a for a in apps if a.lower() != process_name.lower()]
        _save(data)


def all_blocklists():
    with _lock:
        return dict(_load()["blocklists"])


def get_admin():
    """Returns the name of the current administrator, or None if nobody holds the role."""
    with _lock:
        return _load()["admin"]


def set_admin(name):
    """Makes `name` the sole administrator, replacing whoever held the role before."""
    with _lock:
        data = _load()
        data["admin"] = name
        _save(data)


def clear_admin():
    with _lock:
        data = _load()
        data["admin"] = None
        _save(data)


def pin_is_set():
    with _lock:
        return _load()["pin_hash"] is not None


def set_pin(pin):
    salt = secrets.token_hex(16)
    pin_hash = hashlib.sha256((salt + pin).encode()).hexdigest()
    with _lock:
        data = _load()
        data["pin_hash"] = pin_hash
        data["pin_salt"] = salt
        _save(data)


def verify_pin(pin):
    with _lock:
        data = _load()
    if data["pin_hash"] is None:
        return False
    candidate = hashlib.sha256((data["pin_salt"] + pin).encode()).hexdigest()
    return secrets.compare_digest(candidate, data["pin_hash"])
