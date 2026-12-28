"""The simulated OT-2: what the commands of PyLabRobot's own driver do to tips, liquids and time, and what the robot refuses."""

import asyncio

import pytest
from pylabrobot.opentrons.errors import OpentronsCommandError
from pylabrobot.resources import Coordinate

from src.ot2 import speeds
from src.ot2.clock import NoClock
from src.ot2.lab import Lab
from src.ot2.liquids import AIR, Layers, Vessel
from src.ot2.protocols import Gel
from src.ot2.speeds import Straight


@pytest.fixture
def lab():
    protocol = Gel()
    return Lab(protocol, protocol.Choices(), NoClock(), check=False)


def use(lab, work):
    """Run `work(pipette, run)` on the robot, homed."""
    async def go():
        await lab.robot.setup()
        try:
            return await work(lab.robot.left_pipette, lab.robot._run)
        finally:
            await lab.server.stop()
    return asyncio.run(go())


def refused(lab, work) -> str:
    with pytest.raises(OpentronsCommandError) as error:
        use(lab, work)
    return str(error.value)


def test_a_long_move_a_short_move_and_the_slowest_axis():
    far = Straight((0, 0, 0), (400, 0, 0))
    assert far.top == 400 and far.seconds == pytest.approx(400 / 400 + 400 / 3000)
    assert Straight((0, 0, 0), (0, 0, 100)).top == speeds.Z_MOST == 125, "a mount goes up slower than the gantry goes sideways"
    short = Straight((0, 0, 0), (0, 0, 1))
    assert short.top < 125 and short.at(short.seconds / 2)[2] == pytest.approx(0.5)
    slow = Straight((0, 0, 0), (0, 0, 10), 5)
    assert slow.seconds == pytest.approx(2, abs=0.01) and slow.at(1)[2] == pytest.approx(5, abs=0.02)
    places = [far.at(t / 100)[0] for t in range(200)]
    assert places == sorted(places) and places[-1] == 400


def test_every_number_has_a_source():
    for name, known in speeds.KNOWN.items():
        assert known.source.split(":")[0].split(",")[0] in ("opentrons", "estimate", "physics"), name


def test_a_tip_gives_back_the_last_first():
    tip = Layers()
    tip.draw({AIR: 1})
    tip.draw({"sample": 4, "buffer": 1})
    assert tip.volume == 6 and tip.liquid == 5
    assert tip.push(5) == [{"sample": 4, "buffer": 1}] and tip.push(3) == [{AIR: 1}] and tip.volume == 0


def test_a_tube_mixes_and_an_empty_one_gives_air():
    tube = Vessel(sample=8)
    tube.add({"buffer": 2, AIR: 1})
    assert tube.take(5) == pytest.approx({"sample": 4, "buffer": 1})
    assert tube.take(6) == pytest.approx({"sample": 4, "buffer": 1, AIR: 1}) and tube.volume == 0


def test_eight_tips_leave_the_rack_and_hang_on_the_nozzles(lab):
    async def work(pipette, run):
        await pipette.pick_up_tips(lab.deck.slots[9]["A1:H1"])
    use(lab, work)
    rack = lab.world.deck.slots[9]
    assert all(spot.tip is None for spot in rack["A1:H1"]) and sum(spot.tip is not None for spot in rack.get_all_items()) == 88
    for k in range(8):
        tip = lab.world.model.shaft("left", k).tip
        nozzle = lab.world.model.nozzle("left")
        end = tip.get_absolute_location("c", "c", "b") - lab.world.deck.get_absolute_location()
        assert (end.x, end.y) == pytest.approx((nozzle.x, nozzle.y - 9 * k), abs=0.01)
        assert end.z == pytest.approx(nozzle.z - (39.2 - 8.25), abs=0.01)
    assert lab.machine.pipettes["left"].z == lab.machine.top["left"], "after it has taken tips, the pipette goes up to its switch"


def test_one_tip_and_the_nozzles_that_find_none(lab):
    async def work(pipette, run):
        await pipette.pick_up_tips(lab.deck.slots[10]["H12:H12"])
    use(lab, work)
    assert [k for k in range(8) if lab.world.model.shaft("left", k).tip] == [0] == list(lab.machine.pipettes["left"].tips)


def test_the_robot_takes_what_really_stands_there(lab):
    """The program forgets that a tip is gone; the nozzle finds nothing, and nobody tells it."""
    lab.world.deck.slots[9]["A1"][0].tip.unassign()

    async def work(pipette, run):
        await pipette.pick_up_tips(lab.deck.slots[9]["A1:H1"])
        return len(pipette.tips)
    assert use(lab, work) == 8 and sorted(lab.machine.pipettes["left"].tips) == [1, 2, 3, 4, 5, 6, 7]


def test_liquid_goes_from_the_tube_that_is_under_the_tip(lab):
    strip = lab.deck.get_resource("PCR_strip_1")
    zero = lab.deck.slot_locations[0]
    tubes = sorted(strip.get_all_items(), key=lambda tube: -tube.get_location_wrt(lab.deck).y)
    before = lab.world.vessels[tubes[0].name].volume

    async def work(pipette, run):
        await pipette.pick_up_tips(lab.deck.slots[9]["A1:H1"])
        end = tubes[0].get_location_wrt(lab.deck, "c", "c", "cavity_bottom") - zero + Coordinate(z=1)
        begin = lab.clock.time
        await run.move_to(pipette.pipette_id, end)
        went = lab.clock.time
        await run.aspirate_in_place(pipette.pipette_id, 3, 7.6)
        return went - begin, lab.clock.time - went
    way, plunger = use(lab, work)
    assert [lab.world.vessels[tube.name].volume for tube in tubes] == pytest.approx([before - 3] * 8)
    assert all(lab.world.of(tip).layers == [pytest.approx({"sample": 3})] for tip in lab.machine.pipettes["left"].tips.values())
    assert plunger == pytest.approx(3 / 7.6) and 1.5 < way < 4


