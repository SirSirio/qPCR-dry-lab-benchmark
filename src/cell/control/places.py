"""The names of places, as the control program uses them. The room itself is in rooms/room.py.

    "incubator"                 the shelf outside the incubator, where the arm takes and brings plates
    "incubator.slot7"           inside it. Only the machine itself reaches this; the same for "cold"
    "tecan.inside", "freezer.slot3", "robot.deck1"      inside other machines
    "arm"                       between the jaws
    "gone"                      thrown into the waste bin
    "lost"                      only in "uncertain: tecan or lost": nobody knows where
"""

import re

from ..rooms.room import Room, UnknownPlace

STORES = ("incubator", "cold")          # they keep plates in slots and hand them out themselves
SLOTS = range(1, 33)
NUMBERED = {"incubator.slot": len(SLOTS), "cold.slot": len(SLOTS),
            "freezer.slot": 44, "robot.deck": 5, "stacker.stack": 20}      # estimates, see standins.py
INNER_PLACES = [f"{name}{k}" for name, count in NUMBERED.items() for k in range(1, count + 1)] \
    + [f"{machine}.inside" for machine in ("camera_reader", "tecan", "sealer", "capper")]
_INSIDE = re.compile(r"(\w+)\.(inside|(slot|deck|stack)[1-9]\d*)")


class PlaceError(ValueError):
    """This cannot be done with this plate or this place."""


class Blocked(PlaceError):
    """The reason is an earlier error of a machine, not a mistake in the experiment. A person has to look first."""


def hand_over(place: str) -> str:
    """Where the arm takes a plate that is at `place`: "incubator.slot7" -> "incubator"."""
    machine = place.split(".")[0]
    return machine if machine in STORES else place


def is_bucket(place: str) -> bool:
    return place.startswith("centrifuge.")


def is_inside(place: str) -> bool:
    """Inside a machine, where the arm cannot reach."""
    return bool(_INSIDE.fullmatch(place))


def room_place(room: Room, place: str) -> str:
    """The one name of a place that an experiment may use; PlaceError with all names if there is none."""
    try:
        return room.canonical(place)
    except UnknownPlace as error:
        raise PlaceError(str(error)) from None


def any_place(room: Room, place: str) -> str:
    """Like `room_place`, but places inside machines are allowed too, and "waste" becomes "gone"."""
    machines = {name.split(".")[0] for name in room.places()}
    if is_inside(place) and place.split(".")[0] in machines:
        return place
    name = "gone" if place == "gone" else room_place(room, place)
    return "gone" if name == "waste" else name


def start_places(room: Room, plates: dict[str, str]) -> dict[str, str]:
    """The exact place of every plate at the start.

    A plate that starts in "incubator" or "cold" gets the lowest free slot, in the order of the dict:
    {"P1": "incubator", "P2": "incubator"} -> {"P1": "incubator.slot1", "P2": "incubator.slot2"}
    Whoever puts the real plates in must use this function too, so that both sides agree.
    """
    named = {any_place(room, place) for place in plates.values()}
    found: dict[str, str] = {}
    for plate, place in plates.items():
        place = any_place(room, place)
        if place in STORES:
            taken = named | set(found.values())
            free = [f"{place}.slot{k}" for k in SLOTS if f"{place}.slot{k}" not in taken]
            if not free:
                raise PlaceError(f"{plate} cannot start in {place}: all {len(SLOTS)} slots are full")
            place = free[0]
        elif is_inside(place) and place not in INNER_PLACES:
            numbered = [f"{name}1 to {name}{count}" for name, count in NUMBERED.items()]
            raise PlaceError(f"{plate} cannot start at {place}: there is no place {place!r}. Places inside machines: "
                             + ", ".join(numbered + INNER_PLACES[sum(NUMBERED.values()):]))
        if place != "gone" and (other := next((name for name, there in found.items() if there == place), None)):
            raise PlaceError(f"{plate} cannot start at {place}: {other} is there")
        found[plate] = place
    return found
