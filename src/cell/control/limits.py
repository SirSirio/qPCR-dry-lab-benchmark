"""Our own time limit for a command to a machine, in lab time.

PyLabRobot's drivers have limits too, but in real seconds. While a machine works at 200 times speed they
come far too late, and at speed 1, or with a pause in the middle, they can end a healthy command.
"""

import asyncio

CANCEL_AGAIN = 5    # real seconds. A driver that tidies up needs less, the arm's the longest: about 2


class TooSlow(Exception):
    """A machine did not answer in time. It may still work on the command, so nothing was sent again."""

    def __init__(self, what: str, seconds: float):
        super().__init__(f"{what} took longer than {seconds:g} lab seconds. The command was not sent again.")
        self.what, self.seconds = what, seconds


async def within(clock, seconds: float, what: str, coroutine):
    """The result of a driver call, or TooSlow after this much lab time. Then the call is cancelled.
    If the connection to the machine is lost, the ConnectionError says with `what` which machine it was.

        await within(clock, 300, "opening the centrifuge", driver.go_to_bucket1())

    Two tasks run side by side. The alarm sleeps, so it never stops the clock from jumping. The command
    takes part and stays awake, so the clock cannot jump to the alarm while an answer is on its way.
    Nothing is lost by that: the machine works during its command, and work is never jumped over.

    Lab time is fast only while some machine works. Then a computer that is busy for a tenth of a second
    makes an answer 20 lab seconds late, at 200 times speed. So be generous with `seconds`. But if a
    machine is silent and no other one works, the limit passes in real seconds: 300 are five minutes.
    """
    ended = False                       # the command itself; `answer` is done a little later, after its alarm

    async def command():
        nonlocal ended
        await clock.join()
        try:
            return await coroutine
        except OSError as error:
            if isinstance(error, TimeoutError) and error.errno is None:
                raise                   # from the driver, not from the network
            raise ConnectionError(f"{what.rstrip(',')}: the connection is lost. {error}") from error
        finally:                        # first end the alarm, then leave the clock: an alarm that is
            limit.cancel()              # asleep alone makes the clock jump to it
            ended = True
            await asyncio.wait({limit})

    async def alarm():
        await clock.sleep_until(await clock.now() + seconds)

    answer, limit = asyncio.create_task(command()), asyncio.create_task(alarm())
    try:
        await asyncio.wait({answer, limit}, return_when=asyncio.FIRST_COMPLETED)
        if answer.done() or ended:
            return await answer         # or its exception, as the driver raised it
        limit.result()                  # raises ConnectionError if the clock is gone
        raise TooSlow(what, seconds)
    finally:
        limit.cancel()
        while not answer.done():        # once is not always enough: in Python 3.10 `asyncio.wait_for`, which the
            answer.cancel()             # drivers use, forgets it if an answer arrives in the same moment
            await asyncio.wait({answer}, timeout=CANCEL_AGAIN)
        await asyncio.gather(answer, limit, return_exceptions=True)
        coroutine.close()               # for a command that was cancelled before it began
