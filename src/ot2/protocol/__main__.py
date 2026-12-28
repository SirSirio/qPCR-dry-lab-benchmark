"""python -m src.ot2.protocol [num_PCR_strips=6 Loading_Buffer=False ...]: the protocol against the robot on paper, on the plain deck."""

import asyncio
import json
import sys

from pylabrobot.resources import set_volume_tracking

from .choices import Choices
from .load_gel import main
from .places import Places
from .plain_deck import fill, plain_deck
from .recorder import recorded_ot2


async def run(choices: Choices) -> None:
    set_volume_tracking(True)
    deck = plain_deck()
    fill(Places(deck), choices)
    robot, recorder = await recorded_ot2(deck)
    await main(robot, deck, choices)
    print(f"{len(recorder.steps)} steps on the robot")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    pairs = (argument.split("=") for argument in sys.argv[1:])
    asyncio.run(run(Choices(**{name: json.loads(value.lower()) for name, value in pairs})))
