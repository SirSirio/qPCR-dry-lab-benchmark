"""The machines that have no mock server yet, as an experiment uses them.

    await lab.move("P1", "tecan")
    await lab.tecan.measure("P1")

They take lab time and move plates, and that is all: no measured values, no faults. A method waits until the
machine and its hand-over place are free, and keeps the arm away while it works. The plate must be there already:
if it is not, as far as the program knows, the method raises WrongPlace and nothing moves.
"""

import contextvars
import itertools
import json
import pathlib

from ..net import JsonClient
from .limits import within
from .messages import MessageLog
from .pipetting import COMMANDS_PER_PLATE, Pipetting
from .places import PlaceError

TIMES = json.loads((pathlib.Path(__file__).parent / "standins.json").read_text(encoding="utf-8"))
SPARE = 300                 # lab seconds a command may take longer than planned; generous, as in centrifuge.py

FREEZER_SLOTS = [f"freezer.slot{k}" for k in range(1, 45)]      # estimate: from the model name STX44
DECK = [f"robot.deck{k}" for k in range(1, 6)]                  # estimate: one plate carrier


class WrongPlace(PlaceError):
    """The plate is not where the machine needs it. Nothing was sent to the machine."""


IN_STEPS = contextvars.ContextVar("in_steps", default=False)    # also True in all tasks that the steps start


def check_not_in_steps() -> None:
    """The steps of `pipette` keep the robot busy. If they waited for something in the lab, they could wait for themselves."""
    if IN_STEPS.get():
        raise PlaceError("the robot is busy with the steps of `pipette`; call this before or after them")


class StandInError(RuntimeError):
    """The machine could not do it. The text has its own words."""


class StandIn:
    """What all of them have in common. `address` is "HOST:PORT", from machines.json."""

    name = ""

    def __init__(self, address: str, lab):
        self._port, self._lab = int(address.rsplit(":", 1)[1]), lab
        self._connection: JsonClient | None = None
        self._state, self._messages = "not connected", MessageLog()
        self._times = {job: entry["value"] for job, entry in TIMES[self.name].items()}

    async def start(self) -> None:
        self._connection = await self.connect()
        self._state = "ready"

    async def connect(self) -> JsonClient:
        """simulated.py puts its own in this place: there the stand-ins have no process."""
        return await JsonClient.connect(self._port)

    async def stop(self) -> None:
        """End the connection. A machine that still works finishes its command."""
        if self._connection:
            await self._connection.close()
        self._state = "not connected"

    def state(self) -> dict:
        """What the program knows. It is our own record: nothing is asked."""
        return {"state": self._state, "stand_in": True, "last_messages": self._messages.lines()}

    async def bring(self, doing: str, plate: str, start: str, target: str, seconds: float) -> None:
        """Only the command: whoever calls this has reserved the places and writes the journal."""
        await self._timed(f"{doing} {plate}", seconds, self._send("carry", src=start, dst=target, seconds=seconds))

    async def _carry(self, doing: str, plate: str, start: str, target: str, seconds: float) -> None:
        """The same with the journal. Once begun, it is finished even if the experiment stops."""
        async def order(plate):
            await self.bring(doing, plate, start, target, seconds)
        await self._lab.to_the_end(self._lab.carried_by_machine(plate, start, target, order))

    async def _treat(self, doing: str, plate: str, seconds: float) -> None:
        """The plate goes inside, is worked on, and comes back to the same place."""
        async def in_and_out():
            await self._carry(doing, plate, self.name, inside, 0)
            await self._carry(doing, plate, inside, self.name, seconds)
        inside = f"{self.name}.inside"
        async with self._lab.hold(self.name):
            self._expect(plate, self.name)
            await self._lab.to_the_end(in_and_out())

    def _expect(self, plate: str, place: str) -> None:
        if (believed := self._lab.where(plate)) != self._lab.room.canonical(place):
            raise WrongPlace(f"plate {plate} must be at {place}, but it is at {believed}")

    def _first_free(self, places: list[str], plate: str) -> str:
        free = next((place for place in places if self._lab.plate_at(place) is None), None)
        if free is None:
            there = ", ".join(self._lab.plate_at(place) for place in places)
            raise WrongPlace(f"plate {plate} finds no free place in the {self.name}: {there} are there")
        return free

    async def _timed(self, doing: str, seconds: float, work):
        self._state = doing
        try:
            result = await within(self._lab.clock, seconds + SPARE, f"the {self.name}, {doing},", work)
        except BaseException:
            self._state = f"failed: {doing}"
            raise
        self._state = "ready"
        return result

    async def _send(self, op: str, **fields) -> None:
        self._messages.sent(json.dumps({"op": op, "machine": self.name, **fields}))
        answer = await self._connection.call(op, machine=self.name, **fields)
        self._messages.received(json.dumps(answer))
        if answer["result"] != "done":
            raise StandInError(f'the {self.name}, {self._state}, answered "{answer["result"]}"')


