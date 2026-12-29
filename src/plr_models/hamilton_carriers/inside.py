"""The true inside of a vessel, and what follows from it: how high a volume stands, and how much is in it up to a height.

    from src.plr_models.hamilton_carriers import inside_of
    inside = inside_of(trough)              # None for a vessel that we have not measured
    inside.height(10_000)                   # uL -> mm above the lowest point of the inside
    inside.volume(10.6)                     # mm -> uL, the way back

No viewer and no Blender is needed. The walls of the 3D model and the liquid in the picture are made from the same outlines, so the
level that one sees is always the level that belongs to the volume. Heights count from the lowest point of the inside, as PyLabRobot's
`liquid_height` and `compute_height_from_volume` do.

An outline is a list of (y, half): at this y the inside reaches from the middle line minus `half` to the middle line plus `half`.
Every outline of a vessel has the same number of points, so two of them can be joined to a wall point by point.
"""

import bisect
import json
import math
from pathlib import Path
from typing import Dict, List, Optional, Tuple

Outline = List[Tuple[float, float]]
Rings = List[Tuple[float, Outline]]
ARC_STEPS = 10              # pieces of the quarter circle at the round end


def _area(outline: Outline) -> float:
    return sum((b[0] - a[0]) * (a[1] + b[1]) for a, b in zip(outline, outline[1:]))


def _between(low: Outline, high: Outline, share: float) -> Outline:
    return [(a[0] + (b[0] - a[0]) * share, a[1] + (b[1] - a[1]) * share) for a, b in zip(low, high)]


def _outline_at(rings: Rings, height: float) -> Outline:
    k = min(bisect.bisect_right([at for at, _ in rings], height), len(rings) - 1)
    (low, a), (high, b) = rings[k - 1], rings[k]
    return _between(a, b, (height - low) / (high - low) if high > low else 1.0)


