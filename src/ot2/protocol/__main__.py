"""python -m src.ot2.protocol [num_PCR_strips=3 Loading_Buffer=no ...]: the protocol against the robot on paper, on the plain deck.
python -m src.ot2.protocol choices: what one can choose."""

import asyncio
import sys
from dataclasses import fields

from pylabrobot.resources import set_volume_tracking

from .choices import Choices
from .load_gel import main
from .places import Places
from .plain_deck import fill, plain_deck
from .recorder import recorded_ot2

YES_NO = {"yes": True, "true": True, "on": True, "no": False, "false": False, "off": False}


def read_choices(words: list[str]) -> Choices:
    """["num_PCR_strips=3", "Loading_Buffer=no"] -> Choices"""
    kinds, chosen = {one.name: one.type for one in fields(Choices)}, {}
    for word in words:
        name, _, value = word.partition("=")
        if name not in kinds:
            raise ValueError(f"There is no choice {name!r}. `python -m src.ot2.protocol choices` shows them all.")
        try:
            chosen[name] = YES_NO[value.lower()] if kinds[name] is bool else kinds[name](value)
        except (KeyError, ValueError):
            raise ValueError(f"{name}={value}: this must be {'yes or no' if kinds[name] is bool else 'a number'}") from None
    return Choices(**chosen)


def show_choices() -> None:
    for one in fields(Choices):
        lowest, highest = one.metadata["lowest"], one.metadata["highest"]
        limits = "yes or no" if lowest is None else f"{lowest:g} to {highest:g}"
        normal = one.default if lowest is not None else ("yes" if one.default else "no")
        print(f"{one.name:27} {limits:10} normally {normal!s:4}  {one.metadata['says']}")


async def run(choices: Choices) -> None:
    set_volume_tracking(True)
    deck = plain_deck()
    fill(Places(deck), choices)
    robot, recorder = await recorded_ot2(deck)
    await main(robot, deck, choices)
    print(f"{len(recorder.steps)} steps on the robot")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["choices"]:
        show_choices()
    else:
        try:
            asyncio.run(run(read_choices(sys.argv[1:])))
        except (ValueError, RuntimeError) as problem:
            sys.exit(str(problem))
