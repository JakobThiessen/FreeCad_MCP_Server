"""Start and stop a FreeCAD test instance, including everything a launcher script started.

A Linux AppImage is started through ``AppRun``. In FreeCAD 1.1.4 that script does not ``exec`` FreeCAD, so ending only the
started process leaves FreeCAD running and listening on the test port. On POSIX every instance therefore gets its own
process group, and stopping ends that group. Windows starts ``freecad.exe`` directly and needs no group.

On Windows every FreeCAD test instance runs on its own, never shown desktop, so that no window, pop-up notification or
dialog appears on the screen of the person using the PC and no focus is taken. ``FREECAD_TEST_VISIBLE=1`` turns that off.
"""
import os
import signal
import subprocess
import time


def start(command, **kwargs):
    if (os.name == "nt" and "freecad" in os.path.basename(str(command[0])).lower()
            and not os.environ.get("FREECAD_TEST_VISIBLE")):
        return _HiddenProcess([str(part) for part in command], **kwargs)
    return subprocess.Popen(command, start_new_session=os.name != "nt", **kwargs)


_desktop = None


def _hidden_desktop():
    """Create (once per launcher process) the desktop the instances live on; the handle keeps it alive."""
    global _desktop
    import ctypes

    name = f"FreeCADTests{os.getpid()}"
    if _desktop is None:
        create = ctypes.WinDLL("user32", use_last_error=True).CreateDesktopW
        create.restype = ctypes.c_void_p
        _desktop = create(name, None, None, 0, 0x10000000, None)  # GENERIC_ALL
        if not _desktop:
            raise ctypes.WinError(ctypes.get_last_error())
    return "winsta0\\" + name


class _HiddenProcess:
    """The part of ``subprocess.Popen`` the launchers use; Popen itself cannot choose a desktop."""

    def __init__(self, command, env=None, cwd=None, stdout=None, stderr=None):
        import ctypes
        import msvcrt
        from ctypes import wintypes

        class StartupInfo(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("lpReserved", wintypes.LPWSTR), ("lpDesktop", wintypes.LPWSTR),
                        ("lpTitle", wintypes.LPWSTR)] + [(n, wintypes.DWORD) for n in
                        ("dwX", "dwY", "dwXSize", "dwYSize", "dwXCountChars", "dwYCountChars", "dwFillAttribute", "dwFlags")] + [
                        ("wShowWindow", wintypes.WORD), ("cbReserved2", wintypes.WORD), ("lpReserved2", ctypes.c_void_p),
                        ("hStdInput", wintypes.HANDLE), ("hStdOutput", wintypes.HANDLE), ("hStdError", wintypes.HANDLE)]

        class ProcessInfo(ctypes.Structure):
            _fields_ = [("hProcess", wintypes.HANDLE), ("hThread", wintypes.HANDLE),
                        ("dwProcessId", wintypes.DWORD), ("dwThreadId", wintypes.DWORD)]

        self._kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        info = StartupInfo(cb=ctypes.sizeof(StartupInfo), lpDesktop=_hidden_desktop())
        null = None
        handles = []
        if stdout is not None:
            null = open(os.devnull, "rb")
            error = stdout if stderr in (None, subprocess.STDOUT) else stderr
            handles = [msvcrt.get_osfhandle(stream.fileno()) for stream in (null, stdout, error)]
            for handle in handles:
                os.set_handle_inheritable(handle, True)
            info.dwFlags = 0x100  # STARTF_USESTDHANDLES
            info.hStdInput, info.hStdOutput, info.hStdError = handles
        block = "".join(f"{k}={v}\0" for k, v in sorted((env or os.environ).items(), key=lambda kv: kv[0].upper())) + "\0"
        process = ProcessInfo()
        try:
            created = self._kernel.CreateProcessW(
                None, ctypes.create_unicode_buffer(subprocess.list2cmdline(command)), None, None, bool(handles),
                0x400,  # CREATE_UNICODE_ENVIRONMENT
                ctypes.create_unicode_buffer(block, len(block)), str(cwd) if cwd else None,
                ctypes.byref(info), ctypes.byref(process))
            if not created:
                raise ctypes.WinError(ctypes.get_last_error())
        finally:
            for handle in handles:
                os.set_handle_inheritable(handle, False)
            if null is not None:
                null.close()
        self._kernel.CloseHandle(wintypes.HANDLE(process.hThread))
        self._handle = wintypes.HANDLE(process.hProcess)
        self.pid = process.dwProcessId
        self.returncode = None

    def poll(self):
        if self.returncode is None and self._kernel.WaitForSingleObject(self._handle, 0) == 0:
            import ctypes

            code = ctypes.c_ulong()
            self._kernel.GetExitCodeProcess(self._handle, ctypes.byref(code))
            self.returncode = code.value
        return self.returncode

    def wait(self, timeout=None):
        milliseconds = 0xFFFFFFFF if timeout is None else int(timeout * 1000)
        if self.returncode is None and self._kernel.WaitForSingleObject(self._handle, milliseconds) != 0:
            raise subprocess.TimeoutExpired("FreeCAD", timeout)
        return self.poll()

    def terminate(self):
        if self.poll() is None:
            self._kernel.TerminateProcess(self._handle, 1)

    kill = terminate


def _group_alive(process):
    process.poll()  # reap the started process, or its zombie keeps the group alive
    try:
        os.killpg(process.pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:  # macOS reports this when only an unreaped process is left in the group
        return process.poll() is None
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
        except (ProcessLookupError, PermissionError):
            return
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline and _group_alive(process):
            time.sleep(0.1)
