"""Paced arm motion for the twin: every move cut into short segments, each one asked for.

The simulator finishes an arm command in milliseconds and the 3D viewer draws only the state it is
sent, so a plain move looks like a jump. Here each elbow move is cut into segments of at most
`SEGMENT_MM`. Before each segment the run asks the gate (so Pause, Step and Stop act within 5 mm)
and the collision hook; then the arm moves, the simulated clock advances by that segment's share of
a trapezoid speed profile, the carried plate follows the fingers, and the run waits the segment's
time divided by the speed setting.

Simulated time never depends on the speed setting; wall time does. Pacing is held to a wall-clock
deadline rather than one sleep per segment, because Windows sleeps at least ~16 ms per call: at
speed 8 a 5 mm segment is due in ~3 ms.
"""

import asyncio
import math
from typing import Awaitable, Callable, Optional

from pylabrobot.legacy.liquid_handling.standard import GripDirection
from pylabrobot.resources.coordinate import Coordinate

from src.lab.workcell import GRIP_DEPTH_MM, _finger_offset, _is_under, grip_point
from src.twin.collisions import SegmentChecker, chain

SEGMENT_MM = 5.0

# (top speed mm/s, acceleration mm/s²) per elbow axis. ILLUSTRATIVE: chosen to look like a robot
# arm, not measured on a real STARlet. Durations computed from them are not real run times.
PROFILE: dict[str, tuple[float, float]] = {"x": (200.0, 500.0), "y": (150.0, 500.0),
                                           "z": (60.0, 300.0)}
JAW_SECONDS = 1.0       # opening or closing the gripper (illustrative)
TURN_SECONDS = 1.5      # rotating the arm to face left (illustrative)

# Every carry grips from the left: the qPCR machine stands beside the robot on its left, the only
# side a STARlet's iSWAP reaches out of (docs/RESEARCH-NOTES.md). The jaws close across the way
# the gripper points (PyLabRobot's STAR backend: front/back grips take the plate's X size,
# left/right its Y size), so facing left they close along Y, on the plate's 85.48 mm width.
FACING = "left"

# A real force-sensed close stops pressing into the plate: PyLabRobot measured a plate stated at
# 85.5 mm held at 80.3 mm. The simulator's close feels nothing and leaves the jaws open, so the twin
# drives them there itself (only when they still read open: on a real robot that is a no-op).
GRIP_SQUEEZE_MM = 5.2
CATCH_UP_LIMIT = 0.1    # s: further behind schedule than this (a pause), pacing restarts from now

AXIS_MOVE = {"x": "elbow_move_to_x_position", "y": "elbow_move_to_y_position",
             "z": "elbow_move_to_z_position"}


def trapezoid_time(s: float, d: float, v: float, a: float) -> float:
    """Time to cover the first `s` mm of a `d` mm move that accelerates at `a` up to `v`, cruises,
    and brakes at `a`. A move too short to reach `v` is a triangle (accelerate, then brake)."""
    if d <= 0:
        return 0.0
    s = min(max(s, 0.0), d)
    ramp = v * v / (2 * a)               # distance to reach top speed
    if 2 * ramp > d:                     # never reaches it
        ramp = d / 2
        v = math.sqrt(a * d)
    t_ramp = v / a
    cruise = d - 2 * ramp
    if s <= ramp:
        return math.sqrt(2 * s / a)
    if s <= ramp + cruise:
        return t_ramp + (s - ramp) / v
    total = 2 * t_ramp + cruise / v
    return total - math.sqrt(2 * (d - s) / a)


