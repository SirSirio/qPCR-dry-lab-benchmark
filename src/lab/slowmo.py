"""Slow-motion playback of the plate route, for watching in the 3D viewer.

The simulator finishes every arm command in milliseconds, and the viewer draws only the state it
is sent, so a plain run looks like the plate flashing from A to B. Here each long arm move is cut
into short steps with a pause after each (interpolation), at speeds roughly like a real arm's, and
every action is announced as it starts, so the workflow can be read while it is watched.

Demo only: the tests use `move_plate_to`, which stays fast. The speeds are illustrative, not
measured from a real STARlet.

Run: .venv\\Scripts\\python.exe -m src.lab.slowmo
"""

import asyncio
import math
import time

from pylabrobot.resources.coordinate import Coordinate

from src.lab.workcell import (
    GRIP_DEPTH_MM,
    Workcell,
    _finger_offset,
    _is_under,
    build_workcell,
    grip_point,
)

STEP_MM = 5.0                                       # length of one drawn step
SPEED_MM_S = {"x": 200.0, "y": 150.0, "z": 60.0}    # illustrative arm speeds
JAW_SECONDS = 1.0                                   # opening or closing the gripper
TURN_SECONDS = 1.5                                  # rotating the arm to face front

_t0 = time.monotonic()


def say(text: str) -> None:
    print(f"[{time.monotonic() - _t0:6.1f} s] {text}", flush=True)


class _Carry:
    """Where the elbow is, and whether the plate hangs from the fingers.

    The simulator never attaches the plate to the arm, so while it is carried the plate is put on
    the deck directly and its location is set after every arm step to sit under the fingers.
    Setting `Resource.location` is what the viewer listens to, so the plate is drawn moving.
    """

    def __init__(self, wc: Workcell):
        self.wc = wc
        self.elbow = {"x": 0.0, "y": 0.0, "z": 0.0}
        self.off = None
        self.holding = False

    async def read(self) -> None:
        iswap = self.wc.star.iswap
        self.elbow = {"x": await iswap.elbow_request_x_position(),
                      "y": await iswap.elbow_request_y_position(),
                      "z": await iswap.elbow_request_z_position()}
        self.off = await _finger_offset(self.wc)

    def follow(self) -> None:
        if not self.holding:
            return
        plate, deck = self.wc.plate, self.wc.deck
        d = deck.get_absolute_location()
        plate.location = Coordinate(
            self.elbow["x"] + self.off.x - plate.get_size_x() / 2 - d.x,
            self.elbow["y"] + self.off.y - plate.get_size_y() / 2 - d.y,
            self.elbow["z"] + self.off.z - (plate.get_size_z() - GRIP_DEPTH_MM) - d.z)

    def take(self) -> None:
        """Lift the plate off its holder and hang it from the fingers."""
        plate, deck = self.wc.plate, self.wc.deck
        plate.unassign()
        deck.assign_child_resource(plate, location=Coordinate.zero(), ignore_collision=True)
        self.holding = True
        self.follow()


AXIS_MOVE = {"x": "elbow_move_to_x_position", "y": "elbow_move_to_y_position",
             "z": "elbow_move_to_z_position"}


async def _glide(c: _Carry, axis: str, end: float, speedup: float) -> None:
    """Move one axis in steps of STEP_MM, pausing so the whole takes distance/speed."""
    move = getattr(c.wc.star.iswap, AXIS_MOVE[axis])
    start = c.elbow[axis]
    distance = abs(end - start)
    steps = max(1, math.ceil(distance / STEP_MM))
    for i in range(1, steps + 1):
        value = start + (end - start) * i / steps
        await move(value)
        c.elbow[axis] = value
        c.follow()
        await asyncio.sleep(distance / steps / SPEED_MM_S[axis] / speedup)


async def _glide_fingers_over(c: _Carry, x: float, y: float, speedup: float) -> None:
    await _glide(c, "x", x - c.off.x, speedup)
    await _glide(c, "y", y - c.off.y, speedup)


async def _glide_fingers_to_z(c: _Carry, z: float, speedup: float) -> None:
    await _glide(c, "z", z - c.off.z, speedup)


async def _raise(c: _Carry, speedup: float) -> None:
    await _glide(c, "z", c.wc.star.iswap.configuration.elbow_z_range[1], speedup)


async def carry_plate_slowly(wc: Workcell, destination, speedup: float = 1.0, checkpoint=None) -> None:
    """The same route as `move_plate_to`, paced and narrated.

    `checkpoint`, if given, is awaited with each action's description before the action runs:
    the twin's run panel uses it to pause, step or stop between actions.
    """
    plate, iswap = wc.plate, wc.star.iswap
    if not _is_under(destination, wc.deck):
        raise ValueError(f"Resources '{destination.name}' is not in the subtree of 'deck'.")
    pause = lambda s: asyncio.sleep(s / speedup)  # noqa: E731

    async def mark(text: str) -> None:
        say(text)
        if checkpoint is not None:
            await checkpoint(text)

    c = _Carry(wc)
    source = grip_point(plate.parent, plate)   # read before the plate leaves its holder

    await mark(f"--- move the plate: {plate.parent.name} -> {destination.name} ---")
    await mark("clear the pipetting channels out of the arm's way")
    await iswap.make_space()
    await mark("turn the gripper to face front")
    await iswap.rotate_to_angles(elbow_absolute_angle="front", gripper_absolute_angle="front")
    await pause(TURN_SECONDS)
    await c.read()
    await mark("raise the arm to safe height")
    await _raise(c, speedup)

    await mark(f"travel to the plate on {plate.parent.name}")
    await _glide_fingers_over(c, source.x, source.y, speedup)
    await mark("open the jaws")
    await iswap.gripper_open()
    await pause(JAW_SECONDS)
    await mark("lower onto the plate")
    await _glide_fingers_to_z(c, source.z, speedup)
    await mark("close the jaws on the plate")
    await iswap.gripper_close_with_force_sensed_width_window(width=plate.get_size_y())
    c.take()
    await pause(JAW_SECONDS)
    await mark("lift the plate")
    await _raise(c, speedup)

    target = grip_point(destination, plate)
    await mark(f"carry the plate to {destination.name}")
    await _glide_fingers_over(c, target.x, target.y, speedup)
    await mark("lower it into place")
    await _glide_fingers_to_z(c, target.z, speedup)
    await mark("open the jaws: release")
    await iswap.gripper_open()
    c.holding = False
    await wc.lh.move_plate(plate, destination)   # the plate now belongs to its new holder
    await pause(JAW_SECONDS)
    await mark("lift clear")
    await _raise(c, speedup)
    await mark(f"plate is on {plate.parent.name}")


async def play(wc: Workcell, speedup: float = 1.0) -> None:
    for stop in (wc.sealer_dock, wc.cycler, wc.home):
        await carry_plate_slowly(wc, stop, speedup)
        await asyncio.sleep(3 / speedup)
    say("park the arm")
    await wc.star.iswap.park()


if __name__ == "__main__":
    import logging
    import sys

    from src.lab.viewer import start_viewer, stop_viewer

    async def _main() -> None:
        logging.disable(logging.WARNING)
        wc = await build_workcell()
        viewer = await start_viewer(wc, open_browser=True)
        try:
            say("viewer is up; starting in 10 s - tilt the view with the mouse meanwhile")
            await asyncio.sleep(10)
            await play(wc)
            say("done. Close this window to stop the viewer.")
            await asyncio.Event().wait()
        finally:
            await stop_viewer(viewer)

    sys.stdout.reconfigure(line_buffering=True)
    try:
        asyncio.run(_main())
    except KeyboardInterrupt:
        pass
