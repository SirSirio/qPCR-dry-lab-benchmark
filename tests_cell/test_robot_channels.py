"""The channels of the pipetting robot in the simulated lab: PyLabRobot's drawing of them does what the program's commands say."""

import asyncio

import pytest
from pylabrobot.hamilton.star.driver.simulator import SimulatedPipettes

from src.cell.control.motions import Film
from src.cell.control.pipetting import Pipetting
from src.cell.control.robot_channels import QUICK
from tests_cell.simulated_bench import simulated        # noqa: F401 (a fixture)
from tests_cell.test_machines_stand import make
from tests_cell.test_motions import longest_leap, watch


async def commands_of(steps, *plates) -> list[tuple]:
    return await Pipetting(lambda line: None).run(steps, [*plates, *[None] * (5 - len(plates))])


@pytest.fixture
async def tree():
    room = make("g")
    await room.watch()
    room.add("P1", "robot.deck1")
    room.add("N1", "robot.deck2")
    return room


def ends(tree) -> list[tuple[float, float, float]]:
    """The lower end of every channel, on the deck."""
    pipettes = tree.robot.pipettes
    return [(at.x, at.y, at.z) for at in map(pipettes.get_reference_point_location, range(8))]


def tips(tree) -> list:
    return [tree.robot.pipettes.get_mounted_tip(k) for k in range(8)]


async def column(robot, volume=50, wells="A2:H2"):
    rack, old, new = (robot.deck.get_resource(name) for name in ("tips1", "P1", "N1"))
    await robot.pick_up_tips(rack[wells])
    await robot.aspirate(old[wells], vols=[volume] * 8)
    await robot.dispense(new[wells], vols=[volume] * 8)
    await robot.discard_tips()


async def test_a_column_goes_from_plate_to_plate(tree):
    deck, home = tree.robot.deck, ends(tree)
    rack, new = deck.get_resource("robot_tips1"), tree.tree.get_resource("N1")
    all_names = {thing.name for thing in tree.tree.get_all_children()}
    film = tree.gripper.channels.pipette(await commands_of(column, "P1", "N1"), 40)
    seen = watch(film, 40, lambda: (ends(tree), [tip and tip.name for tip in tips(tree)], [tip.tracker.volume if tip else 0 for tip in tips(tree)],
                                    [well.tracker.volume for well in new["A2:H2"]], [spot.tip is None for spot in rack["A2:H2"]]), 1600)
    for channel in range(8):
        assert longest_leap([at[channel] for at, *_ in seen]) < 25, "nothing jumps"
    names = [f"robot_tips1_tipspot_{row}2#0" for row in "ABCDEFGH"]
    story = []
    for _, carried, held, in_the_new, taken in seen:
        now = (carried == names, held[0], in_the_new[7], taken[3])
        if not story or story[-1] != now:
            story.append(now)
    assert story == [(False, 0, 0, False), (True, 0, 0, True), (True, 50, 0, True), (True, 0, 50, True), (False, 0, 50, True)]
    assert ends(tree) == [pytest.approx(at) for at in home], "back home: the gripper hangs on the same arm"
    assert {thing.name for thing in tree.tree.get_all_children()} == all_names, "a name that comes or goes makes the viewer draw everything again"
    assert tree.tree.get_resource(names[0]).parent is deck.get_trash_area()
    assert new.get_item("A1").tracker.volume == 0


async def test_the_ends_of_all_ways_are_those_of_pylabrobots_own_simulator(tree, monkeypatch):
    """Its simulated STARlet gets the same commands. It jumps from end to end, and for liquids it does not go down at all."""
    seen = {}
    film = tree.gripper.channels.pipette(await commands_of(column, "P1", "N1"), 40)
    places = watch(film, 40, lambda: ends(tree), 1600)
    for what, second in (("pick_up_tips", 0), ("aspirate", 1), ("dispense", 2), ("discard_tips", 3)):
        part = places[second * 400:(second + 1) * 400]
        seen[what] = min(part, key=lambda at: at[0][2])

    other = make("g")
    await other.watch()
    other.add("P1", "robot.deck1")
    other.add("N1", "robot.deck2")
    robot = other.robot
    robot.x_arm.head96 = robot.driver.autoload = None       # ours has none, but the recorded one says that it is there
    lowest, original = [], SimulatedPipettes.update_location_by_reference_point

    def listen(self, channel, y=None, z=None):
        original(self, channel, y=y, z=z)
        lowest.append(self.get_reference_point_location(0).z)
    monkeypatch.setattr(SimulatedPipettes, "update_location_by_reference_point", listen)
    rack, old, new = (other.tree.get_resource(name) for name in ("robot_tips1", "P1", "N1"))
    for what, do in (("pick_up_tips", lambda: robot.pipettes.pick_up_tips(rack["A2:H2"])),
                     ("aspirate", lambda: robot.pipettes.aspirate(old["A2:H2"], volumes=[50] * 8)),
                     ("dispense", lambda: robot.pipettes.dispense(new["A2:H2"], volumes=[50] * 8)), ("discard_tips", robot.pipettes.discard_tips)):
        lowest.clear()
        await do()
        for ours, theirs in zip(seen[what], ends(other)):
            assert ours[:2] == pytest.approx(theirs[:2], abs=0.2), what         # its commands count in tenths of a millimetre
        if what in ("pick_up_tips", "discard_tips"):
            assert seen[what][0][2] == pytest.approx(min(lowest), abs=0.5), what
    bottom = old.get_item("A2").get_location_wrt(robot.deck, "c", "c", "cavity_bottom").z
    assert seen["aspirate"][0][2] - 51.9 == pytest.approx(bottom, abs=0.2), "the tip stands on the bottom of the well"