class Arm:
    """Where the elbow is, the fingers' offset from it, and whether the plate hangs from them.

    Two frames meet here. The drives (and `request_pose`) answer in the STAR's deck frame; the
    deck's resources, the plate and the collision boxes are absolute (the facility's frame). The
    deck's absolute location (`origin`) is the difference. `elbow` and `off` are drive readings;
    `finger_centre()` is absolute, and moves are sent as absolute target - `origin` - `off`.

    The simulator never attaches the plate to the arm, so while it is carried the plate sits on
    the deck directly and its location is reset after every segment to hang under the fingers.
    Setting `Resource.location` is what the viewer listens to, so the plate is drawn moving.
    """

    def __init__(self, ctx) -> None:
        self.wc = ctx.workcell
        self.elbow = {"x": 0.0, "y": 0.0, "z": 0.0}
        self.off = Coordinate.zero()
        self.origin = Coordinate.zero()
        self.holding = False

    async def read(self) -> None:
        iswap = self.wc.star.iswap
        self.elbow = {"x": await iswap.elbow_request_x_position(),
                      "y": await iswap.elbow_request_y_position(),
                      "z": await iswap.elbow_request_z_position()}
        self.off = await _finger_offset(self.wc)
        self.origin = self.wc.deck.get_absolute_location()

    def finger_centre(self) -> Coordinate:
        """Absolute: where the 3D view draws the grip (between the pads, at their underside)."""
        return Coordinate(self.elbow["x"] + self.off.x + self.origin.x,
                          self.elbow["y"] + self.off.y + self.origin.y,
                          self.elbow["z"] + self.off.z + self.origin.z)

    def elbow_for(self, axis: str, finger: float) -> float:
        """The drive target (deck frame) that puts the fingers at absolute `finger` on `axis`."""
        return finger - getattr(self.off, axis) - getattr(self.origin, axis)

    def follow(self) -> None:
        if not self.holding:
            return
        plate, deck = self.wc.plate, self.wc.deck
        d, f = deck.get_absolute_location(), self.finger_centre()
        plate.location = Coordinate(f.x - plate.get_size_x() / 2 - d.x,
                                    f.y - plate.get_size_y() / 2 - d.y,
                                    f.z - (plate.get_size_z() - GRIP_DEPTH_MM) - d.z)

    def take(self) -> None:
        """Lift the plate off its holder and hang it from the fingers."""
        plate, deck = self.wc.plate, self.wc.deck
        plate.unassign()
        deck.assign_child_resource(plate, location=Coordinate.zero(), ignore_collision=True)
        self.holding = True
        self.follow()

    def release(self) -> None:
        self.holding = False


async def _arm(ctx) -> Arm:
    if ctx.arm is None:
        ctx.arm = Arm(ctx)
        await ctx.arm.read()
    return ctx.arm


