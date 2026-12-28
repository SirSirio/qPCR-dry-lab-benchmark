"""The parts on the deck of the OT-2: files, places, liquids, and how far the owner's calibrated points are from the shapes."""

import collections
import hashlib
import json

import pytest
from pylabrobot.resources import Container, Coordinate, Resource, Tip, TipRack
from pylabrobot.resources.opentrons import OTDeck
from pylabrobot.visualizer3D.scene import build_scene

from src.plr_models.common.check import LABELS, _check_probes, read_glb
from src.plr_models.common.parts import NOTHING, load_spec
from src.plr_models.gel_parts import (CALIBRATED, CLEAR, LOADING_BUFFER, SAMPLE_WITH_BUFFER, Contents, FilterTip20, GelWell, PcrTube, TipRack20,
                                      build_deck, compare_with_protocol)
from src.plr_models.gel_parts.contents import height_of, volume_of
from src.plr_models.gel_parts.resource import HERE, SIZE, containers

SPEC = load_spec(HERE)


@pytest.fixture(scope="module")
def deck():
    return build_deck(OTDeck())


def at(deck, name, slot):
    """The corner of a thing, from the corner of a slot."""
    place = deck.get_resource(name).get_location_wrt(deck) - deck.slot_locations[slot - 1]
    return place.x, place.y, place.z


# ---- files

def test_every_number_has_a_source_and_a_label():
    names = [feature["what"] for feature in SPEC["features"]]
    assert len(names) == len(set(names))
    for feature in SPEC["features"]:
        assert feature["label"] in LABELS and len(feature["source"]) > 10 and feature["unit"], feature["what"]
        assert feature["label"] not in ("measured", "estimate") or feature["uncertainty"] > 0, feature["what"]


def test_the_shapes_have_the_sizes_in_the_spec():
    """measured.json holds what rays hit in the finished files, and a mark of each file: a changed file or number fails here."""
    assert len(SPEC["probes"]) > 20 and not _check_probes(HERE, SPEC)
    for glb, size in {"rack_01_16_pink": "rack size", "rack_17_32_pink": "rack size", "rack_33_48_pink": "rack size", "buffer_rack_pink": "buffer rack size",
                      "rack_holder_pink": "rack holder size", "rack_holder_green": "rack holder size", "gel_adapter_pink": "gel adapter size",
                      "gel_adapter_green": "gel adapter size", "casting_stand": "casting stand size", "gel_tray": "gel tray size", "gel": "gel size",
                      "trash": "trash size"}.items():
        found = read_glb(HERE / f"{glb}.glb")
        assert found["size"] == pytest.approx(SIZE[size], abs=0.15), glb
        assert found["min"] == pytest.approx([0, 0, 0], abs=0.1), glb


def test_the_three_racks_have_different_numbers():
    marks = {hashlib.sha256((HERE / f"rack_{n}_pink.glb").read_bytes()).hexdigest() for n in ("01_16", "17_32", "33_48")}
    assert len(marks) == 3


def test_the_whole_deck_stays_light():
    """Everything on it drawn at once, with liquid in every tube and gel well."""
    deck = build_deck(OTDeck())
    for thing in deck.get_all_children():
        if isinstance(thing, GelWell):
            thing.set_contents(6, SAMPLE_WITH_BUFFER)
    drawn = [thing.mesh["path"] for thing in deck.get_all_children() if getattr(thing, "mesh", None)]
    triangles = {path: read_glb(path)["triangles"] for path in set(drawn) if path != str(NOTHING.resolve())}
    assert sum(triangles.get(path, 0) for path in drawn) < 150_000
    assert sum(path.stat().st_size for path in HERE.glob("*.glb")) < 600_000
    kinds = len(build_scene(deck).models)
    assert kinds < 60, "equal tubes and tips must look equal to the viewer, or it draws each of them alone"


# ---- places

