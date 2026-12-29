"""The run as the 3D lab needs it: how the table is set, which functions are steps, and what things are called. load.py knows nothing of the lab."""

import argparse
import importlib
import pathlib
import re

from pylabrobot.resources.opentrons import OTDeck

from src.plr_models.gel_parts import build_deck

from ..gel import Gel, Liquid
from .for_page import short
from .load import take_out_used_tips
from .plan import (LADDER_NAMES, LADDERS, LINES, MOST_STRIPS, STRIPS_ON_A_GEL, WELL_HOLDS, Choices, Plan, gels_for, make_plan, number_of, place_of,
                   samples_of)
from .table import from_the_back, wells_of
from .tips import Tips


PAGE_COLOURS = pathlib.Path(__file__).parents[1] / "desk" / "page" / "picture.css"


def page_colours() -> dict[str, tuple[float, float, float]]:
    """The colours of the page that prepares the run: s1 to s6 for the strips, buffer, ladder_1, ladder_2."""
    block = PAGE_COLOURS.read_text(encoding="utf-8").split(":root", 1)[1].split("}", 1)[0]
    found = dict(re.findall(r"--(s[1-6]|buffer|ladder_[12]):\s*(#[0-9a-fA-F]{6})\b", block))
    return {name: tuple(int(value[k:k + 2], 16) / 255 for k in (1, 3, 5)) for name, value in found.items()}


def colour_number(strip: int) -> int:
    """Six colours: strip 7 has that of strip 1, and lies in the other gel."""
    return (strip - 1) % STRIPS_ON_A_GEL + 1


