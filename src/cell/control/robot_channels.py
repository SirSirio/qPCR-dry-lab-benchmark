"""The 8 channels of the pipetting robot at work, as PyLabRobot draws them.

The program's own commands run on PyLabRobot's `LiquidHandler`, which only prints (pipetting.py). They say where each channel goes. Here the drawn
channels go there: over the place, down, take a tip, draw, give or throw away, up again. A tip really changes its place in the tree: rack, channel, waste.

The ends of all ways are the ones of PyLabRobot's simulated STARlet, the test compares them. But that one jumps from end to end, and for
liquids it does not go down at all. So the way between the ends is ours, and so is how a command's time is divided.

What is in a well before the first command nobody knows, so only what the program itself puts in or takes out again is shown.
"""

from pylabrobot.resources import Coordinate, Plate, TipRack, TipSpot, Well

from .motions import Film

BETWEEN = 245                   # mm above the deck: so high the ends of the tips go from place to place, PyLabRobot's own number
THROW_AT = 50                   # mm: so high over the waste a tip is let go, also PyLabRobot's
UNDER = -80                     # mm: how deep it then lies in the waste, where one cannot see it
PITCH = 9                       # mm: nearer two channels cannot come
SAME = 0.5                      # mm: what is nearer in x is one place for the arm
OVER, DOWN, STAY, UP = 2.0, 1.2, {"pick_up_tips": 0.4, "drop_tips": 0.4, "aspirate": 1.6, "dispense": 1.6}, 1.2     # our choice: how a command's time is divided
QUICK = 12                      # with the speed "auto": after the first round of tips the others are only more of the same


