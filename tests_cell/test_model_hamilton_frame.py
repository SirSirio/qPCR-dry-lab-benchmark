"""The frame of the STARlet: files, sizes and sources, that everything stands where PyLabRobot has it, and that the robot notices nothing.

The numbers that a robot depends on stand here a second time, written by hand: a changed spec.json must not pass unseen.
"""

import json
import re

import pytest
from pylabrobot.hamilton.star import STAR, STARlet
from pylabrobot.resources import Coordinate, Resource, cor_96_wellplate_360uL_Fb
from pylabrobot.resources.hamilton import hamilton_plate_carrier_L5_ac, hamilton_tip_carrier_L5

from src.plr_models.common.check import LABELS, _check_probes, read_glb
from src.plr_models.hamilton_frame import dress
from src.plr_models.hamilton_frame.dress import HERE, SHAPES, SPEC, pieces
from src.plr_models.hamilton_star import improve

VALUES = {feature["what"]: feature["value"] for feature in SPEC["features"]}
FILES = ("frame.glb", *SHAPES.values())


@pytest.fixture
async def star():
    star = STARlet(simulation=True)
    carrier = hamilton_plate_carrier_L5_ac("plates")
    carrier[0] = cor_96_wellplate_360uL_Fb("plate")
    star.deck.assign_child_resource(carrier, track=15)
    star.deck.assign_child_resource(hamilton_tip_carrier_L5("tips"), track=3)
    await star.setup()
    yield star
    await star.stop()


def part(star, category):
    return next(thing for thing in star.get_all_children() if thing.category == category)


def meet(one, other, by=0.05):
    return all(min(one[1][i], other[1][i]) - max(one[0][i], other[0][i]) > by for i in range(3))


def at_home(star, category):
    """The solid boxes of a part in the frame of the robot."""
    at = part(star, category).get_location_wrt(star)
    return [(tuple(low[i] + (at.x, at.y, at.z)[i] for i in range(3)), tuple(high[i] + (at.x, at.y, at.z)[i] for i in range(3))) for low, high in pieces(category)]


# ---------------------------------------------------------------- files and numbers
def test_every_number_has_a_source_and_the_shapes_have_the_numbers():
    assert _check_probes(HERE, SPEC) == []
    names = [feature["what"] for feature in SPEC["features"]]
    assert len(names) == len(set(names))
    for feature in SPEC["features"]:
        assert feature["label"] in LABELS and set(re.findall(r"\bsource ([A-Z])\b", feature["source"])) <= set(SPEC["sources"]), feature["what"]
        assert re.findall(r"\bsource ([A-Z])\b", feature["source"]) or feature["label"] == "estimate", feature["what"]
        assert feature["label"] not in ("measured", "estimate") or "uncertainty" in feature, feature["what"]


def test_the_files_are_small_and_all_there():
    found = [read_glb(HERE / name) for name in FILES]
    assert sum(one["triangles"] for one in found) < 38_000                        # PyLabRobot's own frame, tray, housing and loader have about 22,000, and its belt comes on top
    assert sum(one["bytes"] for one in found) < 200_000


def test_the_frame_is_as_large_as_pylabrobot_says():
    frame = read_glb(HERE / "frame.glb")
    assert frame["min"][0] == pytest.approx(0, abs=0.1) and frame["min"][2] == pytest.approx(0, abs=0.1)
    assert frame["max"] == pytest.approx([1130.0, 785.8, 903.0], abs=0.1)
    assert -200 < frame["min"][1] < -150                                          # the window, folded up, stands out to the front
    assert read_glb(HERE / "left_housing.glb")["max"] == pytest.approx([265.0, 779.0, 855.0], abs=0.1)


