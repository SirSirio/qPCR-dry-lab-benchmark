"""Would the pipette hit something? Every move is looked at before it begins, along its whole way.

The deck is a map of heights seen from above, and the pipette with its nozzles and tips is one seen from below (heights.py). The pipette only moves
without turning, so on its way one map slides over the other, and the smallest distance in height tells whether they meet.

What this cannot see: something that reaches under a roof, and how far a tip is from the side wall of a tube. Neither happens on this deck.

A collision stops the pipette. What only touches, by our drawings, is told lightly, once, in one sentence for one move
(remarks.py). The findings are those of src/plr_collisions, so the report and the red and orange boxes in the viewer are the same.
"""

import math

import numpy as np

from pylabrobot.resources import TipSpot

from src.plr_collisions.boxes import Box
from src.plr_collisions.check import Allowed, Finding

from . import heights, remarks, speeds
from .heights import GRID, TOUCH, Surface, Tool
from .remarks import TIPS, Touch
from .world import TIP_END

STEP = 0.5              # mm of one step of the way
MARGIN = 2.0            # mm: a nozzle without a tip that comes nearer than this is worth a line: PyLabRobot's own number, `empty_nozzle_clearance`
PRESS = 2.0             # mm: so far under the drawn floor of a tube a tip may end. The thickness of the plastic is an estimate


class CollisionAhead(RuntimeError):
    """The move was not begun."""

    def __init__(self, finding: Finding, text: str):
        super().__init__(text)
        self.finding = finding


