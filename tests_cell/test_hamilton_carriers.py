"""Hamilton's trough carrier and the 60 mL trough: shapes, the level of the liquid, and that the robot notices nothing of our models.

The numbers that a robot depends on stand here a second time, written by hand: a changed spec.json must not pass unseen.
"""

import json
import math
import pathlib
import re
import shutil
import subprocess
import warnings

import pylabrobot.visualizer3D
import pytest
from pylabrobot.hamilton.star import STARlet
from pylabrobot.resources import Coordinate, Resource, cor_96_wellplate_360uL_Fb, set_volume_tracking
from pylabrobot.resources.hamilton import (
    Trough_CAR_5R60_A00,
    hamilton_1_trough_60mL_Vb,
    hamilton_96_tiprack_300uL_filter,
    hamilton_plate_carrier_L5_ac,
    hamilton_tip_carrier_L5,
)
from pylabrobot.visualizer3D.scene import build_scene

from src.plr_collisions import solid_boxes
from src.plr_models.common.check import advice, check_files, read_glb
from src.plr_models.hamilton_carriers import Inside, dress, inside_of, round_inside, vessel_liquid
from src.plr_models.hamilton_carriers.page import LANDMARKS, STATIC

FOLDER = STATIC.parent
PIECES = ("trough_60ml", "trough_carrier_5x60", "tip_carrier_5", "plate_carrier_5_ac")
PAGE = pathlib.Path(pylabrobot.visualizer3D.__file__).parent / "static"


@pytest.fixture
def trough():
    return hamilton_1_trough_60mL_Vb("buffer")


@pytest.fixture
def inside(trough):
    return inside_of(trough)


@pytest.fixture
def carrier():
    return Trough_CAR_5R60_A00("carrier")


# ---------------------------------------------------------------- files, sizes, sources
@pytest.mark.parametrize("piece", PIECES)
def test_files_and_numbers_agree_and_every_number_has_a_source(piece):
    assert check_files(FOLDER / piece) == []
    assert advice(FOLDER / piece) == []
    spec = json.loads((FOLDER / piece / "spec.json").read_text(encoding="utf-8"))
    for feature in spec["features"]:
        named = re.findall(r"[Ss]ource ([A-Z])\b", feature["source"])
        assert named or feature["label"] == "estimate", feature["what"]
        assert set(named) <= set(spec["sources"]), feature["what"]


def test_the_models_have_the_size_that_pylabrobot_gives(trough, carrier):
    """The trough is 0.3 mm larger on each side at its rim: it gets wider to the top, and PyLabRobot counts with 19 x 90."""
    for thing, piece, file in ((trough, "trough_60ml", "trough.glb"), (carrier, "trough_carrier_5x60", "carrier.glb")):
        found = read_glb(FOLDER / piece / file)
        assert found["max"] == pytest.approx([thing.get_size_x(), thing.get_size_y(), thing.get_size_z()], abs=0.31), piece
        assert found["min"][2] == pytest.approx(0, abs=0.05)
    assert read_glb(FOLDER / "trough_carrier_5x60" / "carrier.glb")["min"][1] == pytest.approx(-24.5, abs=0.1)     # the handle


def test_the_floor_of_the_trough_is_where_the_robot_looks_for_it(trough, inside):
    assert inside.floor == trough.material_z_thickness == 1.58
    measured = json.loads((FOLDER / "trough_60ml" / "measured.json").read_text(encoding="utf-8"))
    floor = next(probe["hit"] for probe in measured["probes"] if probe["towards"] == "-z" and probe["from"][1] == 30)
    assert floor[2] == pytest.approx(1.58, abs=0.05)


# ---------------------------------------------------------------- how high the liquid stands
def test_the_level_is_the_one_that_was_measured_in_the_real_trough(trough, inside):
    """PyLabRobot has 22 points, measured by its authors with a channel that feels the liquid."""
    off = [inside.height(volume) - height for height, volume in trough.height_volume_data.items()]
    assert max(map(abs, off)) < 0.7
    assert max(abs(x) for x, volume in zip(off, trough.height_volume_data.values()) if volume <= 70_000) < 0.5         # it is sold as 60 mL
    assert (sum(x * x for x in off) / len(off)) ** 0.5 < 0.27


