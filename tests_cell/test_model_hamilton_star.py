"""The pipetting channels of the STARlet: files, numbers, and what physics allows. No Blender, no browser, no internet.

The numbers a robot depends on stand here a second time, written by hand: a changed spec.json must not pass unseen.
"""

import asyncio
import hashlib
import json
import struct
import sys

import pytest
from pylabrobot.hamilton.star import STARlet
from pylabrobot.resources import Coordinate
from pylabrobot.resources.hamilton import hamilton_1_trough_60mL_Vb, hamilton_96_tiprack_300uL_filter, hamilton_tip_carrier_L5
from pylabrobot.visualizer3D import Facility, Viewer3D

from src.plr_models.hamilton_star import improve
from src.plr_models.hamilton_star.channels import FOLDER, SPEC, VALUES

PITCH = 8.98                    # mm, what the real STARlet answers for the width of a channel
EVERY = [f"{kind}_{side}{more}" for side in ("right", "left") for kind, more in (("channel", ""), ("channel", "_plain"), ("carriage", ""), ("carriage", "_plain_1"),
                                                                                   ("carriage", "_plain_2"))] + ["stop_disc", "sleeve_end", "arm", "head96", "iswap_column", "iswap_shaft"]


def box(name):
    """The outer size of a GLB in mm, in the frame of its resource."""
    data = (FOLDER / f"{name}.glb").read_bytes()
    length = struct.unpack("<I", data[12:16])[0]
    parts = json.loads(data[20:20 + length])
    corners = [parts["accessors"][p["attributes"]["POSITION"]] for mesh in parts["meshes"] for p in mesh["primitives"]]
    return [1000 * min(c["min"][i] for c in corners) for i in range(3)], [1000 * max(c["max"][i] for c in corners) for i in range(3)]


