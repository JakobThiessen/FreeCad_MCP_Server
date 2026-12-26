"""The test harness must not leave FreeCAD running behind a launcher script (POSIX)."""
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import freecad_process  # noqa: E402 - sys.path must be set before this import


def running(pid):
    try:
        state = Path(f"/proc/{pid}/stat").read_text(encoding="ascii").rsplit(")", 1)[1].split()[0]
    except FileNotFoundError:
        return False
    return state != "Z"


@unittest.skipUnless(sys.platform.startswith("linux"), "launcher scripts without exec are a Linux AppImage matter")
class LauncherScriptTests(unittest.TestCase):
    def stop_launcher(self, child):
        with tempfile.TemporaryDirectory() as directory:
            pid_file = Path(directory) / "pid"
            # Like AppRun of FreeCAD 1.1.4: the program runs as a child of the script, not in its place.
            process = freecad_process.start(["sh", "-c", f'{child} & echo $! > "{pid_file}"; wait'])
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline and not (pid_file.exists() and pid_file.read_text().strip()):
                time.sleep(0.05)
            pid = int(pid_file.read_text())
            self.assertTrue(running(pid))
            freecad_process.stop(process, timeout=2)
            self.assertFalse(running(pid))
            self.assertIsNotNone(process.poll())

    def test_stop_ends_the_program_behind_the_script(self):
        self.stop_launcher("sleep 60")

    def test_stop_forces_a_program_that_ignores_the_request(self):
        self.stop_launcher("(trap '' TERM; exec sleep 60)")


if __name__ == "__main__":
    unittest.main()
