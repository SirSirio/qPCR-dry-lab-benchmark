"""The MicroSpin centrifuge as a mock server:  python -m src.cell.mocks.microspin

PyLabRobot ships a mock that knows all commands of the machine, but not how long they take. This one
inherits its commands and replies, and adds lab time, a rotor that speeds up and runs down, and a door
that the hidden world knows about.

Where the texts of the replies come from. The labels are used in the comments below, too:

    recorded    said by PyLabRobot's author to be captured from a real machine: the ACK!, OK!, ERROR! and
                ABORTED! lines, the error line with number, time, code and text, code -12 with "not
                recognized" and with "Abnormal number of parameters", the answer to abort, and the lines
                of version, list, info and help. The serial number and the version name are replaced
    inferred    from PyLabRobot's driver and documentation: "homed", "not homed", "device is not homed"
    invented    how the machine refuses in all other cases. We do not know its words or its code, so
                these lines have SIM-UNVERIFIED in the place of the code

Inherited from PyLabRobot's mock and not like the real machine (microspin.md, section 9). Our program does not use them:

    whoami       gives the number of the command, not of the client
    disconnect   says OK! and stays connected
    commandstat  knows no command, so it always ends in an error
    errors 0     gives all errors, not none
"""

import asyncio
import dataclasses
import time
import traceback

from pylabrobot.legacy.centrifuge.highres import mock_server as plr

from ..net import announce
from ..times import rpm_for, timing
from . import common

STATION = "centrifuge"
UNKNOWN = "SIM-UNVERIFIED"
MOTIONS = {"home": 0, "open": 1, "spin": 4}     # and how many parameters each one needs

DOOR_SHUT, DOOR_OPEN = -258, 19242              # recorded; invented: PyLabRobot's mock has it
DOOR_BETWEEN = 9492                             # invented: where an abort leaves a door that was closing
# inferred: 1958 is in an example of PyLabRobot's documentation, and 8192 counts are taken as one turn.
# Which bucket stands there is not known.
BUCKETS = {1: 1958, 2: 1958 + 4096}


class Rotor:
    """The speed at any lab time. It changes in straight lines, which is simpler than the real brake."""

    def __init__(self):
        self._since, self._from, self._to, self._rate = 0.0, 0.0, 0.0, 1.0

    def rpm(self, t: float) -> float:
        change = self._rate * (t - self._since)
        if self._from < self._to:
            return min(self._to, self._from + change)
        return max(self._to, self._from - change)

    def change_to(self, rpm: float, rate: float, t: float) -> float:
        """From lab time t on, go to this speed with `rate` rpm per second. Returns the seconds it takes."""
        self._from = self.rpm(t)
        self._since, self._to, self._rate = t, rpm, rate
        return abs(self._to - self._from) / rate


@dataclasses.dataclass
class State(plr.MockState):
    door_position: int = DOOR_SHUT
    lab_time: float = 0.0       # of the newest error

    def push_error(self, code, message: str) -> None:
        """Like the original, but with the lab clock's time."""
        clock = time.strftime("%H:%M:%S", time.gmtime(self.lab_time))
        self.errors.append(f"Error {len(self.errors) + 1}: ({clock}) {code}: {message}")


