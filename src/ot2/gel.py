"""The gel loading of the owner (src/ot2/protocol), as the lab needs it: how the table is set, which functions are steps, and what things are called.

The protocol itself knows nothing of this lab: the same files run on a real robot.
"""

import argparse
import contextlib
import dataclasses
import importlib
import re
from dataclasses import dataclass

from pylabrobot.resources import Container
from pylabrobot.resources.opentrons import OTDeck

from src.plr_collisions.check import Allowed
from src.plr_models.gel_parts import build_deck

SPARE = 5           # uL more than the run takes, in each tube: our choice
MOST_STRIPS = 12    # that have a place on the deck


@dataclass(frozen=True)
class Liquid:
    name: str
    colour: tuple[float, float, float]
    strong: float = 1.0         # a dye colours more than its share
    short: str = ""             # for a table


class Gel:
    name = "gel"
    title = "Load PCR samples into gels"
    about = "8-tube strips are mixed with loading buffer and loaded into agarose gels, with DNA ladders beside them"
    in_gel = (0.25, 0.3, 0.6)                       # so much of its red, green and blue a sample shows in a well: the darkest thing in the picture
    first_step = 1                                  # number of the first step in the list
    places_called: dict[str, str] = {}              # name of a place in show.py -> what this protocol calls it
    pipettes = {"left": "p20_multi_gen2"}
    also_there = {"right": "p300_multi_gen2"}       # hangs on the real robot, and the protocol does not use it: only in the picture
    short = {"num_PCR_strips": "strips", "Loading_Buffer": "loading-buffer", "sample_volume": "volume"}      # shorter names on the command line
    # The buffer is blue as in the owner's timelapse. The others are our choice: a sample is clear and a ladder is blue in reality, and then
    # nobody would see which is which.
    liquids = {"sample": Liquid("PCR sample", (0.35, 0.68, 0.98), 1, "sample"),
               "buffer": Liquid("Loading buffer", (0.05, 0.16, 0.62), 4, "buffer"),
               "ladder_1": Liquid("DNA ladder 1", (0.95, 0.45, 0.10), 2, "ladder 1"),
               "ladder_2": Liquid("DNA ladder 2", (0.15, 0.62, 0.30), 2, "ladder 2")}

    # Contacts that the drawings cannot settle. They are small, so nothing stops there; a look at the real robot would tell. `nearest`: mm, seen from above
    known = [Allowed(f"the tube of ladder {n}", frozenset({"nozzle 5", "nozzle 8"}), 8.5, why="hangs 7 or 8 mm beside the middle of that tube, "
                     "whose rim is drawn 6.4 mm wide: about 1 mm too much. Worth a look at the real robot") for n in (1, 2)]
    known += [Allowed(f"the tube of {tube}", frozenset({"the pipette", "the ejector of the pipette"}), 2, why="presses on its open lid by less than "
                      "2 mm. A lid hangs on a soft hinge and gives way") for tube in ("loading buffer", "ladder 1", "ladder 2")]

    def __init__(self):
        self.module = importlib.import_module("src.ot2.protocol.load_gel")
        self.Choices = importlib.import_module("src.ot2.protocol").Choices

    # ---- the command line

    def flag(self, name: str) -> str:
        """The name of a choice as one types it."""
        return "--" + self.short.get(name, name).replace("_", "-")

    def options(self, parser: argparse.ArgumentParser) -> None:
        for one in dataclasses.fields(self.Choices):
            says = one.metadata["says"].replace("%", "%%")
            if type(one.default) is bool:
                parser.add_argument(self.flag(one.name), dest=one.name, action=argparse.BooleanOptionalAction, default=one.default, help=says)
            else:
                low, high = one.metadata["lowest"], one.metadata["highest"]
                parser.add_argument(self.flag(one.name), dest=one.name, type=type(one.default), default=one.default, metavar=f"{low:g}-{high:g}",
                                    help=f"{says} (normally {one.default:g})")

    def choose(self, wanted: argparse.Namespace):
        """ValueError with the names that one has typed."""
        try:
            return self.Choices(**{one.name: getattr(wanted, one.name) for one in dataclasses.fields(self.Choices)})
        except ValueError as error:
            name, _, rest = str(error).partition(" ")
            raise ValueError(f"{self.flag(name)} {rest}") from None

    def notes(self, choices) -> list[str]:
        """What one should know before the run: the warnings of the protocol, in the words of this lab."""
        found = []
        for text in choices.warnings():
            if text.startswith("No sample goes to gel 2"):
                off = " ".join("--no-" + self.flag(f"ladder_{ladder}_{side}_gel2")[2:] for ladder, side in choices.ladders(2))
                text = f"Gel 2 gets ladders and no sample, as in your original with up to 6 strips. Without them: {off}"
            found.append(text)
            if "loading buffer strip needs" in text and (most := self.most_strips(choices)):
                found.append(f"With {choices.sample_volume:g} \u00b5L per sample take at most {most} strips.")
        return found

    @staticmethod
    def most_strips(choices) -> int:
        """So many strips can be served before the buffer strip needs more than the tip holds."""
        fit = (n for n in range(choices.num_PCR_strips, 0, -1) if dataclasses.replace(choices, num_PCR_strips=n).lb_stops_at() is None)
        return min(next(fit, 0), MOST_STRIPS)

    # ---- the table

    def everything(self):
        """Choices with which all things stand on the deck."""
        return self.Choices(num_PCR_strips=MOST_STRIPS)

    def deck(self, choices) -> OTDeck:
        """The deck with everything that the choices need, filled as the operator does it."""
        deck = build_deck(OTDeck())
        for number in range(1, MOST_STRIPS + 1):
            strip = deck.get_resource(f"PCR_strip_{number}")
            if number in choices.strips:
                for tube in strip.get_all_items():
                    tube.tracker.set_volume(choices.sample_volume + SPARE)
            else:
                strip.unassign()
        if len(choices.strips) <= 6 and not choices.ladders(2):
            deck.slots[1].unassign()
        for tube, least in (("eppendorf_LB", 8 * choices.lb_total_per_well), ("eppendorf_ladder_1", 4 * choices.sample_volume),
                            ("eppendorf_ladder_2", 4 * choices.sample_volume)):
            tracker = deck.get_resource(tube).tracker
            tracker.set_volume(max(tracker.volume, least + SPARE))
        return deck

    def contents(self, deck: OTDeck) -> dict[str, dict[str, float]]:
        """name of a tube -> liquid -> uL"""
        return {thing.name: {self.liquid_in(thing.name): thing.tracker.volume} for thing in deck.get_all_children()
                if isinstance(thing, Container) and hasattr(thing, "tracker") and thing.tracker.volume}

    @staticmethod
    def liquid_in(name: str) -> str:
        return next((liquid for beginning, liquid in LIQUID_IN if name.startswith(beginning)), "sample")

    def thing(self, name: str) -> str:
        """What people call a tube, a well or a part on the deck."""
        for pattern, text in THINGS:
            if found := re.match(pattern, name):
                return text.format(*(part.replace("_", " ") for part in found.groups()))
        return name.replace("_", " ")

    def one(self, name: str) -> str:
        """The same for a single tube or well, for the window about it."""
        return self.thing(name)

    def in_table(self, name: str) -> str:
        """The same for the table at the end: what has the same name there stands in one row."""
        return self.thing(name)

    def mark(self, name: str) -> str:
        """The liquid whose colour a ring around this tube shall have, or nothing."""
        return ""

    def what_is(self, name: str) -> str:
        """One sentence about it, for the info window."""
        return next((text for beginning, text in SENTENCES if name.startswith(beginning)), "")

    # ---- the run

    async def run(self, robot, deck, choices, say, going) -> None:
        """`say` gets the comments of the protocol; `going`: the place that it goes to, in words, before each move, and "" after it."""
        warnings = [f"\u26a0 {text}" for text in choices.warnings()]        # they were said before, see `notes`
        with self._goals(going):
            await self.module.main(robot, deck, choices, say=lambda text: None if text in warnings else say(text))

    @contextlib.contextmanager
    def _goals(self, going):
        """Only the protocol knows how it calls the place that it goes to; the robot gets three numbers."""
        kind = importlib.import_module("src.ot2.protocol.pipetting").Pipetting
        plain = kind.move_to

        async def move_to(pipetting, place, *arguments, **more):
            going("" if place.name.startswith("air") else self.thing(place.name))
            try:
                return await plain(pipetting, place, *arguments, **more)
            finally:
                going("")
        kind.move_to = move_to
        try:
            yield
        finally:
            kind.move_to = plain

    def steps(self, choices) -> dict[str, object]:
        """Function of the protocol -> its words for the list of steps, made from the values it is called with."""
        def strip(number: int) -> str:
            row = (number - 1) // 3
            doing = f"Mix strip {number} with buffer, load it into" if choices.Loading_Buffer else f"Load strip {number} into"
            halves = ", front half and back half" if number % 3 == 0 else ""
            return f"{doing} gel {1 + row // 2}, {('left', 'right')[row % 2]} row{halves}"

        def ladder(tube, lane) -> str:
            gel, side = re.match(r"gel(\d)_(\w+)_ladder", lane.name).groups()
            return f"Load ladder {tube.name[-1]} into gel {gel}, {side} row"
        by_number = ("load_single_strip", "load_split_strip", "process_single_strip_with_lb", "process_split_strip_with_lb")
        return {"fill_lb_strip": lambda: "Fill the loading buffer strip", "load_ladder_from": ladder, **dict.fromkeys(by_number, strip)}