class CameraReader(StandIn):
    name = "camera_reader"

    async def picture(self, plate: str) -> None:
        """Photograph all 96 wells. There is no picture to look at: a stand-in invents nothing."""
        await self._treat("photographing", plate, self._times["picture"])


class Tecan(StandIn):
    name = "tecan"

    async def measure(self, plate: str) -> None:
        """Measure the whole plate. No values come back: a stand-in invents nothing."""
        await self._treat("measuring", plate, self._times["measure"])


class Sealer(StandIn):
    name = "sealer"

    async def seal(self, plate: str) -> None:
        await self._treat("sealing", plate, self._times["seal"])


class Capper(StandIn):
    name = "capper"

    async def open(self, rack: str) -> None:
        """Take the caps off all tubes of a rack."""
        await self._treat("opening", rack, self._times["open"])

    async def close(self, rack: str) -> None:
        await self._treat("closing", rack, self._times["close"])


class Freezer(StandIn):
    name = "freezer"

    async def store(self, plate: str) -> None:
        """From the hand-over place "freezer" into the first free slot."""
        async with self._lab.hold(self.name):
            self._expect(plate, self.name)
            slot = self._first_free(FREEZER_SLOTS, plate)
            await self._carry("storing", plate, self.name, slot, self._times["store"])

    async def fetch(self, plate: str) -> None:
        """From its slot to the hand-over place "freezer". Waits until no other plate stands there."""
        async with self._lab.hold(self.name, until_empty=True):
            slot = self._lab.where(plate)
            if slot not in FREEZER_SLOTS:
                raise WrongPlace(f"plate {plate} must be in a slot of the freezer, but it is at {slot}")
            await self._carry("fetching", plate, slot, self.name, self._times["fetch"])


class Stacker(StandIn):
    name = "stacker"

    def __init__(self, address: str, lab):
        super().__init__(address, lab)
        self._names = (f"N{k}" for k in itertools.count(1))

    async def next(self) -> str:
        """Bring an empty new plate to the place "stacker", and return its name: "N1", "N2", ...

        Waits until the plate before it has been fetched.
        """
        async with self._lab.hold(self.name, until_empty=True):
            plate = next(name for name in self._names if self._is_new(name))
            await self._lab.to_the_end(self._bring_new(plate))
            return plate

    async def _bring_new(self, plate: str) -> None:
        stack = "stacker.stack1"        # the lowest plate of the stack. It gets its name when we want it
        await self._timed(f"naming {plate}", 0, self._send("new", plate=plate, place=stack))
        self._lab.new_plate(plate, stack)
        await self._carry("bringing", plate, stack, self.name, self._times["next"])

    def _is_new(self, name: str) -> bool:
        try:
            self._lab.where(name)
        except PlaceError:
            return True
        return False


