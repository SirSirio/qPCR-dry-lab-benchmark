"""What an arm carries, as something else than the arm.

Nobody has to compare the parts of one arm with each other: its own driver knows which moves would fold it into itself. PyLabRobot's PF400
does so (`_get_column_clearance` in brooks/precise_flex/driver/features/arm.py). But that rule looks at the gripper and the forearm only, and
not at the plate between the jaws. A plate held by its long sides stands out about 47 mm beyond the finger tips, so it can go into the
arm's own column while the driver says that all is well. So whatever hangs in a hand is compared with all parts of its own arm too,
except with the hand itself, which is meant to touch it.
"""

from __future__ import annotations

from typing import AbstractSet, Iterator, List, Optional, Set, Tuple

from pylabrobot.resources import Resource
from pylabrobot.resources.end_effector import MechanicalGripper


def hands_of(machine: Resource) -> List[Resource]:
    return [resource for resource in _all(machine) if isinstance(resource, MechanicalGripper)]


def carried_by(hand: Resource) -> List[Resource]:
    """What hangs on the hand and is no part of it. PyLabRobot knows the parts of a `MechanicalGripper`; anything else has none."""
    own = {id(part) for part in (hand.body, *hand.jaws, *hand.fingers, *hand.pads)} if isinstance(hand, MechanicalGripper) else set()
    holding = [hand, *(part for part in _all(hand) if id(part) in own)]
    return [child for part in holding for child in part.children if id(child) not in own]


def hand_and_load(machine: Resource, hand: Optional[Resource] = None) -> Tuple[AbstractSet[int], AbstractSet[int]]:
    """The ids of all parts of the hand (or of all hands), and of all that is carried."""
    load: Set[int] = set()
    parts: Set[int] = set()
    for one in [hand] if hand else hands_of(machine):
        load |= {id(resource) for thing in carried_by(one) for resource in _all(thing)}
        parts |= {id(resource) for resource in _all(one)}
    return parts - load, load


def _all(resource: Resource) -> Iterator[Resource]:
    yield resource
    for child in resource.children:
        yield from _all(child)
