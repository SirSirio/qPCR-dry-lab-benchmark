"""The true inside of a well, and what follows from it: how high a volume stands, how much is in it up to a height, how much room a tip has.

    inside.height(50)           # uL -> mm above the lowest point of the inside
    inside.volume(1.57)         # mm -> uL, the way back
    inside.room(1.0, x, y)      # mm from this place to the nearest wall, at this height

An inside is a pile of pieces, from the lowest point to the rim:

    Cone      a round piece with straight walls. The same radius below and above makes a cylinder
    Sphere    a round piece out of a sphere, for a U bottom and for the rounded tip of a V
    Grid      rectangles side by side, with sloping walls: a box, a pyramid, or the 96 small pits in the floor of a trough plate

The size of the surface of each of them is a polynomial of second degree in the height. So Simpson's rule gives the volume exactly, without
any step width. No viewer, no Blender and no PyLabRobot is needed here.
"""

import bisect
import math
from dataclasses import dataclass
from typing import List, Sequence, Tuple

Span = Tuple[float, float]


@dataclass(frozen=True)
class Cone:
    low: float
    high: float
    r_low: float
    r_high: float

    def radius(self, height: float) -> float:
        return self.r_low + (self.r_high - self.r_low) * (height - self.low) / (self.high - self.low)

    def surface(self, height: float) -> float:
        return math.pi * self.radius(height) ** 2

    def room(self, height: float, x: float, y: float) -> float:
        return self.radius(height) - math.hypot(x, y)

    def for_the_page(self) -> dict:
        return {"cone": [self.r_low, self.r_high]}


@dataclass(frozen=True)
class Sphere:
    low: float
    high: float
    r: float                # of the sphere
    middle: float           # height of its middle

    def radius(self, height: float) -> float:
        return math.sqrt(max(0.0, self.r ** 2 - (height - self.middle) ** 2))

    surface, room = Cone.surface, Cone.room

    def for_the_page(self) -> dict:
        return {"sphere": [self.r, self.middle]}


@dataclass(frozen=True)
class Grid:
    """`x_low` are the spans (from, to) of the rectangles in x at the lower end, `x_high` at the upper end; the same in y. Every x with every y."""
    low: float
    high: float
    x_low: Tuple[Span, ...]
    x_high: Tuple[Span, ...]
    y_low: Tuple[Span, ...]
    y_high: Tuple[Span, ...]

    def spans(self, height: float) -> Tuple[List[Span], List[Span]]:
        share = (height - self.low) / (self.high - self.low)
        return tuple([(a + (c - a) * share, b + (d - b) * share) for (a, b), (c, d) in zip(low, high)]
                     for low, high in ((self.x_low, self.x_high), (self.y_low, self.y_high)))

    def surface(self, height: float) -> float:
        xs, ys = self.spans(height)
        return sum(b - a for a, b in xs) * sum(b - a for a, b in ys)

    def room(self, height: float, x: float, y: float) -> float:
        return min(max(min(at - a, b - at) for a, b in spans) for at, spans in zip((x, y), self.spans(height)))

    def for_the_page(self) -> dict:
        return {"x": [self.x_low, self.x_high], "y": [self.y_low, self.y_high]}


