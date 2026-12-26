"""Our own time limit for a command to a machine, in lab time.

PyLabRobot's drivers have limits too, but in real seconds. At 200 times speed they come far too late,
and at speed 1, or with a pause in the middle, they can end a healthy command.
"""

import asyncio


class TooSlow(Exception):
    """A machine did not answer in time. It may still work on the command, so nothing was sent again."""

    def __init__(self, what: str, seconds: float):
        super().__init__(f"{what} took longer than {seconds:g} lab seconds. The command was not sent again.")
        self.what, self.seconds = what, seconds


async def within(clock, seconds: float, what: str, coroutine):
    """The result of a driver call, or TooSlow after this much lab time. Then the call is cancelled.

        await within(clock, 300, "opening the centrifuge", driver.go_to_bucket1())

    Two tasks run side by side. The alarm sleeps, so it never stops the clock from jumping. The command
    takes part and stays awake, so the clock cannot jump to the alarm while an answer is on its way.
    Nothing is lost by that: the machine works during its command, and work is never jumped over.

    Be generous with `seconds`. At 200 times speed, a computer that is busy for a tenth of a second
    makes every answer 20 lab seconds late.
    """
    async def command():
        await clock.join()
        try:
            return await coroutine
        finally:                        # first end the alarm, then leave the clock: an alarm that is
            limit.cancel()              # asleep alone makes the clock jump to it
            await asyncio.wait({limit})

    async def alarm():
        await clock.sleep_until(await clock.now() + seconds)

    answer, limit = asyncio.create_task(command()), asyncio.create_task(alarm())
    try:
        await asyncio.wait({answer, limit}, return_when=asyncio.FIRST_COMPLETED)
        if answer.done() or limit.cancelled():
            return await answer         # or its exception, as the driver raised it
        limit.result()                  # raises ConnectionError if the clock is gone
        raise TooSlow(what, seconds)
    finally:
        answer.cancel()
        limit.cancel()
        await asyncio.gather(answer, limit, return_exceptions=True)
        coroutine.close()               # for a command that was cancelled before it began
