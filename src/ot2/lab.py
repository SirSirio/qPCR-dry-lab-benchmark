"""One lab: the machine with its deck, a protocol, and PyLabRobot's own `OT2` that steers it. Nothing here needs a viewer.

    lab = Lab(protocol, choices, clock)
    await lab.run()                 # the protocol from the beginning to the end

`rehearse` does that once in no time. From it come the list of steps and all that would go wrong.
"""

import contextlib
import functools
from dataclasses import dataclass, field

from pylabrobot.opentrons import OT2
from pylabrobot.resources import set_tip_tracking, set_volume_tracking

from src.cell.workflow.steps import STEP, Planned
from src.plr_models.opentrons_ot2 import OT2Model

from .clearance import Clearance, CollisionAhead
from .clock import NoClock
from .desk import LabOfSteps, OwnSteps
from .machine import Machine
from .names import Words
from .protocols import words_of_call
from .robot import RobotServer
from .world import World

HOME = "Switch on: the robot finds its zero"


class Lab:
    def __init__(self, protocol, choices, clock, check: bool = True, like: "Lab | None" = None):
        """`like`: a lab with the same things on its deck. What was worked out there about their shapes is used again."""
        self.protocol, self.choices, self.clock = protocol, choices, clock
        set_tip_tracking(True)
        set_volume_tracking(True)
        self.deck = protocol.deck(choices)                  # what the program believes
        truth = protocol.deck(choices, true=True)
        self.world = World(model_with(truth, protocol.pipettes), truth, protocol.contents(truth))
        self.watch = Clearance(self.world, protocol.thing, like.watch if like else None, protocol.known) if check else None
        self.machine = Machine(self.world, clock, protocol.pipettes, self.watch)
        self.server = RobotServer(self.machine, Words(self.world, protocol.thing), door_closed=False)
        self.robot = OT2("simulated", deck=self.deck, io=self.server, command_poll_interval=0)
        self.steps = OwnSteps(LabOfSteps(clock))
        self.comments: list[str] = []                       # what the protocol says
        self.remarks: list[str] = []                        # what went another way than the program believes
        # name of a resource -> what a click on it says, for things that hold no liquid
        self.parts_about = {thing.name: {"title": (name := protocol.thing(thing.name))[0].upper() + name[1:], "about": protocol.what_is(thing.name)}
                            for thing in truth.get_all_children() if protocol.what_is(thing.name)}
        self.doing = ""
        self.machine.say, self.machine.remark = self._say, self._remark
        if self.watch:
            self.watch.time, self.watch.during = (lambda: clock.time), (lambda: self.doing)
            self.watch.step = STEP.get
            self.watch.tell = lambda said: self.steps.problem(said["step"], said["text"])

    def now(self) -> str:
        """In words, for the info window."""
        return self.steps.doing() or ("Ready" if not self.clock.paused else "Stands still")

    def _say(self, text: str) -> None:
        self.doing = text
        self.steps.command(STEP.get(), text)

    def _remark(self, text: str) -> None:
        self.remarks.append(text)
        self.steps.problem(STEP.get(), text)

    async def run(self) -> None:
        """Raises what the protocol raises, or CollisionAhead."""
        await self.robot.setup(skip_home=True)              # the protocol homes by itself, as the real one does
        try:
            with self._as_steps():
                await self.protocol.run(self.robot, self.deck, self.choices, self.comments.append)
        except Exception as error:
            hit = self.server.failure
            if isinstance(hit, CollisionAhead):
                raise hit from error
            raise
        finally:
            await self.server.stop()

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
        @functools.wraps(function)
        async def step(*arguments, **more):
            if STEP.get() is not None:                      # a step in a step is only a part of it
                return await function(*arguments, **more)
            text = words_of_call(function, words, arguments, more)

            async def call(text):
                return await function(*arguments, **more)
            code = getattr(function, "__code__", None)
            return await self.steps.do(name, call, (text,), {}, code.co_filename if code else "", code.co_firstlineno if code else 0)
        return step


@dataclass
class Rehearsal:
    steps: list[Planned] = field(default_factory=list)
    commands: list[list[str]] = field(default_factory=list)
    seconds: float = 0.0            # how long the real robot would need
    broken: str = ""                # why the protocol stopped, or nothing
    findings: list[dict] = field(default_factory=list)
    comments: list[str] = field(default_factory=list)
    lab: Lab | None = None


async def rehearse(protocol, choices) -> Rehearsal:
    """The whole protocol in no time, in a lab of its own. A collision does not end it: so all of them are found."""
    lab = Lab(protocol, choices, NoClock())
    if lab.watch:
        lab.watch.stop_at_collision = False
    broken = ""
    try:
        await lab.run()
    except Exception as error:
        broken = f"{type(error).__name__}: {error}" if not str(error) else str(error)
    names = Planned.__dataclass_fields__
    done = [Planned(**{name: getattr(step, name) for name in names}) for step in lab.steps.all]
    for plan, step in zip(done, lab.steps.all):
        if step.status == "failed":
            plan.trouble = broken
    hit = next((said for said in lab.watch.told if said["kind"] == "collision"), None) if lab.watch else None
    if hit and not broken:                                  # the run itself will stop there
        number = next(k for k, step in enumerate(lab.steps.all) if step.id == hit["step"])
        done[number].trouble = broken = f"Collision: {hit['text']}"
    return Rehearsal(done, [lab.steps.commands.get(step.id, []) for step in lab.steps.all], lab.clock.time, broken,
                     list(lab.watch.told) if lab.watch else [], lab.comments, lab)


def model_with(deck, pipettes: dict[str, str]):
    """The machine around the deck, with these pipettes, the lights on and the door open."""
    model = OT2Model(deck, left=pipettes.get("left"), right=pipettes.get("right"))
    model.set_lights(True)
    model.set_door(1)           # as in the owner's timelapse. And one sees better what happens on the deck
    return model
