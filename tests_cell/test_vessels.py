"""The inside of the wells, the level that follows from it, where a tip can stand, and that the robot notices nothing of our models.

The numbers that count stand here a second time, written by hand from the makers' sheets: a changed spec.json must not pass unseen.
"""

import json
import math
import pathlib
import re
import shutil
import subprocess

import pytest
from pylabrobot.hamilton.star import STARlet
from pylabrobot.resources import Plate, cor_96_wellplate_360uL_Fb, nest_1_troughplate_195000uL_Vb, set_volume_tracking
from pylabrobot.resources.biorad import biorad_96_wellplate_200uL_Vb
from pylabrobot.resources.celltreat import celltreat_96_wellplate_350uL_Fb
from pylabrobot.resources.corning.axygen.plates import cor_axy_96_wellplate_500uL_Ub
from pylabrobot.resources.corning.falcon.plates import cor_falcon_96_wellplate_250uL_Rb
from pylabrobot.resources.eppendorf.plates import Eppendorf_96_wellplate_250ul_Vb
from pylabrobot.resources.hamilton import hamilton_1_trough_60mL_Vb, hamilton_plate_carrier_L5_ac
from pylabrobot.resources.hamilton import tip_creators
from pylabrobot.visualizer3D.scene import build_scene

from src.plr_collisions import solid_boxes
from src.plr_models import hamilton_carriers
from src.plr_models.common.check import advice, check_files, read_glb
from src.plr_models.vessels import can_stand, dress, inside_of, lowest, solid_of, tip_shape
from src.plr_models.vessels.drawing import for_the_page
from src.plr_models.vessels.plates import FOLDERS, HERE, values
from src.plr_models.vessels.shapes import Cone, Grid, Inside, Sphere
from src.plr_models.vessels.tips import TABLE, robot_height

FLAT, U, V, PCR, TROUGH = MADE = (cor_96_wellplate_360uL_Fb, cor_falcon_96_wellplate_250uL_Rb, cor_axy_96_wellplate_500uL_Ub,
                                  Eppendorf_96_wellplate_250ul_Vb, nest_1_troughplate_195000uL_Vb)
STATIC = pathlib.Path(hamilton_carriers.__file__).parent / "static"


def well_of(make, k=0):
    return make("plate").get_all_items()[k]


# ---------------------------------------------------------------- the formulas, against those in every book
def test_a_cone_a_ball_and_a_pyramid_have_the_volume_of_the_book():
    alone = lambda piece: Inside([piece], 0, (0, 0))
    assert alone(Cone(0, 9, 0, 4)).brimful == pytest.approx(math.pi * 16 * 9 / 3)
    assert alone(Cone(0, 10, 3, 3)).volume(4) == pytest.approx(math.pi * 9 * 4)
    assert alone(Cone(0, 10, 2, 5)).brimful == pytest.approx(math.pi * 10 / 3 * (4 + 10 + 25))
    ball = alone(Sphere(0, 3, 3, 3))
    assert ball.brimful == pytest.approx(math.pi * 27 * 2 / 3)                    # half a ball
    assert ball.volume(1.2) == pytest.approx(math.pi * 1.44 * (9 - 1.2) / 3)      # a cap: pi h2 (3 r - h) / 3
    pyramid = alone(Grid(0, 6, ((0, 0),), ((-4, 4),), ((0, 0),), ((-2, 2),)))
    assert pyramid.brimful == pytest.approx(8 * 4 * 6 / 3)
    assert pyramid.volume(3) == pytest.approx(8 * 4 * 6 / 3 / 8)


@pytest.mark.parametrize("make", (*MADE, biorad_96_wellplate_200uL_Vb))
def test_volume_and_height_are_the_way_there_and_back(make):
    inside = inside_of(well_of(make))
    shares = (0, 1e-4, 0.01, 0.1, 0.33, 0.5, 0.8, 0.999, 1)
    for share in shares:
        assert inside.volume(inside.height(share * inside.brimful)) == pytest.approx(share * inside.brimful, rel=1e-9, abs=1e-9)
    heights = [inside.height(share * inside.brimful) for share in shares]
    assert all(a < b for a, b in zip(heights, heights[1:]))
    middle = inside.rim / 2                                                       # the surface is what the volume grows by
    assert (inside.volume(middle + 1e-4) - inside.volume(middle - 1e-4)) / 2e-4 == pytest.approx(inside.surface(middle), rel=1e-5)
    for wrong in (-0.01, inside.brimful * 1.001):
        with pytest.raises(ValueError, match="volume"):
            inside.height(wrong)
    for wrong in (-0.01, inside.rim + 0.01):
        with pytest.raises(ValueError, match="height"):
            inside.volume(wrong)


