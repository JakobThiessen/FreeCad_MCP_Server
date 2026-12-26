"""Start and stop a FreeCAD test instance, including everything a launcher script started.

A Linux AppImage is started through ``AppRun``. In FreeCAD 1.1.4 that script does not ``exec`` FreeCAD, so ending only the
started process leaves FreeCAD running and listening on the test port. On POSIX every instance therefore gets its own
process group, and stopping ends that group. Windows starts ``freecad.exe`` directly and needs no group.
"""
import os
import signal
import subprocess
import time


def start(command, **kwargs):
    return subprocess.Popen(command, start_new_session=os.name != "nt", **kwargs)


def _group_alive(process):
    process.poll()  # reap the started process, or its zombie keeps the group alive
    try:
        os.killpg(process.pid, 0)
    except ProcessLookupError:
        return False
    return True


def stop(process, timeout=30):
    """Ask the instance to end and force it after ``timeout`` seconds. Only for processes from ``start``."""
    if os.name == "nt":
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout)
            except subprocess.TimeoutExpired:
                process.kill()
        return
    for signum in (signal.SIGTERM, signal.SIGKILL):
        if not _group_alive(process):
            return
        try:
            os.killpg(process.pid, signum)  # only the group created by start()
        except ProcessLookupError:
            return
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline and _group_alive(process):
            time.sleep(0.1)