def test_volume_and_height_are_the_way_there_and_back(inside):
    for volume in (0, 1, 499, 4_000, 5_800, 9_600, 10_000, 45_000, 57_000, 60_000, 78_000, 80_000, inside.brimful):
        assert inside.volume(inside.height(volume)) == pytest.approx(volume, abs=0.01)
    heights = [inside.height(volume) for volume in range(0, 87_000, 500)]
    assert all(a < b for a, b in zip(heights, heights[1:]))
    assert inside.height(0) == pytest.approx(0, abs=1e-6)
    assert inside.height(10_000) == pytest.approx(10.65, abs=0.05)


def test_the_level_sinks_by_what_is_taken_over_the_surface(inside):
    """8 channels take 50 uL each: 0.3 mm. A trough drawn as a plain box, 17 x 88 mm, would give the same up there but not in the v."""
    high, low = inside.height(10_000), inside.height(9_600)
    assert high - low == pytest.approx(400 / inside.surface((high + low) / 2), rel=1e-3) == pytest.approx(0.28, abs=0.02)
    assert inside.height(1_400) - inside.height(1_000) == pytest.approx(0.58, abs=0.05)


def test_more_than_it_holds_and_less_than_nothing_are_refused(inside):
    for wrong in (-1, 90_000):
        with pytest.raises(ValueError, match="volume"):
            inside.height(wrong)
    for wrong in (-0.1, 70):
        with pytest.raises(ValueError, match="height"):
            inside.volume(wrong)


def test_what_is_free_between_the_walls(inside):
    """Whoever sends a channel into the trough needs these numbers."""
    assert inside.width_free(6.8, 25) == pytest.approx(16.6, abs=0.05)       # just over the v
    assert inside.width_free(inside.rim, 25) == pytest.approx(17.6, abs=0.05)
    assert inside.width_free(3.0, 25) == pytest.approx(7.3, abs=0.05)        # in the v
    assert inside.width_free(50, 45) == 0                                    # the wall in the middle
    assert inside.width_free(30, 43) == pytest.approx(8.6, abs=0.05)         # between its ribs, where the wall is open
    assert inside.width_free(60, 45) >= 17                                    # over it


def test_an_unknown_vessel_has_no_inside():
    assert inside_of(cor_96_wellplate_360uL_Fb("plate")) is None


def test_a_round_vessel_holds_exactly_what_its_shape_says():
    """The way for wells: a cylinder, a cone and a half ball, against the formulas from school."""
    cylinder = round_inside([(0, 3.2), (10, 3.2)], (3.4, 3.4), 0.5)
    assert cylinder.volume(10) == pytest.approx(math.pi * 3.2 ** 2 * 10, rel=1e-9)
    assert cylinder.height(100) == pytest.approx(100 / (math.pi * 3.2 ** 2), rel=1e-6)
    cone = round_inside([(0, 0), (6, 3)], (3, 3), 0)
    assert cone.volume(3) == pytest.approx(math.pi * 1.5 ** 2 * 3 / 3, rel=1e-6)
    ball = round_inside([(3 - 3 * math.cos(math.radians(a)), 3 * math.sin(math.radians(a))) for a in range(0, 91, 5)], (3, 3), 0)
    assert ball.volume(3) == pytest.approx(2 / 3 * math.pi * 27, rel=0.005)


def in_node(folder, inside, volumes):
    """Our script for the page, in Node, if there is Node on this computer: what is drawn for each volume."""
    if not shutil.which("node"):
        pytest.skip("no Node here")
    (folder / "level.js").write_text((STATIC / "level.js").read_text(encoding="utf-8"), encoding="utf-8")
    (folder / "shape.js").write_text(f"export const shape = {json.dumps(inside.for_the_page())};\nexport const volumes = {volumes};", encoding="utf-8")
    (folder / "package.json").write_text('{"type": "module"}', encoding="utf-8")
    shutil.copy(pathlib.Path(__file__).with_name("liquid_body.mjs"), folder / "scene.mjs")
    done = subprocess.run(["node", str(folder / "scene.mjs")], capture_output=True, text=True, timeout=20)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_the_drawn_liquid_is_as_much_as_there_is(inside, tmp_path):
    volumes = [500, 4_000, 9_600, 10_000, 45_000, 65_000, 78_000]
    found = in_node(tmp_path, inside, volumes)
    for volume, seen in zip(volumes, found):
        assert seen["height"] == pytest.approx(inside.height(volume), abs=0.001)
        assert seen["top"] == pytest.approx(inside.floor + seen["height"], abs=0.001)
        assert seen["room"] == pytest.approx(volume, rel=0.02)              # it keeps 0.04 mm away from the walls
        assert seen["numbers"] == found[0]["numbers"]                       # so that many vessels can be drawn as one thing
        assert seen["skin"] == pytest.approx(seen["top"] if seen["height"] > 7 else 0, abs=0.001)       # the shade in the milky wall ends at the level


