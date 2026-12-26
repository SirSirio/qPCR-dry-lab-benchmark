"""The arm on its rail as our program uses it: take a plate at one place, put it down at another.

PyLabRobot refuses its own pick and drop methods on a rail, so a trip is put together from single moves.
The arm follows the checked ways of the room (rooms/room.py):

    take    folded: rail and height | way to the front | straight in | jaws shut, look | up 10 mm | straight out | fold
    put     folded: rail and height, 10 mm higher | way | straight in, look | down 10 mm | jaws open | straight out | fold

The rail, and the height by more than these 10 mm, move only while the arm is folded.
"""

import asyncio
import contextlib

from pylabrobot.brooks.precise_flex import PreciseFlex400, PreciseFlexAxis as Axis, PreciseFlexDriver
from pylabrobot.brooks.precise_flex.data_ids import DataID
from pylabrobot.brooks.precise_flex.driver.errors import PreciseFlexError
from pylabrobot.brooks.precise_flex.kinematics import fk

from ..rooms.room import GRIP_ABOVE_SEAT, JAW_OPEN_MORE, JAW_WIDTH, LIFT, Room, Spot, Way, driver_joints, over_the_edge, way_in
from .arm_line import GIVE_UP, ArmMessages, PatientSocket
from .limits import TooSlow, within
from .messages import attach

# Lab seconds until we stop waiting. The longest healthy move needs about 55 s: 2 m of rail at 5 % speed.
LIMITS = {"question": 300, "connect": 300, "home": 300, "move": 300, "jaws": 300}
SLOWEST = 5             # percent, see the line above

# The names of the axes for the rest of our program, in the order in which `wherej` answers.
NAMES = {Axis.BASE: "z", Axis.SHOULDER: "shoulder", Axis.ELBOW: "elbow", Axis.WRIST: "wrist", Axis.GRIPPER: "jaws",
         Axis.RAIL: "rail"}
# How far an axis may be from its target (mm, degrees) and still count as "there". Our choice.
NEAR = {Axis.BASE: 1, Axis.SHOULDER: 0.2, Axis.ELBOW: 0.2, Axis.WRIST: 0.2, Axis.GRIPPER: 2, Axis.RAIL: 1}

STRAIGHT_STEPS = 10     # with 5 the gripper leaves the straight line by up to 2.6 mm
LINE_CLOSED = -1        # the driver's own code for an empty answer: the line was closed while it waited
AT_ONCE = 0.2           # real seconds: then `joints` gives the last known values


class EmptyGrip(Exception):
    """There is no plate between the jaws. The arm is folded again and can go on."""

    def __init__(self, plate: str, place: str, text: str):
        super().__init__(text)
        self.plate, self.place = plate, place


class UnclearGrip(Exception):
    """The two signs of the jaws contradict each other. The arm and the jaws stay as they are."""

    def __init__(self, plate: str, place: str, text: str):
        super().__init__(text)
        self.plate, self.place = plate, place


class NotArrived(Exception):
    """The arm stands still, but not where it was sent. Nothing was sent again."""


class CollisionAhead(Exception):
    """The arm would hit something. It has stopped before the contact, so a plate is still where it was. Only the simulated arm
    sees this in advance (collisions.py). `what_to_do` is for the person who reads it."""

    def __init__(self, text: str, what_to_do: str = ""):
        super().__init__(text)
        self.what_to_do = what_to_do


class NotReady(Exception):
    """The arm cannot begin this, and has not moved: it is not folded, or its jaws are not as they should be."""


