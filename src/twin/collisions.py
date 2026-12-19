"""Box collision checks for the carried plate and the iSWAP fingers (spec §5.4, v1).

Everything is an axis-aligned box, from each resource's absolute location and size (the base
steadyhand and PyLabRobot PR #1470 both use). Before each segment, the moving parts' boxes at the
start and at the end are joined into one swept box (segments are at most 5 mm), and that is tested
against every static box. Plain numpy.

Rules for static boxes:
- a resource with no children is solid; a `Plate` or `TipRack` is solid as a whole (wells and tip
  spots are not looked at);
- a resource that holds things (deck, carriers, holders) is solid only from its bottom up to its
  lowest child's bottom: the "frame" rule from PR #1470;
- the sealer dock and the cycler are solid as their full box (the frame rule misses instrument
  walls, as PR #1470 shows);
- the robot's own moving machinery (x-arm, channels, 96-head, iSWAP) is not an obstacle;
- anything named in `exempt` is skipped (its children are still looked at).

Honest limits: boxes, not shapes; only the fingers and the carried plate move; the arm's links and
the channels are not checked.
"""

from dataclasses import dataclass
from typing import Iterable, Optional

import numpy as np
from pylabrobot.resources import Plate, Resource, TipRack

CLEARANCE_MM = 1.0           # boxes must overlap by more than this: touching faces are no hit
INSTRUMENTS = {"sealer_dock", "qpcr"}
MACHINE_PARTS = {"STARlet_left_x_arm"}    # the moving arm with channels, 96-head and iSWAP

# The fingers as one box: 20 mm (X) x 100 mm (Y, along the jaws: the plate's 85.48 mm width plus a
# pad each side) x 40 mm (Z), centred on the finger centre in X and Y, its top at the finger
# centre. The gripper faces left on every carry (`motion.FACING`), so its jaws close along Y.
# APPROXIMATE: not measured from the iSWAP's configuration (spec §5.4 VERIFY).
FINGER_BOX_MM = (20.0, 100.0, 40.0)


@dataclass(frozen=True)
class Box:
    name: str
    lo: np.ndarray
    hi: np.ndarray

    def overlaps(self, other: "Box") -> bool:
        depth = np.minimum(self.hi, other.hi) - np.maximum(self.lo, other.lo)
        return bool(np.all(depth > CLEARANCE_MM))

    def shifted(self, delta: np.ndarray) -> "Box":
        return Box(self.name, self.lo + delta, self.hi + delta)


def sweep(a: Box, b: Box) -> Box:
    """The smallest box holding both: what a part covers on its way from `a` to `b`."""
    return Box(a.name, np.minimum(a.lo, b.lo), np.maximum(a.hi, b.hi))


def _box_of(resource: Resource, top: Optional[float] = None) -> Box:
    at = resource.get_absolute_location()
    lo = np.array([at.x, at.y, at.z])
    size = np.array([resource.get_size_x(), resource.get_size_y(), resource.get_size_z()])
    hi = lo + size
    if top is not None:
        hi[2] = top
    return Box(resource.name, lo, hi)


def static_boxes(deck: Resource, exempt: set[str]) -> list[Box]:
    boxes: list[Box] = []

    def visit(resource: Resource) -> None:
        if resource.name in MACHINE_PARTS:
            return
        whole = isinstance(resource, (Plate, TipRack))
        children = [] if whole else resource.children
        if resource.name not in exempt:
            if whole or not children or resource.name in INSTRUMENTS:
                boxes.append(_box_of(resource))
            else:
                floor = min(c.get_absolute_location().z for c in children)
                if floor > resource.get_absolute_location().z:
                    boxes.append(_box_of(resource, top=floor))
        for child in children:
            visit(child)

    visit(deck)
    return boxes


def moving_boxes(arm) -> list[Box]:
    """The fingers and, while it is held, the plate, where they are now."""
    f = arm.finger_centre()
    w, d, h = FINGER_BOX_MM
    boxes = [Box("fingers", np.array([f.x - w / 2, f.y - d / 2, f.z - h]),
                 np.array([f.x + w / 2, f.y + d / 2, f.z]))]
    if arm.holding:
        boxes.append(_box_of(arm.wc.plate))
    return boxes


def hits(before: list[Box], after: list[Box], statics: Iterable[Box]) -> list[tuple[str, str]]:
    """Every (moving part, what it would hit) pair for one segment, from the swept boxes."""
    statics = list(statics)
    found = []
    for start, end in zip(before, after):
        swept = sweep(start, end)
        found += [(start.name, obstacle.name) for obstacle in statics if swept.overlaps(obstacle)]
    return found


def first_hit(before: list[Box], after: list[Box], statics: Iterable[Box]) -> Optional[tuple[str, str]]:
    """(moving part, what it would hit) for the first moving part whose swept box hits, or None."""
    found = hits(before, after, statics)
    return found[0] if found else None


def chain(resource: Resource, deck: Resource) -> set[str]:
    """`resource` and its ancestors up to and including the deck: a holder and its frames."""
    names, node = set(), resource
    while node is not None:
        names.add(node.name)
        if node is deck:
            break
        node = node.parent
    return names


class SegmentChecker:
    """`ctx.check_segment` for one carry: is the next segment clear? Each (part, obstacle) pair is
    reported once per carry, so continuing after a warning does not stop at every segment."""

    def __init__(self, ctx, exempt: set[str]) -> None:
        self.ctx = ctx
        self.exempt = exempt
        self.reported: set[tuple[str, str]] = set()

    def __call__(self, axis: str, value: float) -> Optional[tuple[str, str]]:
        arm = self.ctx.arm
        before = moving_boxes(arm)
        delta = np.zeros(3)
        delta["xyz".index(axis)] = value - arm.elbow[axis]
        after = [b.shifted(delta) for b in before]
        for hit in hits(before, after, static_boxes(self.ctx.workcell.deck, self.exempt)):
            if hit not in self.reported:
                self.reported.add(hit)
                return hit
        return None
