"""Collision reports for the simulated arm: every movement is looked at before it begins (src/plr_collisions does the geometry).

    watch = ArmWatch(room, "runs/1/collisions.jsonl", lambda: "P1: incubator to tecan")
    hit = watch.look(known, goal, motion, "taking P1 from incubator")

`hit` says that the arm must stop, how far it may go, and what it would hit. What only comes very close is noted, and the arm goes on.

Contacts that are meant are the few of `_meant`, and only at the place itself. Everything else is reported.
The arm against its own column is not looked at here: PyLabRobot refuses such a move itself.
"""

import json
import math

from pylabrobot.brooks.precise_flex import PreciseFlexAxis as Axis
from pylabrobot.resources import Plate

from src.plr_collisions import Allowed, Checker, Finding, Move
from src.plr_collisions.check import MARGIN

from ..rooms.room import GRIP_ABOVE_SEAT, IN_FRONT, LIFT, forward, over_the_edge
from ..times.motion import Motion
from .places import is_bucket

# The arm's own names in PyLabRobot, without "arm_" -> what people call them. Things of the room keep their names from rooms/*.json.
PARTS = {"base_plate": "the arm's foot", "z_column": "the arm's column", "z_carriage": "the arm's carriage", "link_1": "the upper arm",
         "link_2": "the forearm", "gripper": "the gripper", "gripper_jaw_left": "the left jaw", "gripper_jaw_right": "the right jaw",
         "gripper_finger_left": "the left finger", "gripper_finger_right": "the right finger"}
OWN_MACHINE = {"camera_reader": "cytation5 (box)"}          # the plate stands 3 mm in front of it, on its tray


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
                               leave_out=[self._room.centrifuge], unseen=self._room.unseen)       # in there it has its real opening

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
        """The contacts that belong to taking a plate or putting it down. All are for the hand only: the gripper and its plate.

        Except at the centrifuge, the hand may only touch these things. If it would go into them, that is reported.
        """
        hand = self._device.gripper.resource
        parts = frozenset({hand.name, *(part.name for part in hand.get_all_children())})
        allowed = []
        for spot, there in self._spots_at_this_height(known, goal):
            for name, (x, y, z, w, d, h) in self._room.solids.items():
                if x <= spot.x <= x + w and y <= spot.y <= y + d and 0 <= spot.seat - z - h < MARGIN:
                    allowed.append(Allowed(name, parts, why="the plate stands on it. The fingers pass 3.5 mm above it, also when they "
                                                            "swing in or out over a wide shelf"))
            if not there:
                continue
            if plate := self._room.plate_at(spot.name):
                allowed.append(Allowed(plate.name, parts, why="the fingers stand 3 mm beside the plate, and then close on it"))
            if spot.name in OWN_MACHINE:
                allowed.append(Allowed(OWN_MACHINE[spot.name], parts, why="the place is right in front of the machine"))
            if is_bucket(spot.name) and self._room.at_door == spot.name:
                # A known fault of our design, not of the program: a flat plate is 14 mm high, the arm's straight fingers are 33 mm high,
                # so beside the plate they reach down in front of the seat, where the machine has its lip. The maker's robot has fingers that
                # hang below the hand. Until ours has such fingers, these two parts may be there, and nothing else.
                fingers = frozenset(name for name in parts if "finger" in name)
                allowed += [Allowed(lip, fingers, enter=True, why="see above: the arm needs other fingers")
                            for lip in ("centrifuge_lip", "centrifuge_lip_left", "centrifuge_lip_right")]
                allowed += [Allowed(part.name, parts, why="the hand goes in through the open door")
                            for part in self._room.solid_centrifuge.children]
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
        if old is not None and finding.kind != "collision" and finding.gap > self.findings[old].gap - 0.1:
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
        if name.startswith("centrifuge_"):
            return "centrifuge's door" if name == "centrifuge_door" else "centrifuge"
        if self._room.tree.has_resource(name) and isinstance(self._room.tree.get_resource(name), Plate):
            return f"plate {name}"
        return name.removesuffix(" (box)")

    def close_calls(self) -> str:
        """What came very close, for the end of a run; empty if nothing did."""
        lines = [_text(said) for said in self.reported if said["kind"] != "collision"]
        return "\n".join(["Very close, but no contact:", *lines]) if lines else ""


def _text(said: dict) -> str:
    trip = f" ({said['trip']})" if said["trip"] else ""
    return f"{said['text']}, at lab time {said['t']:.0f} s, while {said['during']}{trip}"
