"""Maps of heights: all that stands on the deck as seen from above, and the pipette as seen from below. For the check of the ways, clearance.py.

A map has a square of 0.25 mm for each place. For the deck it says how high the highest surface is: a tube is then a hole with the shape of its
inside, and a gel well a slot. For the pipette with its nozzles and tips it says how low the lowest surface is. Both come from the 3D models, so what
is drawn is what is checked. The two sides of each model are worked out once and kept beside this program: shapes/.
"""

import copy
import math
import pathlib
from dataclasses import dataclass, field

import numpy as np
from pylabrobot.resources import Container, Resource, TipRack, TipSpot, Trash

from . import shapes

GRID = 0.25             # mm
TOUCH = 0.5             # mm: so deep two things may overlap, from above or from the side, and still only touch. A calibration is not more exact
HOLE = 3.2              # mm: half the width of the hole in a tip rack
NOZZLE_LONG = 11.0      # mm: what is higher belongs to the housing
FAR_UP = 1e6
MILLIMETRES = {"m": 1000.0, "cm": 10.0, "mm": 1.0}


# ---- one model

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


_sides: dict[tuple[str, bool], np.ndarray] = {}


def side(path: str, up: bool) -> np.ndarray:
    """One point for each square of a model, in mm in its own frame: the highest one, or the lowest one. It is read from the disk if it is there."""
    if (path, up) not in _sides:
        kept = shapes.kept_side(path, up)
        if kept is None:
            kept = work_out(path, up)
        _sides[path, up] = kept
    return _sides[path, up]


def work_out(path: str, up: bool) -> np.ndarray:
    shape = looking(shapes.triangles(path) * MILLIMETRES["m"], up)
    return highest(points_on(shape, GRID)) if up else lowest(points_on(shape, GRID))


def lowest(points: np.ndarray) -> np.ndarray:
    turned = highest(points * (1, 1, -1))
    return turned * (1, 1, -1)


def mesh_of(resource: Resource) -> str | None:
    """The file that the viewer draws for it; None if there is none, or if it is not a model as we make them: metres, z up."""
    mesh = getattr(resource, "mesh", None) or package_mesh(resource)
    if not isinstance(mesh, dict) or "path" not in mesh or mesh.get("units", "mm") != "m" or mesh.get("up", "Y") != "Z":
        return None
    return str(mesh["path"])


def is_upright(resource: Resource) -> bool:
    turned = resource.get_absolute_rotation()
    return all(abs(angle) < 0.01 for angle in (turned.x, turned.y, turned.z))


def package_mesh(resource: Resource) -> dict | None:
    """PyLabRobot draws a resource with a file of its own package when it has one with the name of the model."""
    from pylabrobot.visualizer3D.server import FILTER_SUFFIX, PACKAGE_ROOT, _models_on_disk
    known, name = _models_on_disk(PACKAGE_ROOT), str(resource.model or "")
    path = known.get(name) or (known.get(name[:-len(FILTER_SUFFIX)]) if name.endswith(FILTER_SUFFIX) else None)
    return {"path": path, "units": "m", "up": "Z"} if path else None


# ---- maps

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
        """The upper side of its model, on the deck."""
        path = mesh_of(thing)
        if path is None:
            return None
        if not is_upright(thing):
            raise NotImplementedError(f"{thing.name} does not stand upright: the check of the ways knows it only from above")
        corner = thing.get_location_wrt(self.deck)
        return side(path, up=True) + np.array([corner.x, corner.y, corner.z])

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
        across, along = (slice(math.ceil(a / GRID), math.floor(b / GRID) + 1) for a, b in ((low.x, high.x), (low.y, high.y)))
        return across, along, low.z, high.z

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
    """The lower side of the pipette on this mount: the name of each part, and its points seen from the lower end of the nozzle at the back. The
    carriage above it is not looked at: its cover ends 25 cm over the deck, higher than anything that stands there."""
    end, corner = model.nozzle(mount), model.deck_place
    zero = np.array([end.x + corner.x, end.y + corner.y, end.z + corner.z])
    pipette = model.pipette(mount)
    found = []
    for thing, name in ((pipette, "the pipette"), (pipette.ejector, "the ejector of the pipette"), (model.mounts[mount], "the mount of the pipette")):
        at = thing.get_location_wrt(model)
        found.append((name, side(mesh_of(thing), up=False) + np.array([at.x, at.y, at.z]) - zero))
    return found


def tip_shape(tip) -> np.ndarray:
    """The lower side of a tip: its middle at 0, 0 and its upper end at 0."""
    path = mesh_of(tip)
    if path is None or not pathlib.Path(path).is_file():
        return cone(tip.get_size_z())
    fine = points_on(looking(shapes.triangles(path) * MILLIMETRES["m"], up=False), GRID / 2)
    return fine - np.array([tip.get_size_x() / 2, tip.get_size_y() / 2, tip.get_size_z()])
