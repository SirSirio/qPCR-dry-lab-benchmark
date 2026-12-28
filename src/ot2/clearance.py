"""Would the pipette hit something? Every move is looked at before it begins, along its whole way.

Everything on the deck is seen as from above: for each spot of the deck (a square of 0.25 mm) how high the highest surface is. A tube is then a hole
with the shape of its inside, and a gel well a slot. The pipette with its nozzles and tips is seen as from below: for each spot how low its
lowest surface is. Both come from the 3D models themselves, so what is drawn is what is checked. The pipette only moves without turning, so on
its way one picture slides over the other, and the smallest distance in height tells whether they meet.

What this cannot see: something that reaches under a roof, and how far a tip is from the side wall of a tube. Neither happens on this deck.

The findings are those of src/plr_collisions, so the report and the red and orange boxes in the viewer are the same.
"""

import copy
import math
from dataclasses import dataclass, field

import numpy as np
from pylabrobot.resources import Container, Resource, TipRack, TipSpot, Trash

from src.plr_collisions.boxes import Box
from src.plr_collisions.check import Allowed, Finding

from .shapes import triangles
from .world import TIP_END

GRID = 0.25             # mm
STEP = 0.5              # mm of one step of the way
TOUCH = 0.5             # mm: so deep two things may overlap, from above or from the side, and still only touch. A calibration is not more exact
MARGIN = 2.0            # mm: a nozzle without a tip that comes nearer than this is "very close": PyLabRobot's own number, `empty_nozzle_clearance`
PRESS = 2.0             # mm: so far under the drawn floor of a tube a tip may end. The thickness of the plastic is an estimate
HOLE = 3.2              # mm: half the width of the hole in a tip rack
NOZZLE_LONG = 11.0      # mm: what is higher belongs to the housing
FAR_UP = 1e6


class CollisionAhead(RuntimeError):
    """The move was not begun."""

    def __init__(self, finding: Finding, text: str):
        super().__init__(text)
        self.finding = finding


# ---- shapes