class RobotChannels:
    def __init__(self, robot):
        """`robot`: PyLabRobot's STARlet after its setup."""
        self._deck, self._pipettes, self._arm = robot.deck, robot.pipettes, robot.iswap.arm
        self._home, self._labware = self._read(), []

    def _read(self) -> tuple[float, list[float], list[float]]:
        """x of the arm, and y and height of the lower end of each channel, on the deck."""
        ends = [self._pipettes.get_reference_point_location(k) for k in range(self._pipettes.num_channels)]
        return ends[0].x, [end.y for end in ends], [end.z for end in ends]

    def _show(self, x: float, ys: list[float], zs: list[float]) -> None:
        self._arm.update_location_by_reference_point(x)
        for k, (y, z) in enumerate(zip(ys, zs)):
            self._pipettes.update_location_by_reference_point(k, y=y, z=z)

    # ---- the film

    def pipette(self, commands: list[tuple], seconds: float) -> Film:
        """`commands`: what `Pipetting` has noted. All take equally long. At the end the channels go home, for the gripper sits on the same arm."""
        self._labware = [thing for thing in self._deck.get_all_children() if isinstance(thing, (Plate, TipRack))]
        film = Film()
        for number, (what, jobs) in enumerate(commands):
            places = _by_place(jobs)
            last = number == len(commands) - 1
            whole = len(places) * (OVER + DOWN + STAY[what] + UP) + (OVER if last else 0)
            share = seconds / len(commands) / whole
            if number and what == "pick_up_tips" and commands[number - 1][0] == "drop_tips":
                film.pace = QUICK
            for place in places:
                self._work(film, what, place, share)
            if last:
                self._go(film, OVER * share, lambda: self._home)
        return film

    def _work(self, film: Film, what: str, jobs: list[tuple], share: float) -> None:
        self._go(film, OVER * share, lambda: self._over(jobs))
        self._go(film, DOWN * share, lambda: self._down(what, jobs))
        film.move(STAY[what] * share / 2, lambda f: None)
        film.do(lambda: self._do(what, jobs))
        film.move(STAY[what] * share / 2, lambda f: None)
        self._go(film, UP * share, lambda: self._up())

    def _go(self, film: Film, seconds: float, where) -> None:
        """`where()` is asked when it begins: how high a channel is depends on its tip."""
        ends = []

        def act(f):
            if not ends:
                ends.extend((self._read(), where()))
            (x, ys, zs), (to_x, to_ys, to_zs) = ends
            self._show(x + (to_x - x) * f, [a + (b - a) * f for a, b in zip(ys, to_ys)], [a + (b - a) * f for a, b in zip(zs, to_zs)])
        film.move(seconds, act)

    # ---- where the channels stand

    def _up(self) -> tuple:
        x, ys, _ = self._read()
        return x, ys, [BETWEEN + self._hangs(k) if self._hangs(k) else top for k, top in enumerate(self._home[2])]

    def _over(self, jobs: list[tuple]) -> tuple:
        """All channels are on one rail, so those without work make room."""
        _, ys, zs = self._up()
        busy = {channel: y for channel, _, y, *_ in jobs}
        ys = [busy.get(k, y) for k, y in enumerate(ys)]
        for k in range(1, len(ys)):                         # channel 0 is at the back, where y is largest
            if k not in busy:
                ys[k] = min(ys[k], ys[k - 1] - PITCH)
        for k in reversed(range(len(ys) - 1)):
            if k not in busy:
                ys[k] = max(ys[k], ys[k + 1] + PITCH)
        return jobs[0][1], ys, zs

    def _down(self, what: str, jobs: list[tuple]) -> tuple:
        x, ys, zs = self._read()
        for channel, at_x, y, z, _ in jobs:
            if what == "pick_up_tips":
                zs[channel] = z
            elif what == "drop_tips":
                zs[channel] = z if self._under(at_x, y, TipRack) else z + THROW_AT + self._hangs(channel)
            else:
                zs[channel] = z + self._hangs(channel)
        return x, ys, zs

    def _hangs(self, channel: int) -> float:
        """How far a tip hangs below its channel; 0 without a tip."""
        bottom = self._pipettes.shaft(channel).tip_bottom()
        return -bottom.z if bottom else 0

    # ---- what they do there

    def _do(self, what: str, jobs: list[tuple]) -> None:
        for channel, x, y, _, volume in jobs:
            tip = self._pipettes.get_mounted_tip(channel)
            if what == "pick_up_tips":
                spot = self._under(x, y, TipRack)
                if spot and tip is None:
                    if spot.tip is None:                    # our racks never run empty, see pipetting.py
                        spot.assign_tip(spot.make_tip())
                    self._pipettes.shaft(channel).mount_tip(spot.tip)
            elif tip and what == "drop_tips":
                tip.tracker.set_volume(0)
                spot = self._under(x, y, TipRack)
                if spot and spot.tip is None:
                    spot.assign_tip(tip)
                else:
                    self._throw_away(tip, y)
            elif tip:
                into = 1 if what == "dispense" else -1
                for thing in (self._under(x, y, Plate), tip):
                    if thing:                               # nobody knows what is in the trough
                        there = thing.tracker
                        there.set_volume(min(max(there.volume + into * volume, 0), there.max_volume))
                    into = -into

    def _throw_away(self, tip, y: float) -> None:
        """It stays in the tree, under the hole: a tip that is taken out would make the viewer draw the whole room again."""
        trash = self._deck.get_trash_area()
        tip.unassign()
        trash.assign_child_resource(tip, Coordinate(-tip.get_size_x() / 2, y - trash.get_location_wrt(self._deck).y - tip.get_size_y() / 2, UNDER))

    def _under(self, x: float, y: float, kind: type) -> TipSpot | Well | None:
        """The tip spot or the well at this place, whatever the program calls it: a plate may stand there turned."""
        for thing in self._labware:
            if isinstance(thing, kind):
                at = thing.get_location_wrt(self._deck, "c", "c", "b")
                turned = round(thing.get_absolute_rotation().z) % 180 == 90
                wide, deep = (thing.get_size_x(), thing.get_size_y())[::-1 if turned else 1]
                if abs(at.x - x) <= wide / 2 and abs(at.y - y) <= deep / 2:
                    return min(thing.get_all_items(), key=lambda item: _away(item.get_location_wrt(self._deck, "c", "c", "b"), x, y))
        return None


def _away(at, x: float, y: float) -> float:
    return abs(at.x - x) + abs(at.y - y)


def _by_place(jobs: list[tuple]) -> list[list[tuple]]:
    """All channels hang on one arm: those with the same x work together, one place after the other from the left."""
    places: list[list[tuple]] = []
    for job in sorted(jobs, key=lambda job: job[1]):
        if places and job[1] - places[-1][0][1] < SAME:
            places[-1].append(job)
        else:
            places.append([job])
    return places
