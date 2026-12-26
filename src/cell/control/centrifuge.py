"""The centrifuge as our program uses it: PyLabRobot's MicroSpin, our own time limits, and what we know about it."""

from pylabrobot.legacy.centrifuge import MicroSpin

from .limits import within
from .messages import MessageLog, attach

# Lab seconds until we stop waiting. A healthy machine needs far less (home 15 s, open 4 s: estimates). They
# are generous, because at 200 times speed a short hiccup of the computer is already a lab minute.
# "spin" comes on top of the hold time, for speed-up and brake: 3000 g at 50 % needs about 440 s.
# "standstill": at the start the rotor may still turn, from a spin of an earlier program.
LIMITS = {"question": 300, "home": 300, "open": 300, "spin": 900, "standstill": 1200}

# The driver has limits of its own, in REAL seconds: 30 s for a question, 60 s for `open`, 120 s for `home`,
# hold time + 180 s for `spin`. At speed 1, or with a pause, they would end a healthy command. The driver never
# goes below the `timeout` it is given, so a week switches them off.
A_WEEK = 7 * 24 * 3600

# "Door Position" in the machine's `status`. Both numbers are from PyLabRobot's mock: closed is in a settings list of a
# real machine, open is not confirmed. How far a real door may be off is not known, so the 200 are our estimate.
# Anything else is "not known".
DOOR_CLOSED, DOOR_OPEN, DOOR_PLAY = -258, 19242, 200


class CentrifugeControl:
    """`address` is "HOST:PORT", from machines.json. `limits` replaces some of LIMITS.

    One command at a time. After TooSlow the machine may still work on the old command; to go on, make a new
    object: on the old connection, PyLabRobot first waits for the answer that never came.
    """

    def __init__(self, address: str, clock, limits: dict[str, float] | None = None):
        if unknown := set(limits or {}) - set(LIMITS):
            raise ValueError(f"unknown limits: {', '.join(sorted(unknown))}. There are: {', '.join(LIMITS)}")
        self._clock, self._limits = clock, {**LIMITS, **(limits or {})}
        self._state, self._door = "not connected", "not known"
        self._messages = MessageLog()
        self.driver = self._build(address)

    def _build(self, address: str):
        """PyLabRobot's object for the machine."""
        host, port = address.rsplit(":", 1)
        driver = MicroSpin("centrifuge", host=host, port=int(port), timeout=A_WEEK)
        attach(self._messages, driver.backend.io)
        return driver

    async def start(self) -> None:
        """Connect, wait until the rotor stands still, and home if needed. Homing shuts the door."""
        backend = self.driver.backend
        self._door = "not known"
        await self._do("question", "connecting", self.driver.setup())
        # `status` is answered only when nothing moves any more. The next question is answered at once, and says "not homed"
        # while the machine is still homing. So it comes second.
        report = await self._do("standstill", "waiting until the rotor stands still", backend.request_status())
        self._door = _door_in(report)
        if not await self._do("question", "asking whether it is homed", backend.is_homed()):
            await self._do("home", "homing", backend.home())
        self._state = "ready"

    async def present(self, bucket: int) -> None:
        """Turn bucket 1 or 2 to the door and open it. The arm must be out of the opening."""
        if bucket not in (1, 2):
            raise ValueError(f"the centrifuge has bucket 1 and 2, not {bucket}")
        go = self.driver.go_to_bucket1 if bucket == 1 else self.driver.go_to_bucket2
        await self._do("open", f"turning bucket {bucket} to the door", go())
        self._state, self._door = f"bucket {bucket} at the door", "open"

    async def spin(self, g: float, duration: float) -> None:
        """`duration` is the time at full speed, in seconds. Returns when the rotor stands still, with the door shut."""
        spinning = self.driver.spin(g=g, duration=duration, acceleration=0.5, deceleration=0.5)
        await self._do("spin", f"spinning at {g:g} g for {duration:g} s", spinning, more=duration)
        self._state = "ready"

    async def stop(self) -> None:
        """End the connection. The machine itself is not told anything."""
        if self.driver.setup_finished:
            await self.driver.stop()
        self._state, self._door = "not connected", "not known"

    def state(self) -> dict:
        """What the program knows. It is our own record: nothing is asked. `door` is "open", "closed" or "not known"."""
        return {"state": self._state, "door": self._door, "last_messages": self._messages.lines()}

    async def _do(self, limit: str, doing: str, call, more: float = 0):
        before = self._state, self._door
        self._state = doing
        if limit not in ("question", "standstill"):
            self._door = "closed"           # every motion begins with a shut door
        try:
            return await within(self._clock, self._limits[limit] + more, f"the centrifuge, {doing},", call)
        except ValueError:                  # the driver refused our numbers and sent nothing
            self._state, self._door = before
            raise
        except BaseException as error:
            self._state, self._door = f"failed: {doing}: {str(error) or type(error).__name__}", "not known"
            raise


def _door_in(report: dict[str, str]) -> str:
    """The door in the machine's status report, {"Door Position": "-258", ...}."""
    try:
        position = int(report["Door Position"])
    except (KeyError, ValueError):
        return "not known"
    for name, there in (("closed", DOOR_CLOSED), ("open", DOOR_OPEN)):
        if abs(position - there) <= DOOR_PLAY:
            return name
    return "not known"
