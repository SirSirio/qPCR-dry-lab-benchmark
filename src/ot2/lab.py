"""One lab: the machine with its deck, a protocol, and PyLabRobot's own `OT2` that steers it. Nothing here needs a viewer.

    lab = Lab(protocol, choices, clock)
    await lab.run()                 # the protocol from the beginning to the end

`rehearse` does that once in no time. From it come the list of steps and all that would go wrong.
"""

import contextlib
import functools
from dataclasses import dataclass, field

from pylabrobot.opentrons import OT2
from pylabrobot.resources import Resource, TipSpot, set_tip_tracking, set_volume_tracking

from src.cell.workflow.steps import STEP, Planned
from src.plr_models.opentrons_ot2 import OT2Model

from .beliefs import Beliefs
from .clearance import Clearance, CollisionAhead
from .clock import NoClock
from .panel import LabOfSteps, OwnSteps
from .machine import Machine
from .names import Words
from .protocols import words_of_call
from .robot import RobotServer
from .world import World

HOME = "Switch on: the robot finds its zero"
MACHINE = "Moves a pipette over the deck and pumps small volumes."


class Lab:
    def __init__(self, protocol, choices, clock, check: bool = True, like: "Lab | None" = None):
        """`check`: look at each way for collisions. `like`: a lab with the same things on its deck. What was worked out there about their shapes is
        used again."""
        self.protocol, self.choices, self.clock = protocol, choices, clock
        set_tip_tracking(True)
        set_volume_tracking(True)
        self.deck = protocol.deck(choices)                  # what the program believes
        remember_places(self.deck)
        truth = protocol.deck(choices)                      # what is really there
        model = model_with(truth, {**protocol.also_there, **protocol.pipettes})
        self.world = World(model, truth, protocol.contents(truth))
        self.watch = Clearance(self.world, protocol.thing, like.watch if like else None, protocol.known) if check else None
        self.machine = Machine(self.world, clock, protocol.pipettes, Beliefs(self.deck, protocol.thing), self.watch)
        words = Words(self.world, protocol.thing)
        self.server = RobotServer(self.machine, words, door_closed=False)
        self.robot = OT2("simulated", deck=self.deck, io=self.server, command_poll_interval=0)
        self.steps = OwnSteps(LabOfSteps(clock))
        self.say = lambda text: None                        # gets each comment of the protocol, when it comes
        self.wrong: list[str] = []                          # what went another way than the program believes
        self.wrong_before: list[str] | None = None          # the same, until the first collision: a rehearsal goes on after it
        self.goal = ""                                      # where the program goes just now, in words
        # name of a resource -> what a click on it says, for things that hold no liquid
        self.parts_about = {"bench": {"title": "Bench", "about": "The robot stands on it. Its size is our choice."}}
        for thing in truth.get_all_children():
            if says := protocol.what_is(thing.name):
                name = protocol.thing(thing.name)
                self.parts_about[thing.name] = {"title": name[0].upper() + name[1:], "about": says}
        self.machine.say = lambda text: self.steps.command(STEP.get(), text)
        self.machine.remark = self._goes_wrong
        words.goal = lambda: self.goal
        if self.watch:
            self.watch.time, self.watch.goal, self.watch.step, self.watch.tell = (lambda: clock.time), (lambda: self.goal), STEP.get, self._touches

    def now(self) -> str:
        """In words, for the info window."""
        return self.steps.doing() or ("Ready" if not self.clock.paused else "Stands still")

    def _goes_wrong(self, text: str) -> None:
        if text not in self.wrong:
            self.wrong.append(text)
        self.steps.problem(STEP.get(), text)

    def _touches(self, said: dict) -> None:
        """A collision ends the run and is told with its error. A light touch is only a note at its step."""
        if said["kind"] == "collision":
            self.wrong_before = list(self.wrong) if self.wrong_before is None else self.wrong_before
        else:
            self.steps.touched(said["step"], said["text"], said["numbers"])

    async def run(self) -> None:
        """Raises what the protocol raises, or CollisionAhead."""
        await self.robot.setup(skip_home=True)              # the protocol homes by itself, as the real one does
        try:
            with self._as_steps():
                await self.protocol.run(self.robot, self.deck, self.choices, lambda text: self.say(text), self._goes_to)
        finally:
            await self.server.stop()

    def _goes_to(self, name: str) -> None:
        self.goal = name

    @contextlib.contextmanager
    def _as_steps(self):
        """While the protocol runs, those of its functions that are steps for people go through `Steps`: they appear in the list, and one can stop
        before each of them. The protocol itself is not changed."""
        module, changed = self.protocol.module, {}
        for name, words in self.protocol.steps(self.choices).items():
            changed[name] = getattr(module, name)
            setattr(module, name, self._step(name, changed[name], words))
        self.robot.home = self._step("home", self.robot.home, lambda: HOME)
        try:
            yield
        finally:
            for name, function in changed.items():
                setattr(module, name, function)
            del self.robot.home

    def _step(self, name: str, function, words):
        code = getattr(function, "__code__", None)
        file, line = (code.co_filename, code.co_firstlineno) if code and name != "home" else ("", 0)

        @functools.wraps(function)
        async def step(*arguments, **more):
            if STEP.get() is not None:                      # a step in a step is only a part of it
                return await function(*arguments, **more)
            source = f"{function.__name__}(...)" if file else ""

            async def call(text, source):
                try:
                    return await function(*arguments, **more)
                except Exception as error:
                    if isinstance(self.server.failure, CollisionAhead):     # not what PyLabRobot makes of it
                        raise self.server.failure from error
                    raise
            return await self.steps.do(name, call, (words_of_call(function, words, arguments, more), source), {}, file, line)
        return step


