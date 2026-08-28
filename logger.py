import csv
import os
import time
from datetime import datetime

import config
import process_utils

FIELDS = ["name", "start_time", "end_time", "duration", "confidence", "event", "apps_used", "photo"]


def _format_duration(seconds):
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}h {m}m {s}s"
    if m:
        return f"{m}m {s}s"
    return f"{s}s"


class SessionLogger:
    """
    Tracks continuous "sessions" per identity: from the moment someone is first seen
    until they haven't been seen for SESSION_TIMEOUT_SEC, at which point one row is
    written recording when that session started and ended.
    """

    def __init__(self):
        self._active = {}  # key -> {"start": ts, "last_seen": ts, "best_score": float}
        self._migrate_legacy_log()
        self._split_existing_unknown_rows()
        if not os.path.exists(config.LOG_PATH):
            self._write_header(config.LOG_PATH)
        if not os.path.exists(config.UNKNOWN_LOG_PATH):
            self._write_header(config.UNKNOWN_LOG_PATH)

    def _write_header(self, path):
        with open(path, "w", newline="") as f:
            csv.writer(f).writerow(FIELDS)

    def _migrate_legacy_log(self):
        """If an older per-sighting log format exists, move it aside instead of overwriting it."""
        if not os.path.exists(config.LOG_PATH):
            return
        with open(config.LOG_PATH, newline="") as f:
            header = next(csv.reader(f), [])
        if header != FIELDS:
            legacy_path = os.path.join(config.LOG_DIR, "access_log_legacy.csv")
            os.replace(config.LOG_PATH, legacy_path)

    def _split_existing_unknown_rows(self):
        """
        One-time migration: unknown sessions used to be interleaved into the main
        log. If unknown_log.csv doesn't exist yet but the main log does (in the
        current format), move its "unknown" rows out into their own file.
        """
        if os.path.exists(config.UNKNOWN_LOG_PATH) or not os.path.exists(config.LOG_PATH):
            return
        with open(config.LOG_PATH, newline="") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames != FIELDS:
                return  # legacy-format log; _migrate_legacy_log already moved it aside
            rows = list(reader)

        unknown_rows = [r for r in rows if r["name"] == "unknown"]
        if not unknown_rows:
            return
        known_rows = [r for r in rows if r["name"] != "unknown"]

        with open(config.UNKNOWN_LOG_PATH, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(unknown_rows)

        with open(config.LOG_PATH, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(known_rows)

    def update(self, seen_keys_and_scores):
        """
        seen_keys_and_scores: {identity_key: confidence_score} for everyone detected this tick
        (identity_key is a person's name, or "unknown"). Starts new sessions, extends ongoing
        ones, and closes/logs sessions for anyone no longer present.
        Returns (newly_started_keys, closed_keys).
        """
        now = time.time()
        newly_started = []
        current_app = process_utils.get_foreground_process_name()

        for key, score in seen_keys_and_scores.items():
            if key not in self._active:
                self._active[key] = {
                    "start": now, "last_seen": now, "best_score": score,
                    "apps": set(), "photo": None,
                }
                newly_started.append(key)
            else:
                session = self._active[key]
                session["last_seen"] = now
                session["best_score"] = max(session["best_score"], score)
            if current_app:
                self._active[key]["apps"].add(current_app)

        closed = []
        for key, session in list(self._active.items()):
            if key not in seen_keys_and_scores and now - session["last_seen"] > config.SESSION_TIMEOUT_SEC:
                self._close_session(key)
                closed.append(key)

        return newly_started, closed

    def attach_photo(self, key, path):
        """Records the snapshot taken for this session's first sighting, if not already set."""
        session = self._active.get(key)
        if session and session["photo"] is None:
            session["photo"] = path

    def _close_session(self, key):
        session = self._active.pop(key)
        start = datetime.fromtimestamp(session["start"])
        end = datetime.fromtimestamp(session["last_seen"])
        path = config.UNKNOWN_LOG_PATH if key == "unknown" else config.LOG_PATH
        with open(path, "a", newline="") as f:
            csv.writer(f).writerow([
                key,
                start.isoformat(timespec="seconds"),
                end.isoformat(timespec="seconds"),
                _format_duration(session["last_seen"] - session["start"]),
                f"{session['best_score']:.3f}",
                "recognized" if key != "unknown" else "unknown",
                ";".join(sorted(session["apps"])),
                session["photo"] or "",
            ])

    def close_all(self):
        """Ends every in-progress session, e.g. when monitoring is stopped or the app quits."""
        for key in list(self._active.keys()):
            self._close_session(key)

    def active_sessions(self):
        """Returns [(name, start_time_str), ...] for people currently in front of the camera."""
        return [
            (key, datetime.fromtimestamp(s["start"]).strftime("%H:%M:%S"))
            for key, s in self._active.items()
        ]

    def read_all_rows(self):
        if not os.path.exists(config.LOG_PATH):
            return []
        with open(config.LOG_PATH, newline="") as f:
            return list(csv.DictReader(f))

    def read_unknown_rows(self):
        if not os.path.exists(config.UNKNOWN_LOG_PATH):
            return []
        with open(config.UNKNOWN_LOG_PATH, newline="") as f:
            return list(csv.DictReader(f))