def triangles(path):
    data = open(path, "rb").read()
    parts = json.loads(data[20:20 + struct.unpack("<I", data[12:16])[0]])
    return sum(parts["accessors"][p["indices"]]["count"] // 3 for mesh in parts["meshes"] for p in mesh["primitives"])


def run(job, *, ready=True):
    """A STARlet that is set up, with the better shapes, and `job` done with it."""
    async def whole():
        star = improve(STARlet(simulation=True))
        if ready:
            await star.setup()
        try:
            return await job(star)
        finally:
            await star.stop()
    return asyncio.run(whole())


# ---------------------------------------------------------------- numbers and files
def test_every_number_has_a_source_and_says_how_sure_it_is():
    for feature in SPEC["features"]:
        assert feature["source"] and feature["label"] in ("published", "code", "measured", "estimate"), feature["what"]
        assert feature["label"] in ("published", "code") or feature["uncertainty"] > 0, feature["what"]


def test_the_numbers_fit_the_finished_shapes():
    """Rays that Blender has shot at the files. A changed number, or a file that was not built again, is found here without Blender."""
    measured = json.loads((FOLDER / "measured.json").read_text(encoding="utf-8"))
    for name, mark in measured["files"].items():
        assert hashlib.sha256((FOLDER / name).read_bytes()).hexdigest() == mark, f"{name} was built, but not measured"
    assert len(measured["probes"]) == len(SPEC["probes"]) > 35
    for probe, found in zip(SPEC["probes"], measured["probes"]):
        assert (probe["glb"], probe["from"], probe["towards"]) == (found["glb"], found["from"], found["towards"])
        assert found["hit"] and found["hit"]["xyz".index(probe["towards"][-1])] == pytest.approx(probe["value"], abs=1), probe["what"]


@pytest.mark.parametrize("name, frame", (("channel_right", "channel"), ("carriage_right", "carriage"), ("arm", "arm"), ("head96", "head96"), ("iswap_column", "iswap column")))
def test_the_solid_boxes_are_as_large_as_the_shape_and_no_larger(name, frame):
    """For a check of ways. What sticks out by less than 2 mm does not count."""
    low, high = box(name)
    axis = {"channel": PITCH / 2, "carriage": PITCH / 2, "iswap column": 15.25}.get(frame, 0)
    boxes = [part["box"] for part in SPEC["solid"] if part["frame"] == frame and (frame != "channel" or part["box"][2] >= 0)]
    for i in range(3):
        shift = axis if i < 2 else 0
        assert min(b[i] for b in boxes) == pytest.approx(low[i] - shift, abs=2) and max(b[i + 3] for b in boxes) == pytest.approx(high[i] - shift, abs=2)


def test_no_solid_box_is_larger_than_what_it_holds():
    """The boxes of the channel one by one, against numbers written by hand: a sleeve that is 30 mm wide would forbid every well."""
    boxes = {part["what"]: part["box"] for part in SPEC["solid"] if part["frame"] == "channel"}
    wide = {"stop disc": (7, 7), "sleeve": (8.6, 8.6), "fork": (23.4, 8.8), "module": (58.6, 17.8), "column": (11.8, 8.9)}
    assert {what: (round(b[3] - b[0], 1), round(b[4] - b[1], 1)) for what, b in boxes.items()} == wide
    for what in ("stop disc", "sleeve"):
        assert boxes[what][0] == -boxes[what][3] and boxes[what][1] == -boxes[what][4]


@pytest.mark.parametrize("apart", (8.98, 9.0))
def test_eight_channels_side_by_side_do_not_collide_at_any_height(apart):
    """The most normal position there is. The carriages are no part of it: their motors stand in holes of each other, which no box can say; for them the 9 mm count."""
    parts = [part["box"] for part in SPEC["solid"] if part["frame"] == "channel"]

    def pieces(k, height):                                              # an odd one is turned by half a turn
        return [((-b[3], -b[4], -b[0], -b[1]) if k % 2 else (b[0], b[1], b[3], b[4])) + (b[2] + height, b[5] + height) for b in parts]

    for between in range(1, 8):
        for height in range(-235, 236, 5):
            for one in pieces(0, 0):
                for other in pieces(between, height):
                    deep = min(one[2] - other[0], other[2] - one[0], one[3] - (other[1] - between * apart), other[3] - between * apart - one[1], one[5] - other[4], other[5] - one[4])
                    assert deep <= 0.03, (between, height, one, other)


@pytest.mark.parametrize("name", EVERY)
def test_files_are_there_and_small(name):
    assert 1_000 < (FOLDER / f"{name}.glb").stat().st_size < 150_000


@pytest.mark.parametrize("side", ("right", "left", "right_plain", "left_plain"))
def test_the_module_stands_where_the_numbers_say(side):
    low, high = box(f"channel_{side}")
    assert low[2] == pytest.approx(0, abs=0.1)                          # the lower end of the sleeve
    assert high[2] == pytest.approx(VALUES["module top"], abs=1)
    out = [high[0] - PITCH / 2, PITCH / 2 - low[0]]                     # from the axis to the right and to the left
    assert max(out) == pytest.approx(65.0, abs=1) and out.index(max(out)) == (0 if "right" in side else 1)


# ---------------------------------------------------------------- solid things: do the real shapes fit beside each other
def test_two_channels_on_one_rail_fit_at_the_smallest_distance():
    """9 mm from tube to tube works only because the modules hang left and right in turn: on one side they are 2 x 8.98 mm apart."""
    for side in ("right", "left"):
        low, high = box(f"channel_{side}")
        assert high[1] - low[1] < 2 * PITCH + 0.1
        assert high[1] - low[1] > PITCH                                 # so on one single rail they would cut each other


def test_the_module_reaches_to_the_other_side_no_further_than_its_column():
    low, high = box("channel_right")
    assert PITCH / 2 - low[0] < 6
    column = next(part for part in SPEC["solid"] if part["what"] == "column")["box"]
    assert column[4] - column[1] < PITCH                                # there the neighbour is only 8.98 mm away


def test_the_channel_fits_into_the_60_ml_trough():
    """The exercise: tips of 300 uL, ends 3 mm over the floor. The true inside of the trough is measured in hamilton_carriers, by hand here."""
    trough = hamilton_1_trough_60mL_Vb("trough")
    wide_at_rim, wide_at_tip, first, last, ribs = 17.2, 7.2, 1.1, 88.9, (41.8, 48.8)         # mm, uncertain by 0.5
    ys = (8.7, 17.7, 26.7, 35.7, 54.3, 63.3, 72.3, 81.3)                # where PyLabRobot sends the eight channels
    end_of_sleeve = trough.get_anchor(z="cavity_bottom").z + 3.0 + 59.9                      # the collar of the tip ends where the sleeve begins
    assert trough.get_size_z() - end_of_sleeve == pytest.approx(1.0, abs=0.2)                # so 1 mm of the sleeve is below the rim
    sleeve, collar, tip_end = VALUES["sleeve diameter"], 8.2, 0.9
    assert (wide_at_rim - sleeve) / 2 > 4 and (wide_at_tip - tip_end) / 2 > 3
    assert ys[0] - sleeve / 2 - first > 3 and last - ys[7] - sleeve / 2 > 3
    assert ribs[0] - ys[3] - collar / 2 > 1.5 and ys[4] - collar / 2 - ribs[1] > 1           # the ribs of the wall in the middle
    lowest_wide_part = next(part for part in SPEC["solid"] if part["what"] == "fork")["box"][2]
    assert lowest_wide_part > 60                                        # what is wider than the sleeve stays far above the rim


# ---------------------------------------------------------------- on PyLabRobot's robot
@pytest.mark.parametrize("before", (True, False))
def test_the_shapes_come_whenever_it_is_called(before):
    async def job(star):
        if not before:
            await star.setup()
        improve(star)
        improve(star)
        arm = star.pipettes.arm.resource
        carriages = [part for part in arm.children if part.category == "channel_carriage"]
        assert len(carriages) == 8 and arm.mesh["path"].endswith("arm.glb")
        for k, channel in enumerate(star.pipettes.resources):
            assert channel.mesh["path"].endswith(f"channel_{'left' if k % 2 else 'right'}{'' if k > 5 else '_plain'}.glb")
            assert star.pipettes.shaft(k).mesh["path"].endswith("stop_disc.glb")
            assert carriages[k].channel is channel
            assert (channel.get_size_x(), channel.get_size_y(), channel.get_size_z()) == (PITCH, PITCH, 140)     # PyLabRobot's box stays
    run(job, ready=before)


def test_the_carriers_are_asked_once(monkeypatch):
    asked = []
    monkeypatch.setattr(sys.modules["src.plr_models.hamilton_star.improve"], "dress_carriers", asked.append)
    star = STARlet(simulation=True)
    assert improve(star) is star
    assert asked == [star]


def test_neighbours_on_one_rail_have_their_motors_in_turn():
    async def job(star):
        files = [part.mesh["path"] for part in star.pipettes.arm.resource.children if part.category == "channel_carriage"]
        assert [file.split("carriage_")[-1] for file in files] == ["right_plain_1.glb", "left_plain_1.glb", "right_plain_2.glb", "left_plain_2.glb",
                                                                   "right_plain_1.glb", "left_plain_1.glb", "right.glb", "left.glb"]
    run(job)


def test_the_picture_stays_light():
    """Everything that moves with the arm, as often as it is drawn."""
    async def job(star):
        arm = star.pipettes.arm.resource
        ours = [part for part in [arm, *arm.get_all_children()] if "hamilton_star" in getattr(part, "mesh", {}).get("path", "").replace("\\", "/").split("/")[-2:][0]]
        assert len(ours) == 1 + 4 * 8 + 1 + 2
        assert sum(triangles(part.mesh["path"]) for part in ours) < 60_000
    run(job)


def test_the_arm_stands_where_pylabrobot_has_it():
    low, high = box("arm")
    assert low[0] == pytest.approx(0, abs=0.1) and high[0] == pytest.approx(400.5, abs=3)       # 400.49 mm wide; what runs behind the deck is a little wider
    assert high[1] == pytest.approx(710, abs=0.5) and high[2] == pytest.approx(127.5, abs=0.5)

    async def job(star):
        head = star.head96.resource if hasattr(star.head96, "resource") else next(p for p in star.pipettes.arm.resource.children if p.category == "head96")
        assert head.mesh["path"].endswith("head96.glb") and all(shaft.mesh["path"].endswith("nothing.glb") for shaft in head.children)
        assert (head.get_size_x(), head.get_size_y(), head.get_size_z()) == (160, 120, 140)
    run(job)


def test_nothing_that_pylabrobot_knows_is_changed():
    async def places(star):
        return [star.pipettes.get_reference_point_location(k) for k in range(8)]
    plain = STARlet(simulation=True)

    async def without():
        await plain.setup()
        found = await places(plain)
        await plain.stop()
        return found
    assert run(places) == asyncio.run(without())


def test_a_carriage_goes_with_its_channel_to_the_front_but_never_down():
    async def job(star):
        pipettes, arm = star.pipettes, star.pipettes.arm.resource
        carriage = next(part for part in arm.children if part.name.endswith("carriage_7"))
        before = carriage.location
        pipettes.update_location_by_reference_point(7, y=100, z=150)
        assert carriage.location.y == pytest.approx(pipettes.resources[7].location.y) != pytest.approx(before.y)
        assert carriage.location.z == before.z == 0 and carriage.location.x == pipettes.resources[7].location.x
        x = carriage.get_location_wrt(star.deck).x
        pipettes.arm.update_location_by_reference_point(500)
        assert carriage.get_location_wrt(star.deck).x - x == pytest.approx(500 - 362.9)
    run(job)


def test_without_a_tip_the_sleeve_reaches_down_to_the_steel_ring():
    """A tip pushes its end up into the rest of the sleeve. PyLabRobot sends the viewer places and no new shapes, so it is a place that changes."""
    async def job(star):
        carrier = hamilton_tip_carrier_L5(name="carrier")
        carrier[0] = tips = hamilton_96_tiprack_300uL_filter(name="tips")
        star.deck.assign_child_resource(carrier, track=3)
        ends = [next(part for part in channel.children if part.category == "sleeve_end") for channel in star.pipettes.resources]
        assert all(end.location == Coordinate(0, 0, VALUES["steel seen below the sleeve"] - 8) for end in ends)
        await star.pipettes.pick_up_tips(tips["A1:D1"])
        assert [end.location.z > 0 for end in ends] == [True] * 4 + [False] * 4
        assert 2.1 <= VALUES["steel seen below the sleeve"] <= 4.7              # mm of steel in the two pictures
    run(job)


def test_the_gripper_hangs_on_the_arm():
    """PyLabRobot draws its arm and its hand, and nothing that holds them."""
    async def job(star):
        arm = star.pipettes.arm.resource
        head = next(part for part in arm.children if part.category == "iswap_head")
        column = next(part for part in arm.children if part.category == "iswap_column")
        assert column.mesh["path"].endswith("iswap_column.glb") and head.mesh["path"].endswith("iswap_shaft.glb")
        assert (column.location.x, column.location.y, column.location.z) == (head.location.x, head.location.y, 0)
        head.location = Coordinate(head.location.x, 300, -150)
        assert (column.location.y, column.location.z) == (300, 0)
        assert -150 + box("iswap_shaft")[1][2] > box("iswap_column")[0][2]      # the shaft still reaches up into the column
    run(job)


def test_the_parked_gripper_stands_before_the_back_plate():
    async def job(star):
        head = next(part for part in star.pipettes.arm.resource.children if part.category == "iswap_head")
        low = [piece["box"] for piece in SPEC["solid"] if piece["frame"] == "iswap column" and piece["box"][2] < 123]
        assert head.location.y + head.get_size_y() / 2 + max(piece[4] for piece in low) < 685                   # where the plate begins
    run(job)


def test_a_viewer_that_shows_a_channel_on_its_way_shows_the_carriage_there_too():
    """The page of the exercise sends places on the way, which PyLabRobot's model does not know."""
    async def job(star):
        room = Facility(name="room", size_x=2000, size_y=1000, size_z=1000)
        room.assign_child_resource(star, location=Coordinate(0, 0, 0))
        viewer = Viewer3D(room, open_browser=False)
        channel = star.pipettes.resources[2]
        on_the_way = {**channel.serialize_state(), "location": Coordinate(channel.location.x, 123.0, -77.0).serialize()}
        viewer._enqueue(channel.name, on_the_way)
        sent = {name: state[0]["location"] for name, state in viewer._pending.items()}
        assert (sent[channel.name]["y"], sent[channel.name]["z"]) == (123, -77)
        assert (sent["STARlet_channel_carriage_2"]["y"], sent["STARlet_channel_carriage_2"]["z"]) == (123, 0)
        viewer._pending.clear()
        Viewer3D(Facility(name="other", size_x=1, size_y=1, size_z=1), open_browser=False)._enqueue(channel.name, on_the_way)
        assert not viewer._pending                                      # another room is another room
    run(job)


def test_a_second_robot_gets_its_shapes_too():
    """Restart on the page makes a new robot with the same names. For PyLabRobot the two are equal, and the old one may still be there."""
    async def job(first):
        second = improve(STARlet(simulation=True))
        await second.setup()
        assert first == second
        for star in (first, second):
            room = Facility(name="room", size_x=2000, size_y=1000, size_z=1000)
            room.assign_child_resource(star, location=Coordinate(0, 0, 0))
            viewer = Viewer3D(room, open_browser=False)
            channel = star.pipettes.resources[5]
            viewer._enqueue(channel.name, channel.serialize_state())
            assert "STARlet_channel_carriage_5" in viewer._pending
        await second.stop()
    run(job)


# ---------------------------------------------------------------- physics that PyLabRobot must keep: would a wrong model be refused?
def test_reach_is_refused_and_not_drawn():
    async def job(star):
        for wrong in (star.pipettes.move_to_x_position(94), star.pipettes.move_to_x_position(801), star.pipettes.move_to_y_position(0, 607),
                      star.pipettes.move_to_y_position(7, 5), star.pipettes.move_stop_disc_to_z_position(0, 99), star.pipettes.move_stop_disc_to_z_position(0, 335.5)):
            with pytest.raises(ValueError):
                await wrong
    run(job)


def test_channels_never_pass_or_touch_each_other():
    async def job(star):
        ys = {k: 300 - 9 * k for k in range(8)}
        await star.pipettes.move_to_y_positions(ys, make_space=True)
        places = await star.pipettes.request_y_positions()
        assert all(a - b >= PITCH for a, b in zip(places, places[1:]))
        for wrong in ({3: 273, 4: 265}, {3: 260, 4: 270}):              # too near, and in the wrong order
            with pytest.raises(ValueError):
                await star.pipettes.move_to_y_positions(wrong)
    run(job)


def test_a_tip_sits_with_its_collar_against_the_sleeve():
    async def job(star):
        carrier = hamilton_tip_carrier_L5(name="carrier")
        carrier[0] = tips = hamilton_96_tiprack_300uL_filter(name="tips")
        star.deck.assign_child_resource(carrier, track=3)
        await star.pipettes.pick_up_tips(tips["A1:H1"])
        for k, channel in enumerate(star.pipettes.resources):
            tip = star.pipettes.get_mounted_tip(k)
            top = tip.get_location_wrt(star.deck).z + tip.get_size_z()
            assert top == pytest.approx(channel.get_location_wrt(star.deck).z, abs=0.05)
    run(job)