# ---------------------------------------------------------------- against the makers
@pytest.mark.parametrize("make, depth, across, holds, within", [
    (FLAT, 10.67, 6.86, 360, 0.02), (U, 10.59, 6.85, 320, 0.01), (V, 12.43, 8.5, 500, 0.08), (TROUGH, 26.85, None, 195_000, 0.002)])
def test_the_wells_hold_what_the_maker_says(make, depth, across, holds, within):
    inside = inside_of(well_of(make))
    assert inside.rim == pytest.approx(depth)
    assert inside.brimful == pytest.approx(holds, rel=within)
    if across:
        assert 2 * inside.room(inside.rim) == pytest.approx(across)


def test_heights_of_some_volumes():
    """Worked out by hand, or read off the maker's drawing."""
    assert inside_of(well_of(FLAT)).height(50) == pytest.approx(1.56, abs=0.005)
    assert inside_of(well_of(FLAT)).height(100) == pytest.approx(3.085, abs=0.005)
    assert inside_of(well_of(U)).height(50) == pytest.approx(2.632, abs=0.005)
    assert inside_of(well_of(TROUGH)).height(10_000) == pytest.approx(2.465, abs=0.005)
    assert inside_of(well_of(PCR)).rim == 19.5


def test_where_pylabrobot_differs_is_still_so():
    """Each of these is told in NOTES.md. When one fails, PyLabRobot has changed: look, and take it out there."""
    flat, trough = well_of(FLAT), well_of(TROUGH)
    assert flat.compute_height_from_volume(360) == pytest.approx(10.95)           # in a well that is 10.67 deep
    assert flat.compute_height_from_volume(50) - inside_of(flat).height(50) == pytest.approx(0.13, abs=0.01)
    assert trough.compute_height_from_volume(10_000) - inside_of(trough).height(10_000) == pytest.approx(-1.18, abs=0.02)
    u = well_of(U)
    assert u.max_volume == 0.25 and u.get_size_z() == 14.3                        # uL! And as deep as the whole plate is high
    assert not u.supports_compute_height_volume_functions()
    for make, off in ((PCR, (2.5, -2.0)), (V, (0.46, 0.185)), (U, (0.25, -0.11)), (FLAT, (0, 0)), (TROUGH, (0, 0))):
        well = well_of(make)
        middle = inside_of(well).middle
        assert (middle[0] - well.get_size_x() / 2, middle[1] - well.get_size_y() / 2) == pytest.approx(off, abs=0.005), make.__name__


@pytest.mark.parametrize("make", MADE)
def test_the_place_of_the_wells_is_the_one_of_the_maker(make):
    """From the left and the back edge of the maker's plate, for the first and the last well."""
    plate = make("plate")
    v = values(plate.model)
    if make is TROUGH:
        return
    from_left, from_back = {FLAT: (14.3, 11.28), U: (14.38, 11.39), V: (14.38, 11.24), PCR: (12, 9)}[make]
    for well, columns, rows in ((plate["A1"][0], 0, 0), (plate["H12"][0], 11, 7)):
        middle = inside_of(well).middle
        x, y = well.location.x + middle[0] - v["shift"][0], well.location.y + middle[1] - v["shift"][1]
        assert (x, v["width"] - y) == pytest.approx((from_left + columns * v["pitch"], from_back + rows * v["pitch"]), abs=0.01)
        assert well.location.z + inside_of(well).floor == pytest.approx(v["well floor"])


def test_an_unknown_well_has_no_inside_and_a_trough_of_hamilton_has_its_own():
    assert inside_of(well_of(celltreat_96_wellplate_350uL_Fb)) is None
    trough = hamilton_1_trough_60mL_Vb("buffer")
    assert inside_of(trough) is hamilton_carriers.inside_of(trough)


