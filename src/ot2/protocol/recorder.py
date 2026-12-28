"""A robot on paper: it answers PyLabRobot as the server in a real OT-2 does, moves nothing, and writes down every step.

    robot, recorder = await recorded_ot2(deck)
    await main(robot, deck, Choices(num_PCR_strips=6))
    recorder.steps          # ["move", x, y, z, speed, top of the way], ["aspirate", volume, rate], ...

Nothing goes over a network. PyLabRobot talks to a real OT-2 in the same requests, so what is noted here is what a real one would get.
Places are where the end of the back tip goes (at the trash: the middle of the pipette), in mm from the front left corner of slot 1.
"""

import asyncio
import itertools

from pylabrobot.opentrons import OT2
from pylabrobot.resources.opentrons import OTDeck

SPEED = 400                         # mm/s, an OT-2 without another order
ARC_MARGIN = 10                     # mm that a tip travels above the highest thing the robot knows of
NOZZLE_HOME = 237.4                 # mm, the end of the nozzles after homing; after a pick up the pipette goes up there, too
TIP_OVERLAP = 8.25                  # mm that a nozzle goes into a tip
TRASH = (347.84, 351.5, 82.0)       # the middle of the opening of the fixed trash
MOST = 20.0                         # µL in a P20


class Recorder:
    """Takes the place of PyLabRobot's `HTTP`. `on_step`, if given, is awaited with each step before the robot says that it is done."""

    def __init__(self, deck: OTDeck, pipette: str = "p20_multi_gen2", mount: str = "left", on_step=None):
        self.steps, self.requests = [], []
        self._corners = [place - deck.slot_locations[0] for place in deck.slot_locations]
        self._pipette, self._mount, self._on_step = pipette, mount, on_step
        self._numbers = itertools.count(1)
        self._definitions, self._racks, self._answers = {}, {}, {}
        self._at = (0.0, 0.0, NOZZLE_HOME)
        self._tip, self._volume = 0.0, 0.0      # length of the tip below the nozzle, µL in it

    async def setup(self) -> None:
        pass

    async def stop(self) -> None:
        pass

    async def request(self, method: str, path: str, data: dict | None = None) -> dict:
        self.requests.append((method, path, data))
        await asyncio.sleep(0)                  # a real robot takes its time; here at least other tasks get their turn
        if path == "/health":
            return {"name": "recorder", "robot_model": "OT-2 Standard", "api_version": "8.8.2"}
        if path == "/pipettes":
            return {mount: {"name": self._pipette if mount == self._mount else None} for mount in ("left", "right")}
        if path == "/robot/home":
            self._at = (*self._at[:2], NOZZLE_HOME - self._tip)
            await self._note("home")
            return {}
        if path == "/runs":
            return {"data": [] if method == "GET" else {"id": "run", "status": "idle"}}
        if path == "/runs/run":
            return {"data": {"id": "run", "status": "stopped"}}
        if path == "/runs/run/actions":
            return {"data": {}}
        if path == "/runs/run/labware_definitions":
            uri = f"{data['data']['namespace']}/{data['data']['parameters']['loadName']}/{data['data']['version']}"
            self._definitions[uri] = data["data"]
            return {"data": {"definitionUri": uri}}
        if path == "/runs/run/commands":
            number = f"command-{next(self._numbers)}"
            self._answers[number] = await self._do(data["data"]["commandType"], data["data"]["params"])
            return {"data": {"id": number, "status": "queued"}}
        if path.startswith("/runs/run/commands/"):
            return {"data": {"id": path.rsplit("/", 1)[1], **self._answers.pop(path.rsplit("/", 1)[1])}}
        raise NotImplementedError(f"The recorder does not know {method} {path}")

    async def _note(self, *step) -> None:
        self.steps.append(list(step))
        if self._on_step:
            await self._on_step(self.steps[-1])

    async def _do(self, kind: str, params: dict) -> dict:
        """One command. Returns what the robot answers when it is done, or why it refuses."""
        result = {}
        if kind == "loadPipette":
            result = {"pipetteId": "pipette"}
        elif kind == "loadLabware":
            uri = f"{params['namespace']}/{params['loadName']}/{params['version']}"
            self._racks[params["labwareId"]] = (self._corners[int(params["location"]["slotName"]) - 1], self._definitions[uri])
        elif kind == "savePosition":
            result = {"position": dict(zip("xyz", self._at))}
        elif kind == "pickUpTip":
            corner, rack = self._racks[params["labwareId"]]
            well, offset = rack["wells"][params["wellName"]], params["wellLocation"]["offset"]
            assert params["wellLocation"]["origin"] == "bottom"
            place = [getattr(corner, axis) + well[axis] + offset[axis] for axis in "xyz"]
            await self._note("pick_up", *place)
            self._tip, self._volume = rack["parameters"]["tipLength"] - TIP_OVERLAP, 0.0
            self._at = (*place[:2], NOZZLE_HOME - self._tip)
        elif kind == "moveToCoordinates":
            place = tuple(params["coordinates"][axis] for axis in "xyz")
            top = "direct" if params["forceDirect"] else self._top(place, params.get("minimumZHeight"))
            await self._note("move", *place, params.get("speed") or SPEED, top)
            self._at = place
        elif kind == "moveToAddressableAreaForDropTip":
            place = tuple(middle + params["offset"][axis] for middle, axis in zip(TRASH, "xyz"))
            assert params["addressableAreaName"] == "fixedTrash" and not params["alternateDropLocation"]
            await self._note("trash", *place, SPEED, self._top(place, None))
            self._at = place
        elif kind == "dropTipInPlace":
            await self._note("drop")
            self._at = (*self._at[:2], self._at[2] + self._tip)
            self._tip = self._volume = 0.0
        elif kind == "aspirateInPlace":
            if self._volume + params["volume"] > MOST + 1e-6:
                return refused("InvalidAspirateVolumeError", f"Cannot aspirate {params['volume']} µL, {MOST - self._volume} are free")
            self._volume += params["volume"]
            await self._note("aspirate", params["volume"], params["flowRate"])
        elif kind == "dispenseInPlace":
            if params["volume"] > self._volume + 1e-6:
                return refused("InvalidDispenseVolumeError", f"Cannot dispense {params['volume']} µL, {self._volume} are in the tip")
            self._volume -= params["volume"]
            await self._note("dispense", params["volume"], params["flowRate"])
        else:
            raise NotImplementedError(f"The recorder does not know the command {kind}")
        return {"status": "succeeded", "result": result}

    def _top(self, place, at_least: float | None) -> float:
        """How high the way goes, as Opentrons plans it: over the highest rack it knows, never lower than the beginning or the end."""
        highest = max([rack["dimensions"]["zDimension"] for _, rack in self._racks.values()] + [at_least or 0])
        return max(highest + ARC_MARGIN, place[2], self._at[2])


def refused(kind: str, why: str) -> dict:
    return {"status": "failed", "error": {"errorType": kind, "detail": why}}


async def recorded_ot2(deck: OTDeck, on_step=None, **pipette) -> tuple[OT2, Recorder]:
    """A PyLabRobot OT2, set up, with the recorder in place of the robot."""
    recorder = Recorder(deck, on_step=on_step, **pipette)
    robot = OT2("recorder", deck=deck, io=recorder, command_poll_interval=0)
    await robot.setup(skip_home=True)
    return robot, recorder
