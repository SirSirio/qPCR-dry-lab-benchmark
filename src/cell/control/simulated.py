"""The same lab without mock servers: every machine is played by PyLabRobot's own simulators, inside this program.

    simulation = Simulation()
    lab = await Lab.connect("g", {}, clock_port, {"P1": "incubator"}, "runs/1/journal.jsonl", more_machines=simulation.machines)

`Lab`, the journal, the experiments, the clock and the page are the same as with the mock servers. The controls here
are the normal ones (arm.py, incubator.py, centrifuge.py, standins.py) with another machine behind them, so they do the same steps in the
same order. PyLabRobot's simulators take no time and move no plate between machines. We add both: the lab times
of src/cell/times, and the tree of simulated_room.py.

What the machines "say" here is what PyLabRobot prints instead of sending it, or our own words for the arm, which prints nothing.
"""

import asyncio
import contextlib
import io
import json
import pathlib
import socket
import tempfile

from pylabrobot.brooks.precise_flex import PreciseFlex400, PreciseFlexAxis as Axis
from pylabrobot.brooks.precise_flex.device import RECORDING_PF400
from pylabrobot.legacy.centrifuge import MicroSpin
from pylabrobot.legacy.centrifuge.chatterbox import CentrifugeChatterboxBackend
from pylabrobot.legacy.centrifuge.highres.microspin_backend import MicroSpinBackend
from pylabrobot.legacy.storage import IncubatorChatterboxBackend

from src.plr_collisions.front import SteadyViewer
from src.plr_collisions.viewer import CollisionView

from ..rooms.machines import STACKER_REACH, STACKER_SEAT
from ..rooms.room import forward
from ..times import g_at, rpm_for, timing
from ..times.motion import plan
from .arm import NAMES, ArmControl, CollisionAhead
from .centrifuge import DOOR_CLOSED, DOOR_OPEN, CentrifugeControl
from .collisions import ArmWatch
from .incubator import IncubatorControl
from .messages import MessageLog, quietly
from .motions import PICTURE, Film, hand_on, play, transport, treat
from .places import STORES
from .robot_gripper import space_outside
from .simulated_room import GRIPPER_BELOW_WRIST, NothingThere, PlaceTaken, SimulatedRoom
from .standins import stand_ins

MARK = "(simulated) "
RAIL_LIMITS, Z_LIMITS = [-1000, 1000], [1.5, 1161.5]    # mm, of our arm; the one recorded in PyLabRobot has no rail and a short column
MOST_TURN = 31                                          # degrees between two of them: a faster rotor would seem to stand or to turn back
# A finger of the PF400 (v23) as PyLabRobot draws it, in its own frame, mm: the end that is screwed on, a bar 7 mm high, and only then the
# part with the two pads, which reaches down. Measured in PyLabRobot's 3D file, a little larger everywhere. Its box alone would be all this at once.
FINGER = [((0, 0, 8.1), (21.5, 11.5, 33.1)), ((21.5, 0, 8.1), (79.5, 11.5, 16)), ((79.5, 0, 0), (120.3, 11.5, 16))]
G = 9810                                                # mm/s²: how things fall
FULLY_SHUT = 2                                          # mm from the end of the jaws' way, as in PyLabRobot's `sense_fully_closed`


class SimulatedMessages(MessageLog):
    mark = MARK


