"""The PF400 arm on its rail, as its controller looks from the network:  python -m src.cell.mocks.pf400

Lines of text over TCP, one client at a time. Every command gets one answer: a code (0 = good), then data.
The commands and their answers come from docs/equipment/deep-dive/pf400.md section 6.

A command that moves axes is answered when the move starts; the program then asks `state` until the
arm is still. `GraspPlate`, `ReleasePlate`, `home` and `hp 1` are answered when they are done, and until
then the arm hears nothing else.

Where the answers come from (every answer has one of the labels recorded, manual, inferred, invented):
fixed words in pf400_replies.json; below, each command says it in its first line. The error codes have their
source where they are defined. The words after a code are ours, so they begin with SIM-UNVERIFIED: the driver
reads only the number.
"""

import asyncio
import functools
import inspect
import json
import math
import pathlib
import socket

from ..net import announce
from ..rooms.room import JAW_WIDTH, LIFT, VERSIONS, Room, forward, over_the_edge
from ..times import timing
from ..times.motion import Motion, plan
from . import common

AXES = ("z", "shoulder", "elbow", "wrist", "jaws", "rail")      # the order on the line, mm and degrees
Z, SHOULDER, ELBOW, WRIST, JAWS, RAIL = range(6)

# What counts as an unsafe move: the rail drives, or z moves by more than a lift, and the arm is not folded.
FOLD = Room.load("g").fold      # shoulder, elbow, direction in the room; the same in every room
NEAR_FOLD = 3                   # degrees
STILL = 0.02                    # mm: less is only the rounding of the arm's own numbers
HIGH_IN = [(spot.x, spot.y, over_the_edge(place)) for version in VERSIONS for room in [Room.load(version)]
           for place in room.places() for spot in [room.spot(place)] if over_the_edge(place)]        # there the arm goes up and down farther

# The jaws' numbers are mm between the fingers, so the driver's closed_gripper_position must be 60.
TOUCH = 1                       # mm, invented: a plate is held if the jaws close to its width, or up to this much less
FULLY_CLOSED = 2                # mm from the lower limit, "code": PyLabRobot, sense_fully_closed

# Error codes, with our own words. inferred: these are in PyLabRobot's table, driver/errors.py. That the arm gives them in
# just these cases follows from their descriptions there.
NO_POWER = -1046, "the power is off"
NOT_ATTACHED = -1009, "no program is attached to the arm"
NOT_HOMED = -1021, "the arm is not homed"
OUT_OF_RANGE = -1012            # joint out-of-range
NO_STATION = -2851, "there is no such station"
# -2805 is not in that table. inferred: two comments in PyLabRobot (driver/configuration.py and driver/master.py) quote it
# for a command that the controller does not know. invented: that it also comes for wrong values.
UNKNOWN = -2805, "this mock does not know the command"
BAD_VALUES = -2805, "this mock does not understand the values after the command"

PROFILE = ("Speed", "Speed2", "Accel", "Decel", "AccRamp", "DecRamp", "InRange", "Straight")

_table = json.loads((pathlib.Path(__file__).parent / "pf400_replies.json").read_text(encoding="utf-8"))
REPLIES = {command: entry["reply"] for command, entry in _table["replies"].items()}
TIMES = timing("pf400")
SPEEDS, ACCELERATIONS = TIMES["speeds"], TIMES["accelerations"]
REPLIES["pd 2700"], REPLIES["pd 2702"] = ("0 " + ", ".join(map(str, row)) for row in (SPEEDS, ACCELERATIONS))    # inferred
START = {name: entry["value"] for name, entry in _table["start"].items()}


def _numbers(command: str) -> list[float]:
    """The arm obeys the limits that it tells the driver."""
    return [float(word) for word in REPLIES[command].removeprefix("0 ").split(",")]


LOWEST, HIGHEST = _numbers("pd 16078"), _numbers("pd 16077")


class Refused(Exception):
    """The controller says no: Refused(code, words)."""


