"""The parts on the deck of the OT-2: files, places, liquids, and how far the points of the owner's protocol are from the shapes."""

import collections
import hashlib
import json

import pytest
from pylabrobot.resources import Container, Coordinate, Resource, Tip, TipRack
from pylabrobot.resources.opentrons import OTDeck
from pylabrobot.visualizer3D.scene import build_scene

from src.plr_models.common.check import LABELS, _check_probes, read_glb
from src.plr_models.common.parts import NOTHING, load_spec
from src.plr_models.gel_parts import (CLEAR, LADDER, LOADING_BUFFER, PROTOCOL_POINTS, SAMPLE_WITH_BUFFER, Contents, FilterTip20, GelWell, MicroTube,
                                      PcrStrip, PcrTube, TipRack20, build_deck, compare_with_protocol)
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
    for glb, size in {"rack_holder_pink": "rack holder size", "rack_holder_green": "rack holder size", "gel_adapter_pink": "gel adapter size",
                      "gel_adapter_green": "gel adapter size", "casting_stand": "casting stand size", "gel_tray": "gel tray size", "gel": "gel size",
                      "trash": "trash size", "strip_wedge": "wedge"}.items():
        found = read_glb(HERE / f"{glb}.glb")
        assert found["size"] == pytest.approx(SIZE[size], abs=0.15), glb
        assert found["min"] == pytest.approx([0, 0, 0], abs=0.1), glb


def test_the_gap_under_a_rack_is_dark_and_does_not_reach_the_floor():
    for glb, size in (("rack_01_16_pink", "rack size"), ("rack_17_32_pink", "rack size"), ("rack_33_48_pink", "rack size"), ("buffer_rack_pink", "buffer rack size")):
        found = read_glb(HERE / f"{glb}.glb")
        seat, floor = SIZE["first rack on the holder"][2], SIZE["rack holder floor"]
        assert found["max"] == pytest.approx(SIZE[size], abs=0.1), glb
        assert 0 < seat + found["min"][2] - floor < 0.1 and "gap" in found["materials"], glb


def test_the_caps_hang_on_their_side():
    left, right = (read_glb(HERE / f"pcr_strip_{side}.glb") for side in ("left", "right"))
    assert left["min"][0] < -8 and left["max"][0] < 8 and right["min"][0] > 0 and right["max"][0] > 16
    assert left["max"][2] > SIZE["PCR tube height"] + 2 > right["max"][2], "the left ones stand up, the right ones hang down"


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
    assert sum(triangles.get(path, 0) for path in drawn) < 92_000
    assert sum(path.stat().st_size for path in HERE.glob("*.glb")) < 600_000
    kinds = len(build_scene(deck).models)
    assert kinds < 60, "equal tubes and tips must look equal to the viewer, or it draws each of them alone"


# ---- places

def test_the_things_are_where_the_protocol_has_them(deck):
    slots = [thing.name if thing else None for thing in deck.slots]
    assert slots[:3] == ["gel1_adapter", "gel2_adapter", None] and slots[3:6] == [None] * 3
    assert slots[6:] == ["rack_holder_1", "rack_holder_2", None, "tiprack_20_main", "tiprack_20_aux", "trash_container"]
    for name in PROTOCOL_POINTS:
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


def test_the_wells_of_a_row_are_those_of_the_makers_comb(deck):
    """24 teeth 4.5 apart, and behind them a narrow one for the ladder."""
    for gel in (1, 2):
        for side in ("left", "right"):
            wells = [w for lane in ("lane1", "lane2", "lane3_front", "lane3_back") for w in containers(deck.get_resource(f"gel{gel}_{side}_{lane}"))]
            ys = sorted(w.get_location_wrt(deck, "c", "c", "b").y for w in wells)
            assert len(ys) == 24 and [b - a for a, b in zip(ys, ys[1:])] == pytest.approx([4.5] * 23)
            ladder = deck.get_resource(f"gel{gel}_{side}_ladder")
            assert ladder.get_location_wrt(deck, "c", "c", "b").y - ys[-1] == pytest.approx(3.77)
            assert ladder.get_size_y() < 0.6 * wells[0].get_size_y()
            assert wells[0].nominal_volume == pytest.approx(11, abs=0.1) and 5 < ladder.nominal_volume < 6.5