class Simulation:
    """`room` is there as soon as `machines` was called."""

    CANNOT_SHOW = ("Simulated inside PyLabRobot, without mock servers: every machine works. Only the arm stops if it would hit something.\n"
                   "This version cannot show the messages of the machines, a silent machine, or a lost answer.\n"
                   "Times outside can only be compared at the same speed and in the same version; the lower the speed, the closer to a real lab.")
    NOTE = "Simulated inside PyLabRobot, without mock servers."         # for the page

    def __init__(self, report=None, obstacles: dict | None = None, check_collisions: bool = True):
        """`report`: the file for collisions. `obstacles`: name -> (x, y, z, width, depth, height), things in the way."""
        self._report, self._obstacles, self._check = report, obstacles, check_collisions
        self.room: SimulatedRoom | None = None
        self.watch: ArmWatch | None = None
        self._arm: SimulatedArm | None = None

    def machines(self, lab, plates: dict[str, str]) -> dict:
        """All machines, for `Lab.connect`. `plates`: the exact place of each plate at the start."""
        clock = lab.clock
        centrifuge = MicroSpin("centrifuge", host="", backend=TimedCentrifuge(clock))
        self.room = SimulatedRoom(lab.room, {name: TimedIncubator(clock) for name in STORES}, centrifuge, self._obstacles)
        self.watch = ArmWatch(self.room, self._report, lab.trip_of_the_arm) if self._check else None
        for plate, place in plates.items():
            if place != "gone":
                self.room.add(plate, place)
        others = stand_ins("nowhere:0", lab)
        for machine in others.values():
            machine.connect = StandInsInTheRoom(self.room, clock, others, lab.remark).connect
            machine._messages.mark = MARK
        self._arm = SimulatedArm(self.room, clock, self.watch)
        return {"centrifuge": SimulatedCentrifuge(self.room, clock),
                **{name: SimulatedIncubator(name, self.room, clock) for name in STORES},
                "arm": self._arm, **others}

    async def open_viewer(self, *addons) -> CollisionView:
        """PyLabRobot's own 3D picture of the tree, as a web page at `viewer.url`. Collisions are marked in it. End it with
        `await viewer.stop()`."""
        viewer = CollisionView(SteadyViewer(self.room.tree, fs_port=_free_port(), ws_port=_free_port(), open_browser=False))
        if self.watch:
            viewer.found, viewer.say, viewer.step_of = self.watch.findings, self.watch.text, self.watch.step_of
        for addon in addons:                # screen/run_panel.py
            viewer.add(addon)
        await self.room.watch()
        self.room.drop = self._arm.drop
        self._arm.watched = True
        if self.watch:
            self.watch.add_arm(self._arm.device)        # once more: it must know the parts that have come
        with contextlib.redirect_stdout(io.StringIO()):         # it prints its address; who opens the browser does that
            await viewer.start()
        return viewer


# ---- the centrifuge

class SimulatedCentrifuge(CentrifugeControl):
    def __init__(self, room: SimulatedRoom, clock):
        self._room = room
        super().__init__("", clock)

    def _build(self, address: str):
        self._messages = self._room.centrifuge.backend.messages
        return self._room.centrifuge

    async def present(self, bucket: int) -> None:
        self._room.at_door = None
        await super().present(bucket)
        self._room.at_door = f"centrifuge.bucket{bucket}"

    async def spin(self, g: float, duration: float) -> None:
        at_door, self._room.at_door = self._room.at_door, None
        try:
            await super().spin(g, duration)
        except ValueError:              # wrong numbers: the door has not moved
            self._room.at_door = at_door
            raise


