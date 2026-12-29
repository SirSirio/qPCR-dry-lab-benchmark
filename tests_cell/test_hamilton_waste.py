"""A tip that is thrown away falls into the bag of the STARlet and stays there."""

import pytest
from pylabrobot.hamilton.star import STAR, STARlet
from pylabrobot.hamilton.star.driver.features.pipettes import Pipettes
from pylabrobot.resources import set_tip_tracking, set_volume_tracking
from pylabrobot.resources.hamilton import hamilton_96_tiprack_300uL_filter, hamilton_tip_carrier_L5

from src.plr_models.hamilton_frame.dress import SPEC
from src.plr_models.hamilton_frame.waste import catch_tips, in_the_bag, room_in_the_bag

V = {feature["what"]: feature["value"] for feature in SPEC["features"]}


@pytest.fixture(autouse=True)
def as_pylabrobot_was():
    """`catch_tips` changes a class of PyLabRobot for the whole program, and the other tests want it as it came."""
    before = dict(vars(Pipettes))
    set_tip_tracking(True)
    set_volume_tracking(True)
    yield
    set_tip_tracking(False)
    set_volume_tracking(False)
    for name in set(vars(Pipettes)) - set(before):
        delattr(Pipettes, name)
    Pipettes._release_modelled_tip = before["_release_modelled_tip"]


async def a_robot(kind=STARlet):
    star = kind(simulation=True)
    carrier = hamilton_tip_carrier_L5("tips")
    carrier[0] = rack = hamilton_96_tiprack_300uL_filter("rack")
    star.deck.assign_child_resource(carrier, track=3)
    await star.setup()
    return star, rack


def ends(star, tip):
    """The middles of the lower end and of the collar, in the frame of the robot."""
    return [tip.get_location_wrt(star, "c", "c", z) for z in "bt"]


async def test_eight_tips_lie_in_the_bag_and_nothing_vanishes():
    star, rack = await a_robot()
    catch_tips()
    await star.pipettes.pick_up_tips(rack["A1:H1"])
    held = [star.pipettes.get_mounted_tip(channel) for channel in range(8)]
    held[2].tracker.set_volume(12)
    await star.pipettes.discard_tips()
    assert {id(tip) for tip in in_the_bag(star)} == {id(tip) for tip in held}
    assert held[2].tracker.get_used_volume() == 12, "it keeps what was in it"
    assert not any(star.pipettes.get_mounted_tip(channel) for channel in range(8))
    for tip in held:
        for end in ends(star, tip):
            x0, x1, y0, y1 = room_in_the_bag(end.z)
            assert x0 - 1 < end.x < x1 + 1 and y0 - 1 < end.y < y1 + 1 and V["bag"] < end.z < V["bag"] + 40


async def test_they_lie_on_each_other_and_not_in_each_other():
    star, rack = await a_robot()
    catch_tips()
    for column in range(1, 13):
        await star.pipettes.pick_up_tips(rack[f"A{column}:H{column}"])
        await star.pipettes.discard_tips()
    lines = [[(at.x, at.y, at.z) for at in ends(star, tip)] for tip in in_the_bag(star)]
    assert len(lines) == 96
    assert max(point[2] for line in lines for point in line) < V["bag ring"][5], "a whole rack does not fill the bag"
    # The narrow half of a tip is over 0.6 mm wide and the collar 8 mm. Two axes that cross nearer than a millimetre would lie in each other.
    close = sum(_distance(one, other) < 1.0 for k, one in enumerate(lines) for other in lines[:k])
    assert close <= 2, f"{close} pairs"


def _distance(one, other, steps=40):
    import numpy as np

    a, b = (np.linspace(line[0], line[1], steps) for line in (one, other))
    return float(np.sqrt(((a[:, None] - b[None]) ** 2).sum(axis=2)).min())


async def test_the_fall_begins_at_the_channel_and_goes_down_over_the_steel():
    star, rack = await a_robot()
    falls = []
    catch_tips(falls.append)
    await star.pipettes.pick_up_tips(rack["A1:H1"])
    await star.pipettes.discard_tips()
    assert len(falls) == 8
    fall = falls[0]
    assert 0.2 < fall.seconds < 0.8
    way = [fall.pose(fall.seconds * k / 40) for k in range(41)]
    assert way[0].tilt == 0 and way[-1] == fall.rest
    assert all(after.end[2] <= before.end[2] + 0.01 for before, after in zip(way, way[1:-12])), "no tip goes up before it touches the others"
    steps = [max(abs(a - b) for a, b in zip(one.end, other.end)) for one, other in zip(way, way[1:])]
    assert max(steps) < 45, "no jump: at most 4 m/s"
    fall.at(0)
    first = ends(star, fall.tip)[0]
    fall.at(fall.seconds)
    assert first.z - ends(star, fall.tip)[0].z > 150


async def test_a_new_robot_has_an_empty_bag_and_its_run_looks_the_same():
    lie = []
    for _ in range(2):
        star, rack = await a_robot()
        catch_tips()
        assert in_the_bag(star) == []
        await star.pipettes.pick_up_tips(rack["A1:H1"])
        await star.pipettes.discard_tips()
        lie.append([str(tip.location) for tip in in_the_bag(star)])
    assert lie[0] == lie[1]


async def test_a_tip_that_goes_back_to_its_rack_is_not_waste():
    star, rack = await a_robot()
    catch_tips()
    await star.pipettes.pick_up_tips(rack["A1:H1"])
    await star.pipettes.drop_tips(rack["A1:H1"])
    assert in_the_bag(star) == [] and all(spot.has_tip() for spot in rack["A1:H1"])


async def test_another_robot_is_as_before():
    star, rack = await a_robot(STAR)
    catch_tips()
    await star.pipettes.pick_up_tips(rack["A1:H1"])
    await star.pipettes.discard_tips()
    assert in_the_bag(star) == [], "we have not built its waste"