LIQUID_IN = [("eppendorf_LB", "buffer"), ("PCR_strip_LB", "buffer"), ("eppendorf_ladder_1", "ladder_1"), ("eppendorf_ladder_2", "ladder_2")]

# The name of a resource -> what people call it. The first one that fits counts.
THINGS = [
    (r"PCR_strip_LB", "the loading buffer strip"),
    (r"PCR_strip_(\d+)", "strip {0}"),
    (r"eppendorf_LB", "the tube of loading buffer"),
    (r"eppendorf_ladder_(\d)", "the tube of ladder {0}"),
    (r"gel(\d)_(left|right)_ladder", "gel {0}, {1} row, ladder well"),
    (r"gel(\d)_(left|right)_lane(\d)_(front|back)", "gel {0}, {1} row, lane {2} {3} half"),
    (r"gel(\d)_(left|right)_lane(\d)", "gel {0}, {1} row, lane {2}"),
    (r"tiprack_20_main", "the tip rack in slot 10"),
    (r"tiprack_20_aux", "the tip rack in slot 11"),
    (r"buffer_rack", "the rack for buffer and ladders"),
    (r"rack_(\d)", "the strip rack {0}"),
    (r"rack_holder_(\d)", "the plate under the racks {0}"),
    (r"gel(\d)_adapter", "the adapter of gel {0}"),
    (r"gel(\d)_casting_stand", "the casting stand of gel {0}"),
    (r"gel(\d)_tray", "the tray of gel {0}"),
    (r"gel(\d)$", "gel {0}")]

