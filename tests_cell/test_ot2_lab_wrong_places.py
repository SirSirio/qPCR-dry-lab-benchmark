"""A wrong place in the program must go wrong in the lab, too, and the lab must say it in plain words.

Each test moves one place of the protocol and lets one strip run in no time.
"""

import asyncio
import dataclasses

import pytest
from pylabrobot.resources import Coordinate

from src.ot2.lab import rehearse
from src.ot2.protocol import places
from src.ot2.protocols import Gel


@pytest.fixture
def run(monkeypatch):
    """run("gel1_left_lane1", y=3): one strip, with this place moved by so many mm. `to`: the place stands where another one is."""
    def go(name=None, x=0.0, y=0.0, z=0.0, to=None, **choices):
        points = dict(places.POINTS)
        if name:
            slot, *at = points[to or name]
            points[name] = (slot, at[0] + x, at[1] + y, at[2] + z)
        monkeypatch.setattr(places, "POINTS", points)
        protocol = Gel()
        return asyncio.run(rehearse(protocol, protocol.Choices(**{"num_PCR_strips": 1, "use_ladder_1": False, **choices})))
    return go


def said(done) -> str:
    return "\n".join(done.wrong)


def test_the_right_places_give_no_warning(run):
    done = run()
    assert done.wrong == [] and not done.broken


def test_a_lane_that_is_the_next_one(run):
    done = run("gel1_left_lane1", y=3, Loading_Buffer=False)
    assert "gel 1, left row, lane 1" in said(done) and "gel 1, left row, lane 2" in said(done) and len(done.wrong) == 1
    assert done.wrong[0].startswith("The program gives into")
    assert done.steps[-1].trouble == done.wrong[0], "it stands at its step before the run begins"


def test_a_tip_over_the_liquid_draws_air(run):
    done = run("PCR_strip_1", z=7, Loading_Buffer=False)
    world = done.lab.world
    assert len(done.wrong) == 1 and "over the liquid" in done.wrong[0]
    assert "8 tips drew 5 \u00b5L of air instead of liquid from strip 1" in done.wrong[0]
    lane = [vessel.volume for name, vessel in world.vessels.items() if name.startswith("gel1_left_lane1")]
    assert lane == [0] * 8, "the gel gets nothing"


def test_a_little_too_high_draws_until_the_level_is_at_the_tip(run):
    """10 uL stand about 2 mm high. From 1.9 mm over the floor a part of the 5 uL can be drawn."""
    done = run("PCR_strip_1", z=2.8, Loading_Buffer=False)
    volumes = [vessel.volume for name, vessel in done.lab.world.vessels.items() if name.startswith("gel1_left_lane1")]
    assert all(0.5 < volume < 4.9 for volume in volumes) and "of air" in said(done)


def test_the_buffer_strip_where_no_strip_stands(run):
    done = run("PCR_strip_LB", to="PCR_strip_5")
    assert "the loading buffer strip" in done.wrong[0] and "is lost" in done.wrong[0]
    assert any("8 tips drew 1.01 \u00b5L of air instead of liquid from the loading buffer strip" in one for one in done.wrong)
    gel = [vessel for name, vessel in done.lab.world.vessels.items() if name.startswith("gel1_left_lane1")]
    assert all("buffer" not in vessel.liquids for vessel in gel)


def test_a_gel_that_is_lower_than_the_program_believes(run):
    done = run("gel1_left_lane1", z=10, Loading_Buffer=False)
    assert len(done.wrong) == 1 and "gel 1, left row, lane 1" in done.wrong[0] and "of 8 tips is lost" in done.wrong[0]


def test_one_tube_further_is_the_same_strip_but_not_the_same_tubes(run):
    """9 mm to the front: the pipette would hit the rack with its last tip, so the check stops it; without the check the tubes are the wrong ones."""
    protocol = Gel()
    points = dict(places.POINTS)
    slot, x, y, z = points["PCR_strip_1"]
    before, places.POINTS = places.POINTS, {**points, "PCR_strip_1": (slot, x, y - 9, z)}
    try:
        done = asyncio.run(rehearse(protocol, protocol.Choices(num_PCR_strips=1, use_ladder_1=False, Loading_Buffer=False), check=False))
    finally:
        places.POINTS = before
    assert "other tubes of strip 1" in said(done)


def test_more_than_a_well_holds(run):
    done = run(Loading_Buffer=False, sample_volume=14.0)
    assert any("holds 11 \u00b5L" in one and "runs over the gel" in one for one in done.wrong)


def test_a_collision_names_what_the_program_wanted(run):
    done = run("PCR_strip_1", x=5, Loading_Buffer=False)
    hit = next(one for one in done.findings if one["kind"] == "collision")
    assert hit["text"].startswith("The tips on nozzles 1 to 8 would go ") and hit["text"].endswith("on the way to strip 1.")
    assert "strip rack 1" in hit["text"] and "Go to strip 1" in done.commands[-1] and any("height" in line for line in hit["numbers"])
    assert done.steps[-1].trouble == hit["text"]
    assert [one["text"] for one in done.collisions] == [hit["text"]], "the way out of it again is no second collision"


def test_the_tip_racks_place_is_shown_in_the_words_of_the_step(run):
    done = run()
    assert "Go to the tube of loading buffer" in done.commands[1] and "Go to strip 1" in done.commands[2]


def test_dataclasses_of_the_protocol_are_not_changed():
    assert dataclasses.is_dataclass(places.Place) and places.Place("a", Coordinate(0, 0, 0)).wells == ()
