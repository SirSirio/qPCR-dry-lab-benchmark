import pytest
from pylabrobot.resources.plate import Plate
from pylabrobot.resources.resource_holder import ResourceHolder
from src.lab.workcell import build_workcell, move_plate_to, grip_point
from src.twin.collisions import static_boxes
from tests.conftest import run

# Measured in the simulator, gripper facing left (deck frame): the arm raises ValueError outside.
ELBOW_X_REACH = (62.2, 767.4)
ELBOW_Y_REACH = (178.6, 627.39)
ELBOW_Z_REACH = (11.0, 299.0)
FACING_LEFT = (-275.5, 0.0, -13.0)   # grip centre minus elbow


def test_the_deck_holds_the_labware_and_both_instruments():
    wc = run(build_workcell())
    names = {c.name for c in wc.deck.children}
    assert {"tip_carrier", "trough_carrier", "trough_carrier_2", "plate_carrier",
            "sealer_dock", "qpcr"} <= names
    assert isinstance(wc.plate, Plate)
    assert len(wc.plate.get_all_items()) == 96
    assert set(wc.troughs) == {"mastermix", "mg", "primers_clean", "primers_dimer",
                               "template", "water"}


def test_the_deck_is_under_the_star_and_the_handler_still_addresses_it():
    wc = run(build_workcell())
    assert wc.deck.parent is wc.star          # not the LiquidHandler
    assert wc.lh.deck is wc.deck


def test_the_iswap_carries_the_plate_to_the_sealer_and_the_cycler_and_back():
    async def go():
        wc = await build_workcell()
        home = wc.plate.parent                # the carrier's site, not the carrier
        await move_plate_to(wc, wc.sealer_dock)
        assert wc.plate.parent is wc.sealer_dock
        await move_plate_to(wc, wc.cycler)
        assert wc.plate.parent is wc.cycler
        assert [c.name for c in wc.cycler.children] == ["pcr_plate"]
        await move_plate_to(wc, home)
        assert wc.plate.parent is home
        assert wc.plate.parent is wc.home
    run(go())


def test_a_destination_outside_the_deck_subtree_is_refused():
    async def go():
        wc = await build_workcell()
        stray = ResourceHolder(name="stray", size_x=150, size_y=110, size_z=10)
        wc.facility.assign_child_resource(stray, location=None)
        with pytest.raises(ValueError, match="subtree"):
            await move_plate_to(wc, stray)
    run(go())


def test_pipetting_lands_in_the_tracked_volume():
    async def go():
        wc = await build_workcell()
        assert len(wc.tips["A1:H1"]) == 8     # "A1:H1" is inclusive; the slice form gives 7
        wc.troughs["mastermix"].tracker.set_volume(100_000.0)
        await wc.lh.pick_up_tips(wc.tips["A1:H1"])
        await wc.lh.aspirate([wc.troughs["mastermix"]] * 8, vols=[20.0] * 8,
                             use_channels=list(range(8)))
        await wc.lh.dispense(wc.plate["A1:H1"], vols=[20.0] * 8)
        await wc.lh.drop_tips(wc.tips["A1:H1"])
        return wc.plate.get_item("A1").tracker.get_used_volume()
    assert run(go()) == pytest.approx(20.0)


def test_the_cycler_accepts_an_eight_zone_gradient():
    async def go():
        wc = await build_workcell()
        return await wc.cycler.run_pcr_profile(
            denaturation_temp=[95.0] * 8, denaturation_time=15.0,
            annealing_temp=[48.0, 51.0, 54.0, 57.0, 60.0, 63.0, 66.0, 69.0],
            annealing_time=30.0, extension_temp=[72.0] * 8, extension_time=30.0,
            num_cycles=40, block_max_volume=25.0, lid_temperature=[105.0] * 8)
    assert run(go()) is None                  # it logs; it returns no results


def test_the_sealer_records_what_it_was_asked_to_do():
    async def go():
        wc = await build_workcell()
        await wc.sealer.seal(temperature=170, duration=2.0)
        return wc.sealer.backend.calls
    calls = run(go())
    assert ("seal", {"temperature": 170, "duration": 2.0}) in calls


def test_every_plate_spot_is_inside_the_arms_reach_facing_left():
    wc = run(build_workcell())
    origin = wc.deck.get_absolute_location()
    for holder in (wc.home, wc.sealer_dock, wc.cycler):
        g = grip_point(holder, wc.plate) - origin                 # absolute -> deck frame
        elbow = (g.x - FACING_LEFT[0], g.y - FACING_LEFT[1], g.z - FACING_LEFT[2])
        assert ELBOW_X_REACH[0] <= elbow[0] <= ELBOW_X_REACH[1], holder.name
        assert ELBOW_Y_REACH[0] <= elbow[1] <= ELBOW_Y_REACH[1], holder.name
        assert ELBOW_Z_REACH[0] <= elbow[2] <= ELBOW_Z_REACH[1], holder.name


def test_the_instruments_have_their_real_outer_sizes():
    """Hamilton Plate Sealer 93005-01 and Bio-Rad CFX Opus 96 (docs/RESEARCH-NOTES.md)."""
    wc = run(build_workcell())
    size = lambda r: (r.get_size_x(), r.get_size_y(), r.get_size_z())
    assert size(wc.sealer_dock) == (580.0, 128.5, 124.0)
    assert size(wc.cycler) == (560.0, 330.0, 360.0)     # 330 wide, 560 deep: its front faces the robot


def test_the_left_side_is_open():
    wc = run(build_workcell())
    names = [c.name for c in wc.star.children]
    assert not any("extension_housing" in n or "side_panel" in n for n in names), names


def test_the_qpcr_machine_stands_beside_the_robot():
    wc = run(build_workcell())
    at, robot = wc.cycler.get_absolute_location(), wc.star.get_absolute_location()
    assert at.x + wc.cycler.get_size_x() <= robot.x      # left of the robot's chassis
    assert at.z < robot.z                                # on a shelf below the bench
    assert at.x >= 0.0 and at.y >= 0.0                   # inside the room the 3D view draws


def test_nothing_overlaps_the_instruments():
    wc = run(build_workcell())
    boxes = static_boxes(wc.deck, exempt={"pcr_plate"})
    for name in ("sealer_dock", "qpcr"):
        mine = next(b for b in boxes if b.name == name)
        others = [b.name for b in boxes if b.name != name and mine.overlaps(b)]
        assert others == [], (name, others)
