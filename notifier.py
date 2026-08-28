def _notify(title, message):
    """Best-effort Windows toast notification; failures are swallowed so they never crash the app."""
    try:
        from plyer import notification
        notification.notify(title=title, message=message, timeout=5)
    except Exception:
        pass


def notify_unknown(time_str):
    _notify("Camera Security", f"Unknown person detected at {time_str}")


def notify_blocked_app(person_name, process_name):
    _notify("Camera Security", f'Closed "{process_name}" — blocked for {person_name}')
