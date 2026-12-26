"""Collision reports for a PyLabRobot resource tree: what would a movement hit, where and when?

    checker = Checker(tree)
    findings = checker.check([Move(arm.link_1, turn=30), Move(arm.link_2, turn=-45)])
    for finding in findings:
        print(finding)              # forearm would hit shelf at x 1710, y 1496, height 540 mm (up to 12 mm deep in this movement)

It needs only PyLabRobot and numpy, and knows nothing of our lab. Nothing is moved: the check works out where everything
would be on the way. `viewer.py` shows the findings in PyLabRobot's own 3D viewer.

    boxes.py    which things of a tree are solid, and the gap between two boxes
    check.py    the movement in short steps, and what is reported
    viewer.py   the red boxes and the text in the 3D viewer
"""

from .boxes import Box, solid_boxes
from .check import Allowed, Checker, Finding, Move

__all__ = ["Allowed", "Box", "Checker", "Finding", "Move", "solid_boxes"]
