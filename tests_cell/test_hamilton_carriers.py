"""Hamilton's trough carrier and the 60 mL trough: shapes, the level of the liquid, and that the robot notices nothing of our models.

The numbers that a robot depends on stand here a second time, written by hand: a changed spec.json must not pass unseen.
"""

import json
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

from src.plr_models.common.check import advice, check_files, read_glb
from src.plr_models.hamilton_carriers import dress, inside_of, vessel_liquid
from src.plr_models.hamilton_carriers.page import LANDMARKS, STATIC

FOLDER = STATIC.parent
PIECES = ("trough_60ml", "trough_carrier_5x60")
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
        named = re.findall(r"source ([A-Z])", feature["source"])
        assert named or feature["label"] == "estimate", feature["what"]
        assert set(named) <= set(spec["sources"]), feature["what"]


def test_the_models_have_the_size_that_pylabrobot_gives(trough, carrier):
    for thing, piece, file in ((trough, "trough_60ml", "trough.glb"), (carrier, "trough_carrier_5x60", "carrier.glb")):
        found = read_glb(FOLDER / piece / file)
        assert found["max"] == pytest.approx([thing.get_size_x(), thing.get_size_y(), thing.get_size_z()], abs=0.3), piece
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
    assert max(map(abs, off)) < 0.65
    assert (sum(x * x for x in off) / len(off)) ** 0.5 < 0.3


def test_volume_and_height_are_the_way_there_and_back(inside):
    for volume in (0, 1, 499, 4_000, 5_800, 9_600, 10_000, 45_000, 57_000, 60_000, 78_000, 80_000, inside.brimful):
        assert inside.volume(inside.height(volume)) == pytest.approx(volume, abs=0.01)
    heights = [inside.height(volume) for volume in range(0, 87_000, 500)]
    assert all(a < b for a, b in zip(heights, heights[1:]))
    assert inside.height(0) == pytest.approx(0, abs=1e-6)
    assert inside.height(10_000) == pytest.approx(10.66, abs=0.05)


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
    assert inside.width_free(7.0, 25) == pytest.approx(16.8, abs=0.05)       # just over the v
    assert inside.width_free(inside.rim, 25) == pytest.approx(17.2, abs=0.05)
    assert inside.width_free(3.0, 25) == pytest.approx(7.2, abs=0.05)        # in the v
    assert inside.width_free(50, 45) == 0                                    # the wall in the middle
    assert inside.width_free(30, 43) == pytest.approx(8.6, abs=0.05)         # between its ribs, where the wall is open
    assert inside.width_free(60, 45) > 17                                    # over it


def test_an_unknown_vessel_has_no_inside():
    assert inside_of(cor_96_wellplate_360uL_Fb("plate")) is None


def test_the_drawn_liquid_is_as_much_as_there_is(inside, tmp_path):
    """Our script for the page, in Node, if there is Node on this computer."""
    if not shutil.which("node"):
        pytest.skip("no Node here")
    volumes = [500, 4_000, 9_600, 10_000, 45_000, 65_000, 78_000]
    (tmp_path / "level.js").write_text((STATIC / "level.js").read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "shape.js").write_text(f"export const shape = {json.dumps(inside.for_the_page())};\nexport const volumes = {volumes};", encoding="utf-8")
    (tmp_path / "package.json").write_text('{"type": "module"}', encoding="utf-8")
    shutil.copy(pathlib.Path(__file__).with_name("liquid_body.mjs"), tmp_path / "scene.mjs")
    done = subprocess.run(["node", str(tmp_path / "scene.mjs")], capture_output=True, text=True, timeout=20)
    assert done.returncode == 0, done.stderr
    for volume, seen in zip(volumes, json.loads(done.stdout)):
        assert seen["height"] == pytest.approx(inside.height(volume), abs=0.001)
        assert seen["top"] == pytest.approx(inside.floor + seen["height"], abs=0.001)
        assert seen["room"] == pytest.approx(volume, rel=0.02)              # it keeps 0.04 mm away from the walls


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
    places = {place.name for place in star.deck.get_resource("trough carrier").children}
    assert with_a_model == {"trough carrier", "buffer"} | places            # the places: empty models, else the viewer lays a sheet into each pocket


def test_what_comes_later_is_dressed_too_and_twice_does_no_harm(carrier, trough):
    deck = Resource("deck", 500, 500, 100)
    assert dress(dress(deck)) is deck
    assert len(deck._did_assign_resource_callbacks) == 1
    deck.assign_child_resource(carrier, location=Coordinate(0, 0, 0))
    assert carrier.mesh["path"].endswith("carrier.glb")
    assert not hasattr(trough, "mesh")
    carrier[1] = trough                                                      # a trough put into a carrier that is there already
    assert trough.mesh["path"].endswith("trough.glb")


def test_the_page_gets_the_model_and_the_inside_and_no_path_of_this_computer():
    from pylabrobot.visualizer3D import Viewer3D
    star = dress(a_deck())
    viewer = Viewer3D(star, open_browser=False)
    models = build_scene(star).models
    viewer._register_meshes(models)
    mesh = next(m["mesh"] for m in models if m.get("model") == "hamilton_1_trough_60mL_Vb")
    assert mesh["whole"] and mesh["url"].startswith("mesh/") and "path" not in mesh
    assert mesh["liquid"] == json.loads(json.dumps(inside_of(star.deck.get_resource("buffer")).for_the_page()))


# ---------------------------------------------------------------- the page
def test_the_viewer_still_has_what_our_script_uses():
    addon = vessel_liquid()
    assert (addon.folder / f"{addon.name}.js").is_file()
    for file, texts in LANDMARKS.items():
        page = (PAGE / file).read_text(encoding="utf-8")
        for text in texts:
            assert text in page, f"{file} has no {text!r} any more: look at static/hamilton_liquid.js"
