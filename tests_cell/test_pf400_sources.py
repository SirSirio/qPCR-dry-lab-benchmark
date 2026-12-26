"""Does every answer of the arm's mock that is labelled "recorded" really stand in PyLabRobot's recordings?"""

import json
import pathlib
import re

import pytest
from pylabrobot.brooks.precise_flex.driver.errors import ERROR_CODES
from pylabrobot.brooks.precise_flex.tests import wire_tests

from src.cell.mocks import pf400

RECORDED = {**wire_tests._PF400_REPLIES, **wire_tests._REPLIES}
TABLE = json.loads((pathlib.Path(pf400.__file__).parent / "pf400_replies.json").read_text(encoding="utf-8"))["replies"]


@pytest.mark.parametrize("command", TABLE)
def test_fixed_answers_are_as_recorded(command):
    ours, theirs = TABLE[command]["reply"], RECORDED[command]
    if TABLE[command]["label"].startswith("recorded"):
        assert ours == theirs
    elif command == "pd 16050":
        assert len(ours.split(",")) == len(theirs.split(",")), "only the fifth value is ours"


def test_answers_made_in_code_are_not_called_recorded_without_a_recording():
    commands = {line.split()[0] for line in RECORDED}
    called = {name.removeprefix("do_") for name in dir(pf400.Arm)
              if name.startswith("do_") and re.match("recorded", getattr(pf400.Arm, name).__doc__)}
    assert called and called <= commands


def test_only_the_labelled_code_is_missing_in_the_drivers_table():
    ours = {value[0] if isinstance(value, tuple) else value for name, value in vars(pf400).items()
            if name in ("NO_POWER", "NOT_ATTACHED", "NOT_HOMED", "OUT_OF_RANGE", "NO_STATION", "UNKNOWN", "BAD_VALUES")}
    assert {code for code in ours if code not in ERROR_CODES} == {-2805}
