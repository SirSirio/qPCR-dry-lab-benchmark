"""One plate: incubator -> centrifuge -> incubator, with PyLabRobot's objects and built-in simulators only.

No mock server, no messages, no lab time. Run from the project root with the Python of .venv-cell:
    python prototypes/plr-simulation/one_plate.py          about a second; prints what happened
    python prototypes/plr-simulation/one_plate.py --view   slow, in PyLabRobot's 3D viewer; Ctrl-C ends it
"""
import asyncio, json, sys
from pathlib import Path

from pylabrobot.hamilton.star import STARlet
from pylabrobot.legacy.centrifuge.chatterbox import CentrifugeChatterboxBackend
from pylabrobot.legacy.centrifuge.highres.microspin import MicroSpin
from pylabrobot.legacy.storage import Incubator, IncubatorChatterboxBackend
from pylabrobot.legacy.storage.cytomat.racks import cytomat_c2_tower_shaker_23mm_16
from pylabrobot.resources import Coordinate, Resource, ResourceHolder
from pylabrobot.resources.corning import cor_96_wellplate_360uL_Fb
from pylabrobot.visualizer3D import Viewer3D
from pylabrobot.visualizer3D.facility import Facility

from arm_on_rail import ArmOnRail

PROJECT = Path(__file__).resolve().parents[2]
LAYOUT = json.loads((PROJECT / "prototypes/container-room/layout_g.json").read_text())
CHECKED_WAYS = json.loads((PROJECT / "src/cell/screen/page/plan/paths_g.json").read_text())["paths"]
STATION = {"incubator": "Cytomat warm, above", "turn.middle": "turning place, middle", "centrifuge.bucket1": "MicroSpin"}
VIEW = "--view" in sys.argv


async def experiment(lab):
    """This part names no simulator: the mock-server lab offers the same `move` and `centrifuge.spin`."""
    await lab.move("P1", "centrifuge.bucket1")
    await lab.centrifuge.spin(g=300, duration=300)
    await lab.move("P1", "incubator")


class CentrifugeControl:
    def __init__(self):
        self.device = MicroSpin("centrifuge", host="", backend=CentrifugeChatterboxBackend())

    async def spin(self, g, duration):
        await self.device.spin(g=g, duration=duration, acceleration=0.5)     # the simulator does not know "deceleration"


class PlrLab:
    """The whole room as one PyLabRobot resource tree."""

    def __init__(self):
        self.room = Facility("room", *(LAYOUT["room"][k] for k in "LWH"))
        towers = [cytomat_c2_tower_shaker_23mm_16(f"tower{n}") for n in (1, 2)]
        self.incubator = Incubator(IncubatorChatterboxBackend(), "incubator", 572, 511, 905, towers, Coordinate.zero())
        for n, tower in enumerate(towers):
            tower.location = Coordinate(100 + 200 * n, 150, 100)             # PyLabRobot gives them no place: estimate
        self.centrifuge = CentrifugeControl()
        ours = {"cytomat_warm": self.incubator, "microspin": self.centrifuge.device, "starlet": STARlet(simulation=True, name="robot")}
        for box in LAYOUT["boxes"]:
            if box["kind"] == "solid":                                       # a machine without an object is a plain box
                thing = ours.get(box["id"]) or Resource(box["id"], box["w"], box["d"], box["h"])
                self.room.assign_child_resource(thing, Coordinate(box["x"], box["y"], box["z"]))
        turn = ResourceHolder("turn.middle", 127.76, 85.48, 0)
        self.room.assign_child_resource(turn, Coordinate.zero())
        self.nests = {"incubator": self.incubator.loading_tray, "turn.middle": turn, "centrifuge.bucket1": self.centrifuge.device.bucket1}
        stations = {s["station"]: s for s in LAYOUT["stations"]}
        for place, nest in self.nests.items():                               # put each nest where the layout has it
            station, along_y = stations[STATION[place]], place == "incubator"
            nest.rotate(z=90 if along_y else 0)
            corner = Coordinate(42.74, -63.88, 0) if along_y else Coordinate(-63.88, -42.74, 0)
            centre = Coordinate(*station["plate_centre"], station["seat_height"])
            nest.location = centre + corner - nest.parent.get_absolute_location()
        self.arm = ArmOnRail(self.room, {(p["station"], p["grip"]): p for p in CHECKED_WAYS}, stations, pause=0.4 if VIEW else 0)

    async def move(self, name, to):
        plate = self.room.get_resource(name)
        spot = {place: (STATION[place], nest) for place, nest in self.nests.items()}
        if to == "centrifuge.bucket1":
            await self.incubator.fetch_plate_to_loading_tray(name)
            await self.arm.carry(plate, spot["incubator"], spot["turn.middle"], "long sides")
            await self.centrifuge.device.go_to_bucket1()
            await self.arm.carry(plate, spot["turn.middle"], spot[to], "short sides")
        else:
            await self.arm.carry(plate, spot["centrifuge.bucket1"], spot["turn.middle"], "short sides")
            await self.arm.carry(plate, spot["turn.middle"], spot["incubator"], "long sides")
            await self.incubator.take_in_plate("smallest")


async def main():
    lab = PlrLab()
    lab.incubator.racks[0][3] = cor_96_wellplate_360uL_Fb(name="P1")
    for start in (lab.incubator.setup, lab.centrifuge.device.setup, lab.arm.start):
        await start()
    if VIEW:
        viewer = Viewer3D(lab.room, open_browser="--no-browser" not in sys.argv)
        await viewer.start()
        await viewer.wait_for_browser()
    await experiment(lab)
    print("end: P1 is in", lab.room.get_resource("P1").parent.name)
    if VIEW:
        await asyncio.sleep(3600)

asyncio.run(main())
