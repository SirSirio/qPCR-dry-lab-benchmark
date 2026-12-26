"""The incubator's mock server and the lab clock: how long things take, and what a pause does."""

import asyncio
import time

import pytest
from pylabrobot.legacy.storage.cytomat.errors import CytomatBusyError

from cytomat_bench import Line, bench, driver
from src.cell.mocks.cytomat import Cytomat


@pytest.mark.parametrize("name, warm, co2", [("incubator", 37, 5), ("cold", 4, 0)])
async def test_the_climate_follows_a_new_target_slowly(start_module, name, warm, co2):
    async with bench(start_module, name=name) as lab, driver(lab.address, setup=False) as incubator:
        machine = incubator.backend
        assert await machine.get_temperature() == warm and (await machine.get_co2()).actual_value == co2
        await lab.clock.pause()
        await machine.set_temperature(20)
        climate = await machine.get_incubation_query("it")
        assert climate.nominal_value == 20 and climate.actual_value == warm
        await lab.clock.resume()
        await lab.clock.sleep_until(24 * 3600)              # everybody sleeps: the clock jumps
        assert await machine.get_temperature() == 20


async def test_a_move_lasts_12_seconds_in_small_steps(start_module):
    """Seen from outside, by asking all the time; the 2 s allowed here are 0.2 real seconds."""
    async with bench(start_module, plates={"P1": "incubator.slot20"}) as lab:
        line = await Line.open(lab.port)
        await line.do("ll:in")
        await lab.clock.set_speed(10)
        for move in ("mv:st 0020", "mv:ts 0020"):
            before, acts = await lab.clock.now(), len(await lab.world.journal())
            assert await line.ask(move) == "ok 01"
            seen = []
            while (status := int((await line.ask("ch:bs"))[3:], 16)) & 1:
                if status not in seen:
                    seen.append(status)
                await asyncio.sleep(0.002)
            assert 12 <= await lab.clock.now() - before < 14
            acts = (await lab.world.journal())[acts:]
            took, gave = acts
            assert [took["to"], gave["from"]] == ["incubator.shovel"] * 2 and 0 < took["t"] - before < gave["t"] - before < 12.5
            # 01 busy, 10 plate on the shovel, 20 gate open, 80 plate on the station
            assert seen == ([0x01, 0x11, 0x31, 0xa1] if "st" in move else [0x81, 0xa1, 0x31, 0x11, 0x01])
        line.writer.close()


async def test_questions_are_answered_during_a_move_and_while_the_clock_is_paused(start_module):
    async with bench(start_module, plates={"P1": "incubator.slot1"}) as lab, driver(lab.address) as incubator:
        machine, sites = incubator.backend, incubator.racks[0].sites
        await lab.clock.pause()
        await machine.send_command("mv", "st", "0001")
        with pytest.raises(CytomatBusyError):
            await machine.send_command("mv", "st", "0001")
        with pytest.raises(CytomatBusyError):
            await machine.start_shaking()
        before = time.perf_counter()
        assert (await machine.get_overview_register()).busy_bit_set and await machine.get_temperature() == 37
        assert time.perf_counter() - before < 1
        await lab.clock.resume()
        await machine.wait_for_task_completion()
        assert await lab.world.where("P1") == "incubator"
        await machine.action_transfer_to_storage(sites[0])


async def test_the_clock_cannot_jump_over_a_move(start_module):
    """The program falls asleep as soon as the machine has said yes. The move must still take its time."""
    async with bench(start_module, plates={"P1": "incubator.slot1"}) as lab, driver(lab.address) as incubator:
        started = await lab.clock.now()
        await incubator.backend.send_command("mv", "st", "0001")
        await lab.clock.sleep_until(started + 100_000)
        times = [act["t"] - started for act in await lab.world.journal() if act["act"] == "transfer"]
        assert len(times) == 2 and all(0 < t < 60 for t in times)


async def test_a_move_that_ends_during_a_question_is_not_missed():
    """Ready can be read once. If the answer still says "busy", ready must be kept for the next question."""
    class World:
        async def plates(self):
            if machine._busy:
                machine._busy, machine._ready = False, True     # the move ends while we ask for the plates
            return {}

    machine = Cytomat("incubator", clock=None, world=World())
    machine._busy = True
    assert [await machine.answer("ch:bs") for _ in range(3)] == ["bs 01", "bs 02", "bs 00"]
