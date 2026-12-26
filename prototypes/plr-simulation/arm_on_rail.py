"""What PyLabRobot's simulated PF400 does not do, and we had to add: a rail in the picture, and carrying a plate.

PyLabRobot refuses pick and place on a rail, and its simulator refuses them without one too. The joint moves here are PyLabRobot's.
"""
import asyncio, json, math, tempfile
from pathlib import Path

from pylabrobot.brooks.precise_flex import PreciseFlex400, PreciseFlexAxis as Axis, PreciseFlexCartesianPose
from pylabrobot.brooks.precise_flex.device import RECORDING_PF400
from pylabrobot.brooks.precise_flex.kinematics import ik
from pylabrobot.resources import Coordinate, Rotation

RAIL_START, RAIL_Y, CARRIAGE_TOP = 452, 1100, 126      # mm: the shoulder at rail 0, and the carriage's top
FINGERS = CARRIAGE_TOP + 77.57 - 51.25                 # height of the fingers when the arm's Z is 0
GRIP = 8                                               # mm above the seat: estimate


class ArmOnRail:
    def __init__(self, room, paths, stations, pause=0.0):
        """`paths` are the checked ways of the room, by station and grip. `pause` slows the picture down."""
        # The arm recorded in PyLabRobot has no rail and 400 mm of Z. Declare ours: 2000 mm of rail, 1160 mm of Z.
        arm = json.loads(Path(RECORDING_PF400).read_text())
        arm["rail"] = {"soft_limit_range": [0, 2000]}
        arm["arm"]["soft_limits"]["BASE"] = arm["arm"]["hard_limits"]["BASE"] = [1.5, 1161.5]
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "arm.json"
            file.write_text(json.dumps(arm))
            self.device = PreciseFlex400(simulation=True, declared_configuration_json=str(file), name="arm")
        self.paths, self.stations, self.pause = paths, stations, pause
        room.assign_child_resource(self.device, Coordinate.zero())

    async def start(self):
        await self.device.setup()
        await self.device.gripper.open()

    async def joints(self, **target):
        await self.device.arm.move_to_joint_state({Axis[name]: value for name, value in target.items()})
        rail = (await self.device.arm.request_joint_state())[Axis.RAIL]      # the simulator changes only this number,
        self.device.location = Coordinate(RAIL_START + rail - 201, RAIL_Y - 117.5, CARRIAGE_TOP)       # so we move the picture
        await asyncio.sleep(self.pause)

    def way(self, station, grip):
        """Rail position, and the joints from the fold pose to the plate: the checked path, then straight in."""
        path = self.paths[station, grip]
        way, (dx, dy), (x, y) = path["ways"][-1], path["dir"], self.stations[station]["plate_centre"]
        yaw, elbow = math.degrees(math.atan2(dy, dx)), "right" if way["sg"] > 0 else "left"
        poses = [tuple(pose) for pose in way["way"]]
        for back in (165, 110, 55, 0):                 # mm in front of the plate
            point = Coordinate(x - back * dx - way["s"], y - back * dy - RAIL_Y, 0)
            j = ik(PreciseFlexCartesianPose(point, Rotation(z=yaw), 0, elbow, "cw"), self.device.driver._kinematics_params)
            poses.append((j[Axis.SHOULDER], j[Axis.ELBOW] % 360, yaw))
        return way["s"] - RAIL_START, [dict(SHOULDER=s, ELBOW=e, WRIST=d - s - e + 360) for s, e, d in poses]

    async def carry(self, plate, start, end, grip):
        """Take the plate from one nest to another. `start` and `end` are pairs: station name, nest."""
        for station, nest in (start, end):
            rail, steps = self.way(station, grip)
            height = nest.get_absolute_location().z + GRIP - FINGERS
            await self.joints(RAIL=rail)
            await self.joints(BASE=height if nest is start[1] else height + 20)
            for step in steps:
                await self.joints(**step)
            if nest is start[1]:
                await self.device.gripper.move_to_jaw_position(85.5 if grip == "long sides" else 127.8)
                hang(plate, self.device.gripper.resource)
                await self.joints(BASE=height + 20)
            else:
                await self.joints(BASE=height)
                brought = plate.get_absolute_location("c", "c")
                put(plate, nest)
                off = plate.get_absolute_location("c", "c") - brought
                print(f"  {plate.name} is in {nest.name}; the arm brought it within {math.hypot(off.x, off.y, off.z):.2f} mm")
                await self.device.gripper.open()
            for step in reversed(steps):
                await self.joints(**step)


def hang(plate, hand):
    """Make the plate a child of the gripper without moving it in the room."""
    turned, plate_turned = hand.get_absolute_rotation().z, plate.get_absolute_rotation().z
    away = plate.get_absolute_location() - hand.get_absolute_location()
    c, s = math.cos(math.radians(turned)), math.sin(math.radians(turned))
    plate.unassign()
    plate.rotate_to(z=plate_turned - turned)
    hand.assign_child_resource(plate, Coordinate(away.x * c + away.y * s, away.y * c - away.x * s, away.z))


def put(plate, nest):
    """Make the plate a child of the nest, facing the way the arm brought it (it may be turned by 180 degrees)."""
    nest.check_can_drop_resource_here(plate)           # assign alone would allow two plates in one nest
    turned = round(plate.get_absolute_rotation().z - nest.get_absolute_rotation().z) % 360
    plate.unassign()
    plate.rotate_to(z=turned)
    nest.assign_child_resource(plate)
