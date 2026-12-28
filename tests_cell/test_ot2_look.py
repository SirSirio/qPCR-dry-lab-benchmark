"""What the page of the OT-2 lab gets for its picture: camera places, the other pipette, the colours in the gels. How it looks was judged by eye."""

import pytest

from src.ot2 import show
from src.ot2.bench import Bench
from src.ot2.clock import NoClock
from src.ot2.lab import Lab
from src.ot2.liquids import Vessel
from src.ot2.protocols import Gel


@pytest.fixture
def lab():
    protocol = Gel()
    lab = Lab(protocol, protocol.Choices(), NoClock(), check=False)
    lab.world.room(Bench())
    return lab


@pytest.fixture
def settings(lab):
    return show.look(lab).data["settings.json"]()


def test_no_view_cuts_anything_open(settings):
    """The owner wants to see the machine as a person beside it would. So each view is a place to stand, and nothing in the way is cut."""
    views = [*settings["views"], *settings["places"]]
    assert not any("open" in view for view in views) and settings["near"]
    assert [view["name"] for view in views if "eye" not in view] == ["Whole machine"], "that one is seen from outside"
    assert all(follow["eye"] for follow in settings["follow"])


def test_one_tip_is_seen_from_the_side(lab, settings):
    """It hangs on the back nozzle, and the pipette would hide it from the front. The page looks at what hangs on these eight places."""
    [follow] = settings["follow"]
    assert follow["hands"] == [shaft.name for shaft in lab.world.model.pipette("left").shafts]
    (x, y, _), (front_x, front_y, _) = follow["alone"], follow["eye"]
    assert x / -y > 1 > front_x / -front_y, "more from the right than from the front"


def test_nobody_stands_in_a_thing(lab, settings):
    boxes = []
    for thing in (slot.resource for slot in lab.world.deck.children if getattr(slot, "resource", None)):
        low, high = thing.get_absolute_location(), thing.get_absolute_location("r", "b", "t")
        boxes.append((thing.name, (low.x, low.y, low.z), (high.x, high.y, high.z)))
    for view in [*settings["views"], *settings["places"]]:
        if "eye" in view:
            assert not [name for name, low, high in boxes if all(a - 20 < v < b + 20 for a, v, b in zip(low, view["eye"], high))], view["name"]


def test_the_menu_is_short(settings):
    assert [view["name"] for view in settings["views"]] == ["Front", "Like your film", "From above", "Whole machine"]
    assert [view["name"] for view in settings["places"]] == ["Gel 1", "Gel 2", show.LOADED, "Samples and tubes", "Samples 7 to 12", "Tips", "Trash"]
    assert [one["label"] for one in settings["follow"]] == ["the pipette"]
    assert settings["one_machine"] and settings["spare"] == [""], "no strip and no well can be followed: they never move"


def test_the_other_pipette_hangs_there_and_does_nothing(lab):
    show.look(lab)
    show.liquids(lab)           # both make sure of it, and it comes once
    pipette = lab.world.model.pipettes["right"]
    assert pipette.kind == "p300_multi_gen2" and lab.world.model.nozzle("right").z == pytest.approx(pipette.highest)
    assert list(lab.machine.pipettes) == ["left"] and lab.world.model.active == "left"
    assert show.about(lab)[pipette.name]["title"].startswith("P300")


def test_a_loaded_well_is_dark_and_a_ladder_keeps_its_colour(lab):
    def colour(name: str, **liquids) -> str:
        lab.world.vessels[name] = Vessel(**liquids)
        return next(layers[0][1] for known, layers in show.levels(lab) if known == name)

    def light(code: str) -> int:
        return sum(int(code[k:k + 2], 16) for k in (1, 3, 5))
    wells = [name for name in lab.world.vessels if name.startswith("gel1")]
    tube = "PCR_strip_1_A1"
    assert light(colour(wells[0], sample=4, buffer=1)) < 0.65 * light(colour(tube, sample=4, buffer=1))
    assert colour(wells[1], ladder_1=5) == colour(tube, ladder_1=5)


def test_at_the_end_one_sees_the_gels_that_are_there(lab, settings):
    wanted = show.liquids(lab).data["shapes.json"]()["at_the_end"]
    assert wanted == show.LOADED and wanted in [view["name"] for view in settings["places"]]
    lab.world.deck.children[1].resource.unassign()
    names = [view["name"] for view in show.look(lab).data["settings.json"]()["places"]]
    assert show.liquids(lab).data["shapes.json"]()["at_the_end"] in names and show.LOADED not in names
