"""How long a move of the arm takes, and where the arm is on the way. Arithmetic only."""

import json
import math
import pathlib

import pytest

from src.cell.mocks import pf400
from src.cell.mocks.pf400_motion import plan
from src.cell.rooms.room import VERSIONS, Room

SPEEDS = (500, 360, 720, 720, 400, 750)
ACCELERATIONS = (1000,) * 6
HOME = (100, 0, 180, 180, 100, 0)


def move(target, **percent):
    return plan(HOME, target, 10.0, SPEEDS, ACCELERATIONS, **percent)


def test_a_long_move_speeds_up_drives_and_brakes():
    """1500 mm of rail at 750 mm/s and 1000 mm/s2: 2 s of driving, and 0.75 s for getting fast and slow."""
    motion = move((100, 0, 180, 180, 100, 1500))
    assert motion.seconds == pytest.approx(2.75) and motion.end == pytest.approx(12.75)
    assert motion.at(10.75)[5] == pytest.approx(750 * 0.75 / 2)
    assert motion.at(10 + 2.75 / 2)[5] == pytest.approx(750)
    assert (motion.at(9), motion.at(99)) == (HOME, motion.target)


def test_a_short_move_never_gets_fast():
    assert move((110, 0, 180, 180, 100, 0)).seconds == pytest.approx(2 * math.sqrt(10 / 1000))


def test_the_set_percentages_count():
    slow = move((100, 0, 180, 180, 100, 1500), speed=50)
    assert slow.seconds == pytest.approx(1500 / 375 + 0.375)
    assert move((110, 0, 180, 180, 100, 0), acceleration=25, deceleration=25).seconds == pytest.approx(0.4)


def test_all_axes_arrive_together_and_the_slowest_decides():
    both = move((100, 0, 270, 180, 100, 1500))
    assert both.seconds == move((100, 0, 180, 180, 100, 1500)).seconds
    here = both.at(10 + both.seconds / 2)
    assert (here[2], here[5]) == (pytest.approx(225), pytest.approx(750))


def test_no_distance_takes_no_time():
    assert move(HOME).seconds == 0 and move(HOME).at(10) == HOME


def test_every_reply_from_the_table_says_where_it_comes_from():
    """Plan 14: every reply is recorded, manual, inferred or invented."""
    table = json.loads((pathlib.Path(pf400.__file__).parent / "pf400_replies.json").read_text(encoding="utf-8"))
    assert "PyLabRobot" in table["source"] and "MIT" in table["source"]
    for command, entry in table["replies"].items():
        assert entry["label"].split(":")[0] in ("recorded", "manual", "inferred", "invented"), command


def test_the_fold_pose_is_the_same_in_every_room():
    """The mock is not told the room, so its check of unsafe moves rests on this."""
    assert {Room.load(version).fold for version in VERSIONS} == {pf400.FOLD}