class Arm:
    def __init__(self, clock, world):
        self.clock, self.world = clock, world
        self.times = TIMES
        self.power = self.attached = self.homed = False
        self.joints = tuple(map(float, START["joints"]))    # where the arm stood after the last move
        self.moves: list[Motion] = []                       # the one that runs, then those that wait
        self.worker: asyncio.Task | None = None             # carries out the moves
        self.held: float | None = None                      # the width of the plate between the jaws
        self.profiles: dict[int, list] = {}
        self.stations: dict[int, float] = {}                # rail positions
        self.settings = {name: START[name] for name in ("mspeed", "payload")}
        self.grasp = START["GraspData"]

    async def answer(self, line: str) -> str:
        """One command, one answer."""
        if self.worker and self.worker.done():
            self.worker.result()                # if it failed, clock or world are gone: end this process loudly
        if line in REPLIES:
            return REPLIES[line]
        name, *words = line.split()
        try:
            act, values = self.command_named(name), _numbers_in(words)
            _check_count(act, values)
            data = await act(*values)
            return "0" if data is None else f"0 {data}"
        except Refused as refused:
            code, reason = refused.args
        common.log(await self.clock.now(), "refused", command=line, code=code, reason=reason)
        return f"{code} *SIM-UNVERIFIED {reason}*"

    def command_named(self, name: str):
        """The method that plays a command."""
        if name in PROFILE:
            return functools.partial(self.profile_value, PROFILE.index(name))
        if name in self.settings:
            return functools.partial(self.setting, name)
        if act := getattr(self, f"do_{name}", None):
            return act
        raise Refused(*UNKNOWN)

    # ---- power and state

    async def do_hp(self, on=None, timeout=0):
        """recorded. Motor power; the answer comes when it is on."""
        if on is None:
            return int(self.power)
        if on and not self.power:
            await self.clock.work(self.times["power_on"])
        if not on:
            await self.stop()
        self.power = bool(on)

    async def do_attach(self, on=None):
        """recorded. Take the arm for this program."""
        if on is None:
            return int(self.attached)
        if on and not self.power:
            raise Refused(*NO_POWER)
        self.attached = bool(on)

    async def do_sysState(self):
        """recorded for 7; 20 and 21 inferred from the driver's list of states."""
        return 7 if not self.power else 21 if self.attached else 20

    async def do_pd(self, number, *_):
        """recorded: 21 for 234, and 0 and 1 for 2800. The other numbers stand in pf400_replies.json."""
        if number == 234:
            return await self.do_sysState()
        if number == 2800:
            return int(self.homed)
        raise Refused(*UNKNOWN)

    async def do_state(self):
        """recorded for 1 = still; 3 = on the way, from the manual."""
        return 3 if self.moves else 1

    async def do_wherej(self):
        """recorded for five axes, inferred for the rail as the sixth."""
        return _line(self.where(await self.clock.now()) if self.moves else self.joints)

    async def do_destJ(self, mode=0):
        """recorded for five axes, inferred for the rail. The end of the last move."""
        return _line(self.goal())

    async def do_IsFullyClosed(self):
        """recorded for -1 = closed. The sensor at the end of the jaws' way."""
        return -1 if self.joints[JAWS] <= LOWEST[JAWS] + FULLY_CLOSED else 0

    async def do_home(self):
        """recorded. Opens the jaws to find their zero, so a plate falls. The other axes stay."""
        self.check_ready(homed=True)
        await self.until_still()
        await self.clock.join()
        start = await self.clock.now()
        if self.held:
            await self.let_go(start, self.joints)
        end = await self.clock.work(self.times["home"], since=start)
        self.joints = (*self.joints[:JAWS], float(self.times["jaws_after_home_mm"]), self.joints[RAIL])
        self.homed = True
        common.log(end, "home", start=start, end=end)
        await self.clock.leave()

    # ---- settings

    def profile(self, number) -> list:
        return self.profiles.setdefault(int(number), list(START["profile"]))

    async def profile_value(self, index, number, value=None):
        """recorded for reading, and for writing `Speed`; inferred for writing the others. One value of a motion profile,
        for example `Speed 1` or `Speed 1 60`."""
        if value is None:
            value = self.profile(number)[index]
            return f"{number:g} {bool(value) if PROFILE[index] == 'Straight' else f'{value:g}'}"
        self.profile(number)[index] = value

    async def do_Profile(self, number, *values):
        """recorded for reading, inferred for writing. All eight values; the ramps stand after both accelerations."""
        if not values:
            return _short(number, *self.profile(number))
        if len(values) != len(PROFILE):
            raise Refused(*BAD_VALUES)
        self.profiles[int(number)] = list(values)

    async def setting(self, name, value=None):
        """recorded for reading, inferred for writing."""
        if value is None:
            return _short(self.settings[name])
        self.settings[name] = value

    async def do_GraspData(self, *values):
        """recorded for reading, inferred for writing. Only `pickplate` uses it, which we do not play."""
        if not values:
            return _short(*self.grasp)
        width, speed, force = values
        self.grasp = [width, speed, force]

    # ---- moves

    async def do_moveJ(self, profile, *joints):
        """inferred, also that several moves wait in a row. PyLabRobot's tests send `moveJ`, but it is not in their table of
        recorded replies, and their fake controller answers "0" to everything that is not in it."""
        if len(joints) != len(AXES):
            raise Refused(*BAD_VALUES)
        await self.move(joints, profile)

    async def do_MoveOneAxis(self, axis, position, profile):
        """recorded for axis 1, inferred for the others. Axis 5 is the jaws, 6 the rail.

        The jaws hold or let go of a plate as with GraspPlate."""
        await self.move(self.changed(int(axis) - 1, position), profile)

    async def do_Rail(self, station, position):
        """inferred. Remember where the rail has to be for a station."""
        if not 1 <= station <= 20:
            raise Refused(*NO_STATION)
        self.stations[int(station)] = position

    async def do_MoveRail(self, station, mode):
        """inferred from the driver, modes from the manual: 1 = go now. The others we do not play."""
        if station not in self.stations:
            raise Refused(*NO_STATION)
        if mode != 1:
            raise Refused(*UNKNOWN)
        await self.move(self.changed(RAIL, self.stations[station]), 1)

    async def do_GraspPlate(self, width, speed, force):
        """recorded for -1 = a plate is held; 0 = nothing, from the manual. The answer comes at the end.

        On nothing the real jaws run a little past the width (a comment in the driver). How far is not
        known, so ours stop at it.
        """
        await self.move(self.changed(JAWS, width), jaw_speed=speed)
        await self.until_still()
        return -1 if self.held else 0

    async def do_ReleasePlate(self, width, speed):
        """inferred. The answer comes when the jaws are open."""
        await self.move(self.changed(JAWS, width), jaw_speed=speed)
        await self.until_still()

    async def do_halt(self):
        """recorded. Stop at once; the power stays on, and moves that wait are forgotten."""
        await self.stop()

    def check_ready(self, homed=False) -> None:
        for fine, why in ((self.power, NO_POWER), (self.attached, NOT_ATTACHED), (self.homed or homed, NOT_HOMED)):
            if not fine:
                raise Refused(*why)

    def goal(self) -> tuple:
        """Where the arm stands when all moves are done."""
        return self.moves[-1].target if self.moves else self.joints

    def changed(self, axis: int, position: float) -> tuple:
        if not 0 <= axis < len(AXES):
            raise Refused(*BAD_VALUES)
        return tuple(position if k == axis else now for k, now in enumerate(self.goal()))

    def where(self, t: float) -> tuple:
        return next((move.at(t) for move in self.moves if t < move.end), self.goal())

    async def move(self, target: tuple, profile=1, jaw_speed=None) -> None:
        """Start a move, or let it wait for the one before. Returns when the clock knows about it."""
        self.check_ready()
        outside = [f"{axis} {position:g} is not within {low:g} to {high:g}"
                   for axis, position, low, high in zip(AXES, target, LOWEST, HIGHEST) if not low <= position <= high]
        if outside:
            raise Refused(OUT_OF_RANGE, "joint out-of-range: " + ", ".join(outside))
        speed, _, up, down = self.profile(profile)[:4]
        percent = {"speed": speed * self.settings["mspeed"] / 100, "acceleration": up, "deceleration": down}
        if jaw_speed is not None:
            percent = {"speed": jaw_speed}

        begin = self.goal()
        if self.moves:                          # the worker takes this one, too
            self.moves.append(plan(begin, target, self.moves[-1].end, SPEEDS, ACCELERATIONS, **percent))
        else:
            started = asyncio.get_running_loop().create_future()
            self.worker = asyncio.create_task(self.work(started, begin, target, percent))
            await asyncio.wait({started, self.worker}, return_when=asyncio.FIRST_COMPLETED)
        if reason := unsafe(begin, target):
            common.log(self.moves[-1].start if self.moves else await self.clock.now(), "unsafe-move", reason=reason,
                       begin=_named(begin), target=_named(target),
                       fold=dict(zip(("shoulder", "elbow", "direction"), FOLD)),
                       limits={"degrees_off": NEAR_FOLD, "free_z_mm": _free_z(target)})

    async def work(self, started: asyncio.Future, begin: tuple, target: tuple, percent: dict) -> None:
        """A task of its own: the arm finishes its moves even if the program is gone."""
        await self.clock.join()                 # before the answer goes out, so that nobody jumps over the move
        self.moves.append(plan(begin, target, await self.clock.now(), SPEEDS, ACCELERATIONS, **percent))
        started.set_result(None)
        while self.moves:
            move = self.moves[0]
            stop = list(move.target)
            if self.held and stop[JAWS] > self.held + TOUCH:
                await self.let_go(move.start, move.begin)
            await self.clock.work(move.seconds, since=move.start)
            if stop[JAWS] < move.begin[JAWS] - STILL and not self.held:
                await self.close_jaws(move)
            if self.held:
                stop[JAWS] = self.held          # the plate stops the jaws
            self.joints = tuple(stop)
            common.log(move.end, "move", start=round(move.start, 3), end=round(move.end, 3), begin=_named(move.begin),
                       target=_named(move.target), jaws=stop[JAWS])
            self.moves.pop(0)
        await self.clock.leave()

    async def until_still(self) -> None:
        if self.worker:
            await self.worker

    async def stop(self) -> None:
        if not self.moves:
            return
        t = await self.clock.now()
        here = self.where(t)
        self.worker.cancel()
        await asyncio.gather(self.worker, return_exceptions=True)
        self.worker = None
        self.moves.clear()
        self.joints = here
        self.held = JAW_WIDTH.get(await self.world.held_by())       # the jaws may have been in the middle of an act
        common.log(t, "halt", at=_named(here))

    # ---- the plate

    async def close_jaws(self, move: Motion) -> None:
        """The jaws have closed. The world knows if there is a plate, and which sides they touch."""
        place = _gripper(move.target)
        plate = await self.world.grip(*place, t=move.end)
        width = JAW_WIDTH.get(await self.world.held_by())
        if plate and not move.target[JAWS] - TOUCH <= width <= move.begin[JAWS] + TOUCH:
            await self.world.release(*place, t=move.end)
            common.log(move.end, "missed", plate=plate, gripper=place, begin=move.begin[JAWS], target=move.target[JAWS],
                       reason=f"the plate is {width} mm wide here: the jaws began too narrow, or did not close far enough")
            return
        self.held = width
        common.log(move.end, "grip", plate=plate, gripper=place, width=width)

    async def let_go(self, t: float, joints: tuple) -> None:
        """The jaws begin to open."""
        self.held = None
        place = _gripper(joints)
        common.log(t, "release", gripper=place, result=await self.world.release(*place, t=t))