class Clearance:
    def __init__(self, world, name=lambda name: name, like: "Clearance | None" = None, known: list[Allowed] = ()):
        """`name`: name of a resource -> what people call it. `like`: the check of another world: shapes that are the same are not worked out
        again. `known`: contacts that the drawings cannot settle; `why` is said with the numbers."""
        self.world, self.name, self.known = world, name, list(known)
        self.things = [thing.name for thing in world.deck.get_all_children() if not isinstance(thing.parent, TipSpot)]
        self.surface = like.surface if like and like.things == self.things else Surface(world.deck, name)
        self.findings: list[Finding] = []
        self.told: list[dict] = []              # for each finding: kind, text, numbers, step
        self.step = lambda: None                # the number of the step that runs
        self.goal = lambda: ""                  # where the program goes, in words
        self.time = lambda: 0.0
        self.tell = lambda said: None
        self.stop_at_collision = True
        self.checks = 0
        self._said: set[tuple] = set()          # what was told already: the same at each strip would hide the rest
        self._bodies: dict[str, list] = like._bodies if like else {}
        self._tools: dict[tuple, Tool] = like._tools if like else {}
        self._tip_shapes: dict[str, np.ndarray] = like._tip_shapes if like else {}

    # ---- what moves

    def _body(self, model, pipette) -> list[tuple[str, np.ndarray]]:
        """The pipette as it is drawn, with its nozzles, seen from the back nozzle."""
        if pipette.mount not in self._bodies:
            self._bodies[pipette.mount] = [part for name, points in heights.model_parts(model, pipette.mount)
                                           for part in heights.with_nozzles(name, points, pipette.channels)]
        return self._bodies[pipette.mount]

    def _tip(self, tip) -> np.ndarray:
        key = f"{tip.model} {tip.get_size_z()}"
        if key not in self._tip_shapes:
            self._tip_shapes[key] = heights.tip_shape(tip)
        return self._tip_shapes[key]

    def tool(self, machine, pipette) -> Tool:
        key = (pipette.mount, *sorted(pipette.tips))
        if key not in self._tools:
            parts, axes = list(self._body(machine.model, pipette)), []
            for k, tip in pipette.tips.items():
                axes.append((len(parts), 0.0, -9.0 * k, speeds.TIP_OVERLAP - tip.get_size_z()))
                parts.append((f"{TIPS} {k + 1}", self._tip(tip) + np.array([0, -9.0 * k, speeds.TIP_OVERLAP])))
            self._tools[key] = Tool(parts, axes)
        return self._tools[key]

    # ---- the way

    def look(self, machine, pipette, move, taking=()) -> None:
        """Raises CollisionAhead before a contact. `taking`: spots whose tips the nozzles go into."""
        self.checks += 1
        tool = self.tool(machine, pipette)
        highest = max([self.surface.top, *(top for *_, top in self.world.spots())])
        if min(move.start[2], move.end[2]) + tool.lowest > highest + MARGIN:
            return                                      # far above everything
        sideways = math.hypot(move.end[0] - move.start[0], move.end[1] - move.start[1])
        down = move.end[2] < move.start[2]
        steps = np.linspace(0, 1, max(math.ceil(sideways / STEP), 1) + 1) if sideways > 1e-6 else np.array([1.0 if down else 0.0])
        nearest: dict[tuple[str, str], tuple] = {}
        for share in steps:
            x, y, z = (a + (b - a) * share for a, b in zip(move.start, move.end))
            for gap, part, thing, at in self._gaps(tool, x, y, z, taking):
                if (part, thing) not in nearest or gap < nearest[part, thing][0]:
                    nearest[part, thing] = gap, at, float(share), (x, y, z)
        touches = [touch for (part, thing), found in sorted(nearest.items(), key=lambda pair: pair[1][0])
                   if (touch := self._judge(tool, part, thing, *found, taking, pipette))]
        for family, thing in dict.fromkeys((one.family, one.thing) for one in touches if one.kind == "collision"):
            self._collision(move, [one for one in touches if (one.kind, one.family, one.thing) == ("collision", family, thing)])
        self._light([one for one in touches if one.kind != "collision"])

    def _judge(self, tool: Tool, part: str, thing: str, gap: float, at, share: float, where, taking, pipette) -> Touch | None:
        """None: nothing to say."""
        is_tip = part.startswith(TIPS)

        def touch(kind: str, how: str = "", numbers: str = "") -> Touch:
            return Touch(part, thing, kind, how, gap, numbers, at, share)
        if gap >= -TOUCH:
            return None if is_tip or gap >= MARGIN else touch("near") if gap > 0.05 else touch("touch", "brush")
        if not any((one, other) == (part, thing) and deep < -TOUCH for deep, one, other, _ in self._gaps(tool.core, *where, taking)):
            return None if is_tip else touch("touch", "brush")
        if is_tip and (found := self._gives_way(part, thing, where, pipette)):
            return touch("touch", *found)
        if rule := next((rule for rule in self.known if rule.fits(part, thing) and -gap <= rule.nearest), None):
            return touch("touch", "brush", rule.why)
        return touch("collision")

    def _gives_way(self, part: str, thing: str, where, pipette) -> tuple[str, str] | None:
        """A thin tip that goes into its own tube beside the middle slides down the cone and bends; it can also press on the floor a little. And
        agarose is soft. In reality the robot goes on, so this does; but it is said, with the numbers. None if it is a real contact."""
        k = int(part.rsplit(" ", 1)[1]) - 1
        x, y, z = where[0], where[1] - 9.0 * k, where[2] - pipette.tip_length
        place = self.world.below(x, y)
        if place is None:
            return None
        aside, low = place.aside(x, y), place.bottom - z
        if not place.is_slot and self.name(place.resource.name) == thing and aside + TIP_END <= place.half[0] and low <= PRESS:
            floor = f"{low:.1f} mm lower than the floor of the tube is drawn"
            if aside < 0.3:
                return "floor", floor
            return "wall", f"{aside:.1f} mm beside the middle" + (f" and {floor}" if low > 0.3 else "")
        if place.is_slot and thing.startswith("gel ") and low <= 0:
            return "gel", f"{abs(x - place.x):.1f} mm in x and {abs(y - place.y):.1f} mm in y beside the middle of the well"
        return None

    def _gaps(self, tool: Tool, x: float, y: float, z: float, taking) -> list[tuple]:
        """For the things under the pipette: how much air there is, or, below 0, how deep they would meet."""
        found = []
        across, along = tool.map.height.shape
        i, j = int(round((x + tool.map.x) / GRID)), int(round((y + tool.map.y) / GRID))
        a, b = max(i, 0), max(j, 0)
        c, d = min(i + across, self.surface.map.height.shape[0]), min(j + along, self.surface.map.height.shape[1])
        if a < c and b < d:
            ground = self.surface.map.height[a:c, b:d]
            mine = tool.map.height[a - i:c - i, b - j:d - j]
            gap = mine + z - ground
            close = gap < MARGIN
            if close.any():
                pairs = tool.map.who[a - i:c - i, b - j:d - j][close].astype(int) * 100_000 + self.surface.map.who[a:c, b:d][close]
                gaps, squares = gap[close], np.argwhere(close)
                for pair in np.unique(pairs):
                    those = pairs == pair
                    k = int(np.flatnonzero(those)[gaps[those].argmin()])
                    ix, iy = squares[k]
                    found.append((float(gaps[k]), tool.map.names[pair // 100_000], self.surface.map.names[pair % 100_000],
                                  ((a + ix) * GRID, (b + iy) * GRID, float(ground[ix, iy]))))
        ignore = {id(spot) for spot in taking}
        for spot, tip_x, tip_y, top in self.world.spots():
            if id(spot) in ignore or top + MARGIN < z + tool.lowest:
                continue
            half = 3.0
            low_x, low_y = tip_x - half - x - tool.map.x, tip_y - half - y - tool.map.y
            p, q = int(low_x / GRID), int(low_y / GRID)
            r, s = p + int(2 * half / GRID), q + int(2 * half / GRID)
            if r <= 0 or s <= 0 or p >= across or q >= along:
                continue
            part = tool.map.height[max(p, 0):r, max(q, 0):s]
            if part.size and part.min() + z - top < MARGIN:
                ix, iy = np.unravel_index(part.argmin(), part.shape)
                who = tool.map.who[max(p, 0):r, max(q, 0):s][ix, iy]
                rack = self.name(spot.parent.name)
                found.append((float(part.min() + z - top), tool.map.names[who], f"the tip {spot.get_identifier()} of {rack}", (tip_x, tip_y, top)))
        return found

    # ---- the report

    def _collision(self, move, touches: list[Touch]) -> None:
        text = remarks.collision(touches, self.goal())
        first = touches[0]
        stop = max(0.0, first.share - (MARGIN + abs(first.gap)) / max(move.length, 1e-6))
        self._tell("collision", text, touches, stop)
        if self.stop_at_collision:
            raise CollisionAhead(self.findings[-1], text)

    def _light(self, touches: list[Touch]) -> None:
        """What was said once is not said again. That something was only near is no event of its own: it stands with the numbers of one."""
        new = [one for one in touches if one.kind == "touch" and (one.family, one.thing) not in self._said]
        if new:
            self._said |= {(one.family, one.thing) for one in new}
            self._tell("touches", remarks.light(new, self.goal()), [*new, *(one for one in touches if one.kind == "near")], 1.0)

    def _tell(self, kind: str, text: str, touches: list[Touch], stop: float) -> None:
        first, corner, zero = touches[0], self.world.deck.get_absolute_location(), self.world.deck.slot_locations[0]
        x, y, z = first.at
        place, size = (corner.x + x, corner.y + y, corner.z + z), 9.0 if first.family == TIPS else 14.0
        mine = Box(first.part, place[0], place[1], place[2] + max(first.gap, 0) + 15, (size, size, 30.0))
        theirs = Box(first.thing, place[0], place[1], place[2] - 6, (16.0, 16.0, 12.0))
        deep = max(0.0, -first.gap)
        self.findings.append(Finding(kind, first.part, first.thing, place, depth=deep, gap=max(0.0, first.gap), when=first.share, stop=stop,
                                     boxes=(mine, theirs)))
        numbers = remarks.number_lines(touches, f"place: x {x - zero.x:.1f}, y {y - zero.y:.1f}, height {z:.1f} mm, from the corner of slot 1",
                                       f"lab time: {clock_text(self.time())}")
        said = {"kind": kind, "part": first.part, "thing": first.thing, "gap": round(first.gap, 2), "step": self.step(), "text": text,
                "numbers": numbers, "touches": touches}
        self.told.append(said)
        self.tell(said)

    def of(self, finding: Finding) -> dict:
        return next(said for said, one in zip(self.told, self.findings) if one is finding)


def clock_text(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02}"
