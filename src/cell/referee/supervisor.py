"""Starts all processes of the digital model, and ends them all, whatever happens.

    with Supervisor(run_dir) as lab:
        port = lab.start("clock", "src.cell.clock.server", "20")
        code = lab.run_child("workflow", "src.cell.workflow.run", secret={"clock_port": port})

No process may outlive the program that owns the supervisor. Windows has "job objects" for this: when the
last handle to a job closes, also because its owner was killed, all processes in it end. The owner puts
ITSELF into such a job before it starts anything. Every child is then born inside the job, also the second
Python that the launcher of a virtual environment starts, so there is no moment in which one could escape.
A second job holds only the children: `stop` closes it, and the owner lives on.

This does no harm to the owner, not even to pytest: it ends as always, with its own exit code. But all
that it starts from then on, also without the supervisor, ends together with it.
"""

import ctypes
import functools
import json
import os
import pathlib
import signal
import subprocess
import sys
import threading
import time
from ctypes import wintypes

ROOT = pathlib.Path(__file__).resolve().parents[3]
START_LIMIT = 20    # real seconds a process may take until its ready line
POLITE_LIMIT = 3    # real seconds the workflow gets to end by itself after Ctrl-C
STOP_LIMIT = 5      # real seconds; a killed process is normally gone in a few milliseconds
INTERRUPTED = 130   # the usual exit code for "ended by Ctrl-C"
ENDED_BY_WINDOWS = 0xC000013A       # the exit code of a process that did not handle SIGBREAK
GLANCE = 0.05       # we wait in short pieces: Python on Windows does not notice Ctrl-C during a long wait


