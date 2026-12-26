"""What is solid: machines that hold a plate, racks with tips and tubes, lids, pipettes. Real things of PyLabRobot's library."""

import pytest
from pylabrobot.legacy.plate_reading import PlateReader, PlateReaderChatterboxBackend
from pylabrobot.resources import Coordinate, Deck, Lid, Resource, ResourceHolder, cor_96_wellplate_360uL_Fb
from pylabrobot.resources.container_rack import ContainerRack
from pylabrobot.resources.hamilton import hamilton_96_tiprack_1000uL_filter, hamilton_plate_carrier_L5_ac
from pylabrobot.resources.tube import Tube
from pylabrobot.resources.tube_rack import TubeRack
from pylabrobot.resources.utils import create_ordered_items_2d

from src.plr_collisions import Checker, Move, solid_boxes


def room(**things) -> Resource:
    tree = Resource("room", 4000, 4000, 2000)
    tree.location = Coordinate.zero()
    for thing, corner in things.values():
        tree.assign_child_resource(thing, Coordinate(*corner))
    return tree


def heights(tree, name) -> list[tuple]:
    return sorted((round(box.bottom, 1), round(box.top, 1)) for box in solid_boxes(tree) if box.name == name)


def cart_past(tree, height: float) -> list[str]:
    """What a flat cart hits that drives along x over the things, at this height."""
    cart = Resource("cart", 20, 60, 4)
    tree.assign_child_resource(cart, Coordinate(100, 1010, height))
    found = [found.thing for found in Checker(tree).check([Move(cart, shift=(2000, 0, 0))]) if found.kind == "collision"]
    cart.unassign()
    return found


# ---- machines and holders

def test_a_machine_with_a_plate_inside_stays_full():
    """A plate reader is a "holder" in PyLabRobot. Its plate is inside, so nobody can drive through it."""
    reader = PlateReader("reader", 200, 200, 300, backend=PlateReaderChatterboxBackend(), child_location=Coordinate(30, 50, 30))
    tree = room(reader=(reader, (1000, 1000, 0)))
    assert heights(tree, "reader") == [(0, 300)] and cart_past(tree, 200) == ["reader"]
    reader.assign_child_resource(cor_96_wellplate_360uL_Fb("P1"))
    assert heights(tree, "reader") == [(0, 300)] and cart_past(tree, 200) == ["reader"]


@pytest.mark.parametrize("deep", [0, 10])
def test_a_place_on_top_of_something_is_free_with_and_without_a_plate(deep):
    """A shaker with a recess of 10 mm: a plate stands out of it. It must be able to go down into its own seat."""
    shaker = ResourceHolder("shaker", 140, 100, 60, child_location=Coordinate(5, 5, 60 - deep))
    tree = room(shaker=(shaker, (1000, 1000, 0)))
    assert heights(tree, "shaker") == [(0, 60 - deep)]
    plate = cor_96_wellplate_360uL_Fb("P1")
    tree.assign_child_resource(plate, Coordinate(1005, 1005, 100))
    assert [found.kind for found in Checker(tree).check([Move(plate, shift=(0, 0, 60 - deep - 100))])] == ["touches"]
    shaker.assign_child_resource(plate)
    assert heights(tree, "shaker") == [(0, 60 - deep)]


def test_a_carrier_is_open_from_above_and_an_empty_deck_is_only_space():
    carrier = hamilton_plate_carrier_L5_ac("carrier")
    carrier[0] = plate = cor_96_wellplate_360uL_Fb("P1")
    tree = room(carrier=(carrier, (1000, 1000, 0)))
    [(_, top)] = heights(tree, "carrier")
    assert top <= plate.get_absolute_location().z + 0.1 < carrier.get_size_z(), "the plate can be lifted out"
    assert heights(tree, "P1"), "and it is looked at by itself"
    assert solid_boxes(room(deck=(Deck(1000, 800, 900, name="deck"), (0, 0, 0)))) == []


# ---- what sits in a rack

def test_tips_reach_out_of_their_rack():
    rack = hamilton_96_tiprack_1000uL_filter("tips")
    tree = room(rack=(rack, (1000, 1000, 100)))
    bottom, top = min(low for low, _ in heights(tree, "tips")), max(high for _, high in heights(tree, "tips"))
    tip = rack.get_item("A1").tip
    assert bottom == pytest.approx(tip.get_absolute_location().z, abs=0.1) and bottom < 50 and top >= 100 + rack.get_size_z() - 0.1
    assert cart_past(tree, 60) == ["tips"]
    rack.empty()
    assert cart_past(tree, 60) == [], "without tips there is nothing below the rack"


def test_a_checker_notices_that_the_tips_are_gone():
    rack = hamilton_96_tiprack_1000uL_filter("tips")
    tree = room(rack=(rack, (1000, 1000, 100)), cart=(cart := Resource("cart", 20, 60, 4), (100, 1010, 60)))
    checker = Checker(tree)
    assert checker.check([Move(cart, shift=(2000, 0, 0))])
    rack.empty()
    assert checker.check([Move(cart, shift=(2000, 0, 0))]) == []


def test_a_rack_with_tips_that_is_carried_drags_them_along():
    rack = hamilton_96_tiprack_1000uL_filter("tips")
    tree = room(rack=(rack, (100, 1000, 100)), low=(Resource("low thing", 50, 50, 60), (1000, 1020, 0)))
    assert [found.thing for found in Checker(tree).check([Move(rack, shift=(1500, 0, 0))])] == ["low thing"]


def test_tubes_stand_out_of_their_rack():
    slots = create_ordered_items_2d(ResourceHolder, 2, 2, 10, 10, 5, 40, 40, size_x=20, size_y=20, size_z=0)
    rack = TubeRack("rack", 100, 100, 48, ordered_items=slots)
    assert isinstance(rack, ContainerRack)
    tree = room(rack=(rack, (1000, 1000, 0)))
    assert cart_past(tree, 70) == []
    rack["A1"][0].assign_child_resource(Tube("tube", 15, 15, 90, max_volume=1000))
    assert cart_past(tree, 70) == ["rack"]


def test_a_lid_that_stands_out_counts():
    plate = cor_96_wellplate_360uL_Fb("P1")
    tree = room(plate=(plate, (1000, 1000, 100)))
    high = 100 + plate.get_size_z() + 4
    assert cart_past(tree, high) == []
    plate.assign_child_resource(Lid("lid", 127, 85, 12, nesting_z_height=2))
    assert cart_past(tree, high) == ["lid"]


def test_the_plates_in_a_picture_are_solid_but_not_the_picture():
    machine = Resource("machine", 200, 200, 200)
    bucket = ResourceHolder("bucket", 130, 90, 0)
    machine.assign_child_resource(bucket, Coordinate(20, 20, 50))
    bucket.assign_child_resource(cor_96_wellplate_360uL_Fb("P1"))
    tree = room(machine=(machine, (1000, 1000, 0)))
    assert {box.name for box in solid_boxes(tree)} == {"machine"}
    assert {box.name for box in solid_boxes(tree, pictures={id(machine)})} == {"P1"}
    cart = Resource("cart", 20, 60, 4)
    tree.assign_child_resource(cart, Coordinate(100, 1020, 55))
    assert [found.thing for found in Checker(tree, leave_out=[machine]).check([Move(cart, shift=(2000, 0, 0))])] == ["P1"]