# What a person sees who stands in front of the deck. The files are looked at by name: they are what is drawn.
DRAWN = {"gel1_adapter": "gel_adapter_pink", "gel2_adapter": "gel_adapter_green", "rack_holder_1": "rack_holder_pink", "rack_holder_2": "rack_holder_green",
         "rack_1": "rack_01_16_pink", "rack_2": "rack_17_32_pink", "rack_3": "rack_33_48_pink", "rack_4": "rack_01_16_pink", "rack_5": "rack_17_32_pink",
         "rack_6": "rack_33_48_pink", "buffer_rack": "buffer_rack_pink", "PCR_strip_LB": "pcr_strip_left", "eppendorf_LB": "micro_tube",
         "eppendorf_ladder_1": "micro_tube", "eppendorf_ladder_2": "micro_tube", "gel1_casting_stand": "casting_stand", "gel2_casting_stand": "casting_stand",
         "gel1_tray": "gel_tray", "gel2_tray": "gel_tray", "gel1": "gel", "gel2": "gel", "tiprack_20_main": "tip_rack", "tiprack_20_aux": "tip_rack",
         "trash_container": "trash", "wedge_left": "strip_wedge", "wedge_right": "strip_wedge",
         **{f"PCR_strip_{n}": f"pcr_strip_{'left' if n % 2 else 'right'}" for n in range(1, 13)}}
# Where the back tube or well of each thing stands: x, y of its middle and its floor, from the corner of its slot. Written down by hand from the owner's
# files (racks) and the maker's comb (gel), so that a mistake in the code cannot be in here, too.
STANDS = {"PCR_strip_1": (6.46, 72.00, 11.70), "PCR_strip_2": (15.46, 76.50, 11.70), "PCR_strip_3": (38.40, 72.00, 11.70), "PCR_strip_4": (47.40, 76.50, 11.70),
          "PCR_strip_5": (70.34, 72.00, 11.70), "PCR_strip_6": (79.34, 76.50, 11.70), "PCR_strip_LB": (102.28, 72.00, 11.70),
          "eppendorf_LB": (116.77, 70.75, 9.75), "eppendorf_ladder_1": (116.77, 42.75, 9.75), "eppendorf_ladder_2": (116.77, 14.75, 9.75)}
STANDS |= {f"PCR_strip_{n + 6}": STANDS[f"PCR_strip_{n}"] for n in range(1, 7)}
STANDS |= {f"gel{gel}_{side}_{lane}": (x, y, 14.70) for gel in (1, 2) for side, x in (("left", 9.25), ("right", 66.25))
           for lane, y in (("lane1", 74.08), ("lane2", 78.58), ("lane3_front", 110.08), ("lane3_back", 114.58), ("ladder", 118.35))}
SLOTS = {**{f"PCR_strip_{n}": 7 if n < 7 else 8 for n in range(1, 13)}, "PCR_strip_LB": 7, "eppendorf_LB": 7, "eppendorf_ladder_1": 7, "eppendorf_ladder_2": 7}


def test_every_thing_is_drawn_with_its_own_file(deck):
    for name, glb in DRAWN.items():
        assert deck.get_resource(name).mesh["path"].endswith(f"{glb}.glb"), name


def test_every_strip_tube_and_lane_stands_where_it_should(deck):
    assert STANDS.keys() == PROTOCOL_POINTS.keys()
    for name, (x, y, z) in STANDS.items():
        slot = SLOTS.get(name) or int(name[3])
        assert PROTOCOL_POINTS[name][0] == slot, name
        place = containers(deck.get_resource(name))[0].get_location_wrt(deck, "c", "c", "cavity_bottom") - deck.slot_locations[slot - 1]
        assert (place.x, place.y, place.z) == pytest.approx((x, y, z), abs=0.05), name


def test_the_points_of_the_protocol_are_copied_right():
    """Slot 8 is like slot 7, and slot 2 like slot 1. Some numbers of the original, typed again."""
    for name, (slot, *point) in PROTOCOL_POINTS.items():
        if slot in (2, 8) or name == "PCR_strip_7":
            twin = name.replace("gel2", "gel1") if slot == 2 else f"PCR_strip_{int(name.split('_')[-1]) - 6}"
            assert PROTOCOL_POINTS[twin] == (slot - 1, *point), name
    for name, point in {"PCR_strip_4": (7, 46.82, 76.45, 11.35), "PCR_strip_LB": (7, 100.55, 72, 11.2), "eppendorf_ladder_1": (7, 115.03, 42.75, 8.1),
                        "gel1_right_lane3_front": (1, 66.25, 110.5, 16.4), "gel1_right_ladder": (1, 66.25, 118.5, 16.5)}.items():
        assert PROTOCOL_POINTS[name] == pytest.approx(point), name


def test_a_tip_hangs_as_deep_on_the_nozzle_as_on_the_real_robot():
    """8.25, as in Opentrons' data of the pipette, and not 3.29, as in its file of the tip rack."""
    assert FilterTip20("tip").fitting_depth == 8.25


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


def test_more_strips_or_gels_than_places_are_refused():
    for more in ({"strips": 13}, {"gels": 3}, {"strips": -1}):
        with pytest.raises(ValueError, match="0 to 12 strips and 0 to 2 gels"):
            build_deck(OTDeck(), **more)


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