class Inside:
    """`rings` are pairs (height, outline) from the floor to the rim. Two rings at the same height make a step.

    `middle`: x of the middle line, and `floor`: z of the lowest point of the inside, both in the frame of the vessel.
    `skin`: only for a milky vessel, two rings: its wall from outside, from the height at which the liquid begins to touch it up to the rim. The
    page draws a pale band there up to the level, as one sees it on real polypropylene.
    `bodies`: only if something in the vessel parts the liquid, so that one width for each y does not tell where it is, for example a ridge
    between pits in the floor. Then `rings` tell only how much there is at each height, and `bodies` where: for each part its own (middle, rings).
    All of them fill to the same level. Together they must be as large as `rings`.
    `roughness` of the liquid in the picture, 0 to 1. In many small wells a smooth one mirrors the lamp, and full wells look white.
    `smooth`: a round wall, drawn without edges.
    """

    def __init__(self, rings: Rings, middle: float, floor: float, skin: Optional[Rings] = None,
                 bodies: Optional[List[Tuple[float, Rings]]] = None, roughness: float = 0.08, smooth: bool = False):
        self.rings, self.middle, self.floor, self.skin = rings, middle, floor, skin
        self.bodies, self.roughness, self.smooth = bodies, roughness, smooth
        self._heights = [height for height, _ in rings]
        self._volumes = [0.0]
        for (low, a), (high, b) in zip(rings, rings[1:]):
            # exact for walls that are straight between two outlines
            self._volumes.append(self._volumes[-1] + (high - low) * (_area(a) + 4 * _area(_between(a, b, 0.5)) + _area(b)) / 6)

        self._compare_bodies()

    def _compare_bodies(self) -> None:
        """What is drawn must be what is there."""
        for low, high in zip(self._heights, self._heights[1:]):
            half = (low + high) / 2
            if not self.bodies or high <= low:
                continue
            drawn = sum(_area(_outline_at(rings, half)) for _, rings in self.bodies if rings[0][0] <= half <= rings[-1][0])
            if abs(drawn - self.surface(half)) > 0.002 * self.surface(half):
                raise ValueError(f"at a height of {half:g} mm the bodies have {drawn:.1f} mm2 together, and the vessel has {self.surface(half):.1f}")

    @property
    def rim(self) -> float:
        """mm above the floor of the inside: here it runs over."""
        return self._heights[-1]

    @property
    def brimful(self) -> float:
        """uL up to the rim."""
        return self._volumes[-1]

    def outline(self, height: float) -> Outline:
        """The inside at this height. At a step: the part above it."""
        self._check(height, self.rim, "height", "mm")
        return _outline_at(self.rings, height)

    def surface(self, height: float) -> float:
        """mm2 of the liquid's surface at this height."""
        return _area(self.outline(height))

    def volume(self, height: float) -> float:
        """uL that stand in it up to this height (mm above the lowest point of the inside)."""
        self._check(height, self.rim, "height", "mm")
        k = min(bisect.bisect_right(self._heights, height), len(self.rings) - 1)
        low, a = self.rings[k - 1]
        top, half = self.outline(height), self.outline((low + height) / 2) if height > low else a
        return self._volumes[k - 1] + (height - low) * (_area(a) + 4 * _area(half) + _area(top)) / 6

    def height(self, volume: float) -> float:
        """mm above the lowest point of the inside at which this volume (uL) stands."""
        self._check(volume, self.brimful, "volume", "uL")
        k = max(1, min(bisect.bisect_left(self._volumes, volume), len(self.rings) - 1))
        low, high = self._heights[k - 1], self._heights[k]
        for _ in range(48):                                 # halve the piece until it is thinner than any robot can see
            half = (low + high) / 2
            low, high = (half, high) if self.volume(half) < volume else (low, half)
        return (low + high) / 2

    def width_free(self, height: float, y: float) -> float:
        """mm from wall to wall at this height and at this y (in the frame of the vessel). 0 where a wall stands."""
        points = self.outline(height)
        at = [a[1] + (b[1] - a[1]) * ((y - a[0]) / (b[0] - a[0])) for a, b in zip(points, points[1:]) if a[0] < b[0] and a[0] <= y <= b[0]]
        return 2 * min(at, default=0.0)

    def for_the_page(self) -> dict:
        """What static/hamilton_liquid.js needs to draw the liquid: numbers only, in the frame of the vessel."""
        def short(outline):
            return [[round(y, 4), round(half, 4)] for y, half in outline]

        def all_of(rings):
            return [[round(height, 4), short(outline)] for height, outline in rings]
        told = {"middle": self.middle, "floor": self.floor, "volumes": [round(v, 3) for v in self._volumes], "rings": all_of(self.rings),
                "roughness": self.roughness, "smooth": self.smooth}
        if self.bodies:
            told["bodies"] = [{"middle": round(middle, 4), "rings": all_of(rings)} for middle, rings in self.bodies]
        if self.skin:
            told["skin"] = all_of(self.skin)
        return told

    @staticmethod
    def _check(value: float, most: float, what: str, unit: str) -> None:
        if not 0 <= value <= most + 1e-9:
            raise ValueError(f"a {what} of {value:g} {unit} is not inside this vessel: it goes from 0 to {most:.1f} {unit}")