def two_pits():
    """A trough of 20 x 10 mm with two pits of 8 x 10, 2 mm deep, and a ridge of 4 mm between them."""
    def straight(low, high, half):
        return [(height, [(0, half), (10, half)]) for height in (low, high)]
    return Inside(straight(0, 2, 8) + straight(2, 12, 10), 10, 1, bodies=[(4, straight(0, 2, 4)), (16, straight(0, 2, 4)), (10, straight(2, 12, 10))])


def test_liquid_that_is_parted_by_a_ridge_lies_on_both_sides_of_it(tmp_path):
    inside = two_pits()
    assert inside.height(160) == pytest.approx(1) and inside.height(320 + 200) == pytest.approx(3)
    low, high = in_node(tmp_path, inside, [160, 520])
    assert low["height"] == pytest.approx(1) and low["room"] == pytest.approx(160, rel=0.03)
    assert low["across"] == [pytest.approx([0.04, 7.96], abs=0.001), pytest.approx([12.04, 19.96], abs=0.001)]          # nothing on the ridge, from 8 to 12
    assert high["height"] == pytest.approx(3) and high["room"] == pytest.approx(520, rel=0.03)
    assert high["across"] == [pytest.approx([0.04, 19.96], abs=0.001)]                                                  # over the ridge


def test_bodies_that_hold_something_else_than_the_vessel_are_refused():
    with pytest.raises(ValueError, match="mm2"):
        Inside(two_pits().rings, 10, 1, bodies=two_pits().bodies[1:])


def test_wells_are_duller_than_a_trough(inside):
    """In 96 smooth wells some mirror the lamp of the viewer, and look white, as if they were empty."""
    assert inside.for_the_page()["roughness"] == 0.08
    assert round_inside([(0, 3), (10, 3)], (3, 3), 0).for_the_page()["roughness"] == 0.3


STAND_IN = """
import { Scene } from "./three.js";
export const page = { view: new Scene(), stateOf: new Map(), meshes: [], world: null, draw: null };
"""


def test_the_page_writes_only_what_has_changed(inside, tmp_path):
    """A plate that moves needs one matrix, and of 96 wells only those are written that got something."""
    if not shutil.which("node"):
        pytest.skip("no Node here")
    well = round_inside([(0, 0), (0, 3.2), (10, 3.4)], (3.4, 3.4), 0.5)
    script = (STATIC / "hamilton_liquid.js").read_text(encoding="utf-8")
    files = {
        "hamilton_liquid.js": re.sub(r'import\("/', 'import("./', script).replace('import("three")', 'import("./three.js")'),
        "level.js": (STATIC / "level.js").read_text(encoding="utf-8"),
        "three.js": (PAGE / "vendor" / "three.core.min.js").read_text(encoding="utf-8"),
        "page.js": STAND_IN,
        "renderer.js": 'import { page } from "./page.js";\nexport const { view } = page;',
        "frame.js": 'import { page } from "./page.js";\nexport const beforeDraw = (draw) => (page.draw = () => { refresh(); draw(); });\nexport const invalidate = () => {};\n'
                    'import { refresh } from "./drawn.js";',
        "drawn.js": 'import { page } from "./page.js";\nimport { world as _, setWorld } from "./world.js";\nexport let meshes = [];\nexport const { stateOf } = page;\n'
                    'export const isVisible = () => true;\nexport const refresh = () => { meshes = page.meshes; setWorld(page.world); };',
        "world.js": "export let world = null;\nexport const setWorld = (next) => (world = next);",
        "shape.js": f"export const well = {json.dumps(well.for_the_page())};\nexport const trough = {json.dumps(inside.for_the_page())};",
        "package.json": '{"type": "module"}',
        "scene.js": pathlib.Path(__file__).with_name("liquid_in_page.mjs").read_text(encoding="utf-8"),
    }
    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    done = subprocess.run(["node", str(tmp_path / "scene.js")], capture_output=True, text=True, timeout=20)
    assert done.returncode == 0, done.stderr
    seen = json.loads(done.stdout)
    assert seen["first"] == 97 and seen["nothing"] == 0
    assert seen["things"] == 3                                              # all wells, the trough, and the shade in its milky wall
    assert seen["eight"] == seen["pieces"] == 8 and seen["share"] == pytest.approx(8 / 96)
    assert seen["roughness"][:2] == [0.3, 0.08]
    assert seen["moved"] == 0 and seen["at"] == 250 and seen["box"]
    assert seen["newScene"] == 0 and seen["sameThing"]                      # nothing blinks when a tip is taken somewhere
    assert seen["level"] == {"volume": 50, "level": pytest.approx(well.height(50), abs=0.001)} and seen["empty"] == 0
    assert seen["left"] == 2
    assert seen["visible"] == [True, False, False]                          # wells with something in them; the trough is still empty
    (x0, x1), (y0, y1), (z0, z1) = seen["one"]                               # the well in row D: its liquid stands in it, and nowhere else
    assert x0 == pytest.approx(3.4 - 3.23, abs=0.08) and x1 == pytest.approx(3.4 + 3.23, abs=0.08)
    assert y0 == pytest.approx(27 + 3.4 - 3.25, abs=0.08) and y1 == pytest.approx(27 + 3.4 + 3.25, abs=0.08)
    assert z0 == pytest.approx(3.5) and z1 == pytest.approx(3.5 + well.height(50), abs=0.001)
    assert seen["offset"] == [0, -2]                                         # the shade in the wall: never by the slant, or it shines through the carrier


