"""The arm's mock with the real clock, the real world and PyLabRobot's unmodified driver, for several test files."""

import json

import pytest
from pylabrobot.brooks.precise_flex import PreciseFlex400, PreciseFlexAxis as Axis, PreciseFlexDriver, PreciseFlexError
from pylabrobot.brooks.precise_flex.kinematics import fk

from src.cell.clock.client import Clock
from src.cell.mocks.pf400 import FOLD
from src.cell.rooms.room import GRIP_ABOVE_SEAT, Room, driver_joints, way_in
from src.cell.world.client import WorldClient

ROOM = Room.load("g")
FOLDED = {Axis.SHOULDER: FOLD[0], Axis.ELBOW: FOLD[1], Axis.WRIST: FOLD[2] - FOLD[0] - FOLD[1] + 360}


class Lab:
    """Clock, world and the arm's mock as processes, and what a test asks them."""

    def __init__(self, clock, world, port, log):
        self.clock, self.world, self.port, self._log = clock, world, port, log
        self.device = self.new_device()

    def new_device(self):
        return PreciseFlex400(driver=PreciseFlexDriver(
            "127.0.0.1", port=self.port, gripper_length=162, gripper_z_offset=-51.25, closed_gripper_position=60,
            has_rail=True))

    async def setup(self, speed=100):
        await self.device.setup(skip_vision_setup=True, with_light_greeting=False)
        await self.device.arm.set_profile_speed(1, speed)

    def log(self, *events) -> list[dict]:
        """The private log. A line is there before the driver hears that the act is over."""
        lines = [json.loads(line) for line in self._log.read_text().splitlines()]
        return [line for line in lines if line["event"] in events]

    async def ask(self, command: str) -> list[float]:
        return [float(word) for word in (await self.device.driver.send_command(command)).split()]

    async def refusal(self, command: str) -> PreciseFlexError:
        with pytest.raises(PreciseFlexError) as refused:
            await self.device.driver.send_command(command)
        return refused.value

    def pose(self, joints):
        """Joints as the driver's own kind of place, with the elbow and the wrist on the same side."""
        rail, z, shoulder, elbow, wrist = joints
        state = {Axis.RAIL: rail, Axis.BASE: z, Axis.SHOULDER: shoulder, Axis.ELBOW: elbow, Axis.WRIST: wrist + 360}
        return fk(state, self.device.driver.configuration.arm.kinematics)

    async def stand_at(self, place: str, grip: str, up: float = 0) -> None:
        """At once to the plate's grip pose, all axes in one move. Unsafe in a real room, and quick."""
        spot = ROOM.spot(place)
        way = spot.grips[grip][0]
        height = spot.seat + GRIP_ABOVE_SEAT + up
        rail, z, shoulder, elbow, wrist = driver_joints(way.rail, height, *way_in(spot, way)[-1])
        await self.device.arm.move_to_joint_state(
            {Axis.RAIL: rail, Axis.BASE: z, Axis.SHOULDER: shoulder, Axis.ELBOW: elbow, Axis.WRIST: wrist + 360})


@pytest.fixture
async def lab(start_module, tmp_path):
    secret = {"token": "secret"}
    _, secret["clock_port"] = start_module("src.cell.clock.server", "--speed", "200")
    _, secret["world_port"] = start_module("src.cell.world.server", secret={"token": "secret", "room": "g"})
    _, port = start_module("src.cell.mocks.pf400", secret=secret)
    clock = await Clock.connect(secret["clock_port"], "test")
    world = await WorldClient.connect(secret["world_port"], "secret")
    await clock.resume()
    lab = Lab(clock, world, port, next(tmp_path.glob("*pf400.log")))
    yield lab
    await lab.device.stop()
    await clock.close()
    await world.close()