def test_the_tubes_are_filled_with_the_right_liquid(deck):
    for name, colour in (("eppendorf_LB", LOADING_BUFFER), ("eppendorf_ladder_1", LADDER), ("eppendorf_ladder_2", LADDER)):
        tube = deck.get_resource(name)
        assert tube.colour == colour and tube.tracker.volume > 100 and len(liquids(tube)) == 1, name
    assert not any(tube.tracker.volume for tube in deck.get_resource("PCR_strip_LB").get_all_items()), "the robot fills this strip"
    assert all(tube.colour == CLEAR and tube.tracker.volume for n in range(1, 13) for tube in deck.get_resource(f"PCR_strip_{n}").get_all_items())


def test_too_much_or_less_than_nothing():
    for tube, volume in ((PcrTube("a"), 250), (PcrTube("b"), -1), (MicroTube("c"), 1600), (GelWell("d"), 26)):
        with pytest.raises(ValueError, match="holds 0 to"):
            tube.set_contents(volume, CLEAR)
        assert not tube.tracker.volume


def test_what_does_not_fit_into_a_gel_well_runs_out_and_is_seen(caplog):
    well = GelWell("well")
    well.set_contents(11, SAMPLE_WITH_BUFFER)
    inside = read_glb(liquids(well)[0].mesh["path"])
    assert not caplog.records and inside["min"][1] >= 0
    well.set_contents(20, SAMPLE_WITH_BUFFER)
    wet = read_glb(liquids(well)[0].mesh["path"])
    assert "runs out over the gel" in caplog.text
    assert wet["min"][1] < -0.5 and wet["max"][2] > well.get_size_z(), "wet around the well, on top of the gel"


def test_a_sample_in_a_gel_is_seen_up_to_the_top():
    """The gel is clear in truth, so nobody has to look into the slit from straight above."""
    well = GelWell("well", ladder=True)
    well.set_contents(2, SAMPLE_WITH_BUFFER)
    assert read_glb(liquids(well)[0].mesh["path"])["max"][2] > well.get_size_z() - 0.2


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


def test_colours_and_layers_are_saved_with_the_state():
    """Without it a loaded deck draws loading buffer as water, as soon as something is taken out."""
    first = PcrStrip("strip")
    first.get_item("A1").set_contents(9, LOADING_BUFFER)
    state = json.loads(json.dumps(first.serialize_all_state()))
    for second in (PcrStrip("strip"), Resource.deserialize(json.loads(json.dumps(first.serialize())))):
        second.load_all_state(state)
        tube = second.get_item("A1")
        assert tube.colour == LOADING_BUFFER and tube.tracker.volume == 9 and len(liquids(tube)) == 1
        blue = liquids(tube)[0].appearance["color"]
        tube.tracker.remove_liquid(5)
        tube.tracker.commit()
        assert [one.appearance["color"] for one in liquids(tube)] == [blue]
        assert not liquids(second.get_item("B1"))
    tip, twin = FilterTip20("tip"), FilterTip20("tip")
    tip.show([(5, SAMPLE_WITH_BUFFER), (1, None)])
    twin.load_state(json.loads(json.dumps(tip.serialize_state())))
    assert liquids(twin)[0].model == liquids(tip)[0].model


# ---- the truth

def test_the_protocol_against_the_shapes(deck):
    """These numbers stand in NOTES.md. If one changes, the shapes or the places have changed: look, and write it down there."""
    found = {(row["place"], row["well"]): row for row in compare_with_protocol(deck)}
    assert len(found) == 13 * 8 + 3 + 2 * 2 * (8 + 8 + 4 + 4 + 1)
    for name, dx, dy, dz in (("PCR_strip_1", 0.04, 0.01, -0.95), ("PCR_strip_6", -1.64, -0.04, -0.25), ("PCR_strip_LB", -1.73, 0.01, -0.50),
                             ("eppendorf_LB", -1.74, 0.01, -1.55), ("gel1_left_lane1", 0, 0.42, 1.70), ("gel1_right_ladder", 0, 0.15, 1.80)):
        row = found[name, 1]
        assert (row["dx"], row["dy"], row["dz"]) == pytest.approx((dx, dy, dz), abs=0.06), name
    for (name, _), row in found.items():                                    # all wells of one place are equally far off
        first = found[name, 1]
        assert (row["dx"], row["dy"], row["dz"]) == pytest.approx((first["dx"], first["dy"], first["dz"]), abs=0.02)
    assert {place for place, _ in found if found[place, 1]["inside"]} == {name for name in PROTOCOL_POINTS if name.startswith("gel")}, "all of the gel, none of the racks"
