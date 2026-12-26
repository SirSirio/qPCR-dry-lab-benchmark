"""An alarm that rings on time, also on Windows.

asyncio on Windows wakes up only every 15.6 ms. At speed 200 that is 3 lab seconds. Windows also has
timers that are exact to about 1 ms, but asyncio does not use them. So a small thread waits for such a
timer and then calls the event loop.
"""

import asyncio
import sys
import threading

LONGEST = 3600              # real seconds; for more than that the clock simply sets the alarm again

if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    HIGH_RESOLUTION = 0x2           # CREATE_WAITABLE_TIMER_HIGH_RESOLUTION, Windows 10 (1803) and later
    ALL_ACCESS = 0x1F0003           # TIMER_ALL_ACCESS
    FOREVER = 0xFFFFFFFF            # INFINITE

    _windows = ctypes.WinDLL("kernel32", use_last_error=True)
    _windows.CreateWaitableTimerExW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
    _windows.CreateWaitableTimerExW.restype = wintypes.HANDLE
    _windows.SetWaitableTimer.argtypes = [wintypes.HANDLE, ctypes.POINTER(ctypes.c_longlong), wintypes.LONG,
                                          ctypes.c_void_p, ctypes.c_void_p, wintypes.BOOL]
    _windows.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    _windows.WaitForSingleObject.restype = wintypes.DWORD

    class Alarm:
        """Calls `ring` in the event loop. Setting it again replaces the earlier time."""

        def __init__(self, ring):
            self._ring, self._loop = ring, asyncio.get_running_loop()
            self._timer = _windows.CreateWaitableTimerExW(None, None, HIGH_RESOLUTION, ALL_ACCESS)
            if not self._timer:
                raise ctypes.WinError(ctypes.get_last_error())
            threading.Thread(target=self._wait, daemon=True).start()

        def set(self, seconds: float) -> None:
            # Windows counts in steps of 100 ns; a negative number means "from now on"
            due = ctypes.c_longlong(-int(min(seconds, LONGEST) * 1e7) - 1)
            if not _windows.SetWaitableTimer(self._timer, ctypes.byref(due), 0, None, None, False):
                raise ctypes.WinError(ctypes.get_last_error())

        def _wait(self) -> None:
            while _windows.WaitForSingleObject(self._timer, FOREVER) == 0:
                try:
                    self._loop.call_soon_threadsafe(self._ring)
                except RuntimeError:
                    return                  # the loop is closed: the process ends

else:
    class Alarm:
        """Other systems wake up on time by themselves."""

        def __init__(self, ring):
            self._ring, self._loop, self._handle = ring, asyncio.get_running_loop(), None

        def set(self, seconds: float) -> None:
            if self._handle:
                self._handle.cancel()
            self._handle = self._loop.call_later(min(seconds, LONGEST), self._ring)