def test_the_things_are_where_the_protocol_has_them(deck):
    slots = [thing.name if thing else None for thing in deck.slots]
    assert slots[:3] == ["gel1_adapter", "gel2_adapter", None] and slots[3:6] == [None] * 3
    assert slots[6:] == ["rack_holder_1", "rack_holder_2", None, "tiprack_20_main", "tiprack_20_aux", "trash_container"]
    for name in CALIBRATED:
        wells = containers(deck.get_resource(name))
        assert len(wells) == (1 if "ladder" in name or "eppendorf" in name else 4 if "lane3" in name else 8), name
        ys = [well.get_location_wrt(deck).y for well in wells]
        assert [a - b for a, b in zip(ys, ys[1:])] == pytest.approx([9] * (len(ys) - 1)), name     # from the back to the front


def test_a_rack_stands_on_the_blocks_and_not_on_the_floor(deck):
    """The notch in a rack is lower than the block in it: a gap stays open under the rack, as in the photos."""
    side, notch = SIZE["rack notch"]
    top = SIZE["rack holder size"][2]
    assert at(deck, "rack_1", 7)[2] == pytest.approx(top - notch) and top - notch > SIZE["rack holder floor"] + 2
    for place in range(4):
        name = f"rack_{place + 1}" if place < 3 else "buffer_rack"
        middle = place * SIZE["racks apart"]
        assert at(deck, name, 7)[0] == pytest.approx(middle)
        assert SIZE["rack holder block"][0] / 2 < side        # half a block goes into the notch of each neighbour


def test_all_25_wells_of_a_row_are_4_5_apart(deck):
    for gel in (1, 2):
        for side in ("left", "right"):
            wells = [w for lane in ("lane1", "lane2", "lane3_front", "lane3_back", "ladder") for w in containers(deck.get_resource(f"gel{gel}_{side}_{lane}"))]
            ys = sorted(w.get_location_wrt(deck).y for w in wells)
            assert len(ys) == 25 and [b - a for a, b in zip(ys, ys[1:])] == pytest.approx([4.5] * 24)


def test_tips_stand_as_in_opentrons_definition(deck):
    rack = deck.get_resource("tiprack_20_main")
    assert isinstance(rack, TipRack) and len(rack.get_all_items()) == 96
    for spot, x, y in (("A1", 14.36, 74.26), ("H1", 14.36, 11.26), ("A12", 113.36, 74.26)):
        tip = rack.get_item(spot).tip
        low = tip.get_location_wrt(rack, "c", "c", "b")
        assert (low.x, low.y, low.z) == pytest.approx((x, y, 25.49))
        assert tip.get_location_wrt(rack, "c", "c", "t").z == pytest.approx(64.69)
        assert tip.maximal_volume == 20 and tip.has_filter


def test_a_tip_comes_back_to_its_place():
    rack = TipRack20("rack")
    spot = rack.get_item("C3")
    tip = spot.unassign_tip()
    assert spot.tip is None
    spot.assign_tip(tip)
    assert tip.location == Coordinate((3.27 - 5.4) / 2, (3.27 - 5.4) / 2, 0)


def test_fewer_strips_and_gels():
    deck = build_deck(OTDeck(), strips=3, gels=1, tips=False, filled=False)
    names = [thing.name for thing in deck.get_all_children()]
    assert "PCR_strip_3" in names and "PCR_strip_4" not in names and "gel2_adapter" not in names
    assert not [thing for thing in deck.get_all_children() if isinstance(thing, (Tip, Contents))]


# ---- liquids

def test_volume_and_height_belong_together():
    for profile in (PcrTube.PROFILE, FilterTip20.PROFILE):
        for volume in (0.5, 5, 12, 19):
            assert volume_of(height_of(volume, profile), profile) == pytest.approx(volume, rel=1e-3)
    assert height_of(1500, SIZE["1.5 mL tube, inside"]) == pytest.approx(33, abs=2)          # PyLabRobot's Thermo tube: 33.8
    assert volume_of(20, PcrTube.PROFILE) > 200                                             # a 0.2 mL tube holds 0.2 mL


