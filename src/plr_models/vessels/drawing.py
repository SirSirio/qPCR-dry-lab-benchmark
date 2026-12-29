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
    """(height, radius) from the lowest point to the rim."""
    found = [(0.0, inside.pieces[0].radius(0.0))]
    for piece in inside.pieces:
        if isinstance(piece, Sphere):
            heights = [piece.low + (piece.high - piece.low) * (1 - math.cos(math.pi / 2 * k / STEPS)) for k in range(1, STEPS)]
            found += [(height, piece.radius(height)) for height in heights]
        found.append((piece.high, piece.radius(piece.high)))
    return found


def _pits(inside: Inside) -> Rings:
    """A trough with a field of small pits: each pit is a body of its own, and what stands above their ridges is one more."""
    x0, y0 = inside.middle
    pits, above = inside.pieces[:-1], inside.pieces[-1]

    def level(piece, height):                               # how much there is at this height, as one rectangle
        half, long = (sum(b - a for a, b in spans) / 2 for spans in piece.spans(height))
        return height, [(y0 - long, half), (y0 + long, half)]

    def at(piece, height, column, row):                     # one pit, or what is above all of them
        (a, b), (c, d) = (spans[k] for spans, k in zip(piece.spans(height), (column, row)))
        return (a + b) / 2, (height, [(y0 + c, (b - a) / 2), (y0 + d, (b - a) / 2)])

    def body(pieces, column, row):
        found = [at(pieces[0], pieces[0].low, column, row)] + [at(piece, piece.high, column, row) for piece in pieces]
        middles = [middle for middle, _ in found]           # the wall of the trough cuts the outer pits: so their middle wanders by 0.3 mm
        return x0 + (min(middles) + max(middles)) / 2, [ring for _, ring in found]

    columns, rows = len(pits[0].x_low), len(pits[0].y_low)
    bodies = [body(pits, column, row) for column in range(columns) for row in range(rows)] + [body([above], 0, 0)]
    rings = [level(piece, height) for piece in inside.pieces for height in (piece.low, piece.high)]
    return Rings(rings, x0, inside.floor, bodies=bodies, roughness=0.3)          # as in the wells: a smooth one mirrors the lamp