# ---------------------------------------------------------------- files, sizes, sources
@pytest.mark.parametrize("folder", FOLDERS.values())
def test_files_and_numbers_agree_and_every_number_has_a_source(folder):
    assert check_files(HERE / folder) == []
    assert advice(HERE / folder) == []
    spec = json.loads((HERE / folder / "spec.json").read_text(encoding="utf-8"))
    for feature in spec["features"]:
        assert set(re.findall(r"source ([A-Z])\b", feature["source"])) <= set(spec["sources"]), feature["what"]


def test_the_clear_plate_is_the_same_mould():
    black, clear = (read_glb(HERE / "corning_96_flat" / f"plate{which}.glb") for which in ("", "_clear"))
    assert black["min"] == pytest.approx(clear["min"], abs=0.02) and black["max"] == pytest.approx(clear["max"], abs=0.02)


def test_the_solid_of_a_plate_has_open_wells():
    star = dress(a_deck())
    plate = star.deck.get_resource("plate 0")
    boxes = solid_boxes(star.deck)

    def solid(x, y, z):
        at = plate.get_absolute_location()
        return plate.name in {box.name for box in boxes if abs(at.x + x - box.x) < box.size[0] / 2 and abs(at.y + y - box.y) < box.size[1] / 2 and abs(at.z + z - box.z) < box.size[2] / 2}
    assert not solid(14.3, 74.2, 3.6) and solid(14.3, 74.2, 3.4)                  # A1, just over its floor and just below
    assert not solid(113.3, 11.2, 5)                                              # H12
    assert solid(18.8, 74.2, 10) and solid(14.3, 69.7, 10)                        # between two wells
    assert solid(0.5, 40, 3) and not solid(0.5, 40, 8)                            # the flange, and over it
    assert solid_of(celltreat_96_wellplate_350uL_Fb("other")) == []


@pytest.mark.parametrize("folder", FOLDERS.values())
def test_the_solid_reaches_as_far_as_the_shape(folder):
    spec = json.loads((HERE / folder / "spec.json").read_text(encoding="utf-8"))
    boxes, shape = [piece["box"] for piece in spec["solid"]], read_glb(HERE / folder / "plate.glb")
    assert [min(box[i] for box in boxes) for i in range(3)] == pytest.approx(shape["min"], abs=0.05)
    assert [max(box[i + 3] for box in boxes) for i in range(3)] == pytest.approx(shape["max"], abs=0.15)      # the letters of the Axygen plate
    assert all(box[i] < box[i + 3] for box in boxes for i in range(3))


# ---------------------------------------------------------------- tips
def a_tip(name):
    return getattr(tip_creators, f"hamilton_{name}")("tip")


@pytest.mark.parametrize("model", TABLE["tips"])
def test_the_tips_have_the_length_of_pylabrobot_and_a_whole_outline(model):
    tip, shape = getattr(tip_creators, model)("tip"), tip_shape(model)
    assert shape.length == tip.get_size_z() == shape.outside[-1][0]
    assert shape.collar == tip.collar_height
    assert shape.outside[0][0] == 0 and shape.radius(0) > shape.orifice / 2
    assert all(a <= b and r <= q for (a, r), (b, q) in zip(shape.outside, shape.outside[1:]))
    assert max(r for _, r in shape.outside) == pytest.approx(tip.get_size_x() / 2, abs=0.09)


def test_a_300_ul_tip_in_the_plate_of_the_exercise():
    tip, well = a_tip("tip_300uL_filter"), well_of(FLAT)
    there = can_stand(tip, well, 1.0)
    assert there and there.below == 1.0
    assert there.beside == pytest.approx(3.175 + 0.255 * 10.67 / 10.67 - (0.45 + 0.078 * 9.67), abs=0.01) and there.at == pytest.approx(9.67)
    assert lowest(tip, well) == (0.0, "the floor")
    assert can_stand(tip, well, 1.0, x=2.2)
    beside = can_stand(tip, well, 1.0, x=2.3)
    assert not beside and beside.beside < 0 and "wall" in beside.why
    assert not can_stand(tip, well, -0.1) and "floor" in can_stand(tip, well, -0.1).why
    assert not can_stand(tip, well, 0.3, spare=0.5) and can_stand(tip, well, 0.5, spare=0.5)