# ---------------------------------------------------------------- the trough in the carrier
def test_a_trough_stands_in_the_real_pocket(carrier, trough):
    measured = json.loads((FOLDER / "trough_carrier_5x60" / "measured.json").read_text(encoding="utf-8"))["probes"]
    seat = next(p["hit"][2] for p in measured if p["towards"] == "-z" and p["from"][:2] == [11, 50])
    fronts = [p["hit"][1] for p in measured if p["towards"] == "-y" and p["from"][2] == 90][:5]
    assert len(fronts) == 5                                                  # the real carrier has five pockets
    for place, front in zip(list(carrier.sites.values())[:3], fronts):
        assert place.location.z == pytest.approx(seat, abs=0.05)             # it stands on the seat, neither in it nor over it
        assert 0 < place.location.y - front < 1


def test_the_wrong_fourth_place_of_pylabrobot_is_said_and_not_changed(carrier, trough):
    """To take this out: when the 4th place in trough_carriers.py is at y = 295."""
    dress(carrier)
    with pytest.warns(UserWarning, match="7 mm behind the real pocket"):
        carrier[3] = trough
    assert carrier.sites[3].location == Coordinate(1.5, 302.0, 63.5)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        carrier[0] = hamilton_1_trough_60mL_Vb("another")


# ---------------------------------------------------------------- racks and plates in their carriers
def pieces(folder, *names):
    """The boxes under `solid` whose name begins with one of these."""
    return [entry["box"] for entry in spec_of(folder)["solid"] if entry["what"].startswith(names)]


def spec_of(folder):
    return json.loads((FOLDER / folder / "spec.json").read_text(encoding="utf-8"))


def meet(one, other):
    return all(min(one[i + 3], other[i + 3]) - max(one[i], other[i]) > 0.01 for i in range(3))


# How much of a box is really full. What is round, or leans, fills less of its box; a flat wall that fills less stands somewhere else.
FILLED = {"floor": 0.1, "round wall": 0.4, "front wall": 0.5, "clamp": 0.5, "catch": 0.6, "barcode": 0.6, "handle": 0.3, "left rail": 0.8, "pin": 0.8}


def test_the_solid_boxes_are_where_the_shape_is():
    """build.py compared them with the finished file. Rounded corners leave 2.7 mm at most, and no box is mostly air by mistake."""
    for piece in PIECES:
        measured = json.loads((FOLDER / piece / "measured.json").read_text(encoding="utf-8"))
        assert measured["bare"] < 2.7, piece
        assert [(entry["what"], entry["box"]) for entry in measured["solid"]] == [(entry["what"], entry["box"]) for entry in spec_of(piece)["solid"]], "run build.py again"
        for entry in measured["solid"]:
            assert entry["filled"] > FILLED.get(entry["what"].split(",")[0].rstrip(" 0123456789"), 0.8), (piece, entry)


