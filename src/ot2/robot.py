"""The robot as PyLabRobot sees it: the program that runs in a real OT-2 and answers over the network. Here it steers `Machine`.

    robot = OT2("simulated", deck=deck, io=RobotServer(machine))
    await robot.setup()

PyLabRobot's own class `OT2` is used as it is. Only its connection is another one: `io` gets each request that would go over the network, and gives
the answer that Opentrons' robot server gives. No network is used, and no real robot can be reached.

A command that the real robot refuses fails here with the same kind of error, as far as Opentrons' public source says what it refuses. A command
that this lab does not know is an error, never silently done.
"""

import asyncio
import itertools
import re

from pylabrobot.io.http import HTTPError
from pylabrobot.resources import Coordinate

from . import speeds
from .machine import Machine, Refused

VERSION = "8.2.0"               # of the software that the simulated robot has
WHERE = {"top": 1.0, "center": 0.5, "bottom": 0.0}
SLOW = 50                       # mm/s: a move that is slower than this is worth a word


class RobotServer:
    """`request` is what `pylabrobot.io.http.HTTP` has. `words`: names the place under a point, for people: names.py."""

    def __init__(self, machine: Machine, words, door_closed: bool = True):
        self.machine, self.words, self.door_closed = machine, words, door_closed
        self.lights = False
        self.runs: dict[str, dict] = {}
        self.commands: dict[str, dict] = {}         # id -> what the robot tells about it
        self.done: list[tuple[str, dict]] = []      # every command with its values, in order
        self._tasks: dict[str, asyncio.Task] = {}
        self._line = asyncio.Lock()                 # the robot does one command after the other
        self._numbers = itertools.count(1)
        self._definitions: dict[str, dict] = {}
        self._labware: dict[str, tuple[dict, Coordinate]] = {}
        self.failure: BaseException | None = None   # why the first command failed
        self._zero = machine.world.deck.slot_locations[0]           # the robot counts from the corner of slot 1, not of the deck

    # ---- the connection

    async def setup(self) -> None:
        pass

    async def stop(self) -> None:
        for task in self._tasks.values():
            task.cancel()

    async def request(self, method: str, path: str, data: dict | None = None) -> dict:
        for (verb, pattern), answer in ROUTES.items():
            if verb == method.upper() and (found := re.fullmatch(pattern, path)):
                return await answer(self, *found.groups(), **({"data": data} if verb == "POST" else {}))
        raise HTTPError(method, path, 404, "the simulated robot does not know this address")

    async def health(self) -> dict:
        return {"name": "simulated", "robot_model": "OT-2 Standard", "api_version": VERSION, "fw_version": "simulated", "robot_serial": "none"}

    async def pipettes(self) -> dict:
        return {mount: {"name": pipette.name, "model": f"{pipette.name}_v2.1", "id": f"simulated-{mount}"} if pipette else {"name": None}
                for mount in ("left", "right") for pipette in [self.machine.pipettes.get(mount)]}

    async def modules(self) -> dict:
        return {"data": []}

    async def list_runs(self) -> dict:
        return {"data": list(self.runs.values())}

    async def new_run(self, data) -> dict:
        for run in self.runs.values():
            run["current"] = False
        run = {"id": f"run-{next(self._numbers)}", "status": "idle", "current": True, "createdAt": "2026-01-01T00:00:00Z"}
        self.runs[run["id"]] = run
        return {"data": run}

    async def one_run(self, run: str) -> dict:
        if run not in self.runs:
            raise HTTPError("GET", f"/runs/{run}", 404, "no such run")
        return {"data": self.runs[run]}

    async def act(self, run: str, data) -> dict:
        if data["data"]["actionType"] == "stop":
            self.runs[run]["status"] = "stopped"
        return {"data": {}}

    async def home(self, data) -> dict:
        async with self._line:
            await self.machine.home()
        return {"message": "homed"}

    async def get_lights(self) -> dict:
        return {"on": self.lights}

    async def set_lights(self, data) -> dict:
        self.lights = data["on"]
        self.machine.model.set_lights(self.lights)
        return {"on": self.lights}

    async def door(self) -> dict:
        return {"data": {"status": "closed" if self.door_closed else "open", "doorRequiredClosedForProtocol": False}}

    async def define(self, run: str, data) -> dict:
        definition = data["data"]
        uri = f"{definition['namespace']}/{definition['parameters']['loadName']}/{definition['version']}"
        self._definitions[uri] = definition
        return {"data": {"definitionUri": uri}}

    async def command(self, run: str, data) -> dict:
        wanted = data["data"]
        if self.runs.get(run, {}).get("status") == "stopped":
            raise HTTPError("POST", run, 409, "this run has ended")
        what = COMMANDS.get(wanted["commandType"])
        if what is None:
            raise HTTPError("POST", run, 422, f"the simulated robot does not know the command {wanted['commandType']!r}")
        name = f"command-{next(self._numbers)}"
        self.commands[name] = {"id": name, "status": "queued", "commandType": wanted["commandType"]}
        self.done.append((wanted["commandType"], wanted["params"]))
        self._tasks[name] = asyncio.create_task(self._do(name, what, wanted["params"]))
        return {"data": self.commands[name]}

    async def _do(self, name: str, what, params: dict) -> None:
        told = self.commands[name]
        async with self._line:
            told["status"] = "running"
            try:
                told["result"] = await what(self, **params) or {}
                told["status"] = "succeeded"
            except Exception as error:
                self.failure = self.failure or error
                kind = error.kind if isinstance(error, Refused) else type(error).__name__
                told.update(status="failed", error={"errorType": kind, "detail": str(error)})

    async def one_command(self, run: str, name: str) -> dict:
        """The answer comes when the command is over: so nobody has to ask again and again."""
        if task := self._tasks.get(name):
            await asyncio.wait({task})
            self._tasks.pop(name, None)
        return {"data": self.commands[name]}

    # ---- places

    def _on_deck(self, x: float, y: float, z: float) -> tuple[float, float, float]:
        return x + self._zero.x, y + self._zero.y, z + self._zero.z

    def _well(self, labwareId: str, wellName: str, wellLocation: dict | None) -> tuple[tuple[float, float, float], dict]:
        """Where a well is: as the program has told it, not as it stands on the deck."""
        if labwareId not in self._labware:
            raise Refused("LabwareNotLoadedError", f"there is no labware {labwareId}")
        definition, corner = self._labware[labwareId]
        well = definition["wells"].get(wellName)
        if well is None:
            raise Refused("WellDoesNotExistError", f"{definition['metadata']['displayName']} has no {wellName}")
        wanted = wellLocation or {}
        away = {"x": 0, "y": 0, "z": 0, **wanted.get("offset", {})}
        height = well["z"] + well["depth"] * WHERE[wanted.get("origin", "top")]
        return (corner.x + well["x"] + away["x"], corner.y + well["y"] + away["y"], corner.z + height + away["z"]), definition

    def _mount(self, pipetteId: str) -> str:
        if pipetteId not in self.machine.pipettes:
            raise Refused("PipetteNotLoadedError", f"there is no pipette {pipetteId}")
        return pipetteId

    # ---- commands of a run. The names of the values are Opentrons'

    async def load_pipette(self, pipetteName, mount, **_):
        pipette = self.machine.pipettes.get(mount)
        if pipette is None or pipette.name != pipetteName:
            raise Refused("PipetteNotAttachedError", f"there is no {pipetteName} on the {mount} mount")
        return {"pipetteId": mount}

    async def load_labware(self, location, loadName, namespace, version, labwareId=None, displayName=None):
        definition = self._definitions.get(f"{namespace}/{loadName}/{version}")
        if definition is None:
            raise Refused("LabwareDefinitionDoesNotExistError", f"nobody has told the robot what {namespace}/{loadName} is")
        slot = self.machine.world.deck.slot_locations[int(location["slotName"]) - 1]
        labware = labwareId or f"labware-{next(self._numbers)}"
        self._labware[labware] = definition, slot
        self.machine.known_heights = (*self.machine.known_heights, slot.z + definition["dimensions"]["zDimension"])
        return {"labwareId": labware}

    async def set_nozzles(self, pipetteId, configurationParams):
        pipette = self.machine.pipettes[self._mount(pipetteId)]
        if pipette.tip_length:
            raise Refused("CommandPreconditionViolated", "the nozzles cannot be chosen while a tip is on the pipette")
        style = configurationParams["style"]
        pipette.front = style != "ALL" and configurationParams.get("primaryNozzle") == "H1"

    async def move_to(self, pipetteId, coordinates, forceDirect=False, minimumZHeight=None, speed=None):
        mount = self._mount(pipetteId)
        goal = self._on_deck(coordinates["x"], coordinates["y"], coordinates["z"])
        self.machine.say(self.words.move(self.machine, mount, goal, speed if speed and speed < SLOW else None))
        await self.machine.go(mount, goal, speed, minimumZHeight, forceDirect)
        return {"position": self._position(mount)}

    async def move_to_well(self, pipetteId, labwareId, wellName, wellLocation=None, forceDirect=False, minimumZHeight=None, speed=None):
        mount = self._mount(pipetteId)
        goal, _ = self._well(labwareId, wellName, wellLocation)
        self.machine.say(self.words.move(self.machine, mount, goal, speed if speed and speed < SLOW else None))
        await self.machine.go(mount, goal, speed, minimumZHeight, forceDirect)
        return {"position": self._position(mount)}

    async def pick_up(self, pipetteId, labwareId, wellName, wellLocation=None):
        mount = self._mount(pipetteId)
        goal, definition = self._well(labwareId, wellName, wellLocation)
        if not definition["parameters"]["isTiprack"]:
            raise Refused("LabwareIsNotTipRackError", f"{definition['metadata']['displayName']} is no rack of tips")
        if self.machine.pipettes[mount].tip_length:
            raise Refused("TipAttachedError", "there is a tip on the pipette already")
        self.machine.say(self.words.take(self.machine, mount, goal))
        pipette = self.machine.pipettes[mount]
        spots = self.machine.tips_under(pipette, goal[0], goal[1] + 9.0 * pipette.nozzle, goal[2])
        await self.machine.go(mount, goal, taking=list(spots.values()))
        await self.machine.press(mount, definition["parameters"]["tipLength"])
        return {"position": self._position(mount)}

    async def drop(self, pipetteId, labwareId, wellName, wellLocation=None, homeAfter=None, alternateDropLocation=False):
        mount = self._mount(pipetteId)
        goal, _ = self._well(labwareId, wellName, wellLocation)
        self.machine.say("Put the tips back into the rack")
        await self.machine.go(mount, goal)
        await self.machine.eject(mount)

    async def go_to_trash(self, pipetteId, addressableAreaName="fixedTrash", offset=None, alternateDropLocation=False,
                          ignoreTipConfiguration=True, **_):
        """The middle of the eight nozzles goes over the middle of the trash."""
        if addressableAreaName != "fixedTrash":
            raise Refused("AddressableAreaDoesNotExistError", f"an OT-2 has no {addressableAreaName}")
        mount = self._mount(pipetteId)
        away = {"x": 0, "y": 0, "z": 0, **(offset or {})}
        pipette = self.machine.pipettes[mount]
        back = (pipette.channels - 1) / 2 * 9.0
        x, y, z = self._on_deck(speeds.TRASH_X + away["x"], speeds.TRASH_Y + away["y"] + back - 9.0 * pipette.nozzle, speeds.TRASH_TOP + away["z"])
        self.machine.say("Go to the trash")
        await self.machine.go(mount, (x, y, z))
        return {"position": self._position(mount)}

    async def drop_here(self, pipetteId, homeAfter=None):
        mount = self._mount(pipetteId)
        count = len(self.machine.pipettes[mount].tips)
        self.machine.say(f"Push off {count} tip{'s' * (count != 1)}")
        await self.machine.eject(mount)

    async def aspirate_here(self, pipetteId, volume, flowRate, **_):
        mount = self._mount(pipetteId)
        self.machine.say(self.words.draw(self.machine, mount, volume))
        await self.machine.draw(mount, volume, flowRate)
        return {"volume": volume}

    async def dispense_here(self, pipetteId, volume, flowRate, pushOut=None, **_):
        mount = self._mount(pipetteId)
        self.machine.say(self.words.give(self.machine, mount, volume, flowRate))
        await self.machine.push(mount, volume, flowRate, pushOut or 0)
        return {"volume": volume}

    async def aspirate(self, pipetteId, labwareId, wellName, volume, flowRate, wellLocation=None, **_):
        await self.move_to_well(pipetteId, labwareId, wellName, wellLocation)
        return await self.aspirate_here(pipetteId, volume, flowRate)

    async def dispense(self, pipetteId, labwareId, wellName, volume, flowRate, wellLocation=None, pushOut=None, **_):
        await self.move_to_well(pipetteId, labwareId, wellName, wellLocation)
        return await self.dispense_here(pipetteId, volume, flowRate, pushOut)

    async def blow_out_here(self, pipetteId, flowRate):
        self.machine.say("Blow out")
        await self.machine.blow_out(self._mount(pipetteId), flowRate)

    async def prepare(self, pipetteId):
        await self.machine.make_ready(self._mount(pipetteId))

    async def save_position(self, pipetteId, **_):
        return {"positionId": f"position-{next(self._numbers)}", "position": self._position(self._mount(pipetteId))}

    def _position(self, mount: str) -> dict:
        if not self.machine.homed:
            raise Refused("MustHomeError", "the robot does not know where it is: it must home first")
        x, y, z = self.machine.end(mount)
        return {"x": x - self._zero.x, "y": y - self._zero.y, "z": z - self._zero.z}

    async def home_axes(self, axes=None, **_):
        await self.machine.home()

    async def wait(self, seconds, message=None):
        self.machine.say(f"Wait {seconds:g} s")
        await self.machine.clock.work(seconds, quick=True)

    async def comment(self, message):
        pass

    async def lights_on(self, on):
        await self.set_lights({"on": on})