@dataclass
class Rehearsal:
    steps: list[Planned] = field(default_factory=list)
    commands: list[list[str]] = field(default_factory=list)
    seconds: float = 0.0            # how long the real robot would need
    broken: str = ""                # why the protocol would stop, or nothing
    error: Exception | None = None  # the same as Python has it, if it was no collision
    wrong: list[str] = field(default_factory=list)          # what would go another way than the program believes, though the robot goes on
    findings: list[dict] = field(default_factory=list)      # collisions and light touches, see clearance.py
    lab: Lab | None = None

    @property
    def collisions(self) -> list[dict]:
        """One for each thing that is hit in a step: the way out of it again is no news."""
        first = {}
        for said in self.findings:
            if said["kind"] == "collision":
                first.setdefault((said["step"], said["touches"][0].family, said["thing"]), said)
        return list(first.values())


async def rehearse(protocol, choices, check: bool = True, like: Lab | None = None, clock: NoClock | None = None) -> Rehearsal:
    """The whole protocol in no time, in a lab of its own. A collision does not end it: so all of them are found. `like`: see Lab.
    `clock`: one that can end it early."""
    lab = Lab(protocol, choices, clock or NoClock(), check, like)
    if lab.watch:
        lab.watch.stop_at_collision = False
    broken, trouble = "", None
    try:
        await lab.run()
    except Exception as error:
        broken, trouble = str(error) or type(error).__name__, error
    done = [Planned(**{name: getattr(step, name) for name in Planned.__dataclass_fields__}) for step in lab.steps.all]
    findings = list(lab.watch.told) if lab.watch else []
    hits = {said["step"]: said["text"] for said in reversed(findings) if said["kind"] == "collision"}
    for plan, step in zip(done, lab.steps.all):
        plan.trouble = broken if step.status == "failed" else hits.get(step.id) or next(iter(step.problems), "")
    if hits and not broken:                                 # the run itself will stop there
        broken = next(iter(said["text"] for said in findings if said["kind"] == "collision"))
    return Rehearsal(done, [lab.steps.commands.get(step.id, []) for step in lab.steps.all], lab.clock.time, broken, trouble,
                     lab.wrong if lab.wrong_before is None else lab.wrong_before, findings, lab)


def model_with(deck, pipettes: dict[str, str]):
    """The machine around the deck, with these pipettes, the lights on and the door open."""
    model = OT2Model(deck, left=pipettes.get("left"), right=pipettes.get("right"))
    model.set_lights(True)
    model.set_door(1)           # as in the owner's timelapse. And one sees better what happens on the deck
    return model


def remember_places(deck: Resource) -> None:
    """Nothing moves on the program's deck, only tips go. PyLabRobot asks for every place on it at each pick-up, again and again, and that takes a
    third of a second in which the picture stands still. So each thing remembers its answers."""
    def with_memory(ask):
        known = {}

        def answer(other, *anchors, **more):
            question = (id(other), anchors, tuple(more.items()))
            if question not in known:
                known[question] = ask(other, *anchors, **more)
            return known[question]
        return answer
    for thing in deck.get_all_children():
        if not isinstance(thing.parent, TipSpot):           # that is a tip
            thing.get_location_wrt = with_memory(thing.get_location_wrt)
