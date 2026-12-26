"""The environment: the pinned PyLabRobot, its three drivers, and the one seam we put into it."""

import importlib.metadata
import json
import re
import socket

import pylabrobot.io.serial as plr_serial
import pytest
import serial
from pylabrobot.brooks.precise_flex import PreciseFlex400, PreciseFlexDriver
from pylabrobot.legacy.centrifuge import MicroSpin
from pylabrobot.legacy.storage.cytomat import CytomatBackend

from src.cell.control import plr
from tests_cell.conftest import ROOT


def installed_commit(package: str) -> str:
    """The git commit pip installed the package from; pip writes it into direct_url.json."""
    text = importlib.metadata.distribution(package).read_text("direct_url.json")
    return json.loads(text)["vcs_info"]["commit_id"]


def test_drivers_can_be_created():
    plr.install_serial_seam()
    CytomatBackend("C2C_450_LIN", "socket://127.0.0.1:1")
    MicroSpin("spin", host="127.0.0.1", port=1)
    PreciseFlex400(driver=PreciseFlexDriver(host="127.0.0.1", port=1, gripper_length=162, gripper_z_offset=-51.25,
                                            closed_gripper_position=60, has_rail=True))


async def test_the_unmodified_driver_reaches_a_socket_address():
    plr.install_serial_seam()
    with socket.create_server(("127.0.0.1", 0)) as listener:
        listener.settimeout(10)
        cytomat = CytomatBackend("C2C_450_LIN", f"socket://127.0.0.1:{listener.getsockname()[1]}")
        await cytomat.io.setup()
        machine, _ = listener.accept()
        with machine:
            machine.settimeout(10)
            await cytomat.io.write(b"ch:bs\r")
            assert machine.recv(100) == b"ch:bs\r"
            await cytomat.io.stop()


def test_com_port_still_works_as_before():      # the short form of the seam recurses for ever here
    plr.install_serial_seam()
    plr.install_serial_seam()                   # twice does no harm
    with pytest.raises(serial.SerialException):
        plr_serial.serial.Serial("COM99")


def test_the_seam_changes_only_pylabrobots_serial_file():
    before = serial.Serial
    plr.install_serial_seam()
    assert serial.Serial is before


def test_commit_is_the_pinned_one():
    assert installed_commit("PyLabRobot") == plr.PLR_COMMIT


def test_requirements_name_what_is_installed():
    text = (ROOT / "requirements-cell.txt").read_text(encoding="utf-8")
    assert f"PyLabRobot[serial] @ git+https://github.com/PyLabRobot/pylabrobot@{plr.PLR_COMMIT}" in text.splitlines()
    pinned = dict(re.findall(r"^([\w-]+)==(\S+)$", text, re.MULTILINE))
    assert set(pinned) == {"numpy", "websockets", "pytest", "pytest-asyncio"}
    assert pinned == {name: importlib.metadata.version(name) for name in pinned}


def test_machines_json_says_how_each_machine_is_reached():
    machines = json.loads((ROOT / "src" / "cell" / "machines.json").read_text(encoding="utf-8"))
    assert machines.pop("note")
    assert set(machines) == {"microspin", "incubator", "cold", "arm", "standins"}
    for machine in machines.values():
        assert re.fullmatch(r"(socket://)?127\.0\.0\.1:\{port\}", machine["address"])
    for name in ("incubator", "cold"):
        address = machines[name]["address"].replace("{port}", "1")
        CytomatBackend(machines[name]["model"], address)        # raises if the driver does not know the model