def points_on(shape: np.ndarray, apart: float) -> np.ndarray:
    """Points on all triangles, nowhere farther than `apart` from each other."""
    if not len(shape):
        return np.zeros((0, 3))
    longest = np.sqrt(((shape - np.roll(shape, 1, axis=1))[:, :, :2] ** 2).sum(axis=2)).max(axis=1)       # seen from above
    parts = np.maximum(np.ceil(longest / apart).astype(int), 1)
    found = []
    for count in np.unique(parts):
        i, j = np.meshgrid(np.arange(count + 1), np.arange(count + 1), indexing="ij")
        keep = i + j <= count
        a, b = i[keep] / count, j[keep] / count
        weights = np.stack((1 - a - b, a, b), axis=1)
        those = shape[parts == count]
        for some in np.array_split(those, max(1, len(those) * len(weights) // 2_000_000)):
            found.append((weights[None] @ some).reshape(-1, 3))
    return np.concatenate(found)


_meshes: dict[str, np.ndarray] = {}
_tops: dict[str, np.ndarray] = {}           # file -> its upper side: for each square the highest point


def looking(shape: np.ndarray, up: bool) -> np.ndarray:
    """Only the triangles that look up, or down: of a solid thing the others are hidden behind them."""
    a, b = (shape[:, 1] - shape[:, 0])[:, :2], (shape[:, 2] - shape[:, 0])[:, :2]
    lean = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
    return shape[lean > 1e-6] if up else shape[lean < -1e-6]


def highest(points: np.ndarray) -> np.ndarray:
    """Of all points in one square only the highest one."""
    if not len(points):
        return points
    squares = np.round(points[:, :2] / GRID).astype(np.int32)
    squares -= squares.min(axis=0)
    wide, deep = squares.max(axis=0) + 1
    number, best = squares[:, 0] * deep + squares[:, 1], np.full(wide * deep, -1, np.int64)
    order = np.argsort(points[:, 2].astype(np.float32))
    best[number[order]] = order                 # the highest one comes last, and stays
    return points[best[best >= 0]]


def model_of(resource: Resource) -> str | None:
    """The file that the viewer draws for it, read into `_meshes`; None if there is none."""
    mesh = getattr(resource, "mesh", None) or package_mesh(resource)
    if not isinstance(mesh, dict) or "path" not in mesh:
        return None
    path = str(mesh["path"])
    if path not in _meshes:
        found = triangles(path) * {"m": 1000.0, "cm": 10.0, "mm": 1.0}[mesh.get("units", "mm")]
        if mesh.get("up", "Y") == "Y":
            found = np.stack((found[..., 0], -found[..., 2], found[..., 1]), axis=-1)
        _meshes[path] = found
    return path


def shape_of(resource: Resource, root: Resource) -> np.ndarray | None:
    """The drawn triangles of one resource in the frame of `root`; None if it has no model."""
    path = model_of(resource)
    if path is None:
        return None
    corner = resource.get_location_wrt(root)
    turn = np.array(resource.get_absolute_rotation().get_rotation_matrix())
    before = np.array(root.get_absolute_rotation().get_rotation_matrix())
    return _meshes[path] @ (before.T @ turn).T + np.array([corner.x, corner.y, corner.z])


def package_mesh(resource: Resource) -> dict | None:
    """PyLabRobot draws a resource with a file of its own package when it has one with the name of the model."""
    from pylabrobot.visualizer3D.server import FILTER_SUFFIX, PACKAGE_ROOT, _models_on_disk
    known, name = _models_on_disk(PACKAGE_ROOT), str(resource.model or "")
    path = known.get(name) or (known.get(name[:-len(FILTER_SUFFIX)]) if name.endswith(FILTER_SUFFIX) else None)
    return {"path": path, "units": "m", "up": "Z"} if path else None


@dataclass
class Picture:
    """A map of heights: the square [i, j] is at x = `x` + i * GRID. `who`: the number of the thing in `names`."""
    x: float
    y: float
    height: np.ndarray
    who: np.ndarray
    names: list[str] = field(default_factory=list)


def _squares(points: np.ndarray, x: float, y: float, shape: tuple[int, int]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    i, j = np.round((points[:, 0] - x) / GRID).astype(int), np.round((points[:, 1] - y) / GRID).astype(int)
    good = (i >= 0) & (j >= 0) & (i < shape[0]) & (j < shape[1])
    return i[good], j[good], points[good, 2]


class Surface:
    """All that stands on the deck, from above. Tips in racks are extra, because they go."""

    def __init__(self, deck: Resource, name=lambda name: name):
        self.deck, self.name = deck, name
        wide, deep = int(deck.get_size_x() / GRID) + 1, int(deck.get_size_y() / GRID) + 1
        self.map = Picture(0.0, 0.0, np.full((wide, deep), 0.0, np.float32), np.zeros((wide, deep), np.int16), ["the deck"])
        self._draw(deck)
        for rack in (thing for thing in deck.get_all_children() if isinstance(thing, TipRack)):
            self._holes(rack)
        self.top = float(self.map.height.max())

    def _draw(self, resource: Resource) -> None:
        for child in resource.children:
            if isinstance(child, TipSpot):
                continue
            points = self._top_of(child)
            if points is not None:
                self._add(points, child.name)
            elif isinstance(child, Container) and not isinstance(child, Trash) and child.max_volume:
                self._hollow(child)
            elif isinstance(child, Trash):
                self._trash(child)
            elif min(child.get_size_x(), child.get_size_y(), child.get_size_z()) > 0.2 and (child.category != "resource_holder"):
                self._block(child)
            self._draw(child)

    def _top_of(self, thing: Resource) -> np.ndarray | None:
        """The upper side of its model, on the deck. Twelve strips have one model, so it is worked out once."""
        found = model_of(thing)
        if found is None:
            return None
        path, turned = found, thing.get_absolute_rotation()
        if any(abs(angle) > 0.01 for angle in (turned.x, turned.y, turned.z)):
            return highest(points_on(shape_of(thing, self.deck), GRID))
        if path not in _tops:
            _tops[path] = highest(points_on(looking(_meshes[path], up=True), GRID))
        corner = thing.get_location_wrt(self.deck)
        return _tops[path] + np.array([corner.x, corner.y, corner.z])

    def _add(self, points: np.ndarray, name: str) -> None:
        i, j, z = _squares(points, 0, 0, self.map.height.shape)
        if not len(z):
            return
        number = self._number(name)
        order = np.argsort(z)
        i, j, z = i[order], j[order], z[order]
        higher = z > self.map.height[i, j]
        self.map.height[i[higher], j[higher]] = z[higher]              # the highest comes last, and stays
        self.map.who[i[higher], j[higher]] = number

    def _number(self, name: str) -> int:
        self.map.names.append(self.name(name))
        return len(self.map.names) - 1

    def _part(self, thing: Resource) -> tuple[slice, slice, float, float]:
        low, high = thing.get_location_wrt(self.deck), thing.get_location_wrt(self.deck, "r", "b", "t")
        return slice(math.ceil(low.x / GRID), math.floor(high.x / GRID) + 1), slice(math.ceil(low.y / GRID), math.floor(high.y / GRID) + 1), low.z, high.z

    def _block(self, thing: Resource) -> None:
        a, b, _, top = self._part(thing)
        if isinstance(thing, TipRack):                          # without a model nobody knows its holes, only that the tips stand on this height
            top = min(spot.get_location_wrt(self.deck).z for spot in thing.get_all_items())
        part = self.map.height[a, b]
        higher = part < top
        part[higher] = top
        self.map.who[a, b][higher] = self._number(thing.name)

    def _hollow(self, thing: Container) -> None:
        """A tube or a well without a model: all of its inside is free."""
        a, b, low, _ = self._part(thing)
        self.map.height[a, b] = low + (thing._material_z_thickness or 0)
        self.map.who[a, b] = self._number(thing.name)

    def _holes(self, rack: TipRack) -> None:
        """Whatever the drawing of a rack says: where a tip stands there is a hole for it, with some air around."""
        height, squares = self.map.height, np.arange(-int(HOLE / GRID), int(HOLE / GRID) + 1)
        a, b = np.meshgrid(squares, squares, indexing="ij")
        around = np.hypot(a, b) * GRID <= HOLE
        for spot in rack.get_all_items():
            at = spot.get_location_wrt(self.deck, "c", "c", "b")
            i, j = int(round(at.x / GRID)) + a[around], int(round(at.y / GRID)) + b[around]
            height[i, j] = np.minimum(height[i, j], at.z - 1)

    def _trash(self, thing: Trash) -> None:
        a, b, _, top = self._part(thing)
        self.map.height[a, b] = np.maximum(self.map.height[a, b], top)
        self.map.who[a, b] = self._number("trash")


class Tool:
    """What moves, from below; the place 0, 0, 0 is the lower end of the nozzle at the back.

    `core` is the same, half a millimetre thinner on every side. Seen from above, a wall that is met by 0.1 mm looks as deep as one that is met by
    3 mm. So a contact counts as a collision only if the core meets it, too. `axes`: points that stay in the core, however thin the thing is there:
    the end of a tip.
    """

    def __init__(self, points: list[tuple[str, np.ndarray]], axes: list[tuple[int, float, float, float]] = ()):
        self._draw(points)
        self.core = copy.copy(self)
        self.core.map = self._thinner(axes)

    def _thinner(self, axes) -> Picture:
        """Each square gets the highest height around it: so an edge moves inwards. A square belongs to one part, and only that part counts."""
        reach = int(TOUCH / GRID)
        old, wide = self.map, np.pad(self.map.height, reach, constant_values=np.inf)
        who = np.pad(self.map.who, reach)
        height, owner = old.height.copy(), old.who.copy()
        a, b = old.height.shape
        for p in range(-reach, reach + 1):
            for q in range(-reach, reach + 1):
                if math.hypot(p, q) <= reach + 0.01:
                    there = wide[reach + p:reach + p + a, reach + q:reach + q + b]
                    np.maximum(height, there, out=height, where=(who[reach + p:reach + p + a, reach + q:reach + q + b] == owner) | np.isinf(there))
        for number, x, y, z in axes:
            i, j = int(round((x - old.x) / GRID)), int(round((y - old.y) / GRID))
            height[i, j], owner[i, j] = z, number
        return Picture(old.x, old.y, height, owner, old.names)

    def _draw(self, points: list[tuple[str, np.ndarray]]) -> None:
        every = np.concatenate([some for _, some in points])
        low, high = np.floor(every[:, :2].min(axis=0) / GRID) * GRID, every[:, :2].max(axis=0)
        shape = tuple(int(round(n)) + 2 for n in (high - low) / GRID)
        self.map = Picture(low[0], low[1], np.full(shape, FAR_UP, np.float32), np.zeros(shape, np.int16), [name for name, _ in points])
        for number, (_, some) in enumerate(points):
            i, j, z = _squares(some, low[0], low[1], shape)
            order = np.argsort(-z)
            i, j, z = i[order], j[order], z[order]
            lower = z < self.map.height[i, j]
            self.map.height[i[lower], j[lower]] = z[lower]
            self.map.who[i[lower], j[lower]] = number
        self.map.height[self.map.height > FAR_UP / 2] = np.inf
        self.lowest = float(self.map.height.min())


class Clearance:
    """`names`: name of a resource -> what people call it."""

    def __init__(self, world, name=lambda name: name, like: "Clearance | None" = None, known: list[Allowed] = ()):
        """`like`: the check of another world with the same shapes, which are then not worked out again. `known`: contacts that the real robot
        has, too, or that nobody could settle yet, each with its reason. They are remarks and stop nothing. Names as in the report."""
        self.known = list(known)
        self.world, self.name = world, name
        self.surface = like.surface if like else Surface(world.deck, name)
        self.findings: list[Finding] = []
        self.told: list[dict] = []
        self._said: set[tuple] = set()          # what was said already: the same eight times would hide the rest
        self.step = lambda: None                # the number of the step that runs
        self.during = lambda: ""                # what the robot does just now, in words
        self.time = lambda: 0.0
        self.tell = lambda said: None
        self.stop_at_collision = True
        self.checks = 0
        self._bodies: dict[str, list] = like._bodies if like else {}
        self._tools: dict[tuple, Tool] = like._tools if like else {}
        self._tip_shapes: dict[str, np.ndarray] = like._tip_shapes if like else {}

    # ---- what moves

    def _body(self, model, pipette) -> list[tuple[str, np.ndarray]]:
        """The pipette as it is drawn, with its nozzles, seen from the back nozzle."""
        if pipette.mount not in self._bodies:
            self._bodies[pipette.mount] = [part for name, shape in model_parts(model, pipette.mount) for part in with_nozzles(name, points_on(looking(shape, up=False), GRID), pipette.channels)]
        return self._bodies[pipette.mount]

    def _tip(self, tip) -> np.ndarray:
        """Its middle at 0, 0 and its upper end at 0."""
        key = f"{tip.model} {tip.get_size_z()}"
        if key not in self._tip_shapes:
            shape = None
            if tip.parent is not None:
                shape = shape_of(tip, tip)
            if shape is None or not len(shape):
                self._tip_shapes[key] = cone(tip.get_size_z())
            else:
                self._tip_shapes[key] = points_on(looking(shape, up=False) - np.array([tip.get_size_x() / 2, tip.get_size_y() / 2, tip.get_size_z()]), GRID / 2)
        return self._tip_shapes[key]

    def tool(self, machine, pipette) -> Tool:
        key = (pipette.mount, *sorted(pipette.tips))
        if key not in self._tools:
            from . import speeds
            parts, axes = list(self._body(machine.model, pipette)), []
            for k, tip in pipette.tips.items():
                axes.append((len(parts), 0.0, -9.0 * k, speeds.TIP_OVERLAP - tip.get_size_z()))
                parts.append((f"the tip on nozzle {k + 1}", self._tip(tip) + np.array([0, -9.0 * k, speeds.TIP_OVERLAP])))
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
        steps = np.linspace(0, 1, max(math.ceil(sideways / STEP), 1) + 1) if sideways > 1e-6 else np.array([1.0 if move.end[2] < move.start[2] else 0.0])
        nearest: dict[tuple[str, str], tuple] = {}
        for share in steps:
            x, y, z = (a + (b - a) * share for a, b in zip(move.start, move.end))
            for gap, part, thing, at in self._gaps(tool, x, y, z, taking):
                if (part, thing) not in nearest or gap < nearest[part, thing][0]:
                    nearest[part, thing] = gap, at, share, (x, y, z)
        together: dict[tuple, list] = {}            # what happens to eight tips at once is said once
        for (part, thing), (gap, at, share, where) in sorted(nearest.items(), key=lambda pair: pair[1][0]):
            if judged := self._judge(tool, part, thing, gap, where, taking, pipette):
                kind, why = judged
                together.setdefault((kind, _family(part), thing), []).append((part, gap, at, share, why))
        for (kind, family, thing), those in sorted(together.items(), key=lambda pair: pair[0][0] != "collision"):
            self._found(move, kind, family, thing, those)

    def _judge(self, tool: Tool, part: str, thing: str, gap: float, where, taking, pipette) -> tuple[str, str] | None:
        """What kind of finding it is, and why it is no collision, if there is something to explain. None: nothing to say."""
        is_tip = _family(part) == TIPS
        if gap >= -TOUCH:
            return None if is_tip or gap >= MARGIN else ("touches" if gap <= 0.05 else "very close", "")
        if not any((one, other) == (part, thing) and deep < -TOUCH for deep, one, other, _ in self._gaps(tool.core, *where, taking)):
            return None if is_tip else ("touches", "")
        if is_tip and (why := self._gives_way(part, thing, where, pipette)):
            return "touches", why
        if rule := next((rule for rule in self.known if rule.fits(part, thing) and -gap <= rule.nearest), None):
            return "touches", rule.why
        return "collision", ""

    def _gives_way(self, part: str, thing: str, where, pipette) -> str:
        """A thin tip that goes into its own tube beside the middle slides down the cone and bends; it can also press on the floor a little. And agarose
        is soft. In reality the robot goes on, so this does; but it is said, with the numbers. Empty if it is a real contact."""
        k = int(part.rsplit(" ", 1)[1]) - 1
        x, y, z = where[0], where[1] - 9.0 * k, where[2] - pipette.tip_length
        place = self.world.below(x, y)
        if place is None:
            return ""
        own, aside, low = self.name(place.resource.name), place.aside(x, y), place.bottom - z
        is_tube = place.half[0] > 2
        if is_tube and own == thing and aside + TIP_END <= place.half[0] and low <= PRESS:
            floor = f"ends {low:.1f} mm lower than the floor of the tube is drawn"
            if aside < 0.3:
                return f"The tip presses on the floor: it {floor}"
            return f"The tip slides down the wall of its tube: it goes in {aside:.1f} mm beside the middle" + (f", and {floor}" if low > 0.3 else "")
        if not is_tube and thing.startswith("gel ") and low <= 0:
            return f"Agarose is soft: the tip goes into it at the edge of its well, {abs(x - place.x):.1f} mm in x and {abs(y - place.y):.1f} mm in y beside the middle"
        return ""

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

    def _found(self, move, kind: str, family: str, thing: str, those: list[tuple]) -> None:
        """`those`: (part, gap, at, share, why) for each part of one family, the worst first."""
        _, gap, at, share, why = those[0]
        part, many = _in_words(family, [one[0] for one in those]), len(those) > 1
        corner, zero = self.world.deck.get_absolute_location(), self.world.deck.slot_locations[0]
        place = (corner.x + at[0], corner.y + at[1], corner.z + at[2])
        size = 9.0 if family == TIPS else 14.0
        mine = Box(part, place[0], place[1], place[2] + max(gap, 0) + 15, (size, size, 30.0))
        theirs = Box(thing, place[0], place[1], place[2] - 6, (16.0, 16.0, 12.0))
        stop = 1.0 if kind != "collision" else max(0.0, share - (MARGIN + abs(gap)) / max(move.length, 1e-6))
        finding = Finding(kind, part, thing, place, depth=max(0.0, -gap), gap=max(0.0, gap), when=float(share), stop=stop, boxes=(mine, theirs))
        what = {"collision": f"{part} would go {-gap:.1f} mm into {thing}", "touches": f"{part} touch{'' if many else 'es'} {thing}",
                "very close": f"{part} come{'' if many else 's'} very close to {thing}: {gap:.1f} mm"}[kind]
        text = (f"{what}, at x {at[0] - zero.x:.1f}, y {at[1] - zero.y:.1f}, height {at[2]:.1f} mm, at lab time {clock_text(self.time())}, "
                f"while: {self.during()}" + (f". {why}" if why else ""))
        if (family, thing, kind) not in self._said:
            self._said.add((family, thing, kind))
            said = {"t": round(self.time(), 1), "kind": kind, "part": part, "thing": thing, "gap": round(gap, 2), "step": self.step(), "text": text}
            self.findings.append(finding)
            self.told.append(said)
            self.tell(said)
        if kind == "collision" and self.stop_at_collision:
            raise CollisionAhead(finding, text)

    def text(self, finding: Finding) -> str:
        return self.told[self.findings.index(finding)]["text"]

    def step_of(self, finding: Finding) -> int | None:
        return self.told[self.findings.index(finding)]["step"]


TIPS, NOZZLES = "the tip on nozzle", "nozzle"


def _family(part: str) -> str:
    return next((family for family in (TIPS, NOZZLES) if part.startswith(family + " ")), part)


def _in_words(family: str, parts: list[str]) -> str:
    """the tip on nozzle 3; the tips on nozzles 1 to 8; nozzles 2, 5 and 8"""
    if len(parts) == 1:
        return parts[0]
    numbers = sorted(int(part.rsplit(" ", 1)[1]) for part in parts)
    row = numbers == list(range(numbers[0], numbers[-1] + 1)) and len(numbers) > 2
    listed = f"{numbers[0]} to {numbers[-1]}" if row else ", ".join(map(str, numbers[:-1])) + f" and {numbers[-1]}"
    return f"the tips on nozzles {listed}" if family == TIPS else f"nozzles {listed}"


def clock_text(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02}"


def cone(length: float) -> np.ndarray:
    """A tip without a model: thin below, 5 mm wide above. Its middle at 0, 0 and its upper end at 0."""
    found = []
    for z, radius in ((0, 0.35), (12, 0.9), (22, 1.7), (length - 12, 2.4), (length, 2.7)):
        for r in np.arange(0, radius + GRID, GRID):
            angles = np.linspace(0, 2 * np.pi, max(int(2 * np.pi * r / GRID), 1), endpoint=False)
            found.append(np.stack((r * np.cos(angles), r * np.sin(angles), np.full_like(angles, z - length)), axis=1))
    return np.concatenate(found)


def with_nozzles(name: str, points: np.ndarray, channels: int) -> list[tuple[str, np.ndarray]]:
    """The nozzles are drawn in one piece with the pipette. In the report each has its own name."""
    if name != "the pipette":
        return [(name, points)]
    k = np.round(-points[:, 1] / 9.0).astype(int)
    is_nozzle = (points[:, 2] < NOZZLE_LONG) & (np.hypot(points[:, 0], points[:, 1] + 9.0 * k) < 3) & (k >= 0) & (k < channels)
    return [(name, points[~is_nozzle]), *((f"nozzle {n + 1}", points[is_nozzle & (k == n)]) for n in range(channels))]


def model_parts(model, mount: str) -> list[tuple[str, np.ndarray]]:
    """The drawn parts of the pipette on this mount: name, and its triangles seen from the lower end of the nozzle at the back. The carriage above it
    is not looked at: its cover ends 25 cm over the deck, higher than anything that stands there."""
    end, corner = model.nozzle(mount), model.deck_place
    zero = np.array([end.x + corner.x, end.y + corner.y, end.z + corner.z])
    pipette = model.pipette(mount)
    found = []
    for thing, name in ((pipette, "the pipette"), (pipette.ejector, "the ejector of the pipette"), (model.mounts[mount], "the mount of the pipette")):
        shape = shape_of(thing, model)
        if shape is not None:
            found.append((name, shape - zero))
    return found
