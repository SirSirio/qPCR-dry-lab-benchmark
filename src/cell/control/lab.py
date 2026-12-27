"""The lab, as an experiment sees it: move plates, spin them, wait, do things side by side.

    lab = await Lab.connect("g", addresses, clock_port, {"P1": "incubator"}, "runs/1/journal.jsonl")
    await lab.move("P1", "centrifuge.bucket1")
    await lab.centrifuge.spin(g=300, duration=300)
    await lab.move("P1", "incubator")
    await lab.close()

What `move` does, in this order:

    check       is there such a plate and such a place, and can the arm get there? If not: PlaceError
    reserve     all places of the whole trip in one step, see locks.py
    bring       the incubator puts the plate on its shelf, or the centrifuge opens its door
    carry       the arm takes the plate and puts it down, if needed over a turning place. In room F the pipetting
                robot does the last step to the camera reader, or the first one away from it
    store       the incubator takes it in

Before and after every act there is a line in the journal, see journal.py. If a machine reports an error, the
plate is `uncertain` between two places, both stay blocked, and the error goes up to the experiment.
"""

import asyncio
import inspect
import logging
import math

from ..clock.client import Clock, ClockSync
from ..rooms.room import Room
from .arm import ArmControl, CollisionAhead, EmptyGrip, NotReady
from .centrifuge import CentrifugeControl
from .incubator import ErrorNotCleared, IncubatorControl
from .journal import Journal
from .locks import Locks
from .places import STORES, Blocked, PlaceError, any_place, hand_over, is_bucket, is_inside, room_place, start_places
from .standins import CameraReader, Capper, Freezer, Robot, Sealer, Stacker, Tecan, check_not_in_steps, stand_ins

MINUTES_ALLOWED = 30            # outside the incubator, for every plate
ADDRESSES = ("microspin", "incubator", "cold", "arm", "standins")       # the names in machines.json
DOOR = "centrifuge"             # both buckets are behind one door, so it is reserved like a place


class NoSuchMachine(RuntimeError):
    """The lab was connected without this machine."""


