"""The arm of a robot that is still switched off: in the picture, and not in the model."""

import pytest
from pylabrobot.hamilton.star import STARlet
from pylabrobot.resources import Resource

from src.plr_look.parked import Parked
from src.plr_look.plain_viewer import better_shapes


def places(star):
    return {one.name: (one.get_location_wrt(star).vector(), getattr(one, "model", None), one.parent.name) for one in star.get_all_children()}


async def test_the_parked_arm_is_what_setup_brings_and_only_for_the_picture():
    dress = better_shapes()
    star, parked = STARlet(simulation=True), Parked(dress)
    dress(star)
    before = places(star)
    await parked.lend(star)
    assert places(star) == before
    with parked.shown():
        seen = places(star)
    assert places(star) == before and len(seen) > len(before) + 100
    await star.setup()
    assert places(star) == seen, "the robot's own arm comes to the same place, under the same names"
    with parked.shown():
        assert places(star) == seen, "and then nothing is lent any more"


async def test_a_robot_that_starts_again_gets_the_same_arm_without_a_second_setup():
    parked, dressed = Parked(lambda star: dressed.append(star)), []
    for _ in range(2):
        star = STARlet(simulation=True)
        await parked.lend(star)
        with parked.shown():
            assert any(one.name == "STARlet_pipette_channel_0" for one in star.get_all_children())
    assert len(dressed) == 1


async def test_after_a_mistake_in_the_middle_the_model_is_as_it_was():
    star, parked = STARlet(simulation=True), Parked(lambda star: None)
    await parked.lend(star)
    children, model = list(star.deck.children), star.deck.model
    with pytest.raises(RuntimeError):
        with parked.shown():
            raise RuntimeError
    assert star.deck.children == children and star.deck.model == model
    with Parked(lambda star: None).shown():
        assert Resource("nothing", 1, 1, 1).children == []
