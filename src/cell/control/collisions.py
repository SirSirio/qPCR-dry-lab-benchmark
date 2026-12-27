"""Collision reports for the simulated arm: every movement is looked at before it begins (src/plr_collisions does the geometry).

    watch = ArmWatch(room, "runs/1/collisions.jsonl", lambda: "P1: incubator to tecan")
    hit = watch.look(known, goal, motion, "taking P1 from incubator")

`hit` says that the arm must stop, how far it may go, and what it would hit. What only touches or comes very close is noted, and the arm
goes on.

Contacts that are meant are the few of `_meant`, and only at the place itself. Everything else is reported.
The arm against its own column is not looked at here: PyLabRobot refuses such a move itself. But it forgets the plate in the jaws, so that is
looked at: src/plr_collisions/hand.py.
"""

import json
import math

from pylabrobot.brooks.precise_flex import PreciseFlexAxis as Axis
from pylabrobot.resources import Plate

from src.plr_collisions import Allowed, Checker, Finding, Move
from src.plr_collisions.check import KINDS, MARGIN

from ..rooms.room import GRIP_ABOVE_SEAT, IN_FRONT, LIFT, forward, over_the_edge
from ..times.motion import Motion
from .names import readable
from .places import is_bucket

# The arm's own names in PyLabRobot, without "arm_" -> what people call them. For the things of the room: names.py
PARTS = {"base_plate": "the arm's foot", "z_column": "the arm's column", "z_carriage": "the arm's carriage", "link_1": "the upper arm",
         "link_2": "the forearm", "gripper": "the gripper", "gripper_jaw_left": "the left jaw", "gripper_jaw_right": "the right jaw",
         "gripper_finger_left": "the left finger", "gripper_finger_right": "the right finger"}


