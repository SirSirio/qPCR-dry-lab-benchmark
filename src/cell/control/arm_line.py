"""The arm's network line: patient while the lab is paused, and with a readable record of the last lines."""

import asyncio

from pylabrobot.io.socket import Socket

from .messages import MessageLog

A_WEEK = 7 * 24 * 3600
GIVE_UP = 1         # real seconds for an answer, once we have given up on the arm
POLLS = ("state", "wherej")     # the driver asks these many times in every move


class PatientSocket(Socket):
    """PyLabRobot's socket, but an answer may take as long as it likes.

    The driver waits 30 REAL seconds for an answer, and then a late answer would be taken for the answer to
    the next question. A pause of the lab must not do that. Our own limits (limits.py) count lab time.

    Who gives up on the arm makes `patience` short: the driver still says goodbye then (detach, power off), and
    must not wait a week for each answer.
    """

    patience: float = A_WEEK

    async def readline(self, timeout: float | None = None) -> bytes:
        # Not the timeout of the plain socket: it uses `asyncio.wait_for`, and in Python 3.10 that forgets a
        # cancellation if the answer comes at the same moment. Then the driver would go on waiting for the arm.
        reading = asyncio.create_task(super().readline(A_WEEK))
        try:
            await asyncio.wait({reading}, timeout=self.patience if timeout is None else timeout)
            if reading.done():
                return reading.result()
        finally:
            reading.cancel()
            await asyncio.gather(reading, return_exceptions=True)
        raise TimeoutError("the arm did not answer in time")


class ArmMessages(MessageLog):
    """Leaves out the polls that were answered well. Otherwise the last ten lines would never show anything else."""

    _poll: str | None = None        # a poll without an answer yet

    def sent(self, text: str) -> None:
        self._show_poll()
        if text in POLLS:
            self._poll = text
        else:
            super().sent(text)

    def received(self, text: str) -> None:
        if self._poll and text.startswith("0 "):
            self._poll = None
            return
        self._show_poll()
        super().received(text)

    def lines(self) -> list[str]:
        return super().lines() + ([f"> {self._poll}"] if self._poll else [])

    def _show_poll(self) -> None:
        if self._poll:
            super().sent(self._poll)
            self._poll = None