def test_the_end_of_a_tip_is_flat_so_in_a_round_bottom_its_edge_touches_first():
    """A disc of radius r in a ball of radius R comes to R - sqrt(R2 - r2)."""
    tip, well, real_middle = a_tip("tip_1000uL_filter"), well_of(U), dict(x=0.25, y=-0.11)
    height, what = lowest(tip, well, **real_middle)
    assert height == pytest.approx(3.175 - math.sqrt(3.175 ** 2 - 0.7 ** 2), abs=1e-3)
    assert what == "its end at the wall"
    assert not can_stand(tip, well, height - 0.02, **real_middle)
    assert can_stand(tip, well, height + 0.02, **real_middle)


def test_a_wide_tip_does_not_reach_the_floor_of_a_pcr_well():
    off = dict(x=2.5, y=-2.0)                                                     # into the real middle, see NOTES.md
    small, wide = (lowest(a_tip(name), well_of(PCR), **off)[0] for name in ("tip_50uL_filter", "tip_1000uL_filter_ultrawide"))
    assert small < 0.1
    assert wide == pytest.approx(3.11, abs=0.05)                                  # its end is 3.4 mm wide
    assert lowest(a_tip("tip_50uL_filter"), well_of(PCR))[1] == "it does not go in"     # where PyLabRobot sends it: 3.2 mm beside the middle


def test_the_channel_above_a_short_tip_counts_too():
    trough = hamilton_1_trough_60mL_Vb("buffer")                                  # 64 mm deep, the tip is 30 long
    assert can_stand(a_tip("tip_10uL"), trough, 10, y=-20)
    beside = can_stand(a_tip("tip_10uL"), trough, 10, x=4.6, y=-20)
    assert not beside and beside.why.startswith("the channel")


def test_the_middle_of_the_trough_plate_is_a_ridge():
    """PyLabRobot sends one tip to the middle of the plate. Four pits meet there, 2 mm over their floors."""
    tip, well = a_tip("tip_300uL_filter"), well_of(TROUGH)
    assert lowest(tip, well)[0] == pytest.approx(2.0, abs=1e-3)
    assert lowest(tip, well, x=-4.5, y=4.5) == (0.0, "the floor")


def test_tips_in_the_trough_of_hamilton():
    """In the exercise the ends stand 3 mm over the floor. The walls are 7.33 mm apart there, the tip is 0.9 wide."""
    trough, tip = hamilton_1_trough_60mL_Vb("buffer"), a_tip("tip_300uL_filter")
    there = can_stand(tip, trough, 3.0, y=-20)
    assert there and there.beside == pytest.approx(7.33 / 2 - 0.45, abs=0.01)
    assert not can_stand(tip, trough, 3.0, y=0)                                   # the wall in the middle stands there
    assert not can_stand(tip, trough, 3.0, x=4, y=-20)


def test_the_robot_counts_from_another_floor():
    assert robot_height(well_of(FLAT), 1.0) == pytest.approx(1.0)
    assert robot_height(well_of(PCR), 1.0) == pytest.approx(1.4)                  # PyLabRobot: floor at 1.2, maker: 0.8
    with pytest.raises(ValueError, match="does not know the floor"):
        robot_height(well_of(U), 1.0)


def test_a_tip_that_nobody_measured_is_refused():
    with pytest.raises(ValueError, match="hamilton_tip_5000uL.*not known"):
        tip_shape("hamilton_tip_5000uL")
    with pytest.raises(NotImplementedError):                                      # PyLabRobot 1.0.0b1 cannot make this tip at all
        a_tip("tip_5000uL")


# ---------------------------------------------------------------- dress: only the picture changes
def a_deck():
    star = STARlet(simulation=True)
    carrier = hamilton_plate_carrier_L5_ac("plate carrier")
    for site, make in enumerate((FLAT, V, TROUGH, celltreat_96_wellplate_350uL_Fb)):
        carrier[site] = make(f"plate {site}")
    star.deck.assign_child_resource(carrier, track=15)
    return star


def test_dress_changes_nothing_that_the_robot_reads():
    star, untouched = a_deck(), a_deck()
    before = {r.name: r.get_absolute_location() for r in star.get_all_children() if r.location is not None}
    dress(dress(star))
    assert {r.name: r.get_absolute_location() for r in star.get_all_children() if r.location is not None} == before
    assert star.deck.serialize() == untouched.deck.serialize()
    dressed = {r.name for r in star.deck.get_all_children() if isinstance(r, Plate) and hasattr(r, "mesh")}
    assert dressed == {"plate 0", "plate 1", "plate 2"}                           # not the one that we do not know