ROUTES = {
    ("GET", "/health"): RobotServer.health, ("GET", "/pipettes"): RobotServer.pipettes, ("GET", "/modules"): RobotServer.modules,
    ("GET", "/runs"): RobotServer.list_runs, ("POST", "/runs"): RobotServer.new_run, ("GET", r"/runs/([^/]+)"): RobotServer.one_run,
    ("POST", r"/runs/([^/]+)/actions"): RobotServer.act, ("POST", r"/runs/([^/]+)/commands"): RobotServer.command,
    ("GET", r"/runs/([^/]+)/commands/([^/]+)"): RobotServer.one_command, ("POST", r"/runs/([^/]+)/labware_definitions"): RobotServer.define,
    ("POST", "/robot/home"): RobotServer.home, ("GET", "/robot/lights"): RobotServer.get_lights, ("POST", "/robot/lights"): RobotServer.set_lights,
    ("GET", "/robot/door/status"): RobotServer.door}

COMMANDS = {
    "loadPipette": RobotServer.load_pipette, "loadLabware": RobotServer.load_labware, "configureNozzleLayout": RobotServer.set_nozzles,
    "moveToCoordinates": RobotServer.move_to, "moveToWell": RobotServer.move_to_well, "pickUpTip": RobotServer.pick_up, "dropTip": RobotServer.drop,
    "moveToAddressableAreaForDropTip": RobotServer.go_to_trash, "dropTipInPlace": RobotServer.drop_here, "aspirateInPlace": RobotServer.aspirate_here,
    "dispenseInPlace": RobotServer.dispense_here, "aspirate": RobotServer.aspirate, "dispense": RobotServer.dispense,
    "blowOutInPlace": RobotServer.blow_out_here, "prepareToAspirate": RobotServer.prepare, "savePosition": RobotServer.save_position,
    "home": RobotServer.home_axes, "waitForDuration": RobotServer.wait, "comment": RobotServer.comment, "setRailLights": RobotServer.lights_on}
