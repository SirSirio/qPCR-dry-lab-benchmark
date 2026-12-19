import json
import struct

import numpy as np
import pytest

from src.lab.workcell import build_workcell
from src.twin.gate import Gate, RunState
from src.twin.steps import demo_workflow, reset_workcell
from src.twin.timeline import SimClock
from src.twin.tips import DIP_MM, cone_glb, dress_tips, shafts
from src.twin.workflow import RunContext, Runner, Workflow
from tests.conftest import run


def read_glb(data: bytes):
    """The JSON and the vertex positions of a .glb, read by hand (no glTF package installed)."""
    magic, version, length = struct.unpack_from("<4sII", data, 0)
    assert (magic, version, length) == (b"glTF", 2, len(data))
    json_len, json_type = struct.unpack_from("<II", data, 12)
    assert json_type == 0x4E4F534A
    doc = json.loads(data[20:20 + json_len])
    bin_start = 20 + json_len + 8
    accessor = doc["accessors"][doc["meshes"][0]["primitives"][0]["attributes"]["POSITION"]]
    view = doc["bufferViews"][accessor["bufferView"]]
    start = bin_start + view.get("byteOffset", 0)
    positions = np.frombuffer(data[start:start + view["byteLength"]], dtype="<f4").reshape(-1, 3)
    return doc, positions


def test_the_tip_mesh_is_a_cone_the_size_of_the_tip():
    doc, p = read_glb(cone_glb(size_xy=8.2, length=59.9))
    assert p.min(axis=0) == pytest.approx([0.0, 0.0, 0.0], abs=1e-5)          # metres, own frame
    assert p.max(axis=0) == pytest.approx([0.0082, 0.0082, 0.0599], abs=1e-5)
    radius = np.hypot(p[:, 0] - 0.0041, p[:, 1] - 0.0041)
    assert radius[p[:, 2] < 0.001].max() < 0.0012        # a point at the bottom...
    assert radius[p[:, 2] > 0.055].max() == pytest.approx(0.0041, abs=1e-5)   # ...full width on top
    assert doc["materials"][0]["alphaMode"] == "BLEND"   # translucent, like polypropylene


def test_every_tip_declares_the_cone_mesh(tmp_path):
    wc = run(build_workcell())
    dress_tips(wc, tmp_path)
    tips = [spot.children[0] for spot in wc.tips.get_all_items()]
    assert len(tips) == 96
    for tip in tips:
        assert tip.mesh["units"] == "m" and tip.mesh["up"] == "Z"
        assert tip.mesh["path"].endswith(".glb")
    assert read_glb(open(tips[0].mesh["path"], "rb").read())


async def pipetting_runner(wc, on_event):
    await reset_workcell(wc)
    gate = Gate()
    gate.set_speed(8.0)
    ctx = RunContext(workcell=wc, gate=gate, clock=SimClock(), timeline=None, on_event=on_event)
    return Runner(Workflow("pipetting only", demo_workflow(wc).steps[:4]), ctx), gate


def test_picked_up_tips_ride_on_the_channels_and_go_back_on_drop():
    async def go():
        wc = await build_workcell()
        spots = wc.tips["A1:H1"]
        seat = [spot.children[0].get_absolute_location() for spot in spots]
        seen = {}

        def look(event):
            if event["type"] == "action" and event["text"] in ("aspirate", "dispense"):
                seen[event["text"]] = [(s.tip.get_absolute_location() if s.has_tip() else None,
                                        s.get_absolute_location(x="c", y="c"))
                                       for s in shafts(wc)]
                seen[event["text"] + " spots"] = [len(spot.children) for spot in spots]
        runner, gate = await pipetting_runner(wc, look)
        gate.play()
        result = await runner.run()
        after = [(len(spot.children), spot.children[0].get_absolute_location() if spot.children else None)
                 for spot in spots]
        return wc, result, seen, seat, after
    wc, result, seen, seat, after = run(go())
    assert result is RunState.DONE
    trough_top = wc.troughs["mastermix"].get_absolute_location(z="t").z
    well_top = wc.plate.get_item("A1").get_absolute_location(z="t").z
    for text, top in (("aspirate", trough_top), ("dispense", well_top)):
        assert seen[text + " spots"] == [0] * 8                  # the rack's column is empty
        for tip_at, shaft_centre in seen[text]:
            assert tip_at is not None                            # every channel carries one
            assert abs(tip_at.x + 4.1 - shaft_centre.x) < 0.5    # on the shaft's axis
            assert abs(tip_at.y + 4.1 - shaft_centre.y) < 0.5
            assert tip_at.z == pytest.approx(top - DIP_MM, abs=0.6)   # its point dipped in
    for (count, at), was in zip(after, seat):                    # dropped: back in the rack
        assert count == 1
        assert (at.x, at.y, at.z) == pytest.approx((was.x, was.y, was.z), abs=0.6)
    assert not any(s.has_tip() for s in shafts(wc))


def test_restart_puts_tips_left_on_the_channels_back_in_the_rack():
    async def go():
        wc = await build_workcell()

        def stop_after_pick_up(event):
            if event["type"] == "step_started" and event["label"] == "Draw 20 µL master mix":
                gate.stop()
        runner, gate = await pipetting_runner(wc, stop_after_pick_up)
        gate.play()
        await runner.run()
        carried = sum(s.has_tip() for s in shafts(wc))
        await reset_workcell(wc)
        return wc, carried
    wc, carried = run(go())
    assert carried == 8
    assert not any(s.has_tip() for s in shafts(wc))
    assert [len(spot.children) for spot in wc.tips["A1:H1"]] == [1] * 8


def test_the_viewer_scene_draws_tips_with_the_cone_in_the_rack_and_on_a_channel(tmp_path):
    from pylabrobot.visualizer3D.scene import build_scene

    from src.twin.tips import MESH_NAME, mount_tips

    def tip_meshes(wc):
        # The pipetting tips only: the STAR's teaching needles (steel, in their own small rack by
        # the waste) are tips to PyLabRobot but are not drawn as cones.
        models = build_scene(wc.facility).serialize()["models"]
        return [m.get("mesh") for m in models
                if m.get("category") == "tip" and "teaching" not in str(m.get("model"))]

    wc = run(build_workcell())
    dress_tips(wc, tmp_path)
    in_rack = tip_meshes(wc)
    mount_tips(wc, wc.tips["A1:H1"], range(8))
    on_channel = tip_meshes(wc)
    for meshes in (in_rack, on_channel):
        assert meshes and all(m and m["path"].endswith(MESH_NAME) for m in meshes)