class TimedCentrifuge(CentrifugeChatterboxBackend):
    """PyLabRobot's print-only centrifuge, with the times and the limits of a MicroSpin."""

    def __init__(self, clock):
        super().__init__()
        self.messages = SimulatedMessages()
        self._clock, self._times = clock, timing("microspin")
        self._homed = self._open = False
        self.model = self.room = None   # the 3D model and the room around it, from simulated_room.py; without them only the time passes

    async def setup(self):
        await quietly(super().setup(), self.messages.received)

    async def stop(self):
        await quietly(super().stop(), self.messages.received)

    async def request_status(self) -> dict[str, str]:
        """The one line of the machine's report that the control reads."""
        return {"Door Position": str(DOOR_OPEN if self._open else DOOR_CLOSED)}

    async def is_homed(self) -> bool:
        return self._homed

    async def home(self) -> None:
        """PyLabRobot's simulator has no home position, so there is nothing to print."""
        await self._clock.work(self._times["home"])
        self._homed = True

    async def go_to_bucket1(self):
        await self._present(1, super().go_to_bucket1())

    async def go_to_bucket2(self):
        await self._present(2, super().go_to_bucket2())

    async def _present(self, bucket: int, printing) -> None:
        """The door shuts, the rotor turns the bucket to the front, the door opens."""
        await quietly(printing, self.messages.received)
        whole, door = self._times["open"], self._times["door"]
        begin, was_open = self.model.rotor.value if self.model else 0, self._open
        way = ((0 if bucket == 1 else 180) - begin + 180) % 360 - 180

        def draw(t: float) -> None:
            self.model.door.open_to(max((1 - t / door) if was_open else 0, (t - whole + door) / door, 0))
            self.model.rotor.turn_to(begin + way * min(max((t - door) / (whole - 2 * door), 0), 1))
        await self._work(whole, draw)
        self._open = True

    async def _work(self, seconds: float, draw, scenes=None) -> None:
        """Lab time passes, and meanwhile the model moves: `draw(t)` is called again and again with the seconds since the start."""
        await play(self._clock, seconds, draw if self.model else lambda t: None, bool(self.room and self.room.watched), scenes)

    async def spin(self, g: float, duration: float, acceleration: float = 0.5, deceleration: float = 0.5):
        """PyLabRobot's simulator takes any number, and does not know `deceleration`. The real driver refuses what we refuse."""
        if not 1 <= g <= MicroSpinBackend.MAX_G_FORCE:
            raise ValueError(f"g must be in [1, {MicroSpinBackend.MAX_G_FORCE}] \u00d7g, got {g}")
        if duration < 1:
            raise ValueError(f"duration must be at least 1 second, got {duration}")
        await quietly(super().spin(g, duration, acceleration), self.messages.received)
        rpm = rpm_for(round(g))
        shut_door = self._times["door"] if self._open else 0
        speed_up = rpm / (acceleration * self._times["speed_up_rpm_per_s"])
        brake = rpm / (deceleration * self._times["brake_rpm_per_s"])
        whole = shut_door + speed_up + round(duration) + brake

        def draw(t: float) -> None:
            if shut_door:
                self.model.door.open_to(max(1 - t / shut_door, 0))
            now = rpm * max(min((t - shut_door) / speed_up, 1, (whole - t) / brake), 0)
            self.model.rotor.turn_to((self.model.rotor.value + min(now * 6 * PICTURE, MOST_TURN)) % 360)
            self.model.swing_buckets(self.model.swing_at(g_at(now)))
        self._open = False
        await self._work(whole, draw, [(0, shut_door + 1)])         # after that the lid is shut, and there is nothing to see


# ---- the incubators

class SimulatedIncubator(IncubatorControl):
    def __init__(self, name: str, room: SimulatedRoom, clock):
        super().__init__(name, "", clock)
        self._room = room

    def _build(self, plates: dict[int, str]) -> None:
        """The plates are in the room already."""
        self.incubator = self._room.incubators[self.name]
        self._driver = self.incubator.backend
        self._talk = self._driver.messages
        inside = {name: slot for slot, name in plates.items()}
        if self.slots() != inside:
            raise ValueError(f"{self.name}: the slots hold {self.slots()}, not {inside}")
        self._own_slot |= inside

    async def _connect(self) -> None:
        await self.incubator.setup()

    async def _fetch(self, plate) -> None:
        self._room.check_free(self.name, plate.name)
        await self.incubator.fetch_plate_to_loading_tray(plate.name)

    async def _store(self, name: str, site) -> None:
        plate = self.incubator.loading_tray.resource
        if plate is None or plate.name != name:
            raise NothingThere(f"{self.name}: {name} is not at the hand-over place")
        await self.incubator.take_in_plate(site)

    async def _look_first(self) -> None:
        """There is never an old error here."""

    async def _error_in_words(self) -> None:
        """For `read_error`: this machine makes no errors of its own."""

    async def _read_climate(self) -> dict:
        """Nothing: PyLabRobot's simulator says 37.0 degrees for every incubator, also for the cold one."""
        return {"temperature": None, "co2": None, "humidity": None}


