"""One script that uses every stand-in, in both rooms: places, times, and what each machine says of itself."""

import pytest

from tests_cell.standins_bench import TIMES, standins_bench


@pytest.mark.parametrize("room", "gf")
async def test_every_machine_once(start_module, tmp_path, room):
    async with standins_bench(start_module, tmp_path, room, {"P1": "freezer.slot3"}) as bench:
        lab, do, where = bench.lab, bench.do, bench.lab.where
        begin = await lab.clock.now()
        await do(lab.freezer.fetch("P1"))
        assert where("P1") == "freezer"
        new = await do(lab.stacker.next())
        assert (new, where(new)) == ("N1", "stacker")
        for machine, job in ((lab.sealer, lab.sealer.seal), (lab.capper, lab.capper.open), (lab.capper, lab.capper.close),
                             (lab.tecan, lab.tecan.measure)):
            await bench.move("P1", machine.name)
            await do(job("P1"))
            assert where("P1") == machine.name
        await bench.move(new, "robot.in")
        await do(lab.robot.take_in())
        assert where(new) == "robot.deck1"
        await do(lab.robot.put_out())
        assert where(new) == lab.room.canonical("robot.out")
        gripper = 2
        if room == "f":                     # here the arm cannot reach the camera reader, the robot does it
            await do(lab.move(new, "camera_reader"))
            await do(lab.camera_reader.picture(new))
            await do(lab.move(new, "robot.in"))
            gripper += 2
        else:
            await bench.move(new, "camera_reader")
            await do(lab.camera_reader.picture(new))
        await bench.move("P1", "freezer")
        await do(lab.freezer.store("P1"))
        assert where("P1") == "freezer.slot1"

        planned = sum(sum(jobs.values()) for machine, jobs in TIMES.items() if machine != "robot")
        planned += gripper * TIMES["robot"]["gripper"]
        assert await lab.clock.now() - begin == pytest.approx(planned, rel=0.02)
        for machine in ("tecan", "camera_reader"):
            assert [place for _, _, place in await bench.acts(machine)] == [f"{machine}.inside", machine]
        await bench.same_story()
        for name in TIMES:
            state = lab.machines[name].state()
            assert (state["state"], state["stand_in"]) == ("ready", True)
            assert state["last_messages"][-1].startswith("< ") and '"stand_in": true' in state["last_messages"][-1]
