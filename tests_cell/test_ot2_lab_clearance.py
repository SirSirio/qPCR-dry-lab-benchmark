"""The check of the ways of the pipette: small worlds of simple shapes, and then the real deck."""

import asyncio
import types

import numpy as np
import pytest
from pylabrobot.resources import Container, Coordinate, Resource
from pylabrobot.resources.opentrons import OTDeck

from src.ot2 import heights, shapes
from src.ot2.bench import boxes_as_glb
from src.ot2.clearance import Clearance, CollisionAhead
from src.ot2.heights import points_on, side, work_out
from src.ot2.clock import NoClock
from src.ot2.lab import Lab, rehearse
from src.ot2.protocols import Gel
from src.ot2.shapes.__main__ import models_of_the_lab
from src.ot2.speeds import Straight
from src.plr_models.common.parts import mesh


def test_a_model_is_read_as_it_is_drawn(tmp_path):
    file = tmp_path / "two.glb"
    file.write_bytes(boxes_as_glb([((1, 0, 0), 0.5, [((10, 20, 30), (40, 60, 80))]), ((0, 1, 0), 0.5, [((0, 0, 0), (5, 5, 5))])]))
    found = shapes.triangles(str(file)) * 1000
    assert found.shape == (24, 3, 3) and found.min(axis=(0, 1)) == pytest.approx([0, 0, 0]) and found.max(axis=(0, 1)) == pytest.approx([40, 60, 80])


def test_no_gap_between_the_points_of_a_triangle():
    points = points_on(np.array([[(0, 0, 0), (10, 0, 5), (0, 10, 0)]], float), 0.25)
    for x, y in ((1, 1), (3.3, 4.4), (9, 0.5)):
        assert np.hypot(points[:, 0] - x, points[:, 1] - y).min() < 0.25


def test_the_unpacked_shapes_belong_to_the_models_as_they_are():
    old = [path.name for path in models_of_the_lab() if shapes.kept_side(str(path), up=True) is None]
    assert not old, "these models have changed: run  python -m src.ot2.shapes"


SQUARE = np.array([[(-1.4, -1.4, 0), (-1.4, 1.4, 0), (1.4, 1.4, 0)], [(-1.4, -1.4, 0), (1.4, 1.4, 0), (1.4, -1.4, 0)]], float)     # looks down


def test_the_kept_sides_are_those_of_the_triangles():
    """They were worked out once and are only read now. A tip rack from above and a pipette from below, against the triangles."""
    for path in models_of_the_lab():
        if path.name in ("pcr_strip_left.glb", "p20_multi_gen2.glb"):
            for up in (True, False):
                kept, new = side(str(path), up), work_out(str(path), up)
                assert len(kept) == len(new) and kept[:, 2].max() == pytest.approx(new[:, 2].max(), abs=0.01)
                assert kept[:, 2].mean() == pytest.approx(new[:, 2].mean(), abs=0.01)


class Small:
    """One nozzle with a tip of 20 mm, a block of 30 mm with a hole down to 10 mm, and a wall."""

    def __init__(self, monkeypatch, tmp_path):
        deck = OTDeck(with_trash=False)
        block = Resource("block", 40, 40, 30)
        file = tmp_path / "block.glb"       # four walls around a hole of 6 mm, and its floor
        file.write_bytes(boxes_as_glb([((1, 1, 1), 0.5, [((0, 0, 0), (17, 40, 30)), ((23, 0, 0), (40, 40, 30)), ((17, 0, 0), (23, 17, 30)),
                                                       ((17, 23, 0), (23, 40, 30)), ((17, 17, 0), (23, 23, 10))])]))
        block.mesh = mesh(file)
        deck.assign_child_at_slot(block, 1)
        holder = Resource("facility", 1000, 1000, 1000)
        holder.location = Coordinate.zero()
        holder.assign_child_resource(deck, Coordinate.zero())
        monkeypatch.setattr(heights, "model_parts", lambda model, mount: [("the pipette", points_on(SQUARE, 0.25))])
        self.watch = Clearance(types.SimpleNamespace(deck=deck, spots=lambda: [], below=lambda x, y: None))
        tip = types.SimpleNamespace(model="short", get_size_z=lambda: 20.0, parent=None)
        self.pipette = types.SimpleNamespace(mount="left", tips={0: tip}, channels=1, tip_length=20 - 8.25)
        zero = deck.slot_locations[0]
        self.hole = zero.x + 20, zero.y + 20
        monkeypatch.setattr(heights, "tip_shape", lambda tip: np.concatenate([_disc(1, z) for z in np.arange(-20, 0, 1)]))

    def go(self, start, end):
        """Places of the end of the tip."""
        up = 20 - 8.25
        self.watch.look(types.SimpleNamespace(model=None), self.pipette, Straight(*((x, y, z + up) for x, y, z in (start, end))))

    def kinds(self):
        return [finding.kind for finding in self.watch.findings]