class TimedIncubator(IncubatorChatterboxBackend):
    """PyLabRobot's print-only incubator, with the times of a Cytomat 2 C450-LiN."""

    def __init__(self, clock):
        super().__init__()
        self.messages = SimulatedMessages()
        self.model = self.room = None   # the 3D model and the room around it, from simulated_room.py; without them only the time passes
        self._frequency, self._shaking, self._at_work = 0.0, None, False        # Hz of the towers; the task that draws it; a transport runs
        times = timing("cytomat")
        self._clock, self._initialised = clock, False
        self._start = times["initialise"] + times["shaker_initialise"]
        self._carry = 2 * times["travel"] + 4 * times["half_shovel"] + times["gate_wait"] + times["gate"]

    async def setup(self):
        await quietly(super().setup(), self.messages.received)
        if not self._initialised:
            await self._clock.work(self._start)
            self._initialised = True

    async def stop(self):
        if self._shaking:
            self._shaking.cancel()
            self._shaking = None
        await quietly(super().stop(), self.messages.received)

    async def reset_error_register(self) -> None:
        """There is nothing to clear."""

    async def fetch_plate_to_loading_tray(self, plate, **more):
        """Only the names go into the text: PyLabRobot would print the whole description of the plate."""
        await quietly(super().fetch_plate_to_loading_tray(plate.name), self.messages.received)
        await self._transport(plate, plate.parent, "fetch")

    async def take_in_plate(self, plate, site, **more):
        await quietly(super().take_in_plate(plate.name, site.name), self.messages.received)
        await self._transport(plate, site, "store")

    async def _transport(self, plate, site, way: str) -> None:
        """The handler of the model carries the plate. PyLabRobot itself puts it to its new place afterwards."""
        if not self.model:
            await self._clock.work(self._carry)
            return
        place = self.room.name_of(site)
        tower, level = divmod(int(place.split("slot")[1]) - 1, 16)
        before, self._at_work = plate.parent, True
        film = transport(self.model, getattr(self.model, way)(tower + 1, level + 1)).fit(self._carry)
        self.room.leaving(plate.name, self.room.name_of(before))
        try:
            await play(self._clock, self._carry, film.show, self.room.watched, film.scenes())
        except BaseException:
            film.show(self._carry)              # no part of the model stays half-way
            hand_on(plate, before)
            raise
        finally:
            self.room.leaving(plate.name, None)
            self._at_work = False

    async def start_shaking(self, frequency: float = 1.0) -> None:
        """Both towers go round on a small circle. They stand still for every fetch and store, as in the real machine."""
        await quietly(super().start_shaking(frequency), self.messages.received)
        self._frequency = frequency
        if self.model and self.room.watched and not self._shaking:
            self._shaking = asyncio.create_task(self._shake())

    async def stop_shaking(self) -> None:
        await quietly(super().stop_shaking(), self.messages.received)
        self._frequency = 0.0

    async def _shake(self) -> None:
        """Only the picture. The towers stand while the clock stands, and a fast one is drawn slower than it is."""
        before, angle = await self._clock.now(), 0.0
        while self._frequency:
            await asyncio.sleep(PICTURE)
            now = await self._clock.now()
            angle, before = (angle + min((now - before) * self._frequency * 360, MOST_TURN)) % 360, now
            if not self._at_work and self.room.watched:
                for tower in self.model.towers.values():
                    tower.turn_to(angle)
        self._shaking = None
        if not self._at_work:
            for tower in self.model.towers.values():
                tower.stop()


# ---- the arm

