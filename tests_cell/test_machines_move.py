"""The machines of the simulated lab at work, with somebody who watches: the plate travels on the machine's own parts, in the machine's own time."""

import asyncio

import pytest

from tests_cell.simulated_bench import simulated        # noqa: F401 (a fixture)
from tests_cell.test_machines_stand import make


async def seen(tree, plate: str, call) -> list:
    """What hangs above the plate while `call` runs, and where the plate is; and how the program's side of the room calls that place."""
    running, states = asyncio.create_task(call), []
    while not running.done():
        thing = tree.tree.get_resource(plate)
        at = thing.get_absolute_location("c", "c", "b")
        states.append((thing.parent.name, round(at.x), round(at.y), round(at.z), tree.where(plate)))
        await asyncio.sleep(0.005)
    await running
    return states


async def test_a_plate_leaves_the_incubator_on_its_shovel(simulated):
    async def experiment(lab, tree):
        tree.watched = True
        await lab.clock.set_speed(20)
        states = await seen(tree, "P1", lab.incubator.fetch("P1"))
        carriers = list(dict.fromkeys(name for name, *_ in states))
        assert carriers[0] != carriers[-1] and any("shovel" in name for name in carriers), carriers
        assert len({state[1:4] for state in states}) > 5, "it moves in small steps"
        assert {place for *_, place in states} <= {"incubator.slot1", "incubator"}, "on its way it still counts as in its slot"
        assert tree.where("P1") == "incubator"
    await simulated("g", {"P1": "incubator"}, experiment)


async def test_a_reader_takes_the_plate_in_on_its_tray(simulated):
    async def experiment(lab, tree):
        tree.watched = True
        await lab.clock.set_speed(50)
        start = await lab.clock.now()
        states = await seen(tree, "P1", lab.tecan.measure("P1"))
        assert await lab.clock.now() - start == pytest.approx(60, abs=4), "the pictures cost no lab time"
        assert max(y for _, _, y, _, _ in states) - min(y for _, _, y, _, _ in states) > 200, "the tray goes in"
        assert {place for *_, place in states} <= {"tecan", "tecan.inside"} and tree.where("P1") == "tecan"
    await simulated("g", {"P1": "tecan"}, experiment)


async def test_the_towers_shake_only_if_somebody_says_so_and_stand_still_for_a_plate(simulated):
    async def experiment(lab, tree):
        tree.watched = True
        await lab.clock.set_speed(1)
        machine, tower = lab.incubator.incubator, tree.models["incubator"].towers[1]
        rest = tower.location

        async def moves() -> bool:
            places = set()
            for _ in range(12):
                places.add((round(tower.location.x, 2), round(tower.location.y, 2)))
                await asyncio.sleep(0.02)
            return len(places) > 2
        assert not await moves()
        await machine.start_shaking(5)
        assert await moves()
        await machine.stop_shaking()
        await asyncio.sleep(0.2)
        assert not await moves() and tower.location == rest
        await machine.start_shaking(5)
        await lab.clock.set_speed(200)
        await lab.incubator.fetch("P1")
        assert tree.where("P1") == "incubator"
    await simulated("g", {"P1": "incubator"}, experiment)


async def test_without_a_watcher_everything_ends_at_the_same_place(simulated):
    async def experiment(lab, tree):
        assert not tree.watched
        await lab.freezer.store("P1")
        assert tree.where("P1") == "freezer.slot1"
        await lab.freezer.fetch("P1")
        new = await lab.stacker.next()
        assert (tree.where("P1"), tree.where(new)) == ("freezer", "stacker")
        assert tree.models["stacker"].arms.value == 0
    await simulated("f", {"P1": "freezer"}, experiment)


async def test_a_plate_falls_into_the_bin_and_does_not_vanish_in_the_hand(simulated):
    async def experiment(lab, tree):
        await tree.watch()
        slow = []

        def drop(*fall):
            """The fall takes 0.3 s. A busy computer needs all of them to show it, so only the way there is quick."""
            async def slowly():
                await lab.clock.set_speed(1)
                lab.arm.drop(*fall)
            slow.append(asyncio.create_task(slowly()))
        lab.arm.watched, tree.drop = True, drop
        await lab.clock.set_speed(5)
        stand, heights = tree.tree.get_resource("waste_bin"), []

        async def look():
            while True:
                heights.append(tree.tree.get_resource("P1").get_absolute_location().z)
                await asyncio.sleep(0.005)

        async def landing():
            while heights[-1] > 5.1:
                await asyncio.sleep(0.02)
        looking = asyncio.create_task(look())
        await lab.move("P1", "waste")
        await asyncio.wait_for(landing(), 10)
        looking.cancel()
        assert tree.where("P1") == "gone" == lab.where("P1")
        falling = [z for z in heights if 25 < z < 490]
        assert len(falling) >= 3 and falling == sorted(falling, reverse=True), "it falls, it does not jump"
        lies = tree.tree.get_resource("P1").get_absolute_location("c", "c", "b")
        middle = stand.get_absolute_location("c", "c", "b")
        assert abs(lies.x - middle.x) < 10 and abs(lies.y - middle.y) < 10 and lies.z == pytest.approx(5)
        tree.watched = lab.arm.watched = False
        tree.drop = None
        await lab.move("P2", "waste")
        assert tree.tree.get_resource("P2").get_absolute_location().z == pytest.approx(5 + 14.2, abs=0.5), "on the first one"
        assert lab.arm.watch.reported == []
    await simulated("g", {"P1": "sealer", "P2": "tecan"}, experiment)


def test_a_full_bin_forgets_its_oldest_plates():
    tree = make("g")
    for k in range(30):
        tree.add(f"P{k}", "sealer")
        tree.arrive(tree.tree.get_resource(f"P{k}"), "waste")
    assert len(tree.bin.plates) == 25 and {tree.where(f"P{k}") for k in range(30)} == {"gone"}
    assert tree.bin.plates[-1].get_absolute_location("c", "c", "t").z < 460, "below its rim"