class ArmControl:
    """`address` is "HOST:PORT", from machines.json. `limits` replaces some of LIMITS.

    One command at a time; only `joints` and `state` may be asked at any moment. After TooSlow, or if a call was
    cancelled, make a new object: on the old line, answers may belong to an earlier question. `stop` the old one
    first, because the arm talks to one program only.
    """

    speed_percent: float = 50       # may be changed at any time; counts from the next trip

    def __init__(self, address: str, clock, room: Room, limits: dict[str, float] | None = None):
        if unknown := set(limits or {}) - set(LIMITS):
            raise ValueError(f"unknown limits: {', '.join(sorted(unknown))}. There are: {', '.join(LIMITS)}")
        self._clock, self._limits, self._fold = clock, {**LIMITS, **(limits or {})}, room.fold
        self._state = "not connected"
        self._known: dict[Axis, float] = {}         # where the arm was when we last asked
        self._speed_sent: float | None = None
        self._hears = False                         # does the arm answer a question at once?
        self._broken = False                        # an answer may be on its way that nobody waits for
        self._question: asyncio.Task | None = None  # of `joints`
        self._at_work: asyncio.Task | None = None   # the task that runs a command now
        self._messages = ArmMessages()
        self.device = self._build(address)

    def _build(self, address: str):
        """PyLabRobot's object for the arm, with our own line to it."""
        host, port = address.rsplit(":", 1)
        # closed_gripper_position 60: then the arm's own numbers for the jaws are mm. recover_out_of_range off: the
        # driver would move the arm by itself, and send a refused move a second time.
        driver = PreciseFlexDriver(host, port=int(port), gripper_length=162, gripper_z_offset=-51.25,
                                   closed_gripper_position=60, has_rail=True, recover_out_of_range=False)
        driver.io = PatientSocket(human_readable_device_name="arm", host=host, port=int(port))
        attach(self._messages, driver.io)
        return PreciseFlex400(driver=driver)

    # ---- for the caller

    async def start(self) -> None:
        """Connect. An arm that is not homed is homed and folded, but only if its jaws are shut on nothing.

        Homing opens the jaws, so a plate would fall. The way to the fold pose must be free. An arm that is homed
        already is not moved at all: `pick` and `place` say if it is not folded, or if it holds something.
        """
        driver = self.device.driver
        with self._doing("connecting"):
            await self._do("connect", self.device.setup, skip_home=True, skip_vision_setup=True, with_light_greeting=False)
            self._hears = True
            homed = await self._do("question", driver.request_parameter, DataID.ROBOT_HOMED)
            _, shut = await self._signs()
        if float(homed.split(",")[0]) == 1:
            return
        if not shut:
            self._state = "not homed, perhaps with a plate in the jaws"
            raise NotReady("the arm is not homed, and its jaws are not fully shut: there may be a plate between them. "
                           "Homing opens the jaws, so it was not started. Take the plate out by hand first")
        with self._doing("homing"), self._deaf():
            await self._do("home", driver.home)
        await self.fold()

    async def pick(self, plate: str, spot: Spot, grip: str, on_grip=None) -> None:
        """Take `plate` at `spot` by its "long" or "short" sides. Ends in the fold pose.

        `on_grip` is awaited as soon as both signs say that the jaws hold the plate, before it is lifted.
        EmptyGrip: nothing was there; the arm is folded, with open jaws.
        """
        self._check(spot, grip)
        with self._doing(f"taking {plate} from {spot.name}"):
            width, shut = await self._begin()
            if not shut and not self._is_open(width):
                raise NotReady(f"the arm cannot take {plate} from {spot.name}: its jaws stand at {width:g} mm, "
                               "so they may hold a plate already")
            await self._open(grip)
            way = self._nearest(spot, grip)
            height, over = spot.seat + GRIP_ABOVE_SEAT, over_the_edge(spot.name)
            points = await self._to_front(spot, way, height + over)
            await self._straight(way, points[1:], height + over)
            await self._move(self._joints(way.rail, height, points[-1]))
            await self._jaws(self.device.gripper.close, {})
            held = await self._holds(plate, spot, grip)
            if held:
                if on_grip:
                    await on_grip()
                height += over or LIFT
            else:
                await self._open(grip)
                height += over
            await self._move(self._joints(way.rail, height, points[-1]))
            await self._back(way, points, height)
            if not held:
                raise EmptyGrip(plate, spot.name, f"the jaws closed on nothing: {plate} is not at {spot.name}")

    async def place(self, plate: str, spot: Spot, grip: str, on_release=None) -> None:
        """Put down at `spot` what the jaws hold by its "long" or "short" sides. Ends in the fold pose.

        `on_release` is awaited as soon as the jaws are open, before the arm goes out.
        EmptyGrip: the plate was lost on the way; the arm is folded.
        """
        self._check(spot, grip)
        with self._doing(f"putting {plate} to {spot.name}"):
            width, _ = await self._begin()
            if self._is_open(width):
                raise NotReady(f"the arm cannot put {plate} to {spot.name}: its jaws stand open, so they hold nothing")
            lost = EmptyGrip(plate, spot.name, f"{plate} is no longer in the jaws, it was lost on the way to {spot.name}")
            if not await self._holds(plate, spot, grip):
                raise lost
            way = self._nearest(spot, grip)
            over = over_the_edge(spot.name)
            height = spot.seat + GRIP_ABOVE_SEAT + (over or LIFT)
            points = await self._to_front(spot, way, height)
            await self._straight(way, points[1:], height)
            held = await self._holds(plate, spot, grip)
            if held:
                height -= over or LIFT
                await self._move(self._joints(way.rail, height, points[-1]))
                await self._open(grip)
                if on_release:
                    await on_release()
                height += over
                await self._move(self._joints(way.rail, height, points[-1]))
            await self._back(way, points, height)
            if not held:
                raise lost

    async def fold(self) -> None:
        """Turn to the fold pose, without rail and height. Only if you know that the way is free."""
        self._check_speed()
        with self._doing("folding"):
            await self._signs()                     # where are we?
            await self._set_speed()
            await self._move(self._folded())

    def grips(self, spot: Spot) -> set[str]:
        """The sides by which the arm can hold a plate there: {"long"}, {"short"} or both."""
        return set(spot.grips)

    async def joints(self) -> dict[str, float]:
        """Where the arm is: rail, z, shoulder, elbow, wrist, jaws, in mm and degrees as its driver counts.

        Answers at once, also in the middle of a move. While the jaws move the arm hears nothing: then these are
        the last known values. Empty before `start`.
        """
        if self._hears and not self._broken:
            if self._question is None:
                # A task of its own: if the caller is cancelled, its answer must still be read from the line.
                self._question = asyncio.create_task(self._where())
                self._question.add_done_callback(self._question_done)
            await asyncio.wait({self._question}, timeout=AT_ONCE)
        return {NAMES[axis]: self._known[axis] for axis in (Axis.RAIL, *NAMES) if axis in self._known}

    def state(self) -> dict:
        """What the program knows. It is our own record: nothing is asked."""
        return {"state": self._state, "last_messages": self._messages.lines()}

    async def stop(self) -> None:
        """End the connection. The driver also turns the power off; a spring keeps the jaws shut then. After TooSlow or
        a cancelled call the power stays on.

        A trip that still runs is cancelled, and the arm stops where it is.
        """
        if self._at_work and self._at_work is not asyncio.current_task():
            self._at_work.cancel()
            await asyncio.wait({self._at_work}, timeout=5 * GIVE_UP)
        io = self.device.driver.io
        io.patience = min(io.patience, GIVE_UP)     # an arm that is gone must not hold us
        self._hears = False
        if question := self._question:
            await asyncio.wait({question}, timeout=GIVE_UP)
            if not question.done():
                question.cancel()
                self._broken = True
        try:
            if self._broken:                        # we could not understand an answer, so ask nothing
                with contextlib.suppress(Exception):
                    await io.write(b"exit\n")
            else:
                await self.device.stop(with_light_farewell=False)
        finally:
            await io.stop()
            self._state = "not connected"

    # ---- the parts of a trip

    async def _begin(self) -> tuple[float, bool]:
        """Is the arm folded? Returns the two signs of the jaws."""
        signs = await self._signs()
        if off := self._off(self._folded()):
            raise NotReady(f"the arm is not in its fold pose ({off}), so the rail and the height must not move. "
                           "If its way is free, call fold() first")
        await self._set_speed()
        return signs

    async def _to_front(self, spot: Spot, way: Way, height: float) -> list[tuple]:
        """From the fold pose to 220 mm in front of the place. Returns the points of the straight part."""
        points = way_in(spot, way, STRAIGHT_STEPS)
        await self._move(self._joints(way.rail, height, self._fold))
        for joints in way.joints[1:]:
            await self._move(self._joints(way.rail, height, joints))
        return points

    async def _back(self, way: Way, points: list[tuple], height: float) -> None:
        """Straight out, and the same way back to the fold pose."""
        await self._straight(way, points[-2::-1], height)
        for joints in way.joints[-2::-1]:
            await self._move(self._joints(way.rail, height, joints))

    async def _straight(self, way: Way, points: list[tuple], height: float) -> None:
        """All points in one call, because the driver waits about 0.2 real seconds in every call.

        Only for the straight part: from the fold pose the driver may turn the wrist the other way round.
        """
        driver = self.device.driver
        targets = [self._joints(way.rail, height, point) for point in points]
        poses = [fk(target, driver.configuration.arm.kinematics) for target in targets]
        await self._drive("move", lambda: driver.arm.move_through_cartesian_poses(poses), targets[-1])

    async def _move(self, target: dict[Axis, float]) -> None:
        """One move of some axes. Axes that are there already are left out; a move of nothing is not sent."""
        target = {axis: value for axis, value in target.items() if abs(value - self._known[axis]) > 0.01}
        if target:
            await self._drive("move", lambda: self.device.arm.move_to_joint_state(target), target)

    async def _open(self, grip: str) -> None:
        """Open the jaws a little wider than the plate: these sides may have little room beside them."""
        width = self._open_width(grip)
        if not _near(Axis.GRIPPER, self._known[Axis.GRIPPER], width):
            await self._jaws(lambda: self.device.gripper.move_to_jaw_position(width), {Axis.GRIPPER: width})

    async def _jaws(self, call, target: dict[Axis, float]) -> None:
        with self._deaf():
            await self._drive("jaws", call, target)

    async def _drive(self, limit: str, call, target: dict[Axis, float]) -> None:
        """Send one move, once, and look whether the arm has arrived."""
        async def there():
            try:
                await call()
            except TimeoutError as error:
                if error.errno is not None:         # from the network, not from the driver
                    raise
                await self._until_still()
            await self._where()
            if off := self._off(target):
                raise NotArrived(f"the arm stands still, but not where it was sent while {self._state}: {off}")

        await self._do(limit, there)

    async def _until_still(self) -> None:
        """The driver waits 60 REAL seconds for the end of a move. In a pause that is too short, and the arm goes on
        later. So keep asking; our own limit, in lab time, ends this."""
        while True:
            try:
                await self.device.arm.request_joint_state()
                return
            except TimeoutError as error:
                if error.errno is not None:
                    raise

    async def _set_speed(self) -> None:
        percent = self.speed_percent
        if percent != self._speed_sent:
            arm = self.device.arm
            await self._do("question", arm.set_profile_speed, arm.profile_index, percent)
            self._speed_sent = percent

    # ---- what the arm tells us

    async def _where(self) -> dict[Axis, float]:
        """Ask for the joints. The driver's own `request_joint_state` would wait until the arm is still."""
        words = (await self.device.driver.send_command("wherej")).split()
        self._known = dict(zip(NAMES, map(float, words), strict=True))
        return self._known

    async def _signs(self) -> tuple[float, bool]:
        """The two signs for a plate: the width between the jaws, and whether they are fully shut."""
        width = (await self._do("question", self._where))[Axis.GRIPPER]
        return width, await self._do("question", self.device.gripper.sense_fully_closed)

    async def _holds(self, plate: str, spot: Spot, grip: str) -> bool:
        """Do the jaws hold a plate by these sides? The driver gives no error for an empty grip."""
        width, shut = await self._signs()
        fits = _near(Axis.GRIPPER, width, JAW_WIDTH[grip])
        if fits == shut:
            raise UnclearGrip(plate, spot.name,
                              f"{plate} at {spot.name}: it is not clear what the jaws hold. They stand at {width:g} mm, a "
                              f"plate has {JAW_WIDTH[grip]:g} mm there, and the arm says that they are "
                              f"{'fully' if shut else 'not fully'} shut. Nothing was moved after that")
        return fits

    def _off(self, target: dict[Axis, float]) -> str:
        """The axes that are not at the target, in words; empty if all are there."""
        return ", ".join(f"{NAMES[axis]} is at {self._known[axis]:g}, not {value:g}" for axis, value in target.items()
                         if not _near(axis, self._known[axis], value))

    def _question_done(self, question: asyncio.Task) -> None:
        self._question = None
        if not question.cancelled():
            question.exception()        # the page gets the last known values; the next command meets the error itself

    # ---- small helpers

    @staticmethod
    def _joints(rail: float, height: float, point: tuple[float, float, float]) -> dict[Axis, float]:
        """Way joints as the driver takes them. The wrist is written + 360, else the driver refuses the first move."""
        rail, z, shoulder, elbow, wrist = driver_joints(rail, height, *point)
        return {Axis.RAIL: rail, Axis.BASE: z, Axis.SHOULDER: shoulder, Axis.ELBOW: elbow, Axis.WRIST: wrist + 360}

    def _folded(self) -> dict[Axis, float]:
        joints = self._joints(0, 0, self._fold)
        return {axis: joints[axis] for axis in (Axis.SHOULDER, Axis.ELBOW, Axis.WRIST)}

    def _open_width(self, grip: str) -> float:
        """6 mm wider than the plate, or as far as the driver opens them (133.5 mm)."""
        return min(JAW_WIDTH[grip] + JAW_OPEN_MORE, self.device.gripper.jaw_width_range[1] - 0.5)

    def _is_open(self, width: float) -> bool:
        return any(_near(Axis.GRIPPER, width, self._open_width(sides)) for sides in JAW_WIDTH)

    def _nearest(self, spot: Spot, grip: str) -> Way:
        return min(spot.grips[grip], key=lambda way: abs(way.rail - self._known[Axis.RAIL]))

    def _check_speed(self) -> None:
        if not SLOWEST <= self.speed_percent <= 100:
            raise ValueError(f"the speed of the arm must be {SLOWEST} to 100 percent, not {self.speed_percent:g}")

    def _check(self, spot: Spot, grip: str) -> None:
        """Mistakes of ours, found before anything is sent."""
        self._check_speed()
        if grip not in spot.grips:
            raise ValueError(f"the arm cannot hold a plate by its {grip} sides at {spot.name}, "
                             f"only: {', '.join(spot.grips) or 'it does not get there at all'}")

    @contextlib.contextmanager
    def _doing(self, what: str):
        """Keeps `state` right, also when something goes wrong."""
        if self._broken:
            raise NotReady("this line to the arm is out of order since an earlier failure. Stop it and make a new ArmControl")
        if self._at_work:                       # its moves would mix with ours
            raise NotReady(f"the arm is busy: {self._state}. Nothing was sent")
        before, self._state, self._at_work = self._state, what, asyncio.current_task()
        try:
            yield
            self._state = "ready"
        except EmptyGrip:
            self._state = "ready"
            raise
        except NotReady:
            self._state = before
            raise
        except BaseException as error:
            self._state = f"failed: {self._state}: {str(error) or type(error).__name__}"
            raise
        finally:
            self._at_work = None

    @contextlib.contextmanager
    def _deaf(self):
        """While the jaws move, the arm answers nothing else."""
        self._hears = False
        try:
            yield
        finally:
            self._hears = True

    async def _do(self, limit: str, call, *args, **kwargs):
        """One call of the driver, with our own limit in lab time."""
        async def patiently():
            # The driver's work is a task of its own. So we hear first that somebody gives up, and the driver
            # finds an impatient line when it cleans up: it halts the arm, or detaches and turns the power off.
            work = asyncio.create_task(call(*args, **kwargs))
            try:
                return await asyncio.shield(work)
            except asyncio.CancelledError:
                self.device.driver.io.patience = GIVE_UP
                work.cancel()
                await asyncio.gather(work, return_exceptions=True)
                raise

        try:
            return await within(self._clock, self._limits[limit], f"the arm, {self._state},", patiently())
        except (TooSlow, asyncio.CancelledError, OSError):
            self._broken = True
            raise
        except PreciseFlexError as error:
            if error.replycode == LINE_CLOSED:
                self._broken = True
            raise


def _near(axis: Axis, a: float, b: float) -> bool:
    return abs(a - b) <= NEAR[axis]