class Inside:
    """`floor`: how high the lowest point of the inside lies above the bottom of PyLabRobot's box of the well.
    `middle`: x and y of the real well in that box. Where PyLabRobot is right, it is the middle of the box."""

    def __init__(self, pieces: Sequence, floor: float, middle: Tuple[float, float]):
        self.pieces, self.floor, self.middle = tuple(pieces), floor, middle
        for below, above in zip(self.pieces, self.pieces[1:]):
            assert math.isclose(below.high, above.low, abs_tol=1e-9), f"there is a gap at {below.high} mm"
        self._volumes = [0.0]
        for piece in self.pieces:
            self._volumes.append(self._volumes[-1] + _between(piece, piece.high))
        self._tops = [piece.high for piece in self.pieces]

    @property
    def rim(self) -> float:
        """mm above the lowest point: here it runs over."""
        return self._tops[-1]

    @property
    def brimful(self) -> float:
        """uL up to the rim."""
        return self._volumes[-1]

    def _piece(self, height: float) -> int:
        self._check(height, self.rim, "height", "mm")
        return min(bisect.bisect_right(self._tops, height), len(self.pieces) - 1)       # at a step: the piece above it

    def surface(self, height: float) -> float:
        """mm2 of the liquid's surface at this height."""
        return self.pieces[self._piece(height)].surface(height)

    def volume(self, height: float) -> float:
        """uL that stand in it up to this height."""
        k = self._piece(height)
        return self._volumes[k] + _between(self.pieces[k], height)

    def height(self, volume: float) -> float:
        """mm above the lowest point of the inside at which this volume (uL) stands."""
        self._check(volume, self.brimful, "volume", "uL")
        k = min(max(0, bisect.bisect_left(self._volumes, volume) - 1), len(self.pieces) - 1)
        piece, rest = self.pieces[k], volume - self._volumes[k]
        low, high = piece.low, piece.high
        for _ in range(60):                                 # halve it until the computer knows no number between the two
            half = (low + high) / 2
            low, high = (half, high) if _between(piece, half) < rest else (low, half)
        return (low + high) / 2

    def room(self, height: float, x: float = 0.0, y: float = 0.0) -> float:
        """mm from this place to the nearest wall, level with it. x and y count from the middle of the real well. Below 0: in the wall."""
        return self.pieces[self._piece(height)].room(height, x, y)

    def for_the_page(self) -> dict:
        """What static/well_liquid.js needs to draw the liquid: only numbers."""
        return {"middle": list(self.middle), "floor": self.floor, "volumes": self._volumes,
                "pieces": [{"low": piece.low, "high": piece.high, **piece.for_the_page()} for piece in self.pieces]}

    @staticmethod
    def _check(value: float, most: float, what: str, unit: str) -> None:
        if not 0 <= value <= most + 1e-9:
            raise ValueError(f"a {what} of {value:g} {unit} is not inside this well: it goes from 0 to {most:.6g} {unit}")


def _between(piece, height: float) -> float:
    """uL in this piece, from its lower end to `height`."""
    return (height - piece.low) / 6 * (piece.surface(piece.low) + 4 * piece.surface((piece.low + height) / 2) + piece.surface(height))


def piled(numbers: Sequence[Sequence]) -> list:
    """Pieces from the lists in a spec.json: ["cone", from, to, diameter below, diameter above], ["sphere", from, to, radius, height of its middle]."""
    return [Cone(low, high, a / 2, b / 2) if kind == "cone" else Sphere(low, high, a, b) for kind, low, high, a, b in numbers]


def trough_with_pits(depth: float, top: Span, bottom: Span, pit_depth: float, pit: float, pit_floor: float, pitch: float, count: Tuple[int, int]) -> list:
    """A rectangular trough whose floor is a field of small pyramids that stand on their heads. Those at the edge are cut by the walls.

    `top` and `bottom` are its length and width at the rim and just above the pits; x and y count from its middle."""
    def spans(height, axis):
        half, wall = (pit_floor + (pit - pit_floor) * height / pit_depth) / 2, bottom[axis] / 2
        middles = [(k - (count[axis] - 1) / 2) * pitch for k in range(count[axis])]
        return tuple((max(m - half, -wall), min(m + half, wall)) for m in middles)

    # between two of these heights every wall is straight: where a pit at the edge meets the wall of the trough there is a bend
    bends = {0.0, pit_depth}
    for axis in (0, 1):
        half = bottom[axis] / 2 - (count[axis] - 1) / 2 * pitch
        bends.add(min(pit_depth, max(0.0, (2 * half - pit_floor) / (pit - pit_floor) * pit_depth)))
    heights = sorted(bends)
    pits = [Grid(low, high, spans(low, 0), spans(high, 0), spans(low, 1), spans(high, 1)) for low, high in zip(heights, heights[1:])]
    (a, b), (c, d) = ([(-size / 2, size / 2) for size in sizes] for sizes in (bottom, top))
    return [*pits, Grid(pit_depth, depth, (a,), (c,), (b,), (d,))]
