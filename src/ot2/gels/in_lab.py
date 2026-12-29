"""The run as the 3D lab needs it: how the table is set, which functions are steps, and what things are called. load.py knows nothing of the lab."""

import argparse
import importlib
import re

from pylabrobot.resources.opentrons import OTDeck

from src.plr_models.gel_parts import build_deck

from ..gel import Gel
from .load import take_out_used_tips
from .plan import (LADDERS, LINES, MOST_STRIPS, STRIPS_ON_A_GEL, WELL_HOLDS, Choices, Plan, gels_for, make_plan, number_of, place_of,
                   samples_of)
from .table import from_the_back, wells_of
from .tips import Tips


class Gels(Gel):
    """`tips`: which ones are gone. A run only takes them from a copy; with `remember` they are really marked as used (not for a rehearsal)."""

    name = "gels"
    title = "Load samples into gels, in the order of the numbers on the racks"
    about = "2 to 12 strips of 8 samples, with or without loading buffer and ladders. The better one of the two"
    first_step = 0                                      # switching the robot on, which is no step of the plan
    known = []                                          # no contact is excused here
    Choices = Choices
    short = {"in_tube": "in-tube", "to_load": "to-load"}

    def __init__(self, tips: Tips | None = None):
        self.module = importlib.import_module("src.ot2.gels.load")
        self.tips, self.remember = tips or Tips(), False
        self._ones: dict[str, str] = {}                 # name of a tube or well -> which sample is in it, in words

    def plan(self, choices: Choices) -> Plan:
        return make_plan(choices, self.tips)

    # ---- the command line

    def options(self, parser: argparse.ArgumentParser) -> None:
        normal = Choices()
        parser.add_argument("--strips", type=int, default=normal.strips, metavar="2-12", help="full strips of 8 samples (normally 6)")
        parser.add_argument("--in-tube", type=float, default=normal.in_tube, metavar="uL", help="so much is in each tube (normally 10)")
        parser.add_argument("--to-load", type=float, default=normal.to_load, metavar="uL",
                            help="so much goes into each well of the gel, sample and buffer together (normally 6)")
        parser.add_argument("--buffer", choices=("mix", "in_samples"), default=normal.buffer,
                            help="mix: the robot adds loading buffer (normal); in_samples: it is in the tubes already")
        parser.add_argument("--ladder", choices=LADDERS, default="ladder_1", help="beside every line of samples (normally ladder_1)")
        for gel, line in LINES:
            parser.add_argument(f"--ladder-{gel}-{line}", choices=LADDERS, help=f"another one beside line {line} of gel {gel}")

    def choose(self, wanted: argparse.Namespace) -> Choices:
        """ValueError with all that must be changed first."""
        ladders = {f"{gel}-{line}": getattr(wanted, f"ladder_{gel}_{line}") or wanted.ladder for gel, line in LINES}
        choices = Choices(wanted.strips, wanted.in_tube, wanted.to_load, wanted.buffer, ladders)
        if stops := [message.text for message in self.plan(choices).messages if message.level == "stop"]:
            raise ValueError("\n".join(stops))
        return choices

    def notes(self, choices: Choices) -> list[str]:
        return [message.text for message in self.plan(choices).messages]

    # ---- the table

    def everything(self) -> Choices:
        return Choices(strips=MOST_STRIPS, ladders=dict(zip(Choices().ladders, ("ladder_1", "ladder_2") * 2)))

    def deck(self, choices: Choices) -> OTDeck:
        """Only what the plan asks for, and as much liquid as it asks for."""
        plan = self.plan(choices)
        deck = build_deck(OTDeck(), gels=1 if choices.strips <= STRIPS_ON_A_GEL else 2, filled=False)
        for number in range(1, MOST_STRIPS + 1):
            strip = deck.get_resource(f"PCR_strip_{number}")
            if number > choices.strips:
                strip.unassign()
                continue
            for tube in strip.get_all_items():
                tube.tracker.set_volume(choices.in_tube)
        used = {step.ladder for step in plan.steps}
        for name, volume in {"eppendorf_LB": plan.buffer_needed if plan.buffer_per_tube else 0,
                             **{f"eppendorf_{ladder}": plan.ladder_needed(ladder) if ladder in used else 0 for ladder in LADDERS[1:]}}.items():
            tube = deck.get_resource(name)
            tube.tracker.set_volume(volume) if volume else tube.unassign()
        take_out_used_tips(deck, self.tips)
        self._name_each(deck, plan)
        return deck

    def _name_each(self, deck: OTDeck, plan: Plan) -> None:
        loaded = {place_of(sample) for strip in range(1, plan.choices.strips + 1) for sample in samples_of(strip)}
        for strip in range(1, plan.choices.strips + 1):
            tubes = reversed(from_the_back(deck.get_resource(f"PCR_strip_{strip}"), deck))
            self._ones |= {tube.name: f"strip {strip}, sample {sample}" for tube, sample in zip(tubes, samples_of(strip))}
        for gel, line in LINES[:2 * gels_for(plan.choices.strips)]:
            for number, well in enumerate(wells_of(deck, gel, line)[:-1], 1):
                sample = f"sample {number_of(gel, line, number)}" if (gel, line, number) in loaded else "for no sample in this run"
                self._ones[well.name] = f"gel {gel}, line {line}, well {number}: {sample}"

    def thing(self, name: str) -> str:
        found = re.match(r"gel(\d)_(left|right)_(ladder)?", name)
        if not found:
            return super().thing(name)
        gel, side, ladder = found.groups()
        return f"gel {gel}, line {1 if side == 'left' else 2}" + (", the ladder well" if ladder else "")

    def one(self, name: str) -> str:
        return self._ones.get(name) or self.thing(name)

    def in_table(self, name: str) -> str:
        thing = self.thing(name)
        return f"{thing}, samples" if re.fullmatch(r"gel \d, line \d", thing) else thing.replace(", the ladder", ", ladder")

    def what_is(self, name: str) -> str:
        if re.fullmatch(r"gel\d", name):
            return "Agarose gel with two lines of 24 wells, number 1 at the front, and behind each line a well for a ladder."
        return super().what_is(name)

    # ---- the run

    def is_known(self, choices: Choices, text: str) -> bool:
        """`text`: what the lab has found in a trial run. True if the plan has warned of just that, and the person starts all the same."""
        return choices.to_load > WELL_HOLDS and "the rest runs over the gel" in text

    async def run(self, robot, deck, choices, say, going) -> None:
        with self._goals(going):
            await self.module.main(robot, deck, self.plan(choices), self.tips if self.remember else self.tips.copy(), say)

    def steps(self, choices) -> dict[str, object]:
        return dict.fromkeys(("fill_buffer_strip", "load_ladder", "load_samples"), lambda step: step.text)