class MicroSpinMock(plr.MicroSpinMockServer):
    def __init__(self, clock, world):
        super().__init__(state=State())
        self._clock, self._world = clock, world
        self._times = timing("microspin")
        self._rotor = Rotor()
        self._running_down: asyncio.Task | None = None      # kept here, asyncio itself does not hold on to tasks

    # ---- every command

    async def _serve_command(self, cmd_line, writer) -> None:
        """A motion takes part at the clock before "ACK!" goes out, until after its last line. So the clock
        cannot jump over it, not even between its steps. Questions do not take part: they take no time."""
        if _name(cmd_line) not in MOTIONS:
            return await super()._serve_command(cmd_line, writer)
        await self._clock.join()
        try:
            await super()._serve_command(cmd_line, writer)
        finally:
            await self._clock.leave()

    async def _dispatch(self, canonical, args, cmd_id):
        common.log(await self._clock.now(), "command", text=" ".join([canonical, *args]), number=cmd_id)
        try:
            return await super()._dispatch(canonical, args, cmd_id)
        except plr._MockError as error:
            self.state.lab_time = await self._clock.now()
            common.log(self.state.lab_time, "refused", number=cmd_id, reason=error.message)
            raise
        except plr._MockAborted:
            raise
        except Exception:       # the program must not read our own mistakes, they may tell of the hidden world
            traceback.print_exc()
            self.state.lab_time = await self._clock.now()
            raise _refusal("the command failed") from None

    # ---- the motions

    async def _h_home(self, args, cmd_id):
        self._check_count("home", args)
        self._require_not_aborted()
        self._require_still()
        return await self._move(self._home())

    async def _home(self) -> None:
        begin = await self._clock.now()
        common.log(begin, "homing")
        self.state.homed = False
        end = await self._shut_door(begin)
        end = await self._clock.work(begin + self._times["home"] - end, since=end)
        self.state.spindle_position = BUCKETS[1]
        self.state.homed = True
        common.log(end, "homed")

    async def _h_open(self, args, cmd_id):
        self._check_count("open", args)
        if args[0] not in ("1", "2"):
            raise _refusal(f"there is no bucket {args[0]}")
        self._require_not_aborted()
        self._require_homed()           # -12 "device is not homed": inferred
        self._require_still()
        return await self._move(self._open(int(args[0])))

    async def _open(self, bucket: int) -> None:
        begin = await self._clock.now()
        common.log(begin, "turning", bucket=bucket)
        end = await self._shut_door(begin)
        turn = begin + self._times["open"] - self._times["door"] - end      # the door opens at the end
        end = await self._clock.work(turn, since=end)
        self.state.spindle_position = BUCKETS[bucket]
        end = await self._clock.work(self._times["door"], since=end)
        self.state.door_position, self.state.at_bucket = DOOR_OPEN, bucket
        common.log(end, "door open", bucket=bucket)
        await self._world.expose(STATION, _place(bucket), end)

    async def _h_spin(self, args, cmd_id):
        self._check_count("spin", args)
        try:
            g, speed_up, brake, seconds = map(int, args)
        except ValueError:
            raise _refusal("the parameters of spin are whole numbers") from None
        if not (1 <= g <= 3000 and 1 <= speed_up <= 100 and 1 <= brake <= 100 and seconds >= 1):
            raise _refusal("a parameter of spin is out of range")
        self._require_not_aborted()
        self._require_homed()
        self._require_still()
        return await self._move(self._spin(g, speed_up / 100, brake / 100, seconds))

    async def _spin(self, g: int, speed_up: float, brake: float, seconds: int) -> None:
        end = await self._shut_door(await self._clock.now())
        plates = [await self._world.at(_place(bucket)) for bucket in BUCKETS]
        common.log(end, "speeding up", g=g, plates=plates)
        up = self._rotor.change_to(rpm_for(g), speed_up * self._times["speed_up_rpm_per_s"], end)
        end = await self._clock.work(up, since=end)
        common.log(end, "at speed", g=g, rpm=round(self._rotor.rpm(end)))
        end = await self._clock.work(seconds, since=end)
        common.log(end, "braking", g=g, held=seconds)
        down = self._rotor.change_to(0, brake * self._times["brake_rpm_per_s"], end)
        end = await self._clock.work(down, since=end)
        self.state.spindle_position = (self.state.spindle_position + g) % 8192      # invented: PyLabRobot's mock has it
        common.log(end, "stopped")

    async def _shut_door(self, t: float) -> float:
        """Every motion begins with this. The world hears it first: nobody can reach in from now on."""
        self.state.at_bucket = None
        await self._world.expose(STATION, None, t)
        if self.state.door_position != DOOR_SHUT:
            self.state.door_position = DOOR_BETWEEN     # nobody asks meanwhile; an abort leaves it so
            t = await self._clock.work(self._times["door"], since=t)
            self.state.door_position = DOOR_SHUT
            common.log(t, "door shut")
        return t

    async def _move(self, steps) -> list:
        """Do the steps of a motion in a task of their own, so that `abort` can end them.

        Meanwhile `spindle_settled` is not set: `status` waits for it, and other motions are refused.
        """
        self.state.spindle_settled.clear()
        motion = self.state.current_motion = asyncio.create_task(steps)
        try:
            await motion
        except asyncio.CancelledError:
            self._running_down = asyncio.create_task(self._run_down())
            raise plr._MockAborted() from None
        except Exception:
            self.state.spindle_settled.set()
            raise
        self.state.spindle_settled.set()
        return []

    async def _run_down(self) -> None:
        """After an abort the rotor brakes by itself. How hard is not known: here with 100 %."""
        await self._clock.join()        # before the aborted command leaves the clock
        begin = await self._clock.now()
        seconds = self._rotor.change_to(0, self._times["brake_rpm_per_s"], begin)
        common.log(begin, "aborted", seconds_to_stop=round(seconds, 1))
        end = await self._clock.work(seconds, since=begin)
        self.state.spindle_settled.set()
        common.log(end, "stopped")

    async def _h_abort(self, args, cmd_id):
        """Answers at once; it does not wait for the rotor."""
        self.state.abort_latched = True
        motion = self.state.current_motion
        if motion and not motion.done():
            motion.cancel()
            await asyncio.wait({motion})
        return ['Issue the "clearbuttonabort" (cba) command to re-enable the machine']      # recorded

    # ---- reasons to refuse

    def _require_still(self) -> None:
        if not self.state.spindle_settled.is_set():
            raise _refusal("the machine is moving, the door stays locked")

    @staticmethod
    def _check_count(name: str, args: list) -> None:
        count = MOTIONS[name]
        if len(args) != count:          # recorded
            raise plr._MockError(f'Abnormal number of parameters ({len(args)}) for command "{name}".  '
                                 f"Min: {count}, Max: {count}")

    # The original looks its commands up here: a method that is only overridden would never be called.
    _handlers = {**plr.MicroSpinMockServer._handlers,
                 "home": _h_home, "open": _h_open, "spin": _h_spin, "abort": _h_abort}


def _refusal(text: str) -> plr._MockError:
    """invented: an error whose real text and code nobody has published."""
    return plr._MockError(text, code=UNKNOWN)


def _name(cmd_line: str) -> str:
    """The full name of the command: "sp 300 50 50 60" -> "spin"."""
    word = cmd_line.split()[0]
    return plr._ALIAS_MAP.get(word, word)


def _place(bucket: int) -> str:
    return f"{STATION}.bucket{bucket}"


async def main() -> None:
    clock, world, _ = await common.connect(STATION)
    async with MicroSpinMock(clock, world) as server:
        announce("microspin", server.port)
        await asyncio.Event().wait()


if __name__ == "__main__":
    asyncio.run(main())