class Supervisor:
    """Owns the processes of one run. Their logs are in run_dir/private/NAME.log."""

    def __init__(self, run_dir: pathlib.Path):
        self._logs = pathlib.Path(run_dir) / "private"
        self._logs.mkdir(parents=True, exist_ok=True)
        self._processes: dict[str, subprocess.Popen] = {}
        self._readers: list[_Reader] = []
        self.ended_silently = False     # after a Ctrl-C: `run_child` had to end the process, so it could not say anything
        _die_together()
        self._job = _new_job()

    def __enter__(self) -> "Supervisor":
        return self

    def __exit__(self, *error) -> None:
        self.stop()

    def start(self, name: str, module: str, *args: str, secret: dict | None = None) -> int:
        """Start `python -m MODULE ARGS`, wait for its ready line and return its port.

        The secret goes through standard input: other programs can read command lines.
        """
        return self.start_many({name: (module, args, secret)})[name]

    def start_many(self, wanted: dict[str, tuple[str, tuple, dict | None]]) -> dict[str, int]:
        """Start several processes side by side: {name: (module, args, secret)} -> {name: port}.

        If one does not get ready, this raises RuntimeError. The others run on until `stop`.
        """
        readers = {name: self._start_logged(name, *what) for name, what in wanted.items()}
        end = time.monotonic() + START_LIMIT
        return {name: self._port(name, reader, end) for name, reader in readers.items()}

    def run_child(self, name: str, module: str, *args: str, secret: dict | None = None) -> int:
        """Run a process whose output goes to the user's terminal; return its exit code.

        Ctrl-C ends it and gives 130, so that the caller can go on and stop the rest. The process itself
        does not get the Ctrl-C (Python would print a traceback) but a SIGBREAK, which ends Python silently.
        One that wants to tidy up can handle SIGBREAK; after POLITE_LIMIT seconds it is killed.
        `ended_silently` tells afterwards whether it did not.
        """
        try:
            for stream in (sys.stdout, sys.stderr):
                stream.flush()      # what we printed before must also stand before
            process = self._spawn(name, module, args, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
            threading.Thread(target=_send_secret, args=(process, secret), daemon=True).start()
            # Not process.wait(seconds): in Python 3.10 a Ctrl-C at its end can make it wait for ever.
            while process.poll() is None:
                time.sleep(GLANCE)
            return process.returncode
        except KeyboardInterrupt:
            self.ended_silently = name not in self._processes or not _end_politely(self._processes[name])
            return INTERRUPTED

    def alive(self) -> dict[str, bool]:
        """For each name whether its process still runs."""
        return {name: process.poll() is None for name, process in self._processes.items()}

    def stop(self) -> None:
        """End every process and close its pipes and its log. A second call does nothing."""
        job, self._job = self._job, None
        if job is not None:
            _kernel32.CloseHandle(job)      # ends all that is in it, also what our children started
        for process in self._processes.values():
            process.kill()                  # in case a Ctrl-C came before the process was in the job
        for process in self._processes.values():
            process.wait(STOP_LIMIT)
        for reader in self._readers:
            reader.join(STOP_LIMIT)

    def _start_logged(self, name: str, module: str, args: tuple, secret: dict | None) -> "_Reader":
        log = _open_log(self._logs / f"{name}.log")
        try:
            # A hidden console of its own keeps the Ctrl-C of the user's terminal away from the process.
            # UTF-8, because the usual Windows encoding cannot write every character into a file.
            process = self._spawn(name, module, args, stdout=subprocess.PIPE, stderr=log,
                                  creationflags=subprocess.CREATE_NO_WINDOW,
                                  env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        except BaseException:
            log.close()
            raise
        reader = _Reader(process, secret, log)
        self._readers.append(reader)
        reader.start()
        return reader

    def _spawn(self, name: str, module: str, args: tuple, **how) -> subprocess.Popen:
        if self._job is None:
            raise RuntimeError("this supervisor has been stopped; make a new one")
        if self.alive().get(name):
            raise ValueError(f"{name} is running already")
        # -u: print at once, so that the last words before a kill are in the log.
        process = subprocess.Popen([sys.executable, "-u", "-m", module, *map(str, args)], cwd=ROOT,
                                   stdin=subprocess.PIPE, **how)
        self._processes[name] = process
        added = _kernel32.AssignProcessToJobObject(self._job, int(process._handle))
        if not added and process.poll() is None:
            raise ctypes.WinError(ctypes.get_last_error())
        return process

    def _port(self, name: str, reader: "_Reader", end: float) -> int:
        while not reader.settled.wait(GLANCE) and time.monotonic() < end:
            pass
        if reader.port is not None:
            return reader.port
        trouble = "ended before it was ready" if reader.settled.is_set() else f"was not ready after {START_LIMIT} s"
        reader.process.kill()
        reader.process.wait(STOP_LIMIT)
        reader.join(STOP_LIMIT)
        raise RuntimeError(f"{name} {trouble}; see {reader.log.name}")


class _Reader(threading.Thread):
    """Hands one process its secret, finds its ready line, and copies all it prints into its log.

    It is a thread because a pipe holds only a few kilobytes: with nobody at the other end, a process
    that prints a lot, or that does not fetch a long secret, would stand still, or we would.
    """

    def __init__(self, process: subprocess.Popen, secret: dict | None, log):
        super().__init__(daemon=True)
        self.process, self.secret, self.log = process, secret, log
        self.port: int | None = None
        self.settled = threading.Event()    # the port is known, or there will never be one

    def run(self) -> None:
        try:
            with self.process.stdout as output, self.log as log:
                _send_secret(self.process, self.secret)
                for line in output:
                    log.write(line)
                    if self.port is None:
                        self.port = _port_in(line)
                        if self.port is not None:
                            self.settled.set()
        finally:
            self.settled.set()


def _open_log(path: pathlib.Path):
    """Open a log at its end, for two writers: the process (its errors) and our reader (its output).

    They share this one open file, so Windows moves one common position for both. With mode "ab" Python
    would look for the end before each write, and now and then overwrite what the process just wrote.
    """
    path.touch()
    log = open(path, "r+b", buffering=0)
    log.seek(0, os.SEEK_END)
    return log


def _port_in(line: bytes) -> int | None:
    """The port, if this is a ready line; other lines may come before it."""
    try:
        message = json.loads(line)
        return message["port"] if "ready" in message else None
    except (ValueError, TypeError, KeyError):
        return None


def _send_secret(process: subprocess.Popen, secret: dict | None) -> None:
    try:
        with process.stdin as pipe:
            pipe.write(json.dumps(secret or {}).encode() + b"\n")
    except OSError:
        pass        # it ended before it read the line; whoever waits for it will see that


def _end_politely(process: subprocess.Popen) -> bool:
    """True if it ended by itself, after its own last words."""
    by_itself = False
    try:
        process.send_signal(signal.CTRL_BREAK_EVENT)
        end = time.monotonic() + POLITE_LIMIT
        while process.poll() is None and time.monotonic() < end:
            time.sleep(GLANCE)
        by_itself = process.poll() not in (None, ENDED_BY_WINDOWS)
    except (OSError, KeyboardInterrupt):
        pass        # there is no console to send it through, or the user pressed Ctrl-C again
    process.kill()
    process.wait(STOP_LIMIT)
    return by_itself


# --- Windows job objects ---

class _BasicLimits(ctypes.Structure):
    """JOBOBJECT_BASIC_LIMIT_INFORMATION"""
    _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD)]


class _Limits(ctypes.Structure):
    """JOBOBJECT_EXTENDED_LIMIT_INFORMATION"""
    _fields_ = [("Basic", _BasicLimits), ("IoCounters", ctypes.c_uint64 * 6), ("MemoryLimits", ctypes.c_size_t * 4)]


_EXTENDED_LIMITS = 9            # JobObjectExtendedLimitInformation
_KILL_ON_JOB_CLOSE = 0x2000     # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.CreateJobObjectW.restype = wintypes.HANDLE
_kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
_kernel32.GetCurrentProcess.restype = wintypes.HANDLE
_kernel32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
_kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]


def _new_job() -> int:
    """A job that ends its processes when its handle closes. Children do not inherit the handle."""
    job = _kernel32.CreateJobObjectW(None, None)
    limits = _Limits()
    limits.Basic.LimitFlags = _KILL_ON_JOB_CLOSE
    if not job or not _kernel32.SetInformationJobObject(job, _EXTENDED_LIMITS, ctypes.byref(limits),
                                                        ctypes.sizeof(limits)):
        raise ctypes.WinError(ctypes.get_last_error())
    return job


@functools.lru_cache(maxsize=None)      # once per program; the handle stays open until the program ends
def _die_together() -> int:
    """Put this program into a job, and with it every process that it will ever start."""
    job = _new_job()
    if not _kernel32.AssignProcessToJobObject(job, _kernel32.GetCurrentProcess()):
        raise ctypes.WinError(ctypes.get_last_error())
    return job