def unsafe(begin: tuple, target: tuple) -> str | None:
    """Why this move could hit something: the arm must be folded when the rail drives or z moves far."""
    drives = [f"{AXES[axis]} moves {abs(target[axis] - begin[axis]):.1f} mm"
              for axis, free in ((RAIL, 0), (Z, _free_z(target))) if abs(target[axis] - begin[axis]) > free + STILL]
    off = [f"{name} is {degrees:.1f} degrees off" for name, degrees in _off_fold(begin, target).items()
           if degrees > NEAR_FOLD]
    return f"{' and '.join(drives)}, but the arm is not folded: {', '.join(off)}" if drives and off else None


def _free_z(joints: tuple) -> float:
    """mm that the arm may go up or down here without being folded."""
    x, y, *_ = _gripper(joints)
    return max([LIFT] + [over for at_x, at_y, over in HIGH_IN if math.hypot(x - at_x, y - at_y) < 5])


def _off_fold(*poses) -> dict[str, float]:
    """How far shoulder, elbow and direction are from the fold pose, in the worse of the poses."""
    worst = dict.fromkeys(("shoulder", "elbow", "direction"), 0.0)
    for joints in poses:
        now = joints[SHOULDER], joints[ELBOW], joints[SHOULDER] + joints[ELBOW] + joints[WRIST]
        for name, here, fold in zip(worst, now, FOLD):
            worst[name] = max(worst[name], abs((here - fold + 180) % 360 - 180))
    return worst