async def test_two_channels_work_and_the_others_make_room(tree):
    async def steps(robot):
        rack, plate, trough = (robot.deck.get_resource(name) for name in ("tips2", "P1", "trough"))
        await robot.pick_up_tips(rack["A1", "D7"], use_channels=[2, 5])         # two columns: one after the other
        await robot.aspirate([trough] * 2, vols=[100, 20], use_channels=[2, 5])
        await robot.dispense(plate["A1", "H12"], vols=[100, 20], use_channels=[2, 5])
        await robot.return_tips()
    rack, plate = tree.tree.get_resource("robot_tips2"), tree.tree.get_resource("P1")
    film = tree.gripper.channels.pipette(await commands_of(steps, "P1"), 60)
    seen = watch(film, 60, lambda: (ends(tree), sum(tip is not None for tip in tips(tree))), 1200)
    for at, _ in seen:
        ys = [y for _, y, _ in at]
        assert all(behind - front > 8.9 for behind, front in zip(ys, ys[1:])), "two channels cannot come nearer than 9 mm"
    assert {count for _, count in seen} == {0, 1, 2}
    assert [plate.get_item(well).tracker.volume for well in ("A1", "H12", "B1")] == [100, 20, 0]
    assert all(rack.get_item(spot).tip is not None for spot in ("A1", "D7")), "they are back in the rack"


async def test_a_plate_that_stands_turned_gets_it_where_the_channels_are(tree):
    new = tree.tree.get_resource("N1")
    nest = new.parent
    new.unassign()
    new.rotate_to(z=180)
    nest.assign_child_resource(new)
    tree.gripper.channels.pipette(await commands_of(lambda robot: column(robot, wells="A1:H1"), "P1", "N1"), 40).show(40)
    assert [new.get_item(well).tracker.volume for well in ("A12", "H12", "A1")] == [50, 50, 0]


async def test_a_used_place_of_a_rack_gives_a_new_tip(tree):
    """The program counts no tips, so its racks never run empty."""
    for _ in range(2):
        tree.gripper.channels.pipette(await commands_of(column, "P1", "N1"), 40).show(40)
    assert len([thing for thing in tree.robot.deck.get_trash_area().children]) == 16
    assert tree.tree.get_resource("N1").get_item("A2").tracker.volume == 100


async def test_only_the_first_round_of_tips_is_slow_with_auto(tree):
    async def steps(robot):
        for _ in range(3):
            await column(robot)
    film = tree.gripper.channels.pipette(await commands_of(steps, "P1", "N1"), 120)
    assert film.scenes() == [(0, pytest.approx(40)), (pytest.approx(40), pytest.approx(120), QUICK)]
    assert tree.gripper.channels.pipette([], 0).scenes() == [] == Film().scenes()


async def test_in_the_lab_the_channels_move_while_the_robot_works(simulated):
    async def experiment(lab, tree):
        await tree.watch()
        await lab.stacker.next()
        home, seen = ends(tree), []
        await lab.together(*(bring(lab, plate) for plate in ("P1", "N1")))

        async def look():
            while True:
                seen.append(ends(tree)[0])
                await asyncio.sleep(0.01)
        await until_done(lab, look)
        assert len(seen) > 5 and min(z for *_, z in seen) < 250
        assert ends(tree)[0] == pytest.approx(home[0])
        assert tree.tree.get_resource("N1").get_item("A2").tracker.volume == 50
        await lab.robot.put_out("N1")           # and the gripper on the same arm still finds its plates
        assert tree.where("N1") == "robot.out"

    async def bring(lab, plate):
        await lab.move(plate, "robot.in")
        await lab.robot.take_in(plate)

    async def until_done(lab, look):
        await lab.clock.set_speed(8)            # at 20, a very busy computer saw only 30 moments of it, and none low down
        looking = asyncio.create_task(look())
        await lab.robot.pipette(column)
        looking.cancel()
        await lab.clock.set_speed(200)
    await simulated("g", {"P1": "turn.middle"}, experiment)


@pytest.mark.parametrize("room", "gf")
async def test_the_samples_go_into_the_same_wells(simulated, room):
    """The arm turns some plates by 180 degrees on their way. The example must be right: both plates stand on the robot as the program thinks."""
    from src.cell.experiments.sample_and_read import PLATES, to_robot

    async def experiment(lab, tree):            # its first half
        new = await lab.stacker.next()
        await lab.together(to_robot(lab, "P1"), to_robot(lab, new))
        assert [tree.plate_at(f"robot.deck{k}").rotation.z % 360 for k in (1, 2)] == [0, 0]
        await lab.robot.pipette(column)
        assert lab.remarks == []
    await simulated(room, PLATES, experiment)


async def test_a_turned_plate_on_the_robot_is_a_remark(simulated):
    async def experiment(lab, tree):
        plate = tree.tree.get_resource("P1")
        nest = plate.parent
        plate.unassign()
        plate.rotate_to(z=180)
        nest.assign_child_resource(plate)
        await lab.robot.pipette(lambda robot: column(robot))
        [said] = lab.remarks
        assert said.startswith("P1 stands turned by 180 degrees on the pipetting robot: A1 in your file is H12 of the plate.")
    await simulated("g", {"P1": "robot.deck1", "N1": "robot.deck2"}, experiment)
