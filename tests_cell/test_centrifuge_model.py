"""The 3D model of the centrifuge in the simulated lab: it stands at the hand-over place, and it moves when the machine works."""

import asyncio

import pytest

from tests_cell.simulated_bench import simulated        # noqa: F401 (a fixture)


@pytest.mark.parametrize("version", ["g", "f"])
async def test_the_bucket_at_the_door_is_where_the_arm_hands_over(simulated, version):
    async def experiment(lab, tree):
        for bucket in (1, 2):
            await lab.machines["centrifuge"].present(bucket)
            spot = lab.room.spot(f"centrifuge.bucket{bucket}")
            middle = tree.microspin.plate_places[bucket].get_absolute_location("c", "c", "b")
            assert (middle.x, middle.y, middle.z) == pytest.approx((spot.x, spot.y, spot.seat), abs=0.01)
            assert tree.microspin.door.fraction == 1
        frame, centrifuge = tree.solids["microspin_frame"], tree.microspin.get_absolute_location()
        assert frame[2] + frame[5] == pytest.approx(centrifuge.z, abs=1), "the machine stands on its frame"
    await simulated(version, {"P1": "incubator"}, experiment)


async def test_door_rotor_and_buckets_move_and_the_plate_goes_with_them(simulated):
    async def experiment(lab, tree):
        model, centrifuge = tree.microspin, lab.machines["centrifuge"]
        await lab.clock.set_speed(20)
        tree.watched = True

        async def seen(call):
            running, states = asyncio.create_task(call), []
            while not running.done():
                states.append((model.door.fraction, model.rotor.value, model.buckets[1].value, tree.tree.get_resource("P1").get_absolute_location()))
                await asyncio.sleep(0.01)
            await running
            return states
        opening = await seen(centrifuge.present(2))
        assert any(rotor % 180 for _, rotor, _, _ in opening) and model.rotor.value % 360 == 180
        assert len({(round(at.x), round(at.y)) for *_, at in opening}) > 2, "the plate travels with the rotor"
        spinning = await seen(centrifuge.spin(300, 5))
        assert max(swing for _, _, swing, _ in spinning) > 89
        assert all(door == 0 for door, _, swing, _ in spinning if swing > 1), "it only turns behind a shut door"
        assert model.door.value == 0 and model.buckets[1].value == pytest.approx(0, abs=0.01)
    await simulated("g", {"P1": "centrifuge.bucket1"}, experiment)