class ArmWatch:
    """`report`: a file that gets one line for every finding, or None. `trip` tells which plate is on its way, and where to."""

    def __init__(self, room, report=None, trip=lambda: ""):
        self._room, self._report, self._trip = room, report, trip
        self._device = None
        self.checker: Checker | None = None
        self.checks = 0
        self.reported: list[dict] = []          # every pair of things once: the collision, or the nearest place
        self.findings: list[Finding] = []       # the same, with the boxes for a picture
        self.step = lambda: None                # gives the number of the step that runs, see workflow/steps.py
        self.tell = lambda said: None           # gets every new line of `reported`

    def add_arm(self, device) -> None:
        """As soon as the arm hangs in the tree."""
        self._device = device
        self.checker = Checker(self._room.tree, device, walls=True, names=self._readable,
                               leave_out=self._room.pictures, unseen=self._room.unseen)       # in there are the solid pieces of all models

    def look(self, known: dict, goal: dict, motion: Motion, during: str) -> Finding | None:
        """The first collision on the straight way of all joints from `known` to `goal`, or None."""
        self.checks += 1
        findings = self.checker.check(self._moves(known, goal), self._meant(known, goal))
        hit = findings[0] if findings and findings[0].kind == "collision" else None
        for finding in [hit] if hit else findings:          # after the first contact the arm does not go on
            self._note(finding, motion.time_of(finding.when), during)
        return hit

    def text(self, hit: Finding) -> str:
        """The finding with its time and its step, for the terminal, the alarm and the journal."""
        return _text(self.reported[self.findings.index(hit)])

    def step_of(self, finding: Finding) -> int | None:
        return self.reported[self.findings.index(finding)]["step"]

    def _moves(self, known: dict, goal: dict) -> list[Move]:
        """The way of each joint, as PyLabRobot's parts of the arm know it."""
        way = {axis: goal[axis] - known[axis] for axis in goal}
        arm, gripper = self._device.arm, self._device.gripper.resource
        left, right = gripper.jaws
        return [Move(self._device, shift=(way[Axis.RAIL], 0, 0)), Move(arm.resource, shift=(0, 0, way[Axis.BASE])),
                Move(arm.link_1, turn=way[Axis.SHOULDER]), Move(arm.link_2, turn=way[Axis.ELBOW]), Move(gripper, turn=way[Axis.WRIST]),
                Move(left, shift=(0, way[Axis.GRIPPER] / 2, 0)), Move(right, shift=(0, -way[Axis.GRIPPER] / 2, 0))]

    def _meant(self, known: dict, goal: dict) -> list[Allowed]:
        """The contacts that belong to taking a plate or putting it down. All are for the fingers, or for the plate in them.

        Except at the centrifuge, they may only come near or touch. If they would go into the thing, or nearer than here, that is reported.
        """
        hand = self._device.gripper.resource
        fingers = frozenset(finger.name for finger in hand.fingers)
        held = frozenset(child.name for child in hand.children if isinstance(child, Plate))
        parts = frozenset({hand.name, *(part.name for part in hand.get_all_children())})
        allowed = []
        for spot, there in self._spots_at_this_height(known, goal):
            for name, (x, y, z, w, d, h) in self._room.solids.items():
                if x <= spot.x <= x + w and y <= spot.y <= y + d and 0 <= spot.seat - z - h < MARGIN:
                    allowed.append(Allowed(name, held, why="the plate is put on it"))
            if not there:
                continue
            if plate := self._room.plate_at(spot.name):
                allowed.append(Allowed(plate.name, fingers, why="they stand 3 mm beside the plate, and then close on it"))
            corners, walls = self._room.solid_near(spot)
            for name in corners:
                allowed.append(Allowed(name, held, why="corners and pins hold the plate: 0.4 mm of play"))
                allowed.append(Allowed(name, fingers, nearest=1, why="the fingers pass above the corners and pins, 2 mm at the capper"))
            for name in walls:
                allowed.append(Allowed(name, held, nearest=1.5, why="the plate stands right in front of the machine, 1.9 mm at the freezer"))
            # A known fault of our design, not of the program: a flat plate is 14 mm high, the arm's straight fingers are 33 mm high and long,
            # so beside the plate they reach down to 8.5 mm above its seat. At two places a corner of the machine is higher there: the lip of the
            # centrifuge at its round ends (17 mm), and the corners of the sealer's adapter for flat plates (13 mm). Fingers that hang below
            # the hand would fit. Until ours has such fingers, these two parts may be there, and nothing else.
            allowed += [Allowed(name, fingers, enter=True, why="see above: the arm needs other fingers") for name in corners + walls
                        if "black lip" in name and "corner" in name or "corner of adapter B" in name]
            if is_bucket(spot.name) and self._room.at_door == spot.name:
                allowed += [Allowed(name, parts, nearest=0.4, why="the hand goes in through the open door, 5 mm beside its sides, just above the lip") for name in corners + walls]
        return allowed

    def _spots_at_this_height(self, known: dict, goal: dict) -> list[tuple]:
        """The places at whose height the hand moves; and for each, whether the movement is on the last 220 mm in front of it."""
        ends = [forward(*(joints[axis] for axis in (Axis.RAIL, Axis.BASE, Axis.SHOULDER, Axis.ELBOW, Axis.WRIST))) for joints in (known, goal)]
        room = self._room.room
        found = []
        for spot in map(room.spot, dict.fromkeys(map(room.canonical, room.places()))):
            if all(-1 <= height - spot.seat - GRIP_ABOVE_SEAT <= max(LIFT, over_the_edge(spot.name)) + 1 for _, _, height, _ in ends):
                found.append((spot, all(math.hypot(x - spot.x, y - spot.y) <= IN_FRONT + 1 for x, y, _, _ in ends)))
        return found

    def _note(self, finding: Finding, t: float, during: str) -> None:
        pair = finding.part, finding.thing
        old = next((k for k, before in enumerate(self.findings) if (before.part, before.thing) == pair), None)
        if old is not None and finding.kind != "collision" and KINDS.index(finding.kind) >= KINDS.index(self.findings[old].kind) \
                and finding.gap > self.findings[old].gap - 0.1:
            return                              # the same trip once more
        said = {"t": round(t, 1), "kind": finding.kind, "part": finding.part, "thing": finding.thing, "at": [round(v, 1) for v in finding.at],
                "depth": round(finding.depth, 1), "gap": round(finding.gap, 1), "during": during, "trip": self._trip(), "step": self.step(), "text": str(finding)}
        if old is None:
            self.findings.append(finding)
            self.reported.append(said)
        else:
            self.findings[old], self.reported[old] = finding, said
        self.tell(said)
        if self._report:
            with open(self._report, "a", encoding="utf-8", newline="\n") as file:
                file.write(json.dumps(said, ensure_ascii=False) + "\n")

    def _readable(self, name: str) -> str | None:
        if name.startswith("arm_") and name[4:] in PARTS:
            return PARTS[name[4:]]
        if name == "arm":
            return PARTS["base_plate"]          # PyLabRobot gives the whole device the size of its foot
        if self._room.tree.has_resource(name) and isinstance(self._room.tree.get_resource(name), Plate):
            return f"plate {name}"
        return readable(name) or name

    def what_to_do(self, hit: Finding) -> str:
        """For the person who reads the report."""
        thing = hit.thing
        if thing in self._room.obstacles:
            first = f"Take {thing} away. In the simulated lab it stands in your file, under OBSTACLES"
        elif thing.startswith("plate "):
            first = f"Move {thing} away before this step"
        else:
            first = f"This is a fault of our lab, not of your file: the arm needs another way there, or {thing} another place"
        return f"What to do: {first}. Then start the run again.\n{WHERE}"

    def close_calls(self) -> str:
        """What was not a collision, for the end of a run; empty if there is nothing."""
        lines = []
        for kind, title in (("stands in", "In contact already when it began to move:"), ("touches", "Touched:"), ("very close", "Very close, but no contact:")):
            if those := [_text(said) for said in self.reported if said["kind"] == kind]:
                lines += [title, *those]
        return "\n".join(lines)


WHERE = "(x and y in mm from the corner at the front wall and the end wall, height from the floor: as in src/cell/rooms/*.json.)"


def _text(said: dict) -> str:
    trip = f" ({said['trip']})" if said["trip"] else ""
    minutes, seconds = divmod(int(said["t"]), 60)
    return f"{said['text']}, at lab time {minutes // 60}:{minutes % 60:02}:{seconds:02}, while {said['during']}{trip}"
