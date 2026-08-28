"""
Companion process to main.py: the two watch each other. main.py periodically checks
that a watchdog.py process is running (relaunching it if not) and this script
periodically checks that a main.py process is running (relaunching it if not). Killing
either one via Task Manager just gets it relaunched by the other within
config.WATCHDOG_CHECK_INTERVAL_SEC seconds. Runs hidden (pythonw.exe), no console.
"""
import time

import config
import process_utils

_MAIN_TASK_NAME = "Camera Security"


def _ensure_main_running():
    # Relaunched via its registered "highest privileges" Task Scheduler task, not a
    # plain subprocess — a plain relaunch would run non-elevated and BlockInput/the
    # forced shutdown would silently fail (see process_utils.block_input's docstring).
    if not process_utils.is_script_running("main.py"):
        process_utils.run_scheduled_task(_MAIN_TASK_NAME)


def main():
    while True:
        _ensure_main_running()
        time.sleep(config.WATCHDOG_CHECK_INTERVAL_SEC)


if __name__ == "__main__":
    main()