# ---------------------------------------------------------------- where things stand
async def test_the_places_in_the_numbers_are_those_of_pylabrobot(star):
    for category, place in SPEC["resources"].items():
        if category != "autoload_sled":                                           # that one moves
            at = part(star, category).get_location_wrt(star)
            assert (at.x, at.y, at.z) == pytest.approx(place, abs=0.06), category
    surface = star.deck.get_location_wrt(star).z + 100
    assert VALUES["deck surface"] == pytest.approx(surface) == 180.5
    first = star.deck.get_location_wrt(star).x + star.deck.track_to_location(1).x
    assert VALUES["first slide block"] == pytest.approx(first, abs=0.05)


async def test_carriers_and_tools_go_into_nothing(star):
    solid = pieces("frame") + at_home(star, "waste_block") + at_home(star, "autoload_loading_tray")
    for name in ("plates", "tips"):
        thing = star.deck.get_resource(name)
        at = thing.get_location_wrt(star)
        box = ((at.x, at.y, at.z), (at.x + thing.get_size_x(), at.y + thing.get_size_y(), at.z + thing.get_size_z()))
        # the strip at the back reaches 3 mm into the end of a carrier: so it finds its place
        assert not [other for other in solid if meet(box, other, by=3.05)], name
        assert at.z == pytest.approx(180.5)


async def test_the_arm_passes_under_the_roof_and_between_window_and_back(star):
    arm = part(star, "x_arm")
    at = arm.get_location_wrt(star)
    for x in (95.0, 450.0, 800.2):                                                # its reach on a real STARlet, see hamilton_star/NOTES.md
        left = star.deck.get_location_wrt(star).x + x - 223.0
        beam = ((left, at.y, at.z), (left + 400.5, at.y + 712.0, at.z + 140.0))
        hit = [other for other in pieces("frame") + at_home(star, "left_extension_housing") if meet(beam, other)]
        assert not hit, (x, hit)


async def test_the_grippers_and_the_needles_have_room(star):
    holder = read_glb(HERE / "gripper_holder.glb")
    assert holder["size"] == pytest.approx([39.0, 61.4, 19.5], abs=0.1)
    block = part(star, "waste_block").get_location_wrt(star)
    rack = part(star, "tip_rack")
    spots = [spot.get_location_wrt(star, "c", "c", "b") for spot in rack.get_all_items()]
    y0, y1, shelf = VALUES["needle holes"]
    assert all(y0 < spot.y < y1 for spot in spots) and all(spot.z == pytest.approx(shelf) for spot in spots)
    assert all(spot.x == pytest.approx(903.0 + (block.x - 891.2), abs=1.0) for spot in spots)


# ---------------------------------------------------------------- dress
async def test_dress_changes_nothing_that_the_robot_reads(star):
    before = {thing.name: thing.get_location_wrt(star) for thing in star.get_all_children()}
    def saved():
        return re.sub(r"#\d+", "#", json.dumps(star.deck.serialize()))            # PyLabRobot counts its needles anew each time
    as_it_was = saved()
    dress(dress(star))
    assert {thing.name: thing.get_location_wrt(star) for thing in star.get_all_children()} == before
    assert saved() == as_it_was
    assert star.mesh["path"].endswith("frame.glb")
    for category, file in SHAPES.items():
        assert part(star, category).mesh["path"].endswith(file)


async def test_what_setup_brings_is_dressed_too():
    star = improve(STARlet(simulation=True))
    assert star.mesh["path"].endswith("frame.glb")
    await star.setup()
    assert part(star, "autoload_loading_tray").mesh["path"].endswith("tray.glb")
    assert part(star, "autoload_sled").solid_pieces == pieces("autoload_sled")
    await star.stop()


def test_another_robot_and_other_things_are_left_alone():
    big = dress(STAR(simulation=True))
    assert not hasattr(big, "mesh")
    room = Resource("room", 3000, 3000, 3000)
    small = STARlet(simulation=True)
    room.assign_child_resource(small, location=Coordinate(100, 100, 0))
    dress(room)
    assert not hasattr(room, "mesh") and hasattr(small, "mesh")
