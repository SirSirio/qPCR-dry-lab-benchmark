"""Puts the drawn parts where the calibration of the real robot found them.

The places of the parts come from their drawings, and the points of the protocol from the real robot: the owner has let the tip go into each tube and
well by eye. The two are up to 1.7 mm apart, more and more from the left rack to the right one: printed parts are not exact, and racks are pushed
together by hand. The robot did go to those points and hit the tubes. So for the lab the points are right, and the parts are moved to them:

    a rack and a gel        sideways, by the mean of what stands in it
    a strip and a tube      by the rest, and down until its floor is not above the end of the tip

Nothing is hidden: `Moved` says how far each thing was moved, the command without a viewer prints it, and more than MOST is an error: then a shape
or a place is wrong, and moving would only cover it up.
"""

from dataclasses import dataclass

from pylabrobot.resources import Coordinate, Resource

MOST = 2.5          # mm
END = 0.05          # mm of air between the end of the tip and the floor


@dataclass(frozen=True)
class Moved:
    name: str
    x: float
    y: float
    z: float


def settle(deck: Resource, places: dict, bodies: dict[str, tuple[str, ...]]) -> list[Moved]:
    """`places`: name of a strip, a tube or a lane -> its `Place` in the protocol. `bodies`: a rack or a gel -> the names of what stands in it."""
    corner = deck.slot_locations[0]

    def away(name: str) -> Coordinate:
        place = places[name]
        return place.point + corner - place.wells[0].get_location_wrt(deck, "c", "c", "cavity_bottom")
    moved = []

    def shift(thing: Resource, by: Coordinate) -> None:
        if max(map(abs, (by.x, by.y, by.z))) > MOST:
            raise ValueError(f"{thing.name} is drawn {by.x:.1f}, {by.y:.1f}, {by.z:.1f} mm from its calibrated place. More than {MOST:g} mm is a fault of a shape or a place")
        thing.location += by
        moved.append(Moved(thing.name, round(by.x, 2), round(by.y, 2), round(by.z, 2)))
    for body, names in bodies.items():
        found = [away(name) for name in names]
        x, y = (sum(getattr(one, axis) for one in found) / len(found) for axis in "xy")
        shift(deck.get_resource(body), Coordinate(x, y, 0))
        if body.startswith("gel"):
            continue                    # the wells are holes in one piece of gel: they cannot move alone
        for name in names:
            rest = away(name)
            shift(deck.get_resource(name), Coordinate(rest.x, rest.y, min(rest.z - END, 0)))
    return moved
