"""The incubator's mock server, asked by the unmodified PyLabRobot driver and by a bare TCP line."""

import pytest
from pylabrobot.legacy.storage.cytomat.errors import (
    CytomatHandlerOccupiedError, CytomatNoMtpLoadedOnHandlerShovelError, CytomatNoMtpUnloadedFromHandlerShovelError,
    CytomatTransferStationEmptyError, CytomatTransferStationOccupiedError)
from pylabrobot.resources import cor_96_wellplate_360uL_Fb

from cytomat_bench import Line, bench, driver


async def test_store_and_fetch_move_the_plate_in_the_list_and_in_the_world(start_module):
    async with bench(start_module, plates={"P1": "incubator"}) as lab, driver(lab.address) as incubator:
        plate, tower = cor_96_wellplate_360uL_Fb("P1"), incubator.racks[0]
        incubator.loading_tray.assign_child_resource(plate)
        await incubator.take_in_plate(tower.sites[0])
        assert await lab.world.where("P1") == "incubator.slot1" and plate.parent is tower.sites[0]
        assert await incubator.fetch_plate_to_loading_tray("P1") is plate
        assert await lab.world.where("P1") == "incubator" and plate.parent is incubator.loading_tray


async def test_slot_numbers_are_right_in_both_towers(start_module):
    sites = {1: (0, 0), 16: (0, 15), 17: (1, 0), 32: (1, 15)}
    plates = {f"P{slot}": f"incubator.slot{slot}" for slot in sites}
    async with bench(start_module, plates=plates) as lab, driver(lab.address) as incubator:
        for slot, (tower, level) in sites.items():
            site = incubator.racks[tower].sites[level]
            await incubator.backend.action_storage_to_transfer(site)
            assert await lab.world.at("incubator") == f"P{slot}"
            await incubator.backend.action_transfer_to_storage(site)
            assert await lab.world.where(f"P{slot}") == f"incubator.slot{slot}"


async def test_what_the_machine_refuses(start_module):
    plates = {"P1": "incubator.slot1", "P2": "incubator", "P3": "incubator.slot3"}
    async with bench(start_module, plates=plates) as lab, driver(lab.address) as incubator:
        machine, sites = incubator.backend, incubator.racks[0].sites
        with pytest.raises(CytomatTransferStationOccupiedError):
            await machine.action_storage_to_transfer(sites[0])
        await machine.action_transfer_to_storage(sites[1])
        with pytest.raises(CytomatTransferStationEmptyError):
            await machine.action_transfer_to_storage(sites[1])
        with pytest.raises(CytomatNoMtpLoadedOnHandlerShovelError):         # nothing in slot 5
            await machine.action_storage_to_transfer(sites[4])
        assert (await machine.get_overview_register()).error_register_set
        await machine.reset_error_register()
        assert not (await machine.get_overview_register()).error_register_set
        await machine.action_storage_to_wait(sites[0])
        with pytest.raises(CytomatNoMtpUnloadedFromHandlerShovelError):     # slot 3 is full
            await machine.action_wait_to_storage(sites[2])
        await machine.reset_error_register()
        with pytest.raises(CytomatHandlerOccupiedError):
            await machine.action_storage_to_transfer(sites[2])
        assert await lab.world.where("P1") == "incubator.shovel"
        await machine.action_wait_to_storage(sites[0])
        assert await lab.world.where("P1") == "incubator.slot1"


async def test_the_words_of_the_line(start_module):
    async with bench(start_module, plates={"P1": "incubator.slot1"}) as lab:
        line = await Line.open(lab.port)
        assert await line.ask("ll:va") == "er 64"
        assert await line.do("ll:in") == "bs 02"
        assert await line.ask("ch:bs") == "bs 00"           # ready can be read only once
        assert await line.ask("ch:xx") == await line.ask("zz:bs") == "er 02"
        assert await line.ask("hello") == "er 03"
        assert await line.ask("mv:st 0033") == await line.ask("mv:st 0000") == "er 05"
        assert await line.ask("mv:st 001") == await line.ask("se:pb 20 fast") == await line.ask("ll:it warm") == "er 04"
        assert (await line.ask("mv:wh")).startswith("SIM-UNVERIFIED")
        assert await line.ask("?:2000:00::c2") == "!:2000:21:00000000;0000;0000;0000;0000;0000:e4"
        assert await line.do("mv:st 0001") == "bs 82"
        assert await line.ask("ch:be") == "be 00" and await line.ask("ch:bw") == "bw 00"
        line.writer.close()


async def test_nothing_moves_before_the_first_initialisation(start_module):
    async with bench(start_module, plates={"P1": "incubator.slot1"}) as lab, driver(lab.address, setup=False) as incubator:
        machine = incubator.backend
        assert not (await machine.get_sensor_register()).TURNTABLE_INITIALIZED
        with pytest.raises(Exception, match="UNABLE_TO_PERFORM_COMMAND"):
            await machine.action_storage_to_transfer(incubator.racks[0].sites[0])
        await machine.initialize()
        sensors = await machine.get_sensor_register()
        assert sensors.TURNTABLE_INITIALIZED and sensors.GATE_CLOSED and not sensors.SHOVEL_OCCUPIED


async def test_shaking_is_set_in_rpm_and_read_back(start_module):
    async with bench(start_module) as lab, driver(lab.address) as incubator:
        machine = incubator.backend
        assert await machine.get_installed_shakers() == 2 and await machine.get_shaking() == []
        await machine.start_shaking(300)
        assert await machine.get_shaking() == [1, 2]
        assert [await machine.get_shaking_frequency(k) for k in (1, 2)] == [300, 300]
        await machine.stop_shaking()
        assert await machine.get_shaking() == []