class SimulatedArm(ArmControl):
    """PyLabRobot's simulated PF400 does all moves of the joints, and refuses those that would hit its own column.

    It cannot pick or place, it does not know what its jaws hold, and a move takes no time. That is added here.
    """

    def __init__(self, room: SimulatedRoom, clock, watch: ArmWatch | None = None):
        self._tree, self._times, self.watch = room, timing("pf400"), watch
        self._motion = None                     # the move that runs now
        self.watched = False                    # True: somebody looks at the tree, so it follows the arm also in the middle of a move
        super().__init__("", clock, room.room)

    def _build(self, address: str):
        self._messages = SimulatedMessages()
        arm = json.loads(pathlib.Path(RECORDING_PF400).read_text(encoding="utf-8"))
        arm["rail"] = {"soft_limit_range": RAIL_LIMITS}
        arm["arm"]["soft_limits"]["BASE"] = arm["arm"]["hard_limits"]["BASE"] = Z_LIMITS
        arm["arm"]["kinematics"]["gripper_z_offset"] = -GRIPPER_BELOW_WRIST
        with tempfile.TemporaryDirectory() as folder:
            file = pathlib.Path(folder) / "arm.json"
            file.write_text(json.dumps(arm), encoding="utf-8")
            return PreciseFlex400(simulation=True, declared_configuration_json=str(file), name="arm")

    # ---- for the caller; `pick` and `place` are the normal ones

    async def start(self) -> None:
        with self._doing("homing"):
            await self._clock.work(self._times["power_on"] + self._times["home"])
            await self.device.setup(skip_vision_setup=True, with_light_greeting=False)
            hand = self.device.gripper.resource
            for finger in hand.fingers:
                finger.solid_pieces = FINGER            # for the collision check
            self._tree.add_arm(self.device, hand)
            if self.watch:
                self.watch.add_arm(self.device)
            await self._where()
        await self.fold()

    async def place(self, plate: str, spot, grip: str, on_release=None) -> None:
        """PlaceTaken if a plate is there. The arm has not moved then."""
        if spot.name != "waste":
            self._tree.check_free(spot.name, plate)
        await super().place(plate, spot, grip, on_release)

    async def joints(self) -> dict[str, float]:
        """Where the arm is, also in the middle of a move. Empty before `start`."""
        known = self._known
        if self._motion:
            known = dict(zip(NAMES, self._motion.at(await self._clock.now())))
        return {NAMES[axis]: known[axis] for axis in (Axis.RAIL, *NAMES) if axis in known}

    async def stop(self) -> None:
        """A trip that still runs is cancelled, and the arm stops where it is."""
        if self._at_work and self._at_work is not asyncio.current_task():
            self._at_work.cancel()
            await asyncio.wait({self._at_work})
        await self.device.stop(with_light_farewell=False)
        self._state = "not connected"

    # ---- the parts of a trip that are different here

    async def _straight(self, way, points: list[tuple], height: float) -> None:
        """One move after the other: no driver waits between them."""
        for point in points:
            await self._move(self._joints(way.rail, height, point))

    async def _drive(self, limit: str, call, target: dict[Axis, float]) -> None:
        """All moves end here. An empty `target`: the jaws close.

        CollisionAhead if something is in the way: then the arm goes only so far that it does not touch it.

        Not with `call`, the normal command: for the jaws, PyLabRobot's simulator would warn each time that they hold nothing.
        """
        jaws, closing = limit == "jaws", not target
        low, _ = self.device.gripper.jaw_width_range
        goal = {**self._known, **(target or {Axis.GRIPPER: low + 0.5})}         # the driver stops half a mm before the end
        if jaws and not closing:
            self._tree.let_go()                 # as soon as the jaws begin to open
        self._messages.sent(("jaws: " if jaws else "joints: ") + ", ".join(
            f"{NAMES[axis]} {value:.1f}" for axis, value in goal.items() if value != self._known[axis]))
        start = await self._clock.now()

        def motion():
            return plan(self._known.values(), goal.values(), start, self._times["speeds"], self._times["accelerations"],
                        self.device.gripper.default_finger_speed_percent if jaws else self.speed_percent)
        self._motion, hit = motion(), None
        passing = asyncio.create_task(self._clock.work(self._motion.seconds, since=start))
        try:
            await asyncio.sleep(0)              # the clock hears of it first: PyLabRobot computes 10 real ms for every move,
            if self.watch:
                until = goal                    # a plate stops the jaws, so they do not go further than that
                if closing and (width := self._tree.between_jaws(*self._gripper())[1]):
                    until = {**goal, Axis.GRIPPER: width}
                hit = self.watch.look(self._known, until, self._motion, self._state)
            if hit:
                closing = False
                passing.cancel()
                goal = {axis: value + (until[axis] - value) * hit.stop for axis, value in self._known.items()}
                self._motion = motion()
                passing = asyncio.create_task(self._clock.work(self._motion.seconds, since=start))
            if self.watched:
                await self._follow(passing, closing)
            if jaws:                            # and at 200 times speed that is as long as the move itself
                await passing
            if closing:                         # a plate stops the jaws; PyLabRobot's simulator does not know that
                goal[Axis.GRIPPER] = self._tree.grip(*self._gripper()) or goal[Axis.GRIPPER]
            await self.device.arm.move_to_joint_state(goal, close_gripper_without_force_sensing=jaws)
            if goal[Axis.RAIL] != self._known[Axis.RAIL]:
                self._tree.move_arm(goal[Axis.RAIL])
            await passing
            self._known = goal                  # the simulator is always exactly where it was sent
        finally:
            self._motion = None
            passing.cancel()                    # does nothing, unless the move was refused
        if hit:
            raise CollisionAhead(f"Collision: {self.watch.text(hit)}", self.watch.what_to_do(hit))

    async def _follow(self, passing: asyncio.Task, closing: bool) -> None:
        """Stand the arm in the tree where it is now, again and again until the move is over. PyLabRobot's simulator knows only the end."""
        gripper, narrowest = self.device.gripper, 0.0
        if closing:
            narrowest = self._tree.between_jaws(*self._gripper())[1] or 0.0
        while not passing.done():
            now = dict(zip(self._known, self._motion.at(await self._clock.now())))
            self.device.arm.update_joint_state(now)
            gripper.update_width(max(gripper._firmware_units_to_mm(now[Axis.GRIPPER]), narrowest))
            self._tree.move_arm(now[Axis.RAIL])
            await asyncio.wait({passing}, timeout=PICTURE)

    def drop(self, plate, start, end) -> None:
        """The plate falls into the bin, as fast as things fall. Only a picture: nothing waits for it, and it takes no lab time."""
        async def fall():
            share = 0.0
            begin = await self._clock.now()
            with contextlib.suppress(ConnectionError):          # the run is over, and the clock is gone
                while share < 1:
                    self._tree.bin.lies_at(plate, start + (end - start) * share, False)
                    await asyncio.sleep(PICTURE / 2)
                    share = G / 2 * (await self._clock.now() - begin) ** 2 / (start.z - end.z)
        falling = self._falling = asyncio.create_task(fall())       # somebody must keep it, or Python may throw it away
        falling.add_done_callback(lambda _: self._tree.bin.lies_at(plate, end, True))

    def _gripper(self) -> tuple[float, float, float, float]:
        """The middle of the jaws in the room, and where they point."""
        z, shoulder, elbow, wrist, _, rail = self._known.values()
        return forward(rail, z, shoulder, elbow, wrist)

    async def _where(self) -> dict[Axis, float]:
        joints = await self.device.arm.request_joint_state()
        self._known = {axis: joints[axis] for axis in NAMES}
        return self._known

    async def _signs(self) -> tuple[float, bool]:
        width = self._known[Axis.GRIPPER]
        return width, width <= self.device.gripper.jaw_width_range[0] + FULLY_SHUT

    async def _set_speed(self) -> None:
        """Nothing to send: `_drive` reads `speed_percent`."""

    async def _do(self, limit: str, call, *args, **kwargs):
        """Without a time limit: nothing can be silent here."""
        return await call(*args, **kwargs)