def liquids(thing):
    return [child for child in thing.children if isinstance(child, Contents)]


def test_the_picture_follows_the_volume():
    tube = PcrTube("tube")
    assert not liquids(tube)
    tube.set_contents(10, CLEAR)
    (ten,) = liquids(tube)
    assert ten.location == Coordinate(0, 0, SIZE["PCR tube floor"])
    assert read_glb(ten.mesh["path"])["max"][2] == pytest.approx(height_of(10, PcrTube.PROFILE), abs=0.01)
    tube.tracker.add_liquid(10)
    tube.tracker.commit()
    (twenty,) = liquids(tube)
    assert twenty.name != ten.name, "the viewer remembers the look of a name"
    assert twenty.get_size_z() > ten.get_size_z() + 1
    tube.set_contents(20, LOADING_BUFFER)
    assert liquids(tube)[0].mesh != twenty.mesh
    tube.tracker.set_volume(0)
    assert not liquids(tube)


def test_a_gel_well_gets_bluer_the_more_is_in_it():
    well = GelWell("well")
    blues = []
    for volume in (0.5, 2, 6):
        well.set_contents(volume, SAMPLE_WITH_BUFFER)
        blues.append(liquids(well)[0].appearance["color"] >> 16)            # the red part, which goes away
    assert blues == sorted(blues, reverse=True) and len(set(blues)) == 3


def test_a_tip_shows_its_layers():
    tip = FilterTip20("tip")
    tip.show([(5, SAMPLE_WITH_BUFFER), (1, None), (2, CLEAR)])
    (inside,) = liquids(tip)
    found = read_glb(inside.mesh["path"])
    assert found["max"][2] == pytest.approx(height_of(8, FilterTip20.PROFILE), abs=0.01) and len(found["materials"]) == 2
    tip.show([])
    assert not liquids(tip)


def test_the_viewer_sees_no_vessel(deck):
    """It would paint a white block over each tube, see `Shown.serialize`. For PyLabRobot the volume stays a number."""
    for thing in deck.get_all_children():
        if isinstance(thing, Container) and "trash" not in thing.name:
            assert isinstance(thing.max_volume, float) and isinstance(thing.serialize()["max_volume"], str)
        assert thing.category != "tip_spot"


def test_the_deck_can_be_saved_and_loaded(deck):
    saved = json.loads(json.dumps(deck.serialize()))
    loaded = Resource.deserialize(saved)
    assert loaded == deck
    kinds = collections.Counter(type(thing).__name__ for thing in loaded.get_all_children())
    assert kinds["PcrTube"] == 13 * 8 and kinds["GelWell"] == 100 and kinds["Contents"] == 12 * 8 + 3
    strip = loaded.get_resource("PCR_strip_2")
    assert strip.caps == "right" and "right" in strip.mesh["path"]


# ---- the truth

def test_the_protocol_against_the_shapes(deck):
    """These numbers stand in NOTES.md. If one changes, the shapes or the places have changed: look, and write it down there."""
    found = {(row["place"], row["well"]): row for row in compare_with_protocol(deck)}
    assert len(found) == 13 * 8 + 3 + 2 * 2 * (8 + 8 + 4 + 4 + 1)
    for name, dx, dy, dz in (("PCR_strip_1", 0.04, 0.01, -0.95), ("PCR_strip_6", -1.64, -0.04, -0.25), ("PCR_strip_LB", -1.73, 0.01, -0.50),
                             ("eppendorf_LB", -1.74, 0.01, -1.55), ("gel1_left_lane1", -0.75, 1.22, 3.40), ("gel1_right_ladder", -0.75, 0.22, 3.50)):
        row = found[name, 1]
        assert (row["dx"], row["dy"], row["dz"]) == pytest.approx((dx, dy, dz), abs=0.06), name
    for (name, _), row in found.items():                                    # all wells of one place are equally far off
        first = found[name, 1]
        assert (row["dx"], row["dy"], row["dz"]) == pytest.approx((first["dx"], first["dy"], first["dz"]), abs=0.02)
