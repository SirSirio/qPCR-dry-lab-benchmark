"""IncubatorControl against the mock server: the way the lab's program uses the incubator."""

import pytest
from pylabrobot.legacy.storage.cytomat.errors import CytomatTransferStationEmptyError, CytomatTransferStationOccupiedError

from cytomat_bench import IN_SLOTS, SLOTS, assert_agree, bench
from src.cell.control.incubator import IncubatorControl


async def arm_takes(lab, plate):
    """What the arm does later: the incubator is not told."""
    await lab.world.transfer("test", "incubator", "tecan.inside")
    assert await lab.world.where(plate) == "tecan.inside"


async def test_plates_go_out_and_back_into_their_own_slots(start_module):
    async with bench(start_module, plates=IN_SLOTS) as lab:
        control = IncubatorControl("incubator", lab.address, lab.clock)
        await control.start(SLOTS)
        for slot, plate in SLOTS.items():
            assert control.slot_of(plate) == slot
            await control.fetch(plate)
            assert await lab.world.at("incubator") == plate and control.slot_of(plate) is None
            await assert_agree(lab, control)
            await control.store(plate)
            assert control.slot_of(plate) == slot
            await assert_agree(lab, control)
        await control.stop()


async def test_two_plates_outside_and_a_new_one(start_module):
    async with bench(start_module, plates={**IN_SLOTS, "NEW": "robot.deck1"}) as lab:
        control = IncubatorControl("incubator", lab.address, lab.clock)
        await control.start(SLOTS)
        await control.fetch("P1")
        with pytest.raises(CytomatTransferStationOccupiedError):
            await control.fetch("P2")
        await assert_agree(lab, control)
        await arm_takes(lab, "P1")
        await control.fetch("P2")
        await assert_agree(lab, control)
        await lab.world.transfer("test", "incubator", "robot.deck2")
        with pytest.raises(CytomatTransferStationEmptyError):
            await control.store("P2")
        await assert_agree(lab, control)
        await lab.world.transfer("test", "robot.deck1", "incubator")
        await control.store("NEW")
        assert control.slot_of("NEW") == 2, "slot 1 is free, but it belongs to P1"
        await assert_agree(lab, control)
        await lab.world.transfer("test", "tecan.inside", "incubator")
        await control.store("P1")
        assert control.slot_of("P1") == 1
        await assert_agree(lab, control)
        await control.stop()


@pytest.mark.parametrize("name, warm, co2", [("incubator", 37, 5), ("cold", 4, 0)])
async def test_climate_and_state(start_module, name, warm, co2):
    async with bench(start_module, name=name, plates={"P1": f"{name}.slot1"}) as lab:
        control = IncubatorControl(name, lab.address, lab.clock)
        assert control.state() == {"state": "not connected", "last_messages": [], "temperature": None, "co2": None}
        await control.start({1: "P1"})
        climate = await control.climate()
        assert (climate["temperature"], climate["co2"]) == (warm, co2) and 0 < climate["humidity"] <= 95
        await control.fetch("P1")
        state = control.state()
        assert (state["state"], state["temperature"], state["co2"]) == ("ready", warm, co2)
        assert "> mv:st 0001" in state["last_messages"] and state["last_messages"][-1] == "< bs 82"
        await control.stop()