def test_what_comes_later_is_dressed_too_and_in_the_colour_that_was_asked_for():
    star = dress(a_deck(), clear=True)
    late = FLAT("late")
    star.deck.get_resource("plate carrier")[4] = late
    assert late.mesh["path"].endswith("plate_clear.glb")
    assert late["A1"][0].mesh["liquid"] is late["H12"][0].mesh["liquid"]
    assert dress(FLAT("alone")).mesh["path"].endswith("plate.glb")


def test_the_page_gets_the_model_and_the_inside_and_no_path_of_this_computer():
    from pylabrobot.visualizer3D import Viewer3D
    star = dress(a_deck())
    viewer = Viewer3D(star, open_browser=False)
    models = build_scene(star).models
    viewer._register_meshes(models)
    kinds = [m["mesh"] for m in models if "liquid" in m.get("mesh", {})]
    assert len(kinds) == 3                                                        # one for each kind of plate, not for each well
    assert all(mesh["whole"] and "path" not in mesh for mesh in kinds)
    assert json.loads(json.dumps(for_the_page(inside_of(star.deck.get_resource("plate 0")["A1"][0])))) in [json.loads(json.dumps(m["liquid"])) for m in kinds]


# ---------------------------------------------------------------- the picture: drawn by hamilton_carriers, from rings
@pytest.mark.parametrize("make", MADE)
def test_the_drawn_liquid_is_as_much_as_there_is(make, tmp_path):
    """The script of hamilton_carriers for the page, in Node, if there is Node on this computer."""
    if not shutil.which("node"):
        pytest.skip("no Node here")
    inside = inside_of(well_of(make))
    volumes = [share * inside.brimful for share in (0.01, 0.02, 0.05, 0.1, 0.2, 0.3, 0.6, 0.95)]
    (tmp_path / "level.js").write_text((STATIC / "level.js").read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "shape.js").write_text(f"export const shape = {json.dumps(for_the_page(inside))};\nexport const volumes = {volumes};", encoding="utf-8")
    (tmp_path / "package.json").write_text('{"type": "module"}', encoding="utf-8")
    shutil.copy(pathlib.Path(__file__).with_name("liquid_body.mjs"), tmp_path / "scene.mjs")
    done = subprocess.run(["node", str(tmp_path / "scene.mjs")], capture_output=True, text=True, timeout=20)
    assert done.returncode == 0, done.stderr
    for volume, seen in zip(volumes, json.loads(done.stdout)):
        assert seen["height"] == pytest.approx(inside.height(volume), abs=0.01)
        assert seen["top"] == pytest.approx(inside.floor + seen["height"], abs=0.001)
        assert seen["room"] == pytest.approx(volume, rel=0.04, abs=0.6)           # it keeps 0.04 mm away from the walls


def test_the_last_few_ml_in_the_trough_plate_lie_in_its_pits():
    """The middles of the pits as the maker has them: 9 mm apart, in a trough whose middle is a ridge."""
    page = for_the_page(inside_of(well_of(TROUGH)))
    pits = page["bodies"][:-1]
    assert len(pits) == 96
    for k, pit in enumerate(pits):
        column, row = divmod(k, 8)
        bottom = pit["rings"][0][1]
        assert pit["middle"] == pytest.approx(54 + (column - 5.5) * 9, abs=0.16)
        assert (bottom[0][0] + bottom[-1][0]) / 2 == pytest.approx(36 + (row - 3.5) * 9, abs=0.001)
        assert 2 * bottom[0][1] == pytest.approx(1.93, abs=0.001)


@pytest.fixture(autouse=True)
def _tracking():
    set_volume_tracking(True)


@pytest.mark.parametrize("name", ["tip_10uL", "tip_50uL", "tip_300uL", "tip_1000uL"])
def test_the_glossy_tips_have_the_size_of_pylabrobots(name):
    ours, theirs = (read_glb(path) for path in (HERE / "tip_models" / f"{name}.glb", pathlib.Path(tip_creators.__file__).parent / "resource_model" / f"hamilton_{name}.glb"))
    for one, other in zip(ours["min"] + ours["max"], theirs["min"] + theirs["max"]):
        assert one == pytest.approx(other, abs=0.3)
    assert ours["triangles"] < 900, "480 of them stand on a full carrier"