# The beginning of a name -> one sentence for the info window. The first one that fits counts.
WELL = "A slot in the agarose gel. A sample sinks into it, and the current pulls its DNA through the gel."
SENTENCES = [
    ("PCR_strip_LB", "A strip of 8 tubes, 0.2 mL each. The robot fills it first, so that all 8 tips can take loading buffer at once."),
    ("PCR_strip", "A strip of 8 tubes, 0.2 mL each, with one PCR sample in each."),
    ("eppendorf_LB", "A 1.5 mL tube. Loading buffer is heavy and blue, so that a sample sinks into its well."),
    ("eppendorf", "A 1.5 mL tube with pieces of DNA of known length. In the gel they are the ruler beside the samples."),
    ("buffer_rack", "Your printed holder for the strip with loading buffer and three 1.5 mL tubes: buffer at the back, then ladder 1 and ladder 2."),
    ("rack_holder", "Your printed plate: it is clamped in a slot of the deck, and four racks stand on its blocks."),
    ("rack_", "Your printed rack for two strips. The right strip stands 4.5 mm further back, so in the gel its samples come between those of "
              "the left one."),
    *((f"gel{gel}_{part}", text) for gel in (1, 2) for part, text in (
        ("adapter", "Your printed plate that holds the casting stand of the gel in a slot of the deck."),
        ("casting_stand", "The casting stand of the RunOne system. Its grooves hold the combs that make the wells."),
        ("tray", "The clear tray in which the gel is cast. It goes with the gel into the electrophoresis chamber."),
        ("", WELL))),
    ("gel", "Agarose gel with two rows of wells. Three strips and one ladder go into each row.")]