def test_every_rack_stands_on_the_sheet_and_hangs_in_its_hole():
    """The underside of the rack, measured in PyLabRobot's model of it: 3.75 to 118.45 mm in x, 5.0 to 77.5 in y, 1.5 mm deep for the clips."""
    carrier = hamilton_tip_carrier_L5("tips")
    solid = pieces("tip_carrier_5", "left side", "right side", "bar", "pin")
    for k in range(5):
        carrier[k] = rack = hamilton_96_tiprack_300uL_filter(f"rack {k}")
        at = rack.get_absolute_location()
        frame_bottom = at.z + rack.sinking_depth
        assert frame_bottom == pytest.approx(114.95, abs=0.01)
        below = (at.x + 3.75, at.y + 5.0, at.z, at.x + 118.45, at.y + 77.5, frame_bottom)
        frame = (at.x, at.y, frame_bottom, at.x + rack.get_size_x(), at.y + rack.get_size_y(), at.z + rack.get_size_z())
        assert not any(meet(below, box) or meet(frame, box) for box in solid), k
        assert any(meet((*frame[:2], frame_bottom - 0.5, *frame[3:]), box) for box in solid)        # it does not float


def test_a_deep_skirt_stands_on_the_low_strips():
    """PyLabRobot puts a plate whose wells end high above its skirt 4.74 mm below the pedestal. There the real carrier has a strip on each side of a clamp."""
    carrier = hamilton_plate_carrier_L5_ac("plates")
    place = carrier.sites[0]
    skirt = place.location.z + place.pedestal_size_z
    strips = pieces("plate_carrier_5_ac", "strip 0")
    assert len(strips) == 4 and all(box[5] == pytest.approx(skirt, abs=0.01) for box in strips)
    for x in (7.5, 127.5):                                                   # where the author of PyLabRobot's definition measured it with a robot
        for y in (29.5, 74.0):
            assert any(box[0] < x < box[3] and box[1] < y < box[4] for box in strips)


def test_every_plate_stands_on_its_pedestal_between_the_clamps():
    carrier = hamilton_plate_carrier_L5_ac("plates")
    solid = pieces("plate_carrier_5_ac", "ledge", "pedestal", "strip", "clamp", "upper")
    for k in range(5):
        carrier[k] = plate = cor_96_wellplate_360uL_Fb(f"plate {k}")
        at, wells = plate.get_absolute_location(), plate.get_item("A1").get_absolute_location()
        assert wells.z == pytest.approx(86.15, abs=0.01)                    # the wells stand on the raised middle ...
        around = (at.x, at.y, at.z, at.x + plate.get_size_x(), at.y + plate.get_size_y(), at.z + plate.get_size_z())
        # ... which is inside the skirt of the plate, so only what is around it may not be touched
        assert not any(meet(around, box) for box in solid if box not in pieces("plate_carrier_5_ac", "pedestal")), k
        a, b = plate.get_item("A1"), plate.get_item("H12")
        middle = next(box for box in pieces("plate_carrier_5_ac", f"pedestal {k}"))
        for well in (a, b):
            corner = well.get_absolute_location()
            assert middle[0] < corner.x + well.get_size_x() / 2 < middle[3] and middle[1] < corner.y + well.get_size_y() / 2 < middle[4]
            assert corner.z >= middle[5] - 0.01


def test_the_collision_check_knows_walls_and_the_air_between_them():
    star = dress(a_deck())
    boxes = solid_boxes(star.deck)

    def solid(x, y, z):
        return [box.name for box in boxes if abs(x - box.x) < box.size[0] / 2 and abs(y - box.y) < box.size[1] / 2 and abs(z - box.z) < box.size[2] / 2]
    trough = star.deck.get_resource("buffer")
    corner = trough.get_absolute_location()
    assert solid(corner.x + 9.5, corner.y + 25, corner.z + 1.58 + 3) == []                              # a tip 3 mm over the floor
    assert solid(corner.x + 0.5, corner.y + 25, corner.z + 30) and solid(corner.x + 9.5, corner.y + 45, corner.z + 50) == ["buffer"]
    carrier = star.deck.get_resource("tip carrier").get_absolute_location()
    assert solid(carrier.x + 67, carrier.y + 150, carrier.z + 100) == []                                # an empty hole for a rack
    assert solid(carrier.x + 67, carrier.y + 100, carrier.z + 113) == ["tip carrier"]
    plates = star.deck.get_resource("plate carrier").get_absolute_location()
    assert solid(plates.x + 1, plates.y + 20, plates.z + 90) == ["plate carrier"] and solid(plates.x + 1, plates.y + 50, plates.z + 90) == []
    assert solid(plates.x + 7.5, plates.y + 30, plates.z + 81) == ["plate carrier"] and solid(plates.x + 7.5, plates.y + 50, plates.z + 81) == []


