"""How the liquid in our wells gets into the picture: as the rings that hamilton_carriers draws. There is one way to draw a level, and it is there.

The numbers in shapes.py are exact. A ring is an outline at one height, and between two rings the wall is straight, so a sphere becomes some rings.
The volume up to each ring is the exact one, and so the level in the picture is right within 0.01 mm.
"""

import math
from typing import List, Tuple

from src.plr_models.hamilton_carriers import Inside as Rings
from src.plr_models.hamilton_carriers import round_inside

from .shapes import Grid, Inside, Sphere

STEPS = 8                   # rings of a half ball
QUARTER = 6                 # so a circle has 24 corners, at the same places as the walls that build.py makes


def for_the_page(inside: Inside) -> dict:
    """What a well needs as `mesh["liquid"]`."""
    rings = _pits(inside) if isinstance(inside.pieces[0], Grid) else round_inside(_profile(inside), inside.middle, inside.floor, QUARTER)
    return {**rings.for_the_page(), "volumes": [round(inside.volume(min(height, inside.rim)), 3) for height, _ in rings.rings]}


def _profile(inside: Inside) -> List[Tuple[float, float]]:
    """(height, radius) from the lowest point to the rim. A flat floor begins with a ring of no size: that closes the liquid from below."""
    found = [(0.0, 0.0)] + [(0.0, r) for r in [inside.pieces[0].radius(0.0)] if r > 0]
    for piece in inside.pieces:
        if isinstance(piece, Sphere):
            heights = [piece.low + (piece.high - piece.low) * (1 - math.cos(math.pi / 2 * k / STEPS)) for k in range(1, STEPS)]
            found += [(height, piece.radius(height)) for height in heights]
        found.append((piece.high, piece.radius(piece.high)))
    return found


def _pits(inside: Inside) -> Rings:
    """A trough with a field of small pits. An outline has one width for each y, so the pits of one row are drawn as one, in the middle of the row and
    as wide as all of them together: the level is right, the place of the last few mL in the picture is not."""
    x0, y0 = inside.middle
    rows = len(inside.pieces[0].y_low)
    rings = []
    for piece in inside.pieces:
        for height in (piece.low, piece.high):
            xs, ys = piece.spans(height)
            half = sum(b - a for a, b in xs) / 2
            if len(ys) == rows:
                line = [point for a, b in ys for point in ((a, 0.0), (a, half), (b, half), (b, 0.0))]
            else:                                           # above the pits: the same number of points along one long side
                (a, b), = ys
                line = [(a, half)] * 2 + [(b, half)] * (4 * rows - 2)
            if not rings:
                rings.append((height, [(y0 + y, 0.0) for y, _ in line]))        # closes it from below
            rings.append((height, [(y0 + y, half) for y, half in line]))
    return Rings(rings, x0, inside.floor)