# ---- the stand-ins

class StandInsInTheRoom:
    """In the place of the process mocks/standin.py: takes the same commands, and moves the plates in the tree."""

    def __init__(self, room: SimulatedRoom, clock, machines: dict, remark=lambda text: None):
        self._room, self._clock, self._machines, self._remark = room, clock, machines, remark

    async def connect(self) -> "StandInsInTheRoom":
        return self

    async def close(self) -> None:
        pass

    async def call(self, op: str, machine: str, seconds: float = 0, src: str = "", dst: str = "", plate: str = "", place: str = "") -> dict:
        try:
            if op == "carry":
                await self._carry(machine, src, dst, seconds)
            elif op == "work":
                await self._pipette(seconds)
            else:
                await self._clock.work(seconds, scenes=[])
                self._room.add(plate, place)            # "new"
        except (NothingThere, PlaceTaken) as error:
            return {"result": str(error), "stand_in": True}
        return {"result": "done", "stand_in": True}

    async def _pipette(self, seconds: float) -> None:
        """The robot has run the steps already, without time. Now it takes the time, and its channels are seen at work."""
        for plate in self._room.turned_on_the_robot():
            self._remark(f"{plate} stands turned by 180 degrees on the pipetting robot: A1 in your file is H12 of the plate. "
                         "The arm turned it on its way; it depends on the turning place")
        gripper = self._room.gripper
        film = gripper.channels.pipette(self._machines["robot"].commands, seconds) if gripper else Film()
        try:
            await play(self._clock, seconds, film.show, self._room.watched, film.scenes())
        finally:
            film.show(seconds)                  # also after an error: no channel stays half-way

    async def _carry(self, machine: str, src: str, dst: str, seconds: float) -> None:
        """The model of the machine plays it, and then the plate is there."""
        try:
            plate = self._room.check_carry(src, dst)
        except (NothingThere, PlaceTaken):
            await self._clock.work(seconds)     # it takes a machine its time to find out
            raise
        film = self._film(machine, src, dst, plate).fit(seconds)
        self._room.leaving(plate.name, src)
        reach = space_outside(self._room.robot, plate, self._room.nest(dst)) if machine == "robot" else {}
        try:
            with self._room.filled(reach):      # the arm must not come there
                await play(self._clock, seconds, film.show, self._room.watched, film.scenes())
        finally:
            film.show(seconds)                  # also after an error: no part of a model stays half-way
            self._room.leaving(plate.name, None)
        self._room.arrive(plate, dst)

    def _film(self, machine: str, src: str, dst: str, plate) -> Film:
        room, model = self._room, self._room.models.get(machine)
        if machine == "freezer":
            slot, storing = next((int(place.split("slot")[1]), place == dst) for place in (src, dst) if "slot" in place)
            return transport(model, model.store(slot) if storing else model.fetch(slot))
        if machine == "stacker":
            stack = (int(src.split("stack")[-1]) - 1) % 4 + 1
            return transport(model, model.fetch(stack, -STACKER_REACH, STACKER_SEAT, room.nest(dst)))
        if src == f"{dst}.inside":              # it worked on the plate, and hands it out again
            return treat(machine, model, self._machines[machine].state()["state"])
        if machine == "robot":                  # with its own gripper
            return room.gripper.carry(plate, room.nest(dst)) if room.gripper else Film()
        return Film()


# ---- small helpers

def _free_port() -> int:
    """The viewer wants to know its ports before it opens them."""
    with socket.socket() as door:
        door.bind(("127.0.0.1", 0))
        return door.getsockname()[1]