# ---------------------------------------------------------------- dress: only the picture changes
def a_deck():
    star = STARlet(simulation=True)
    for track, carrier, thing in ((3, hamilton_tip_carrier_L5("tip carrier"), hamilton_96_tiprack_300uL_filter("tips")),
                                  (10, Trough_CAR_5R60_A00("trough carrier"), hamilton_1_trough_60mL_Vb("buffer")),
                                  (15, hamilton_plate_carrier_L5_ac("plate carrier"), cor_96_wellplate_360uL_Fb("plate"))):
        carrier[0] = thing
        star.deck.assign_child_resource(carrier, track=track)
    return star


def test_dress_changes_nothing_that_the_robot_reads():
    star, untouched = a_deck(), a_deck()
    before = {r.name: r.get_absolute_location() for r in star.get_all_children() if r.location is not None}
    dress(star)
    assert {r.name: r.get_absolute_location() for r in star.get_all_children() if r.location is not None} == before
    assert star.deck.serialize() == untouched.deck.serialize()
    with_a_model = {r.name for r in star.deck.get_all_children() if getattr(r, "mesh", None)}
    carriers = {"trough carrier", "tip carrier", "plate carrier"}
    places = {place.name for carrier in carriers for place in star.deck.get_resource(carrier).children}
    assert with_a_model == {"buffer"} | carriers | places                   # the places: empty models, else the viewer lays a sheet on each of them


def test_what_comes_later_is_dressed_too_and_twice_does_no_harm(carrier, trough):
    deck = Resource("deck", 500, 500, 100)
    assert dress(dress(deck)) is deck
    assert len(deck._did_assign_resource_callbacks) == 1
    deck.assign_child_resource(carrier, location=Coordinate(0, 0, 0))
    assert carrier.mesh["path"].endswith("carrier.glb")
    assert not hasattr(trough, "mesh")
    carrier[1] = trough                                                      # a trough put into a carrier that is there already
    assert trough.mesh["path"].endswith("trough.glb")


SIZES = {"Trough_CAR_5R60_A00": (22.8, 521.5, 104), "hamilton_tip_carrier_L5": (134.2, 497.3, 121), "hamilton_plate_carrier_L5_ac": (134.2, 497.3, 95.5),
         "hamilton_1_trough_60mL_Vb": (19.6, 90.6, 65.5)}


def test_the_page_gets_the_model_and_the_inside_and_no_path_of_this_computer():
    from pylabrobot.visualizer3D import Viewer3D
    star = dress(a_deck())
    viewer = Viewer3D(star, open_browser=False)
    models = build_scene(star).models
    viewer._register_meshes(models)
    mesh = next(m["mesh"] for m in models if m.get("model") == "hamilton_1_trough_60mL_Vb")
    assert mesh["whole"] and mesh["url"].startswith("mesh/") and "path" not in mesh
    for model in models:
        if model.get("mesh", {}).get("whole"):                               # our files are in metres and stand upright
            assert (model["mesh"]["units"], model["mesh"]["up"]) == ("m", "Z"), model.get("model")
    files = {m["model"]: viewer._mesh_files[m["mesh"]["url"].split("/")[1]] for m in models if str(m.get("model")) in SIZES and "mesh" in m}
    assert set(files) == set(SIZES)
    for name, size in SIZES.items():
        found = read_glb(files[name])                                        # so each carrier has its own file, too
        assert [b - a for a, b in zip(found["min"], found["max"])] == pytest.approx(size, abs=0.5), name
    assert mesh["liquid"] == json.loads(json.dumps(inside_of(star.deck.get_resource("buffer")).for_the_page()))


# ---------------------------------------------------------------- the page
def test_the_viewer_still_has_what_our_script_uses():
    addon = vessel_liquid()
    assert (addon.folder / f"{addon.name}.js").is_file()
    for file, texts in LANDMARKS.items():
        page = (PAGE / file).read_text(encoding="utf-8")
        for text in texts:
            assert text in page, f"{file} has no {text!r} any more: look at static/hamilton_liquid.js"