class Gels(Gel):
    """`tips`: which ones are gone. A run only takes them from a copy; with `remember` they are really marked as used (not for a rehearsal)."""

    name = "gels"
    title = "Load samples into gels, in the order of the numbers on the racks"
    about = "2 to 12 strips of 8 samples, with or without loading buffer and ladders. The better one of the two"
    places_called = {"Samples and tubes": "Samples 1 to 48", "Samples 7 to 12": "Samples 49 to 96"}
    in_gel = (0.82, 0.82, 0.82)                         # a little darker than in the tube, so each lane is seen on the blue gel
    first_step = 0                                      # switching the robot on, which is no step of the plan
    known = []                                          # no contact is excused here
    Choices = Choices
    short = {"in_tube": "in-tube", "to_load": "to-load"}

    def __init__(self, tips: Tips | None = None):
        self.module = importlib.import_module("src.ot2.gels.load")
        self.tips, self.remember = tips or Tips(), False
        self.instead: dict[str, str] = {}               # name of a tube or well that has a ladder in the place of a sample -> which
        self._ones: dict[str, str] = {}                 # name of a tube or well -> which sample is in it, in words
        self.wells: dict[tuple[int, int, int], str] = {}        # (gel, line, well) -> its name on the deck. Well 0 is the one for the ladder
        colour = page_colours()
        self.liquids = {f"sample_{n}": Liquid("PCR sample", colour[f"s{n}"], 1, "sample") for n in range(1, STRIPS_ON_A_GEL + 1)}
        self.liquids |= {"buffer": Liquid("Loading buffer", colour["buffer"], 0.6, "buffer"),      # weak, or it would hide whose sample it is
                         "ladder_1": Liquid("DNA ladder 1", colour["ladder_1"], 2, "ladder 1"),
                         "ladder_2": Liquid("DNA ladder 2", colour["ladder_2"], 2, "ladder 2")}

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
        parser.add_argument("--ladder-start", choices=LADDERS, default="none",
                            help="in the first well of every line, in the place of its sample (normally none: the sample stays there)")
        for gel, line in LINES:
            parser.add_argument(f"--ladder-{gel}-{line}", choices=LADDERS, help=f"another one beside line {line} of gel {gel}")
            parser.add_argument(f"--ladder-start-{gel}-{line}", choices=LADDERS, help=f"another one in the first well of line {line} of gel {gel}")

    def choose(self, wanted: argparse.Namespace) -> Choices:
        """ValueError with all that must be changed first."""
        ladders = {f"{gel}-{line}": getattr(wanted, f"ladder_{gel}_{line}") or wanted.ladder for gel, line in LINES}
        start = {f"{gel}-{line}": getattr(wanted, f"ladder_start_{gel}_{line}") or wanted.ladder_start for gel, line in LINES}
        choices = Choices(wanted.strips, wanted.in_tube, wanted.to_load, wanted.buffer, ladders, start)
        if stops := [message.text for message in self.plan(choices).messages if message.level == "stop"]:
            raise ValueError("\n".join(stops))
        return choices

    def notes(self, choices: Choices) -> list[str]:
        return [message.text for message in self.plan(choices).messages]

    # ---- the table

    def everything(self) -> Choices:
        two = dict(zip(Choices().ladders, ("ladder_1", "ladder_2") * 2))
        return Choices(strips=MOST_STRIPS, ladders=two)

    def deck(self, choices: Choices) -> OTDeck:
        """Only what the plan asks for, and as much liquid as it asks for."""
        plan = self.plan(choices)
        deck = build_deck(OTDeck(), gels=1 if choices.strips <= STRIPS_ON_A_GEL else 2, filled=False)
        for number in range(1, MOST_STRIPS + 1):
            strip = deck.get_resource(f"PCR_strip_{number}")
            if number > choices.strips:
                strip.unassign()
                continue
            for tube, sample in zip(reversed(from_the_back(strip, deck)), samples_of(number)):
                tube.tracker.set_volume(0 if sample in choices.empty_tubes else choices.in_tube)
        used = {step.ladder for step in plan.steps}
        for name, volume in {"eppendorf_LB": plan.buffer_needed if plan.buffer_per_tube else 0,
                             **{f"eppendorf_{ladder}": plan.ladder_needed(ladder) if ladder in used else 0 for ladder in LADDERS[1:]}}.items():
            tube = deck.get_resource(name)
            tube.tracker.set_volume(volume) if volume else tube.unassign()
        if not plan.buffer_per_tube:
            deck.get_resource("PCR_strip_LB").unassign()
        if choices.strips <= STRIPS_ON_A_GEL:
            deck.slots[7].unassign()                    # the racks in slot 8, all empty
        take_out_used_tips(deck, self.tips)
        self._name_each(deck, plan)
        return deck

    def _name_each(self, deck: OTDeck, plan: Plan) -> None:
        loaded, instead = {place_of(sample) for sample in plan.choices.places_with_strips}, plan.choices.empty_tubes
        self.instead = {}
        for strip in range(1, plan.choices.strips + 1):
            tubes = reversed(from_the_back(deck.get_resource(f"PCR_strip_{strip}"), deck))
            for tube, sample in zip(tubes, samples_of(strip)):
                self._ones[tube.name] = f"strip {strip}, sample {sample}"
                if sample in instead:
                    self.instead[tube.name] = instead[sample]
                    self._ones[tube.name] = f"strip {strip}, tube {sample}: {LADDER_NAMES[instead[sample]]} and no sample"
        for gel, line in LINES[:2 * gels_for(plan.choices.strips)]:
            *for_samples, for_ladder = wells_of(deck, gel, line)
            self.wells[gel, line, 0] = for_ladder.name
            for number, well in enumerate(for_samples, 1):
                self.wells[gel, line, number] = well.name
                belongs = number_of(gel, line, number)
                sample = f"sample {belongs}" if (gel, line, number) in loaded else "for no sample in this run"
                if belongs in instead:
                    self.instead[well.name] = instead[belongs]
                    sample = LADDER_NAMES[instead[belongs]]
                self._ones[well.name] = f"gel {gel}, line {line}, well {number}: {sample}"

    @staticmethod
    def liquid_in(name: str) -> str:
        found = re.match(r"PCR_strip_(\d+)", name)
        return f"sample_{colour_number(int(found[1]))}" if found else Gel.liquid_in(name)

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
        if name in self.instead:
            return f"{thing}, ladder in well 1" if name.startswith("gel") else f"{thing}, the tube for the ladder"
        return f"{thing}, samples" if re.fullmatch(r"gel \d, line \d", thing) else thing.replace(", the ladder", ", ladder")

    def mark(self, name: str) -> str:
        """Little is in a tube, deep in its rack. So each has a ring with the colour that the page gives it."""
        return "" if name.startswith("gel") else self.instead.get(name) or self.liquid_in(name)

    def what_is(self, name: str) -> str:
        if re.fullmatch(r"gel\d", name):
            return "Agarose gel with two lines of 24 wells, number 1 at the front, and behind each line a well for a ladder."
        ring = " The ring around it is a mark of ours, with the colour of the page."
        return super().what_is(name) + ring * bool(re.match(r"PCR_strip|eppendorf", name))

    # ---- the run

    def is_known(self, choices: Choices, text: str) -> bool:
        """`text`: what the lab has found in a trial run. True if the plan has warned of just that, and the person starts all the same."""
        return choices.to_load > WELL_HOLDS and "the rest runs over the gel" in text

    async def run(self, robot, deck, choices, say, going) -> None:
        with self._goals(going):
            await self.module.main(robot, deck, self.plan(choices), self.tips if self.remember else self.tips.copy(), say)

    def steps(self, choices) -> dict[str, object]:
        functions = ("fill_buffer_strip", "load_ladder", "put_ladder_into_strip", "mix_samples", "load_samples")
        return dict.fromkeys(functions, lambda step: short(step))


