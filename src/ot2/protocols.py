"""The protocols that this lab can show: `python -m src.ot2 list`.

A `Protocol` tells the lab what it needs to know about one: how to set the table, which of its functions are steps for people, and what the
things on the deck are called. The protocol itself knows nothing of this lab: the same file runs on a real robot.
"""

import argparse
import dataclasses
import importlib
import inspect
import re
from dataclasses import dataclass

from pylabrobot.resources import Container
from pylabrobot.resources.opentrons import OTDeck

GEL_ROWS = {"left": "left row", "right": "right row"}


@dataclass(frozen=True)
class Liquid:
    name: str
    colour: tuple[float, float, float]
    strong: float = 1.0         # a dye colours more than its share


class Gel:
    """The gel loading of the owner: src/ot2/protocol."""

    name = "gel"
    title = "Load PCR samples into gels"
    about = "8-tube strips are mixed with loading buffer and loaded into agarose gels, with DNA ladders beside them"
    pipettes = {"left": "p20_multi_gen2"}
    short = {"num_PCR_strips": "strips", "Loading_Buffer": "loading-buffer", "sample_volume": "volume"}      # shorter names on the command line
    # Our choice. Samples are clear in reality; here they are a light blue, so that one sees where they are.
    liquids = {"sample": Liquid("PCR sample", (0.45, 0.72, 0.95)), "buffer": Liquid("Loading buffer", (0.42, 0.12, 0.62), 4),
               "ladder_1": Liquid("DNA ladder 1", (0.95, 0.45, 0.10), 2), "ladder_2": Liquid("DNA ladder 2", (0.15, 0.62, 0.30), 2)}

    def __init__(self):
        self.module = importlib.import_module("src.ot2.protocol.load_gel")
        self.Choices = importlib.import_module("src.ot2.protocol").Choices

    # ---- the command line

    def options(self, parser: argparse.ArgumentParser) -> None:
        for one in dataclasses.fields(self.Choices):
            says, flag = one.metadata["says"].replace("%", "%%"), "--" + self.short.get(one.name, one.name).replace("_", "-")
            if type(one.default) is bool:
                parser.add_argument(flag, dest=one.name, action=argparse.BooleanOptionalAction, default=one.default, help=says)
            else:
                low, high = one.metadata["lowest"], one.metadata["highest"]
                parser.add_argument(flag, dest=one.name, type=type(one.default), default=one.default, metavar=f"{low:g}-{high:g}",
                                    help=f"{says} (normally {one.default:g})")

    def choose(self, wanted: argparse.Namespace):
        return self.Choices(**{one.name: getattr(wanted, one.name) for one in dataclasses.fields(self.Choices)})

    # ---- the table

    def deck(self, choices) -> OTDeck:
        """The deck with everything on it, filled as the operator does it."""
        from src.ot2.protocol.places import Places
        deck = build_deck()
        fill = importlib.import_module("src.ot2.protocol.plain_deck").fill
        fill(Places(deck), choices)
        return deck

    def contents(self, deck: OTDeck) -> dict[str, dict[str, float]]:
        """name of a tube -> liquid -> uL"""
        return {thing.name: {self.liquid_in(thing.name): thing.tracker.volume} for thing in deck.get_all_children()
                if isinstance(thing, Container) and hasattr(thing, "tracker") and thing.tracker.volume}

    def liquid_in(self, name: str) -> str:
        for beginning, liquid in (("eppendorf_LB", "buffer"), ("PCR_strip_LB", "buffer"), ("eppendorf_ladder_1", "ladder_1"), ("eppendorf_ladder_2", "ladder_2")):
            if name.startswith(beginning):
                return liquid
        return "sample"

    def thing(self, name: str) -> str:
        """What people call a tube, a well or a part on the deck."""
        for pattern, text in THINGS:
            if found := re.match(pattern, name):
                return text.format(*found.groups())
        return name.replace("_", " ")

    def what_is(self, name: str) -> str:
        """One sentence about it, for the info window."""
        return next((text for beginning, text in SENTENCES if name.startswith(beginning)), "")

    # ---- the run

    async def run(self, robot, deck, choices, say) -> None:
        await self.module.main(robot, deck, choices, say=say)

    def steps(self, choices) -> dict[str, object]:
        """Function of the protocol -> its words for the list of steps, made from the values it is called with."""
        def strip(number: int, work) -> str:
            row = (number - 1) // 3
            mixed = "Mix strip {0} with buffer, load it into" if choices.Loading_Buffer else "Load strip {0} into"
            halves = ", front half and back half" if number % 3 == 0 else ""
            return f"{mixed.format(number)} gel {1 + row // 2}, {('left', 'right')[row % 2]} row{halves}"

        def ladder(tube, lane, work) -> str:
            gel, side = re.match(r"gel(\d)_(\w+)_ladder", lane.name).groups()
            return f"Load ladder {tube.name[-1]} into gel {gel}, {side} row"
        by_number = {name: strip for name in ("load_single_strip", "load_split_strip", "process_single_strip_with_lb", "process_split_strip_with_lb")}
        return {"fill_lb_strip": lambda work: "Fill the loading buffer strip", "load_ladder_from": ladder, **by_number}


THINGS = [(r"PCR_strip_LB", "the loading buffer strip"), (r"PCR_strip_(\d+)", "strip {0}"), (r"eppendorf_LB", "the tube of loading buffer"),
          (r"eppendorf_ladder_(\d)", "the tube of ladder {0}"), (r"gel(\d)_(left|right)_ladder", "gel {0}, {1} row, ladder well"),
          (r"gel(\d)_(left|right)_lane(\d)_(front|back)", "gel {0}, {1} row, lane {2} {3} half"), (r"gel(\d)_(left|right)_lane(\d)", "gel {0}, {1} row, lane {2}"),
          (r"tips_main", "the tip rack in slot 10"), (r"tips_aux", "the tip rack in slot 11")]

SENTENCES = [("PCR_strip_LB", "A strip of 8 tubes, 0.2 mL each. The robot fills it first, so that all 8 tips can take loading buffer at once."),
             ("PCR_strip", "A strip of 8 tubes, 0.2 mL each, with one PCR sample in each."),
             ("eppendorf_LB", "A 1.5 mL tube. Loading buffer is heavy and coloured, so that a sample sinks into its well."),
             ("eppendorf", "A 1.5 mL tube with pieces of DNA of known length. In the gel they are the ruler beside the samples."),
             ("gel", "A slot in the agarose gel. A sample sinks into it, and the current pulls its DNA through the gel.")]

PROTOCOLS = {"gel": Gel}


def build_deck() -> OTDeck:
    """The owner's printed parts and the tips on PyLabRobot's deck."""
    try:
        from src.plr_models.gel_parts import build_deck as real
    except ImportError:
        from src.ot2.protocol.plain_deck import plain_deck
        return plain_deck()
    deck = OTDeck()
    return real(deck) or deck


def words_of_call(function, words, arguments: tuple, more: dict) -> str:
    """`words` gets those values that it asks for by name."""
    given = inspect.signature(function).bind(*arguments, **more).arguments
    return words(**{name: given[name] for name in inspect.signature(words).parameters})