def _gripper(joints: tuple) -> tuple[float, float, float, float]:
    """The gripper's x, y, height and direction in the room."""
    return forward(joints[RAIL], joints[Z], joints[SHOULDER], joints[ELBOW], joints[WRIST])


def _numbers_in(words: list[str]) -> list[float]:
    try:
        values = [float(word) for word in words]
    except ValueError:
        raise Refused(*BAD_VALUES) from None
    if not all(map(math.isfinite, values)):
        raise Refused(*BAD_VALUES)
    return values


def _check_count(act, values: list) -> None:
    try:
        inspect.signature(act).bind(*values)
    except TypeError:
        raise Refused(*BAD_VALUES) from None


def _short(*values: float) -> str:
    """60, not 60.0: the driver reads some of them as whole numbers."""
    return " ".join(f"{value:g}" for value in values)


def _line(joints: tuple) -> str:
    return " ".join(f"{value:.3f}" for value in joints)


def _named(joints: tuple) -> dict[str, float]:
    return {axis: round(value, 3) for axis, value in zip(AXES, joints)}


# ---- the network

async def talk(arm: Arm, reader, writer) -> None:
    """One client, until it says `exit` or is gone. The arm keeps its power and its moves."""
    common.log(await arm.clock.now(), "connected")
    while line := await _read_line(reader):
        command = line.decode("ascii", "replace").strip()
        if command == "exit":
            break
        if command:                             # the driver sends an empty line before an emergency `halt`
            writer.write((await arm.answer(command) + "\r\n").encode("ascii", "replace"))
    writer.close()
    common.log(await arm.clock.now(), "disconnected")