class Lab:
    """Use `await Lab.connect(...)`. `changed` is a list of functions; each is called with every new line of the journal.

    `rehearsal` is True while an experiment is only tried out to make the list of its steps: `if not lab.rehearsal: write_my_results()`.
    """

    rehearsal = False

    def __init__(self, room: Room, clock: Clock, watch, machines: dict, journal_path, minutes_allowed: float = MINUTES_ALLOWED):
        """`watch` tells the lab time at once, without `await`: the journal must not wait between two lines."""
        self.room, self.clock = room, clock
        self.machines = machines            # name -> its control: "arm", "incubator", "cold", "centrifuge", ...
        self.changed: list = []
        self.alarms: list[str] = []
        self.remarks: list[str] = []        # what a real lab would not like, although the run goes on
        self.on_remark = lambda text: None  # hears each new one, while the step that it belongs to still runs
        self.locks = Locks(clock, plate_at=lambda place: self._plates.at(place), blocked=self._why_blocked)
        self._watch, self._heard = watch, 0.0
        self._journal = Journal(journal_path)
        self._plates = self._journal.plates
        self._minutes_allowed = minutes_allowed
        self._moving: dict[str, str] = {}   # plate -> "incubator to tecan"; also while it waits for its turn
        self._spinning = ""
        self._arm_error = ""                # after an error the arm stays where it is, and nobody uses it
        self._tasks: set[asyncio.Task] = set()      # those of the experiment: the first one, and the children of `together`

    # ---- start and end

    @classmethod
    async def connect(cls, room: str, addresses: dict[str, str], clock_port: int, plates: dict[str, str],
                      journal_path, minutes_allowed: float = MINUTES_ALLOWED, more_machines=None) -> "Lab":
        """`addresses`: name in machines.json -> address. A machine that is not there is left out.

        `plates`: name -> where it stands at the start, see `start_places`.
        `more_machines(lab, plates)` gives machines without an address, as {name: control}: see simulated.py.

        Run the experiment in the same task: this one takes part in the clock from now on. If it only waited for
        another task, the clock would think that it is busy, and would never jump over a long sleep.
        """
        if unknown := set(addresses) - set(ADDRESSES):
            raise ValueError(f"unknown machines: {', '.join(sorted(unknown))}. There are: {', '.join(ADDRESSES)}")
        version = Room.load(room)
        plates = start_places(version, plates)          # mistakes show before anything is connected
        clock = await Clock.connect(clock_port, "lab")
        machines = {}
        if "microspin" in addresses:
            machines["centrifuge"] = CentrifugeControl(addresses["microspin"], clock)
        for name in STORES:
            if name in addresses:
                machines[name] = IncubatorControl(name, addresses[name], clock)
        if "arm" in addresses:
            machines["arm"] = ArmControl(addresses["arm"], clock, version)
        watch = ClockSync.connect(clock_port, "journal")
        try:
            lab = cls(version, clock, watch, machines, journal_path, minutes_allowed)
        except BaseException:
            watch.close()
            await clock.close()
            raise
        if "standins" in addresses:
            machines.update(stand_ins(addresses["standins"], lab))
        try:
            if more_machines:
                machines.update(more_machines(lab, plates))
            await lab.start(plates)
        except BaseException:
            await lab.close()
            raise
        return lab

    async def start(self, plates: dict[str, str]) -> None:
        """Write down where the plates are, and start all machines side by side."""
        await self.clock.join()             # the task that runs the experiment takes part in the clock
        self._tasks.add(asyncio.current_task())
        for plate, place in plates.items():
            self._write("appeared", plate, at=place)
        starts = [machine.start(self._slots(name, plates)) if name in STORES else machine.start()
                  for name, machine in self.machines.items()]
        for result in await asyncio.gather(*starts, return_exceptions=True):
            if isinstance(result, BaseException):
                raise result

    async def close(self) -> None:
        """End all connections. The machines themselves are not told anything."""
        results = await asyncio.gather(*(machine.stop() for machine in self.machines.values()), return_exceptions=True)
        await self.clock.close()
        self._watch.close()
        self._journal.close()
        for name, result in zip(self.machines, results):
            if isinstance(result, Exception):       # often because the machine is gone already
                logging.warning("%s: could not be closed properly: %r", name, result)

    @staticmethod
    def _slots(store: str, plates: dict[str, str]) -> dict[int, str]:
        return {int(place.split("slot")[1]): plate for plate, place in plates.items() if place.startswith(f"{store}.slot")}

    # ---- the machines

    @property
    def arm(self) -> ArmControl:
        return self._machine("arm")

    @property
    def incubator(self) -> IncubatorControl:
        return self._machine("incubator")

    @property
    def cold(self) -> IncubatorControl:
        return self._machine("cold")

    @property
    def centrifuge(self) -> "Centrifuge":
        self._machine("centrifuge")
        return Centrifuge(self)

    @property
    def camera_reader(self) -> CameraReader:
        return self._machine("camera_reader")

    @property
    def tecan(self) -> Tecan:
        return self._machine("tecan")

    @property
    def sealer(self) -> Sealer:
        return self._machine("sealer")

    @property
    def capper(self) -> Capper:
        return self._machine("capper")

    @property
    def freezer(self) -> Freezer:
        return self._machine("freezer")

    @property
    def stacker(self) -> Stacker:
        return self._machine("stacker")

    @property
    def robot(self) -> Robot:
        return self._machine("robot")

    def _machine(self, name: str):
        if name not in self.machines:
            raise NoSuchMachine(f"this lab runs without the machine {name!r}: it got no address")
        return self.machines[name]

    # ---- what an experiment can ask

    def where(self, plate: str) -> str:
        """The exact place: "incubator.slot3", "tecan", "arm", "gone", or "uncertain: A or B"."""
        self._check_known(plate)
        return self._plates.where(plate)

    def now(self) -> float:
        """Lab time in seconds, since the start."""
        return self._now()

    def minutes_outside(self, plate: str) -> float:
        """Lab minutes since it left the incubator or the cold store; 0 inside. A new plate counts from its first moment."""
        self._check_known(plate)
        return self._plates.minutes_outside(plate, self._now())

    def longest_outside(self, plate: str) -> float:
        """Lab minutes of its longest trip until now."""
        self._check_known(plate)
        return self._plates.longest_outside(plate, self._now())

    # ---- what an experiment can do

    async def move(self, plate: str, to: str) -> None:
        """Bring a plate to a place, for example "tecan" or "incubator" (the machine chooses the slot).

        If the plate is there already, nothing happens. If another plate is there, wait until it has gone;
        PlaceError if nobody is left who could move it away. That always comes before anything moves.
        """
        check_not_in_steps()
        target = self._check_target(plate, to)
        start = self._plates.places(plate)[0]
        if _is_there(start, target):
            return
        self._check_can_leave(plate, start)
        options = self._places_needed(plate, start, target)
        self._moving[plate] = f"{hand_over(start)} to {target}"
        try:
            async with self.locks.take(plate, options, f"go to {target}", self._deadline(plate)) as reserved:
                await self.to_the_end(self._trip(plate, start, target, reserved))
        finally:
            del self._moving[plate]

    async def sleep(self, seconds: float) -> None:
        """Wait this long from now: `await lab.sleep(10 * 60)`. For a fixed time of the run, use `sleep_until`."""
        _check_seconds("sleep", seconds)
        await self.sleep_until(self._now() + seconds)

    async def sleep_until(self, t: float) -> None:
        """Wait until lab time t, in seconds since the start: "8 hours after the start". To wait "10 minutes", use `sleep`."""
        _check_seconds("sleep_until", t)
        check_not_in_steps()
        if not self.clock.takes_part(asyncio.current_task()) and any(map(self.clock.takes_part, self._tasks)):
            raise PlaceError("the lab clock cannot jump over this sleep, so it would last for real hours. "
                             "Use `lab.together(...)`, not `asyncio.gather` or a task of your own")
        await self.locks.all_back()
        await self.clock.sleep_until(t)

    async def together(self, *coroutines) -> list:
        """Do several things side by side, and return their results. Use this and not `asyncio.gather`.

            await lab.together(one_plate(lab, "P1"), one_plate(lab, "P2"))

        If one fails, the others stop as soon as it is safe: a move or a spin that has begun is finished
        first, one that still waits for its turn does not begin. Then the first error goes up. A `Blocked` counts
        only if there is nothing else: it follows from another error, and may still be heard before that one.
        """
        if not all(map(inspect.iscoroutine, coroutines)):
            for given in coroutines:
                for call in given if isinstance(given, (list, tuple)) else [given]:
                    if inspect.iscoroutine(call):
                        call.close()            # otherwise Python says that an `await` is missing
            raise TypeError("together needs calls without `await`, and no list: "
                            "lab.together(lab.move(...), lab.move(...)). For a list, write a star: lab.together(*moves)")
        if not coroutines:
            return []
        errors, left = [], len(coroutines)

        async def child(coroutine):
            self._tasks.add(asyncio.current_task())
            try:
                await self.clock.join()
                return await coroutine
            except asyncio.CancelledError as stop:
                if stop.__cause__:                  # its last act was finished, and failed: see `to_the_end`
                    errors.append(stop.__cause__)
                raise
            except Exception as error:
                errors.append(error)
                raise
            finally:
                self._tasks.discard(asyncio.current_task())
                await self.locks.all_back()

        def ended(task: asyncio.Task) -> None:
            nonlocal left
            left -= 1
            if left:                            # the last one hands over to this task, which goes on now
                self.locks.running -= 1
                self.locks.look_again()

        tasks = [asyncio.create_task(child(coroutine)) for coroutine in coroutines]
        self.locks.running += len(tasks) - 1    # this task only waits
        self.locks.together += 1
        for task in tasks:
            task.add_done_callback(ended)
        try:
            await self.clock.leave()
            await asyncio.wait(tasks, return_when=asyncio.FIRST_EXCEPTION)
        finally:
            for task in tasks:
                task.cancel()                   # does nothing to those that are done
            await asyncio.wait(tasks)
            for coroutine in coroutines:
                coroutine.close()               # does nothing, unless one was stopped before it began
            self.locks.together -= 1
            await self.clock.join()
        if errors:
            raise next((error for error in errors if not isinstance(error, Blocked)), errors[0])
        return [task.result() for task in tasks]

    # ---- for the machines without a mock server (standins.py)

    def hold(self, *places: str, until_empty: bool = False):
        """Keep the arm and all others away from these places while a machine works there:

            async with lab.hold("tecan"):
                ...

        Waits for a move that is on its way there or away. A plate may stand there; nobody can fetch it meanwhile.
        With `until_empty`, wait also until somebody has fetched it. "robot" is no place, but the name of a machine:
        it is reserved like one, so that each machine does one thing at a time.
        """
        names = {place if place in self.machines else any_place(self.room, place) for place in places}
        plates = [plate for plate in map(self._plates.at, sorted(names)) if plate]
        deadline = min(map(self._deadline, plates), default=math.inf)
        machine = places[0].split(".")[0]
        return self.locks.take(f"the {machine}", [names], f"work at {', '.join(sorted(names))}", deadline,
                               may_be_occupied=not until_empty)

    async def carried_by_machine(self, plate: str, start: str, target: str, order) -> None:
        """`await order(plate)`: a machine brings the plate from `start` to `target`. The places must be held.

        With a line in the journal before and after it. If it fails, the plate is uncertain between the two places.
        """
        try:
            await self._by_machine(plate, start, target, order)
        except BaseException as error:
            self._note_error(plate, error)
            raise

    def plate_at(self, place: str) -> str | None:
        """The plate that stands there, or that perhaps does."""
        return self._plates.at(place) or self._plates.perhaps_at(place)

    async def to_the_end(self, act):
        """Finish `act` even if this task is stopped meanwhile: no plate may hang half-way. Then the task stops."""
        act = asyncio.create_task(act)
        try:
            return await asyncio.shield(act)
        except asyncio.CancelledError:
            await asyncio.wait({act})
            raise asyncio.CancelledError() from (None if act.cancelled() else act.exception())     # see `together`

    def record(self, plate: str, place: str, **facts) -> None:
        """The program believes from now on that the plate is there. `facts` go into the journal."""
        self._check_known(plate)
        place = any_place(self.room, place)
        self._check_free(plate, place)
        self._write("placed", plate, at=place, **facts)

    def new_plate(self, plate: str, place: str) -> None:
        """A plate that was not in the lab before."""
        if plate in self._plates.names():
            raise PlaceError(f"there is a plate {plate} already: {self.where(plate)}")
        place = any_place(self.room, place)
        self._check_free(plate, place)
        self._write("appeared", plate, at=place)

    def uncertain(self, plate: str, a: str, b: str, error: BaseException | str) -> None:
        """After a failed act: the plate is at `a` or at `b`. It cannot move, and both places are blocked."""
        self._check_known(plate)
        self._write("uncertain", plate, places=[a, b])
        self._note_error(plate, error)

    # ---- for the page

    async def state(self) -> dict:
        """All that the page may show, and all that this program knows."""
        clock = await self.clock.state()
        return {
            "time": clock["time"], "speed": clock["speed"], "paused": clock["paused"],
            "rate": clock.get("rate", 0 if clock["paused"] else clock["speed"]),
            "room": self.room.version, "alarms": list(self.alarms), "step": self._step(),
            "arm": await self._arm_joints(),
            "plates": {plate: {"place": self._plates.where(plate), "certain": self._plates.is_certain(plate),
                               "minutes_outside": self._plates.minutes_outside(plate, clock["time"])}
                       for plate in self._plates.names()},
            "machines": {name: self._machine_state(machine.state()) for name, machine in self.machines.items()}}

    def _step(self) -> str:
        """What happens now, in one sentence. Plates that wait for their turn are not in it."""
        moves = [f"{plate}: {way}" for plate, way in self._moving.items() if self.locks.has_places(plate)]
        return "; ".join(moves + ([self._spinning] if self._spinning else []))

    async def _arm_joints(self) -> dict | None:
        """None without an arm, or before it has said where it is."""
        joints = await self.machines["arm"].joints() if "arm" in self.machines else {}
        if not joints:
            return None
        return {**joints, "jaws": {"width": joints["jaws"], "holds": self._plates.at("arm")}}

    @staticmethod
    def _machine_state(state: dict) -> dict:
        shown = {key: state[key] for key in ("state", "last_messages", "door") if key in state}
        return {"stand_in": state.get("stand_in", False), **shown}

    def trip_of_the_arm(self) -> str:
        """The plate that has the arm, and its whole way: "P1: incubator to tecan". Empty if there is none."""
        plate = self.locks.owner("arm")
        return f"{plate}: {self._moving[plate]}" if plate in self._moving else ""

    # ---- checks: a mistake in an experiment must show before anything moves

    def _check_known(self, plate: str) -> None:
        if plate not in self._plates.names():
            raise PlaceError(f"there is no plate {plate!r}. Plates: {', '.join(self._plates.names()) or 'none'}")

    def _check_target(self, plate: str, to: str) -> str:
        """The one name of the target, if this plate may be moved at all."""
        self._check_known(plate)
        if plate in self._moving:
            raise PlaceError(f"{plate} cannot go to {to}: it is on its way already, {self._moving[plate]}")
        if not self._plates.is_certain(plate):
            raise Blocked(f"{plate} cannot go to {to}: it is not certain where it is ({self.where(plate)})")
        if is_inside(to) and hand_over(to) != to:
            if to == self.where(plate):
                return hand_over(to)
            raise PlaceError(f"{plate} cannot go to {to}: say {hand_over(to)!r}, the machine chooses the slot")
        try:
            return room_place(self.room, to)
        except PlaceError as error:
            raise PlaceError(f"{plate} cannot go to {to}: {error}") from None

    def _check_can_leave(self, plate: str, place: str) -> None:
        if place == "gone":
            raise PlaceError(f"{plate} cannot be moved: it is in the waste bin")
        if place == "arm":
            raise Blocked(f"{plate} cannot be moved: it hangs in the jaws since an error. {self._arm_error}")
        if is_inside(place) and hand_over(place) == place:
            raise PlaceError(f"{plate} cannot be moved: it is inside a machine ({place}), which must hand it out first")

    def _check_free(self, plate: str, place: str) -> None:
        other = self.plate_at(place)
        if place != "gone" and other not in (None, plate):
            raise PlaceError(f"{plate} cannot be at {place}: {other} is there ({self.where(other)})")

    def _why_blocked(self, place: str) -> str | None:
        if place == "arm" and self._arm_error:
            return f"the arm has stopped: {self._arm_error}"
        if plate := self._plates.perhaps_at(place):
            return f"{plate} may be there ({self.where(plate)})"
        return None

    # ---- the way of a plate

    def _places_needed(self, plate: str, start: str, target: str) -> list[set[str]]:
        """All places that this trip touches. With a turning place there are several sets, the shortest way first."""
        begin = hand_over(start)
        needed = {begin, target} - {"waste"}            # the waste bin takes any number of plates
        for place in (begin, target):
            if place in STORES:
                self._machine(place)
        if is_bucket(begin) or is_bucket(target):
            self._machine("centrifuge")
            needed.add(DOOR)
        fetch, bring = self._arms_end(begin), self._arms_end(target)
        if (fetch, bring) != (begin, target):
            needed |= {fetch, bring, "robot"}
        if fetch == bring:                              # for example, it stands on the shelf of its incubator
            return [needed]
        self._check_arm()
        first, last = self._sides(plate, fetch), self._grips(bring)
        if first & last:
            return [needed]
        turns = [spot.name for spot in self.room.turning_places() if spot.name not in needed]
        turns.sort(key=lambda turn: self._rail_travel(first, fetch, turn) + self._rail_travel(last, turn, bring))
        return [needed | {turn} for turn in turns]

    def _arms_end(self, place: str) -> str:
        """Where the arm takes or brings the plate. In room F it does not reach the camera reader: there the
        pipetting robot's own gripper brings plates from "robot.in" and back."""
        by_robot = place == "camera_reader" and "robot" in self.machines and not self.room.spot(place).grips
        return "robot.in" if by_robot else place

    def _rail_travel(self, sides: set[str], a: str, b: str) -> float:
        """The shortest way along the rail, in mm. This is what costs time; the rest of a trip is always the same."""
        return min(abs(one.rail - other.rail) for grip in sides & self._grips(a) & self._grips(b)
                   for one in self.room.spot(a).grips[grip] for other in self.room.spot(b).grips[grip])

    def _check_arm(self) -> None:
        self._machine("arm")
        if self._arm_error:
            raise Blocked(f"the arm has stopped: {self._arm_error}")

    def _grips(self, place: str) -> set[str]:
        """The sides by which the arm can hold a plate there."""
        grips = self.arm.grips(self.room.spot(place))
        if not grips:
            raise PlaceError(f"the arm cannot reach {place} in room {self.room.version}")
        return grips

    def _sides(self, plate: str, place: str) -> set[str]:
        """The sides by which the arm can take this plate there.

        At a turning place it comes from two directions, one for each pair of sides. At the rescue place it always comes
        from the same one, so only the sides fit by which it put the plate down. A plate that somebody else put there
        lies for the short sides.
        """
        grips, spot = self._grips(place), self.room.spot(place)
        along_the_room = {way.inward[0] != 0 for grip in grips for way in spot.grips[grip]}
        if len(grips) > 1 and len(along_the_room) == 1:
            return {self._plates.grip(plate) or "short"}
        return grips

    async def _trip(self, plate: str, start: str, target: str, reserved) -> None:
        """All acts of a move. The places are reserved."""
        begin = hand_over(start)
        fetch, bring = self._arms_end(begin), self._arms_end(target)
        slot = self._free_slot(plate, target) if target in STORES else None
        if fetch != bring:
            self._check_arm()               # it may have stopped while we waited
        try:
            await self._open_door(begin if is_bucket(begin) else target)
            if start != begin:
                await self._by_machine(plate, start, begin, self._machine(begin).fetch)
            if begin != fetch:
                await self._by_robot(plate, begin, fetch, reserved)
            if fetch != bring:
                async with self.locks.take(plate, [{"arm"}], f"be carried to {target}", self._deadline(plate)):
                    await self._by_arm(plate, fetch, bring, reserved)
            if bring != target:
                await self._by_robot(plate, bring, target, reserved)
            if slot:
                await self._by_machine(plate, target, slot, self._machine(target).store)
        except Blocked:                     # the arm has stopped while this plate waited for it
            raise
        except BaseException as error:
            self._note_error(plate, error)
            raise

    def _free_slot(self, plate: str, store: str) -> str:
        try:
            return f"{store}.slot{self._machine(store).slot_for(plate)}"
        except ValueError as error:
            raise PlaceError(f"{plate} cannot go to {store}: {error}") from None

    async def _open_door(self, place: str) -> None:
        if is_bucket(place):
            await self._machine("centrifuge").present(int(place[-1]))

    async def _by_machine(self, plate: str, start: str, target: str, order) -> None:
        """The incubator fetches or stores."""
        async def act(done):
            await order(plate)
            await done()
        await self._act(plate, start, target, act)

    async def _by_robot(self, plate: str, start: str, target: str, reserved) -> None:
        """The pipetting robot's own gripper. Afterwards others may use the robot and the place that the plate has left."""
        await self._by_machine(plate, start, target, lambda plate: self.robot.bring("carrying", plate, start, target))
        self.locks.free(reserved, start, "robot")

    async def _by_arm(self, plate: str, begin: str, target: str, reserved) -> None:
        """Carry it, over the reserved turning place if there is one. The arm is ours."""
        turn = next((spot.name for spot in self.room.turning_places() if spot.name in reserved.places - {begin, target}), None)
        try:
            sides = self._sides(plate, begin)
            if turn:
                grip = min(sides)
                await self._take(plate, begin, grip)
                self._left(begin, target, reserved)
                await self._put(plate, turn, grip)
                grip = min(self._grips(target))
                await self._take(plate, turn, grip)
                self.locks.free(reserved, turn)
            else:
                grip = min(sides & self._grips(target))
                await self._take(plate, begin, grip)
                self._left(begin, target, reserved)
            if is_bucket(begin):
                await self._open_door(target)           # it could not open before: the other bucket was at the door
            await self._put(plate, target, grip)
        except EmptyGrip:
            raise                                       # the arm is folded and can go on
        except BaseException as error:
            self._arm_error = _text(error)
            raise

    def _left(self, begin: str, target: str, reserved) -> None:
        """The plate has left, and the arm is out of the way: others may use the place, and close the door."""
        self.locks.free(reserved, begin)
        if is_bucket(begin) and not is_bucket(target):
            self.locks.free(reserved, DOOR)

    async def _take(self, plate: str, place: str, grip: str) -> None:
        await self._act(plate, place, "arm", lambda done: self.arm.pick(plate, self.room.spot(place), grip, done))

    async def _put(self, plate: str, place: str, grip: str) -> None:
        await self._act(plate, "arm", place, lambda done: self.arm.place(plate, self.room.spot(place), grip, done), grip=grip)

    async def _act(self, plate: str, start: str, target: str, act, **facts) -> None:
        """One physical act with its lines in the journal. `act` awaits the function it gets as soon as it is certain
        that the plate has changed its place. `facts` go into the line "placed"."""
        async def done():
            if target == "arm":
                self._write("in_hand", plate, **{"from": start})
            else:
                self._write("placed", plate, at="gone" if target == "waste" else target, **facts)

        self._write("planned", plate, **{"from": start, "to": target})
        try:
            await act(done)
        except BaseException as error:
            if self._plates.places(plate) == [start]:       # else it was done, and the error came after it
                if isinstance(error, EmptyGrip):
                    # The jaws are empty, so it is not in the hand. It fell, or it stands crooked at the place.
                    places = [target if start == "arm" else start, "lost"]
                elif isinstance(error, (ErrorNotCleared, CollisionAhead)) or (isinstance(error, NotReady) and target == "arm"):
                    raise       # the machine was sent nothing, or the arm has stopped in time: the plate has not changed its place
                else:
                    places = [start, target]
                self._write("uncertain", plate, places=places)
            raise

    # ---- spinning

    async def spin(self, g: float, duration: float) -> None:
        """What `lab.centrifuge.spin` does."""
        self._check_buckets()
        plates = [plate for place in self.room.places() if is_bucket(place) and (plate := self._plates.at(place))]
        deadline = min(map(self._deadline, plates), default=math.inf)
        async with self.locks.take("the centrifuge", [{DOOR}], "spin", deadline):
            self._check_buckets()               # a move that was on its way may have failed
            await self.to_the_end(self._spin(g, duration))

    async def _spin(self, g: float, duration: float) -> None:
        plates = {place: plate for place in self.room.places() if is_bucket(place) and (plate := self._plates.at(place))}
        self._spinning = f"centrifuge: {', '.join(plates.values()) or 'empty'}, {g:g} g for {duration:g} s"
        self._write("spin", None, plates=plates, g=g, duration=duration)
        if len(plates) == 1:
            [plate] = plates.values()
            self._remark(f"The centrifuge is out of balance: only {plate} is in it. A real one would shake, or stop. "
                         "Put a plate of the same weight into the other bucket")
        try:
            await self._machine("centrifuge").spin(g, duration)
            self._write("spun", None, plates=plates, g=g, duration=duration)
        except BaseException as error:
            self._note_error(None, error)
            raise
        finally:
            self._spinning = ""

    def _check_buckets(self) -> None:
        if self._arm_error:                 # perhaps it stands in the door
            raise Blocked(f"the centrifuge cannot spin, because the arm has stopped: {self._arm_error}")
        for place in filter(is_bucket, self.room.places()):
            if why := self._why_blocked(place):
                raise Blocked(f"the centrifuge cannot spin: {why}")

    # ---- small helpers

    def _write(self, kind: str, plate: str | None, **facts) -> None:
        """One line in the journal; then all who wait for a place or for news look again."""
        line = self._journal.write(self._now(), kind, plate, **facts)
        self.locks.look_again()
        for tell in self.changed:
            try:
                tell(line)
            except Exception:           # a mistake in the page must not stop the arm
                logging.exception("a listener to the journal failed")

    def _remark(self, text: str) -> None:
        if text not in self.remarks:
            self.remarks.append(text)
        self.on_remark(text)

    def _note_error(self, plate: str | None, error: BaseException | str) -> None:
        self._write("error", plate, error=_text(error))
        self.alarms.append(f"{plate} ({self.where(plate)}): {_text(error)}" if plate else f"Centrifuge: {_text(error)}")

    def _now(self) -> float:
        try:
            self._heard = self._watch.now()
        except ConnectionError:         # the clock is gone. The next command will fail, and that must still be written
            pass
        return self._heard

    def _deadline(self, plate: str) -> float:
        """Lab time when it should be inside again."""
        since = self._plates.outside_since(plate)
        return math.inf if since is None else since + 60 * self._minutes_allowed


class Centrifuge:
    """`lab.centrifuge`: the machine as an experiment may use it. The door belongs to `lab.move`."""

    def __init__(self, lab: Lab):
        self._lab = lab

    async def spin(self, g: float, duration: float) -> None:
        """`duration` is the time at full speed, in seconds. Waits for plates that are on their way in or out.

        PlaceError if it is not certain whether a plate is in a bucket.
        """
        await self._lab.spin(g, duration)

    def state(self) -> dict:
        return self._lab.machines["centrifuge"].state()


def _is_there(start: str, target: str) -> bool:
    """Is a plate at `start` where the experiment wants it? "incubator" means inside it, in any slot."""
    if target in STORES:
        return is_inside(start) and hand_over(start) == target
    return start == ("gone" if target == "waste" else target)


def _check_seconds(method: str, value) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value < math.inf:
        raise ValueError(f"{method} needs a number of lab seconds, 0 or more, not {value!r}")


def _text(error: BaseException | str) -> str:
    return str(error) or type(error).__name__