class _Pacer:
    """Waits so that segments end on a wall-clock schedule, not one sleep each."""

    def __init__(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._due = self._loop.time()

    async def wait(self, seconds: float) -> None:
        now = self._loop.time()
        if now - self._due > CATCH_UP_LIMIT:    # held by a pause: carry on, don't rush to catch up
            self._due = now
        self._due += seconds
        await asyncio.sleep(max(0.0, self._due - self._loop.time()))


async def announce(ctx, text: str) -> None:
    """Say what the arm is about to do, once the gate lets it."""
    await ctx.gate.allow()
    ctx.emit("action", text=text)


async def move_axis(ctx, axis: str, target: float, label: Optional[str] = None) -> None:
    """Move the elbow along one axis to `target`, in segments of at most SEGMENT_MM."""
    arm = await _arm(ctx)
    move = getattr(ctx.workcell.star.iswap, AXIS_MOVE[axis])
    start = arm.elbow[axis]
    distance = abs(target - start)
    if distance == 0:
        return
    v, a = PROFILE[axis]
    n = math.ceil(distance / SEGMENT_MM)
    pacer, before = _Pacer(), 0.0
    for i in range(1, n + 1):
        await ctx.gate.allow()
        value = start + (target - start) * i / n
        hit = ctx.check_segment(axis, value) if ctx.check_segment is not None else None
        if hit is not None:                      # the segment waits: the run pauses itself
            moving, obstacle = hit
            f = arm.finger_centre()
            ctx.flag(f"{moving} would hit {obstacle}", objects=[moving, obstacle],
                     resources=[_drawn(ctx, moving), obstacle], axis=axis,
                     to=value, at={"x": round(f.x, 1), "y": round(f.y, 1), "z": round(f.z, 1)})
            await ctx.gate.allow()               # Play: carry on (the warning stays); Stop: StopRun
        await move(value)
        arm.elbow[axis] = value
        after = trapezoid_time(distance * i / n, distance, v, a)
        dt, before = after - before, after
        ctx.clock.advance(dt)
        arm.follow()
        ctx.emit("segment", axis=axis, to=value, dt=dt, holding=arm.holding, label=label)
        await pacer.wait(dt / ctx.gate.speed)


def _drawn(ctx, part: str) -> str:
    """The 3D view's name for a moving part, so the page can outline it: the finger box is drawn
    as the iSWAP's gripper; the plate is drawn as itself."""
    if part == "fingers":
        gripper = getattr(ctx.workcell.star.iswap, "gripper", None)
        return gripper.name if gripper is not None else part
    return part


async def gripper_action(ctx, name: str, seconds: float,
                         do: Optional[Callable[[], Awaitable[None]]] = None) -> None:
    """An arm action that is not an axis move (jaws, turning): one gated segment of `seconds`."""
    arm = await _arm(ctx)
    await ctx.gate.allow()
    if do is not None:
        await do()
    ctx.clock.advance(seconds)
    arm.follow()
    ctx.emit("segment", axis=None, action=name, dt=seconds, holding=arm.holding, label=name)
    await asyncio.sleep(seconds / ctx.gate.speed)


async def _fingers_over(ctx, x: float, y: float, label: str) -> None:
    await move_axis(ctx, "x", ctx.arm.elbow_for("x", x), label)
    await move_axis(ctx, "y", ctx.arm.elbow_for("y", y), label)


async def _fingers_to_z(ctx, z: float, label: str) -> None:
    await move_axis(ctx, "z", ctx.arm.elbow_for("z", z), label)


async def _raise(ctx, label: str) -> None:
    await move_axis(ctx, "z", ctx.workcell.star.iswap.configuration.elbow_z_range[1], label)


async def carry_plate(ctx, destination) -> None:
    """Carry the plate from where it is to `destination`, paced and announced.

    `src.lab.workcell.move_plate_to` files the plate the same way, with no motion. If the run is stopped part-way, the plate
    stays where the arm has it (in the gripper, or still on its holder): it is never filed at the
    destination unless it was really put down there.
    """
    wc = ctx.workcell
    plate, iswap = wc.plate, wc.star.iswap
    if not _is_under(destination, wc.deck):
        raise ValueError(f"Resources '{destination.name}' is not in the subtree of 'deck'.")
    arm = await _arm(ctx)
    source = grip_point(plate.parent, plate)   # read before the plate leaves its holder
    # Not obstacles on this carry: the plate, the holders it leaves and goes to, and their frames
    # (carriers, deck): the finger box reaches into them when it picks or places the plate.
    exempt = chain(plate.parent, wc.deck) | chain(destination, wc.deck) | {plate.name}
    outer, ctx.check_segment = ctx.check_segment, SegmentChecker(ctx, exempt)
    try:
        await _carry(ctx, destination, source)
    finally:
        ctx.check_segment = outer


async def _carry(ctx, destination, source) -> None:
    wc, arm = ctx.workcell, ctx.arm
    plate, iswap = wc.plate, wc.star.iswap

    async def close_and_take():
        width = plate.get_size_y()
        await iswap.gripper_close_with_force_sensed_width_window(width=width)
        if await iswap.gripper_request_width() > width:          # nothing was felt: simulation
            await iswap.gripper_move_to_jaw_position(width - GRIP_SQUEEZE_MM)
        arm.take()

    async def open_and_put_down():
        await iswap.gripper_open()
        arm.release()
        # The plate now belongs to its new holder, and the books say how it was held.
        await wc.lh.move_plate(plate, destination, pickup_direction=GripDirection.LEFT,
                               drop_direction=GripDirection.LEFT,
                               pickup_distance_from_top=GRIP_DEPTH_MM)
        await arm.read()                             # where the simulator left the arm

    await announce(ctx, f"--- move the plate: {plate.parent.name} -> {destination.name} ---")
    await announce(ctx, "clear the pipetting channels out of the arm's way")
    await gripper_action(ctx, "make space", 0.0, iswap.make_space)
    async def turn_to_face_left():
        await iswap.rotate_to_angles(elbow_absolute_angle=FACING, gripper_absolute_angle=FACING)
        await arm.read()                             # the finger offset depends on the angles

    await announce(ctx, "turn the gripper to face left")
    await gripper_action(ctx, "turn to face left", TURN_SECONDS, turn_to_face_left)
    await announce(ctx, "raise the arm to safe height")
    await _raise(ctx, "raise")

    await announce(ctx, f"travel to the plate on {plate.parent.name}")
    await _fingers_over(ctx, source.x, source.y, "travel to the plate")
    await announce(ctx, "open the jaws")
    await gripper_action(ctx, "open the jaws", JAW_SECONDS, iswap.gripper_open)
    await announce(ctx, "lower onto the plate")
    await _fingers_to_z(ctx, source.z, "lower onto the plate")
    await announce(ctx, "close the jaws on the plate")
    await gripper_action(ctx, "close the jaws", JAW_SECONDS, close_and_take)
    await announce(ctx, "lift the plate")
    await _raise(ctx, "lift the plate")

    target = grip_point(destination, plate)
    await announce(ctx, f"carry the plate to {destination.name}")
    await _fingers_over(ctx, target.x, target.y, f"carry to {destination.name}")
    await announce(ctx, "lower it into place")
    await _fingers_to_z(ctx, target.z, "lower into place")
    await announce(ctx, "open the jaws: release")
    await gripper_action(ctx, "release", JAW_SECONDS, open_and_put_down)
    await announce(ctx, "lift clear")
    await _raise(ctx, "lift clear")
    await announce(ctx, f"plate is on {plate.parent.name}")


# --- the eight pipetting channels ---------------------------------------------------------------
#
# The STAR's channels can be driven directly (X with the whole arm, Y and Z per channel), and the
# 3D view draws them where the drives say, as it does the iSWAP. The liquid itself is still moved
# by the liquid handler's simulator; this only shows the channels going there, paced like the arm.
# Like the iSWAP, the drives answer in the deck frame: absolute target - deck origin.

CHANNEL_CLEARANCE_MM = 10.0     # illustrative: a channel without a tip stops this far above
TROUGH_SPACING_MM = 9.0         # eight channels side by side in one trough


def _pipettes(ctx):
    return ctx.workcell.star.driver.pipettes


def spaced(now: list, values: dict, spacings: list) -> dict:
    """Every channel's Y for one segment, each pair at least its minimum spacing apart.

    The channels can start a hair too close: after the iSWAP's `make_space` the simulator leaves
    channels 4 and 5 8.9 mm apart (minimum 9.0), and a straight-line move keeps them too close
    until it ends, which the STAR refuses. As PyLabRobot does for reported positions, walk from the
    front channel to the back and push each one back just enough. Rounded as the drives take it.
    """
    ys = [round(values.get(ch, now[ch]), 2) for ch in range(len(now))]
    for ch in range(len(ys) - 2, -1, -1):
        ys[ch] = max(ys[ch], round(ys[ch + 1] + spacings[ch] + 0.01, 2))
    return dict(enumerate(ys))


async def move_channels(ctx, axis: str, targets, label: Optional[str] = None) -> None:
    """Move the channels along one axis in paced, gated segments of at most SEGMENT_MM.

    `targets` is one X (the channels share the arm) or, for "y" and "z", {channel: position}.
    All named channels move together and arrive together. Deck-frame positions.
    """
    pip = _pipettes(ctx)
    if axis == "x":
        starts, goal = {"x": await pip.request_x_position()}, {"x": targets}
        async def apply(values):
            await pip.move_to_x_position(round(values["x"], 2))
    elif axis == "y":
        now = await pip.request_y_positions()
        starts, goal = {ch: now[ch] for ch in targets}, dict(targets)
        async def apply(values):
            await pip.move_to_y_positions(spaced(now, values, pip.minimum_y_spacings))
    else:
        now = await pip.request_stop_disc_z_positions()
        starts, goal = {ch: now[ch] for ch in targets}, dict(targets)
        async def apply(values):
            await pip.move_stop_disc_to_z_positions({ch: round(v, 2) for ch, v in values.items()})
    distance = max(abs(goal[k] - starts[k]) for k in goal)
    if distance < 0.01:
        return
    v, a = PROFILE[axis]
    n = math.ceil(distance / SEGMENT_MM)
    pacer, before = _Pacer(), 0.0
    for i in range(1, n + 1):
        await ctx.gate.allow()
        await apply({k: starts[k] + (goal[k] - starts[k]) * i / n for k in goal})
        after = trapezoid_time(distance * i / n, distance, v, a)
        dt, before = after - before, after
        ctx.clock.advance(dt)
        ctx.emit("segment", axis=f"channels_{axis}", dt=dt, holding=False, label=label)
        await pacer.wait(dt / ctx.gate.speed)
    if axis == "x" and ctx.arm is not None:
        await ctx.arm.read()          # the iSWAP rides the same arm: it has moved too


async def channels_up(ctx, label: Optional[str] = None) -> None:
    top = _pipettes(ctx).configuration.z_range[1]
    await move_channels(ctx, "z", {ch: top for ch in range(8)}, label)


async def channels_to(ctx, targets: list, label: Optional[str] = None,
                      above: float = CHANNEL_CLEARANCE_MM) -> None:
    """Up, over (X, then each channel's Y), and down until the shafts' ends are `above` mm over
    `targets`: eight absolute points, row A (back) on channel 0."""
    origin = ctx.workcell.deck.get_absolute_location()
    await channels_up(ctx, label)
    await move_channels(ctx, "x", targets[0].x - origin.x, label)
    await move_channels(ctx, "y", {ch: t.y - origin.y for ch, t in enumerate(targets)}, label)
    await move_channels(ctx, "z", {ch: t.z - origin.z + above
                                   for ch, t in enumerate(targets)}, label)


def column_tops(items) -> list:
    """The top centres of a column's eight items (wells or tip spots), A to H."""
    return [item.get_absolute_location(x="c", y="c", z="t") for item in items]


def trough_tops(trough) -> list:
    """Eight points side by side along a trough's length, back to front."""
    c = trough.get_absolute_location(x="c", y="c", z="t")
    return [Coordinate(c.x, c.y + (3.5 - ch) * TROUGH_SPACING_MM, c.z) for ch in range(8)]