def trough_60ml(divider: bool = True) -> Inside:
    """Hamilton's 60 mL trough, from the numbers in trough_60ml/spec.json (their sources stand there).

    `divider=False` leaves out the wall in the middle: build.py puts it in as a piece of its own."""
    spec = json.loads((Path(__file__).parent / "trough_60ml" / "spec.json").read_text(encoding="utf-8"))
    v = {feature["what"]: feature["value"] for feature in spec["features"]}
    middle, floor, v_top = v["outer width"] / 2, v["cavity floor"], v["v height"]
    top = v["outer height"] - floor
    rim_from = top - v["rim height"]
    under, over = v["divider bottom"] - floor, v["divider top"] - floor
    straight = v["outer length"] - v["outer width"]         # from the middle of the round end to the flat one, less half a width

    def inner(height):
        """Half the free width. The walls lean outwards, as they must to come out of the mould; the rim is thicker."""
        return v["rim width"] / 2 - v["taper"] * (top - height) - (v["rim wall"] if height > rim_from + 1 else v["wall"])

    def outline(height, ribs, plate):
        """The floor rises to the walls and to the round end alike, but not to the flat back wall."""
        half = inner(height) if height >= v_top else inner(v_top) * height / v_top
        points = [(middle - half * math.cos(math.pi / 2 * k / ARC_STEPS), half * math.sin(math.pi / 2 * k / ARC_STEPS)) for k in range(ARC_STEPS + 1)]
        narrow = min(half, v["ribs half gap"]) if ribs else half
        shut = 0.0 if plate else half
        a, b, c, d = v["ribs from"], v["divider from"], v["divider to"], v["ribs to"]
        if divider:
            points += [(a, half), (a, narrow), (b, narrow), (b, shut), (c, shut), (c, narrow), (d, narrow), (d, half)]
        return points + [(middle + straight + inner(max(height, v_top)), half)]

    reach = v["ribs half gap"] / inner(v_top) * v_top       # here the rising floor meets the ribs
    rings = [(h, outline(h, True, False)) for h in (0.0, reach, v_top, under)]
    rings += [(h, outline(h, True, True)) for h in (under, over)]
    rings += [(h, outline(h, False, False)) for h in (over, rim_from, rim_from + 1.01, top)]
    return Inside(rings, middle, floor, _outside(v, middle, straight, (v_top, top), floor))


def _outside(v: dict, middle: float, straight: float, heights: Tuple[float, float], floor: float) -> Rings:
    """The wall of the trough from outside, a hair before it, at two heights: there the page shows where liquid touches it."""
    rings, r = [], v["back corner radius"]
    for height in heights:
        half = v["rim width"] / 2 - v["taper"] * (v["outer height"] - floor - height) + 0.05
        back = middle + straight + half
        line = [(middle - half * math.cos(math.pi / 2 * k / ARC_STEPS), half * math.sin(math.pi / 2 * k / ARC_STEPS)) for k in range(ARC_STEPS + 1)]
        rings.append((height, line + [(back - r + r * math.sin(math.pi / 6 * k), half - r + r * math.cos(math.pi / 6 * k)) for k in range(4)]))
    return rings


def round_inside(profile: List[Tuple[float, float]], middle: Tuple[float, float], floor: float, steps: int = 8, roughness: float = 0.3) -> Inside:
    """A round vessel, such as a well: `profile` = (height, radius) from the lowest point to the rim, `middle` = x and y in the frame of the vessel.

    Between two entries the wall is straight. A round bottom needs some more of them: see NOTES.md, "Another vessel". The circle is drawn with
    4 x `steps` corners, a hair outside of the true one, so that its surface is exactly that of the true circle.
    """
    turn = math.pi / 2 / steps
    out = math.sqrt(turn / math.sin(turn))
    circle = [(-math.cos(turn * k), math.sin(turn * k)) for k in range(2 * steps + 1)]
    return Inside([(height, [(middle[1] + radius * out * y, radius * out * half) for y, half in circle]) for height, radius in profile], middle[0], floor,
                  roughness=roughness, smooth=True)


_SHAPES: Dict[str, Inside] = {}


def add_shape(model: str, inside: Inside) -> None:
    """From now on `inside_of` knows the vessels with this `model`. How to make one: NOTES.md, "Another vessel"."""
    _SHAPES[model] = inside


def inside_of(resource) -> Optional[Inside]:
    """The measured inside of a PyLabRobot vessel, found by its `model`; None if we have none."""
    return _SHAPES.get(getattr(resource, "model", None))


add_shape("hamilton_1_trough_60mL_Vb", trough_60ml())