async def _read_line(reader) -> bytes:
    try:
        return await reader.readline()
    except (OSError, ValueError):               # the client was killed, or sent an endless line
        return b""


async def one_client(door: socket.socket, on_open) -> tuple:
    """Open the door, wait for the first client, and shut the door."""
    came = asyncio.get_running_loop().create_future()

    def come_in(reader, writer):
        if came.done():
            writer.close()                      # two at the very same moment
        else:
            came.set_result((reader, writer))

    server = await asyncio.start_server(come_in, sock=door)
    on_open()
    client = await came
    server.close()
    return client


async def main() -> None:
    clock, world, _ = await common.connect("arm")
    arm = Arm(clock, world)
    door = _door(0)
    port, ready = door.getsockname()[1], False
    while True:
        def on_open():
            nonlocal ready
            if not ready:
                ready = True
                announce("arm", port)
        reader, writer = await one_client(door, on_open)
        door = _door(port)
        await talk(arm, reader, writer)


def _door(port: int) -> socket.socket:
    """A socket that has the port but does not listen: a second client is refused, as by the real
    controller ("code": PyLabRobot, `_locked_exchange`), and no other program can take the port."""
    door = socket.socket()
    door.bind(("127.0.0.1", port))
    return door


if __name__ == "__main__":
    asyncio.run(main())
