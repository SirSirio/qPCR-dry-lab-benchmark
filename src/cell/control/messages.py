"""The last lines between our program and a machine, in the machine's own words.

    messages = MessageLog()
    attach(messages, driver.io)         # before the driver's `setup`
    messages.lines()                    # ["> home", "< ACK! home 1", "< OK! home 1"]
"""

import collections
import contextlib
import io
import re

READS = ("read", "readline", "readuntil", "read_exact", "read_until_eof")


class MessageLog:
    """Keeps the newest lines: "> " was sent by us, "< " came from the machine."""

    mark = ""           # stands before every line; simulated.py says with it that nothing was really sent

    def __init__(self, limit: int = 10):
        self._lines = collections.deque(maxlen=limit)

    def sent(self, text: str) -> None:
        self._lines.append(f"{self.mark}> {text}")

    def received(self, text: str) -> None:
        self._lines.append(f"{self.mark}< {text}")

    def lines(self) -> list[str]:
        """The newest at the end."""
        return list(self._lines)


async def quietly(printing, tell=lambda line: None):
    """The result of `printing`, one of PyLabRobot's print-only methods. What it prints goes to `tell`, line by line.

    Only for a coroutine that does not really wait: meanwhile the prints of other tasks would land here, too.
    """
    text = io.StringIO()
    with contextlib.redirect_stdout(text):
        result = await printing
    for line in text.getvalue().splitlines():
        tell(line.rstrip())
    return result


def attach(messages: MessageLog, driver_io) -> None:
    """Listen to the `io` object of one PyLabRobot driver, a Socket or a Serial. The driver notices nothing.

    PyLabRobot also writes all traffic to Python's logging, on its level "IO". We do not use that: there
    the lines of all machines come mixed, and the level would have to be changed for the whole program.
    Here only this one object gets listening versions of its methods.
    """
    write, heard = driver_io.write, _Lines(messages.received)
    spoken = _Lines(messages.sent)

    async def listened_write(data: bytes, *args, **kwargs):
        result = await write(data, *args, **kwargs)
        spoken.add(data)
        return result

    driver_io.write = listened_write
    for name in READS:
        if hasattr(driver_io, name):
            setattr(driver_io, name, _listened_read(getattr(driver_io, name), heard))


def _listened_read(read, heard: "_Lines"):
    async def listened_read(*args, **kwargs):
        data = await read(*args, **kwargs)
        heard.add(data)
        return data
    return listened_read


class _Lines:
    """Puts bytes together to lines: some drivers read letter by letter."""

    def __init__(self, tell):
        self._tell, self._rest = tell, b""

    def add(self, data: bytes) -> None:
        *whole, self._rest = re.split(rb"[\r\n]", self._rest + data)
        for line in whole:
            if line.strip():
                self._tell(line.decode("utf-8", errors="replace").strip())