def test_the_way_goes_up_across_and_down(lab):
    async def work(pipette, run):
        await pipette.pick_up_tips(lab.deck.slots[9]["A1:H1"])
        await run.move_to(pipette.pipette_id, Coordinate(100, 100, 50), force_direct=False)
        return lab.machine.way("left", (400, 200, 20)), lab.machine.way("left", (400, 200, 20), lowest=120), lab.machine.way("left", (400, 200, 20), direct=True)
    arc, high, direct = use(lab, work)
    assert [corner[2] for corner in arc] == [92, 92, 20], "10 mm over the trash, the highest thing that the robot knows"
    assert arc[0][:2] != arc[1][:2] == (400, 200)
    assert high[0][2] == 130 and direct == [(400, 200, 20)]


def test_tips_fall_into_the_trash(lab):
    async def work(pipette, run):
        await pipette.pick_up_tips(lab.deck.slots[9]["A1:D1"])          # the rest of the column is still there, so PyLabRobot refuses
    with pytest.raises(ValueError, match="undeclared tips"):
        use(lab, work)
    lab2 = Lab(lab.protocol, lab.choices, NoClock(), check=False)

    async def more(pipette, run):
        await pipette.pick_up_tips(lab2.deck.slots[9]["E1:H1"])
        assert len(lab2.machine.pipettes["left"].tips) == 4
        await pipette.discard_tips()
    use(lab2, more)
    fallen = [child for child in lab2.world.trash.children]
    assert len(fallen) == 4 and not lab2.machine.pipettes["left"].tips
    trash = lab2.world.trash
    for tip in fallen:
        for end in "bt":
            at = tip.get_absolute_location("c", "c", end) - trash.get_absolute_location()
            assert 5 < at.x < trash.get_size_x() - 5 and 5 < at.y < trash.get_size_y() - 5 and 0 < at.z < 25, "it lies in the box, with both ends"


def test_a_whole_column_goes_back_into_its_rack(lab):
    async def work(pipette, run):
        await pipette.pick_up_tips(lab.deck.slots[9]["A1:H1"])
        await pipette.return_tips()
    use(lab, work)
    assert all(spot.tip for spot in lab.world.deck.slots[9]["A1:H1"])


def test_what_the_robot_refuses(lab):
    async def too_much(pipette, run):
        await pipette.pick_up_tips(lab.deck.slots[9]["A1:H1"])
        await run.aspirate_in_place(pipette.pipette_id, 15, 7.6)
        await run.aspirate_in_place(pipette.pipette_id, 6, 7.6)
    assert "InvalidAspirateVolumeError" in refused(lab, too_much)

    def fresh():
        return Lab(lab.protocol, lab.choices, NoClock(), check=False)
    lab = fresh()

    async def nothing_there(pipette, run):
        await pipette.pick_up_tips(lab.deck.slots[9]["A1:H1"])
        await run.dispense_in_place(pipette.pipette_id, 2, 7.6)
    assert "InvalidDispenseVolumeError" in refused(lab, nothing_there)
    lab = fresh()

    async def no_tip(pipette, run):
        await run.aspirate_in_place(pipette.pipette_id, 2, 7.6)
    assert "TipNotAttachedError" in refused(lab, no_tip)
    lab = fresh()

    async def too_far(pipette, run):
        await run.move_to(pipette.pipette_id, Coordinate(600, 100, 100))
    assert "MoveOutOfBoundsError" in refused(lab, too_far)
    lab = fresh()

    async def unknown(pipette, run):
        await run.execute("dance", {})
    with pytest.raises(Exception, match="does not know the command"):
        use(lab, unknown)


def test_it_must_home_first(lab):
    async def go():
        await lab.robot.setup(skip_home=True)
        await lab.robot.left_pipette.move_to(Coordinate(100, 100, 100))
    with pytest.raises(OpentronsCommandError, match="MustHomeError"):
        asyncio.run(go())


def test_no_network_is_used(lab, monkeypatch):
    import socket
    asyncio.run(asyncio.sleep(0))

    def never(*_, **__):
        raise AssertionError("somebody opened a connection")

    async def go():
        monkeypatch.setattr(socket.socket, "connect", never)
        await lab.robot.setup()
        await lab.robot.left_pipette.pick_up_tips(lab.deck.slots[9]["A1:H1"])
    asyncio.run(go())


def test_what_is_in_the_tips_in_words(lab):
    from src.ot2.report import in_the_tips
    assert in_the_tips(lab) == "No tips on the pipette"

    async def work(pipette, run):
        await pipette.pick_up_tips(lab.deck.slots[9]["A1:H1"])
    use(lab, work)
    assert in_the_tips(lab) == "8 tips, empty"
    for tip in lab.machine.pipettes["left"].tips.values():
        lab.world.of(tip).draw({AIR: 1})
        lab.world.of(tip).draw({"sample": 4.5, "buffer": 0.5})
    assert in_the_tips(lab) == "8 tips, in each: 5 \u00b5L PCR sample + Loading buffer, and 1 \u00b5L of air"