class Robot(StandIn):
    """The pipetting robot. Plates come in over "robot.in", stand on its deck, and go out over "robot.out"."""

    name = "robot"

    def __init__(self, address: str, lab):
        super().__init__(address, lab)
        self._pipetting = Pipetting(self._messages.received)
        self.commands: list[tuple] = []         # what the channels do now, for the picture: see `QuietRobot`

    async def take_in(self, plate: str | None = None) -> None:
        """From "robot.in" to the first free place of the deck. Without a name: the plate that is there.

        In room G the arm reaches "robot.out" over "robot.in", where the robot's gripper then is: so it keeps the arm away from both."""
        async with self._hold("robot.in", "robot.out"):
            plate = plate or self._lab.plate_at("robot.in")
            if plate is None:
                raise WrongPlace("there is no plate at robot.in to take in")
            self._expect(plate, "robot.in")
            await self._carry("taking in", plate, "robot.in", self._first_free(DECK, plate), self._times["gripper"])

    async def put_out(self, plate: str | None = None) -> None:
        """From the deck to "robot.out". Without a name: the only plate on the deck. Waits until "robot.out" is empty."""
        async with self._hold("robot.out", until_empty=True):
            on_deck = [name for name in self._on_deck() if name]
            if plate is None:
                if len(on_deck) != 1:
                    raise WrongPlace(f"put_out needs the name of a plate; on the robot's deck: {', '.join(on_deck) or 'none'}")
                plate = on_deck[0]
            place = self._lab.where(plate)
            if place not in DECK:
                raise WrongPlace(f"plate {plate} must be on the robot's deck, but it is at {place}")
            await self._carry("putting out", plate, place, self._lab.room.canonical("robot.out"), self._times["gripper"])

    async def bring(self, doing: str, plate: str, start: str, target: str, seconds: float | None = None) -> None:
        """Also for `lab.move` to and from the camera reader in room F, with the robot's own gripper."""
        await super().bring(doing, plate, start, target, self._times["gripper"] if seconds is None else seconds)

    async def pipette(self, steps) -> None:
        """Run `await steps(robot)`: PyLabRobot's LiquidHandler with the deck of pipetting.py. It only prints.

            async def steps(robot):
                tips, trough, plate = (robot.deck.get_resource(name) for name in ("tips1", "trough", "P1"))
                await robot.pick_up_tips(tips["A1:H1"])
                await robot.aspirate([trough] * 8, vols=[100] * 8)
                await robot.dispense(plate["A1:H1"], vols=[100] * 8)
                await robot.discard_tips()

        The time: published are 320 s for a plate of 96 wells, which is 48 commands of the 8 channels, 4 for
        each column as above. So every command counts 320 / 48 s. How many channels take part and how much
        they pipette makes no difference. The steps run first, at once; then the robot is busy for that time.
        So the steps cannot move plates or sleep: do that before or after `pipette`.
        """
        async with self._hold():
            await self._lab.to_the_end(self._pipette(steps))

    async def _pipette(self, steps) -> None:
        self.commands = await self._timed("pipetting", 0, self._run(steps))
        seconds = self._times["pipette_96_wells"] * len(self.commands) / COMMANDS_PER_PLATE
        await self._timed("pipetting", seconds, self._send("work", seconds=seconds))

    async def _run(self, steps) -> list[tuple]:
        IN_STEPS.set(True)          # `within` runs this in a task of its own, so it ends with the steps
        return await self._pipetting.run(steps, self._on_deck())

    def _hold(self, *places: str, until_empty: bool = False):
        """The robot and these places."""
        check_not_in_steps()
        return self._lab.hold(self.name, *places, until_empty=until_empty)

    def _on_deck(self) -> list[str | None]:
        return [self._lab.plate_at(place) for place in DECK]


def stand_ins(address: str, lab) -> dict[str, StandIn]:
    """All of them, by the names that `Lab` uses. One process plays them all, so they have the same address."""
    return {kind.name: kind(address, lab) for kind in (CameraReader, Tecan, Sealer, Capper, Freezer, Stacker, Robot)}
