"""Start, check and stop the mock processes. A Windows job object kills them if we die."""
import ctypes, json, os, subprocess, sys
from ctypes import wintypes as w

_job = None
def die_together():
    """Put THIS process in a kill-on-close job. Children are born inside it, so none can escape."""
    global _job
    class Basic(ctypes.Structure):
        _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("LimitFlags", w.DWORD), ("c", ctypes.c_size_t),
                    ("d", ctypes.c_size_t), ("e", w.DWORD), ("f", ctypes.c_size_t), ("g", w.DWORD), ("h", w.DWORD)]
    class Extended(ctypes.Structure):
        _fields_ = [("Basic", Basic), ("Io", ctypes.c_uint64 * 6), ("m", ctypes.c_size_t * 4)]
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateJobObjectW.restype = k.GetCurrentProcess.restype = w.HANDLE
    k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
    k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    _job = k.CreateJobObjectW(None, None)
    info = Extended(); info.Basic.LimitFlags = 0x2000            # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not k.SetInformationJobObject(_job, 9, ctypes.byref(info), ctypes.sizeof(info)): raise ctypes.WinError(ctypes.get_last_error())
    if not k.AssignProcessToJobObject(_job, k.GetCurrentProcess()): raise ctypes.WinError(ctypes.get_last_error())

def start(script, *args, log):
    here = os.path.dirname(os.path.abspath(__file__))
    p = subprocess.Popen([sys.executable, "-u", os.path.join(here, script), *map(str, args)], stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=open(log, "a"), text=True)
    ready = json.loads(p.stdout.readline() or "null")            # one ready line, or nothing if it crashed
    if not ready: raise RuntimeError(f"{script} did not start; see {log}")
    return p, ready["port"]

def stop(*processes):
    for p in processes: p.terminate()
    return [p.wait(5) for p in processes]
