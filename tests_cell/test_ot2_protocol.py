"""The protocol in PyLabRobot does the same as the original: step by step against what Opentrons' own simulator wrote down (ot2_protocol/original).

No test needs the package `opentrons`. How the files were made: ot2_protocol/record_original.py.
"""

import pathlib

import pytest
from pylabrobot.resources import set_tip_tracking, set_volume_tracking

from src.ot2.protocol import Choices, main
from src.ot2.protocol.places import Places
from src.ot2.protocol.plain_deck import fill, plain_deck
from src.ot2.protocol.recorder import recorded_ot2
from tests_cell.ot2_protocol.cases import CASES
from tests_cell.ot2_protocol.steps import differences, read

ORIGINAL = pathlib.Path(__file__).with_name("ot2_protocol") / "original"


@pytest.fixture(autouse=True)
def tracking():
    set_volume_tracking(True)
    yield
    set_volume_tracking(False)
    set_tip_tracking(False)


async def ours(**choices):
    """(steps, why it stopped or None, the deck after the run)"""
    chosen, deck, error = Choices(**choices), plain_deck(), None
    fill(Places(deck), chosen)
    robot, recorder = await recorded_ot2(deck)
    try:
        await main(robot, deck, chosen, say=lambda text: None)
    except RuntimeError as stop:
        error = str(stop)
    return recorder.steps, error, deck


@pytest.mark.parametrize("name", CASES)
async def test_same_steps_as_the_original(name):
    original, head = read(ORIGINAL / f"{name}.txt")
    steps, error, _ = await ours(**head["choices"])
    assert differences(original, steps) == []
    assert bool(error) == bool(head["stops_with"]), (error, head["stops_with"])
