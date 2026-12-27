"""The pipetting robot's own gripper (Hamilton calls it iSWAP), as PyLabRobot draws it.

PyLabRobot shows the gripper only after the robot was set up, and it moves it only with commands of the driver. Our lab has a stand-in for this
robot, without commands. So here the drawn parts are put where they must be, with PyLabRobot's own functions for that. What the real gripper cannot reach is an error.

It reaches to the left: two links of 138 mm in one line, and the jaws at the long sides of a plate.
"""

import contextlib
import io

from .motions import Film, hand_on, hang
from .robot_channels import RobotChannels

TRAVEL = 290                    # mm above the deck: so high it goes from place to place; its highest is 299
GRIP_LOW = 4                    # mm from the underside of the plate to the underside of its fingers
OPEN_MORE = 10                  # mm
ASIDE = 15                      # mm to the right on the way to the picture reader: its housing has a rim 5 mm in front of the plate, too high to pass over
NAME = "the pipetting robot's own gripper"
LONG, SHORT = 127.76, 85.48     # mm, the sides of a plate; at the places outside it lies along the room
BESIDE, ABOVE = 62, 40          # mm: so far beside the plate it may be while it comes and goes, and so high the hand is above its fingers
REACH_Y = 90, 559               # mm on the deck, the middle of a plate outside the left side: Hamilton's manual, section 8.3 (a band of 469 mm that ends 124 mm
#                                 from the rear). PyLabRobot is stricter: it stops at 179, a safe distance to the channels wherever they are


class RobotGripper:
    def __init__(self, robot):
        """`robot` is PyLabRobot's STARlet. Call `draw` before anything else."""
        self._robot = robot

    async def draw(self) -> None:
        """Our robot has no head with 96 channels and no loading tray, and PyLabRobot's simulated one has both: they are taken away."""
        with contextlib.redirect_stdout(io.StringIO()):
            await self._robot.setup()
        for name in ("head96", "autoload_sled", "autoload_loading_tray"):
            if self._robot.has_resource(part := f"{self._robot.name}_{name}"):
                self._robot.get_resource(part).unassign()
        self._iswap, self._arm = self._robot.iswap, self._robot.iswap.arm
        self.picture = self._arm.resource           # the bridge with the channels and the gripper
        self._now = self._parked = self._read()
        self.channels = RobotChannels(self._robot)

    def _read(self) -> tuple:
        """Where it is: x, y and height of its elbow above the deck, both angles as its drives count them, and the width of the jaws."""
        elbow = self._iswap.elbow_get_reference_point_location()
        return (elbow.x, elbow.y, elbow.z, self._iswap.elbow_drive_get_angle(), self._iswap.wrist_drive_get_angle(), self._iswap.gripper.jaw_width)

    def _show(self, pose: tuple) -> None:
        x, y, z, elbow, wrist, width = self._now = pose
        self._arm.update_location_by_reference_point(x + self._iswap.configuration.elbow_x_offset)
        self._iswap.update_location_by_reference_point(y=y, z=z)
        self._iswap.elbow_drive_update_angle(elbow)
        self._iswap.wrist_drive_update_angle(wrist)
        self._iswap.gripper_update_width(width)

    def pose(self, x: float, y: float, seat: float, width: float) -> tuple:
        """How it stands when it holds a plate with its middle at x, y and its underside at `seat`, all in mm in the room."""
        c, deck = self._iswap.configuration, self._robot.deck.get_absolute_location()
        y, z = y - deck.y, seat - deck.z + GRIP_LOW + c.elbow_z_offset_above_finger
        elbow = x - deck.x + c.link_1_length + c.tool_length
        low, high = (end - c.elbow_x_offset for end in self._arm.configuration.x_range)
        if not (low <= elbow <= high and REACH_Y[0] <= y <= REACH_Y[1] and c.elbow_z_range[0] <= z <= c.elbow_z_range[1]):
            raise ValueError(f"the pipetting robot's gripper does not reach a plate at x {x:.0f}, y {y + deck.y:.0f}, height {seat:.0f} mm")
        return elbow, y, z, -90, c.wrist_increments_to_deg(c.wrist_drive_predefined_increments.straight), width

    def carry(self, plate, holder) -> Film:
        """From its place to `holder`: over it, down, grip, up, across, down, let go, and back."""
        film, hand = Film(), self._iswap.gripper
        width = min(plate.get_size_x(), plate.get_size_y())
        ends = [thing.get_absolute_location("c", "c", "b") for thing in (plate, holder)]
        top = self._robot.deck.get_absolute_location().z + TRAVEL - GRIP_LOW - self._iswap.configuration.elbow_z_offset_above_finger
        (start, over_start), (goal, over_goal) = (
            [self.pose(at.x, at.y, height, width) for height in (at.z, max(at.z, top))] for at in ends)

        def opened(pose: tuple) -> tuple:
            return (*pose[:5], width + OPEN_MORE)

        def go(pose: tuple, seconds: float) -> None:
            begin = []

            def act(f):
                begin[:] = begin or [self._now]
                self._show(pose if f == 1 else tuple(a + (b - a) * f for a, b in zip(begin[0], pose)))
            film.move(seconds, act)
        go((*self._parked[:2], over_start[2], *self._parked[3:]), 0.7)
        for pose, seconds in ((opened(over_start), 2), (opened(start), 1), (start, 0.5)):
            go(pose, seconds)
        film.do(lambda: hang(plate, hand))
        if all(at.x < self._robot.get_absolute_location().x for at in ends):        # both places are outside
            across = [((x + ASIDE, *more), seconds) for (x, *more), seconds in ((over_start, 0.3), (over_goal, 2))] + [(over_goal, 0.3)]
        else:                                   # straight out of the robot and straight in, so it needs little room beside it
            corner = (over_goal[0], *over_start[1:]) if over_start[0] < over_goal[0] else (over_start[0], *over_goal[1:])
            across = [(corner, 1), (over_goal, 1)]
        for pose, seconds in ((over_start, 1), *across, (goal, 1)):
            go(pose, seconds)
        film.do(lambda: hand_on(plate, holder))
        for pose, seconds in ((opened(goal), 0.5), (opened(over_goal), 1), ((*self._parked[:2], over_goal[2], *self._parked[3:]), 2), (self._parked, 0.7)):
            go(pose, seconds)
        return film


def space_outside(robot, plate, holder) -> dict[str, tuple]:
    """The space outside the robot where the gripper is while it carries a plate to `holder`: name -> (x, y, z, width, depth, height) in the room."""
    side = robot.get_absolute_location().x
    ends = [at for thing in (plate, holder) if (at := thing.get_absolute_location("c", "c", "b")).x < side]
    if not ends:
        return {}
    x, low = min(at.x for at in ends) - LONG / 2 - 1, min(at.y for at in ends) - SHORT / 2 - BESIDE
    seat = min(at.z for at in ends)
    top = robot.deck.get_absolute_location().z + TRAVEL + ABOVE
    return {NAME: (x, low, seat, side - x, max(at.y for at in ends) + SHORT / 2 + BESIDE - low, top - seat)}