def _disc(radius, z):
    grid = np.arange(-radius, radius + 0.1, 0.25)
    return np.array([(x, y, z) for x in grid for y in grid if x * x + y * y <= radius * radius], float)


@pytest.fixture
def small(monkeypatch, tmp_path):
    return Small(monkeypatch, tmp_path)


def test_into_the_hole_and_not_beside_it(small):
    x, y = small.hole
    small.go((x, y, 60), (x, y, 21))
    assert small.kinds() == [], "the tip is in the hole, and the nozzle still above the block"
    with pytest.raises(CollisionAhead, match="The tip on nozzle 1 would go 9.0 mm into block."):
        small.go((x + 5, y, 60), (x + 5, y, 21))


def test_through_the_floor_of_the_hole(small):
    x, y = small.hole
    small.go((x, y, 60), (x, y, 21))
    with pytest.raises(CollisionAhead, match="into block"):
        small.go((x, y, 60), (x, y, 8))


def test_the_nozzle_beside_the_tip_counts_too(small):
    x, y = small.hole
    small.pipette.tips = {}
    small.go((x, y, 60), (x + 100, y, 60))
    small.watch.look(types.SimpleNamespace(model=None), small.pipette, Straight((x + 10, y, 60), (x + 10, y, 31)))
    assert small.kinds() == [], "1 mm of air is no event"
    small.watch.look(types.SimpleNamespace(model=None), small.pipette, Straight((x + 10, y, 60), (x + 10, y, 29.8)))
    assert small.kinds() == ["touches"] and small.watch.told[0]["text"] == "The pipette brushes block."


def test_the_whole_way_is_looked_at_and_not_only_its_ends(small):
    x, y = small.hole
    small.go((x - 60, y, 40), (x + 60, y, 40))
    assert small.kinds() == []
    with pytest.raises(CollisionAhead):
        small.go((x - 60, y, 25), (x + 60, y, 25))
    finding = small.watch.findings[-1]
    assert 0 < finding.when < 1 and finding.stop < finding.when


# ---- the real deck

@pytest.mark.parametrize("choices", [{"num_PCR_strips": 12}, {"num_PCR_strips": 12, "Loading_Buffer": False, "use_ladder_2": True}])
def test_the_protocol_of_the_owner_hits_nothing(choices):
    """It works on the real robot, so a collision here is a fault of a shape or of a place."""
    protocol = Gel()
    done = asyncio.run(rehearse(protocol, protocol.Choices(**choices)))
    assert [said["text"] for said in done.collisions] == [] and done.wrong == [] and not done.broken
    assert done.lab.watch.checks > 200


def test_light_touches_are_one_sentence_for_one_event():
    """The x of the strips in the protocol is a calculated grid, up to 1.7 mm beside the real racks: the tips slide down the walls."""
    protocol = Gel()
    done = asyncio.run(rehearse(protocol, protocol.Choices()))
    texts = [said["text"] for said in done.findings]
    assert len(texts) <= 7 and len(set(texts)) == len(texts)
    assert texts[0] == "At the tube of loading buffer the pipette brushes the tubes of ladder 1, ladder 2 and loading buffer."
    assert "At strip 5 the tips slide down the wall of their tube." in texts
    strip = next(said for said in done.findings if "strip 5" in said["text"])
    assert strip["numbers"][0] == "the tips on nozzles 1 to 8, strip 5: goes in 1.1 mm beside the middle"
    assert strip["numbers"][1].startswith("place: x ")
    assert not any(step.trouble for step in done.steps), "it is no warning"
    data = done.lab.steps.as_data()
    assert [step["status"] for step in data] == ["done"] * 12
    assert sum(bool(step["notes"]) for step in data) == len({said["step"] for said in done.findings})


def test_single_tips_hang_on_the_back_nozzle_for_a_reason():
    """At the tubes of slot 7: with the back nozzle in the tube, the pipette is free of the tip rack behind; with the front one it stands in it."""
    protocol = Gel()
    lab = Lab(protocol, protocol.Choices(), NoClock())

    async def go():
        await lab.robot.setup()
        await lab.robot.left_pipette.pick_up_tips(lab.deck.slots[10]["H12:H12"])
    asyncio.run(go())
    pipette, zero = lab.machine.pipettes["left"], lab.deck.slot_locations[0]
    x, y, low = zero.x + 115.03, zero.y + 181 + 70.75, 8.2 + pipette.tip_length
    lab.watch.look(lab.machine, pipette, Straight((x, y, 150), (x, y, low)))
    assert not any("slot 10" in said["thing"] for said in lab.watch.told)
    with pytest.raises(CollisionAhead):
        lab.watch.look(lab.machine, pipette, Straight((x, y + 63, 150), (x, y + 63, low)))
    assert any("slot 10" in said["thing"] and said["kind"] == "collision" for said in lab.watch.told)
