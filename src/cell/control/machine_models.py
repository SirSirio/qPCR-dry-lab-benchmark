"""The 3D models of the machines in the simulated lab: which one each machine has, how it stands, and what of it is solid.

    model = stand_up("tecan", room, tree)       # in the tree, with its tray out and its plate place exactly where the arm goes
    solid_shape("tecan", model)                 # its solid pieces, for the collision check

The models know nothing of our lab, and this file knows nothing of time: see motions.py.
"""

import math

from pylabrobot.resources import Coordinate, Resource

from src.plr_models.a4s_sealer.resource import A4SSealer
from src.plr_models.benchcel_4r.resource import BenchCel4R
from src.plr_models.common.parts import PLATE_LONG, PLATE_SHORT, Machine
from src.plr_models.container_room.pieces import GUIDES
from src.plr_models.cytation5.resource import Cytation5
from src.plr_models.cytomat.resource import CytomatC425, CytomatC450
from src.plr_models.intellixcap96.resource import IntelliXcap96
from src.plr_models.liconic_stx44.resource import LiconicSTX44
from src.plr_models.microspin.resource import MicroSpinModel
from src.plr_models.tecan_infinite.resource import InfiniteMPlex

from ..rooms import machines
from ..rooms.room import Room

MODELS = {"incubator": CytomatC450, "cold": CytomatC425, "centrifuge": MicroSpinModel, "camera_reader": Cytation5, "tecan": InfiniteMPlex,
          "sealer": A4SSealer, "capper": IntelliXcap96, "freezer": LiconicSTX44, "stacker": BenchCel4R}
TRAYS = {               # machine -> how far its tray is out, 0 to 1. The door or flap in front of it goes along
    "camera_reader": lambda model, out: model.carrier.open_to(out),
    "tecan": lambda model, out: model.move_tray(out),
    "sealer": lambda model, out: model.tray.open_to(out),
    "capper": lambda model, out: (model.door.open_to(min(3 * out, 1)), model.tray.open_to(max((3 * out - 1) / 2, 0)))}


def stand_up(machine: str, room: Room, parent: Resource, name: str | None = None) -> Machine:
    """A model at its place in the room. `parent` has its corner in the corner of the room."""
    model = MODELS[machine](name or machine)
    if machine in TRAYS:
        TRAYS[machine](model, 1)
    model.rotate_to(z=machines.turn_of(machine, room.version))
    parent.assign_child_resource(model, Coordinate.zero())
    spot = room.spot(machines.STANDS[machine].place)
    if machine == "stacker":                    # its robot brings the plate to a nest that belongs to the room
        model.location = Coordinate(*machines.corner_of(machine, room.version, {"x": spot.x, "y": spot.y, "seat": spot.seat}))
    else:
        plate = model.nests[machines.STANDS[machine].nest].get_absolute_location("c", "c", "b")
        model.location = Coordinate(spot.x - plate.x, spot.y - plate.y, spot.seat - plate.z)
    return model


# ---- solid shapes, only for the collision check. All numbers: mm in the frame of the machine, x0, y0, z0, x1, y1, z1

BODIES = {              # the housing. The arm reaches into none of them, so they need no opening; except the centrifuge
    "incubator": {"cabinet": (0, 0, 0, 572, 511, 905)},
    "cold": {"cabinet": (0, 0, 0, 572, 511, 905)},
    "centrifuge": {"base": (0, 0, 0, 400, 400, 220), "back": (0, 218, 0, 400, 400, 381)},
    "camera_reader": {"housing": (0, 0, 0, 416, 514, 445)},
    "tecan": {"housing": (0, 0, 0, 425, 457, 253)},
    "sealer": {"housing": (0, 0, 0, 230, 507, 276)},
    "capper": {"housing": (0, 0, 0, 256, 464, 340)},
    "freezer": {"base": (0, 0, 0, 485, 541, 390), "cabinet": (0, 0, 390, 485, 440, 1223)},
    "stacker": {"housing": (0, 0, 0, 864, 214, 1260), "cable flap": (-11, 138, 192, 0, 201, 241)}}
STATION = {             # Cytomat: table in src/plr_models/cytomat/NOTES.md
    "corner of the station 1": (203, 545, 207, 222.6, 565, 217), "corner of the station 2": (282.4, 545, 207, 302, 565, 217),
    "corner of the station 3": (203, 667, 207, 222.6, 687, 217), "corner of the station 4": (282.4, 667, 207, 302, 687, 217),
    "platform of the station": (214.5, 511, 60, 290.5, 675, 207), "foot of the station": (188, 511, 60, 318, 527, 207),
    "gate cover, sides": (90.5, 511, 297.4, 367, 571.5, 473.3), "gate frame": (91.5, 511, 160, 366, 540, 303),
    "plugs": (480, 511, 164, 544, 551, 603)}
AROUND_THE_PLACE = {    # until spec.json of the model has a list `solid`: then that one counts
    "incubator": STATION, "cold": STATION,
    "camera_reader": {      # cytation-report: carrier out
        "carrier": (181, -135, 170, 291, 0, 189), "edge of the carrier, left": (181, -135, 189, 193, -32, 192),
        "edge of the carrier, right": (279, -135, 189, 291, -32, 192), "edge of the carrier, front": (181, -135, 189, 291, -131.5, 192),
        "rail of the carrier, left": (181, -32, 189, 191.5, 0, 202.4), "rail of the carrier, right": (280.5, -32, 189, 291, 0, 202.4),
        "open flap": (164.5, -55, 143, 308, 0, 183)},
    "freezer": {            # table in its NOTES.md
        "gate cover": (95, 440, 655, 419, 474, 1143), "transfer plate": (208, 476, 988, 282, 608, 1000),
        "arm of the transfer plate": (208, 476, 895, 282, 600, 905), "post of the transfer plate": (228, 476, 905, 262, 600, 988),
        "end pad 1": (208, 605, 1000, 215, 610, 1003), "end pad 2": (275, 605, 1000, 282, 610, 1003),
        "side guide 1": (198, 502, 1000, 208, 512, 1004), "side guide 2": (282, 502, 1000, 292, 512, 1004),
        "side guide 3": (198, 572, 1000, 208, 582, 1004), "side guide 4": (282, 572, 1000, 292, 582, 1004)}}
SHUT_DOOR = "shut door"
LEG = 19                # mm, one leg of a corner guide: `guides` in container_room/build.py
PLAY = 0.4              # mm between a plate and the corners around it


def without_the_plate(box: tuple, x: float, y: float, seat: float, along_y: bool = False) -> list[tuple]:
    """A rim or a corner piece is listed as one box, and the plate stands inside it. So the box is cut in up to five:
    under the plate it ends at the seat, and around it stay up to four strips. x, y: the middle of the plate."""
    half_x, half_y = (PLATE_LONG / 2 + PLAY, PLATE_SHORT / 2 + PLAY)[::-1 if along_y else 1]
    x0, y0, z0, x1, y1, z1 = box
    left, right, front, back = max(x0, x - half_x), min(x1, x + half_x), max(y0, y - half_y), min(y1, y + half_y)
    if left >= right or front >= back or not z0 < seat + 0.01 < z1:
        return [box]
    parts = [(left, front, z0, right, back, seat), (x0, y0, z0, left, y1, z1), (right, y0, z0, x1, y1, z1),
             (left, y0, z0, right, front, z1), (left, back, z0, right, y1, z1)]
    return [part for part in parts if all(b - a > 0.01 for a, b in zip(part[:3], part[3:]))]


def corner_guides(place: str, spot, along_y: bool = False) -> dict[str, tuple]:
    """The four corner pieces around a plate on a shelf or a nest of the room, as x, y, z, width, depth, height."""
    wide, deep, high = GUIDES
    if along_y:
        wide, deep = deep, wide
    pieces = {}
    for k, (sx, sy) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1)), 1):
        (x0, x1), (y0, y1) = (sorted((c + s * size / 2, c + s * (size / 2 - LEG))) for c, s, size in ((spot.x, sx, wide), (spot.y, sy, deep)))
        for n, (*low, xx, yy, zz) in enumerate(without_the_plate((x0, y0, spot.seat, x1, y1, spot.seat + high), spot.x, spot.y, spot.seat, along_y)):
            pieces[f"guides of {place}, corner {k}{'ab'[n] if n else ''}"] = (*low, xx - low[0], yy - low[1], zz - low[2])
    return pieces


def solid_shape(machine: str, model: Machine) -> dict[str, tuple]:
    """What the arm could hit: name of the piece -> box. The tray counts as out all the time: whoever wants to pass must know that it can come."""
    shape, pieces = dict(BODIES[machine]), []
    if machine != "stacker":
        place, nest = machines.plate_place(machine), machines.STANDS[machine].nest
        lies = next(entry for entry in model.spec["hand_over"] if entry["name"] == nest).get("turn", 0) % 180 == 90
    listed = [(entry["what"], tuple(entry["box"])) for entry in model.spec.get("solid", ())]
    for what, box in listed or AROUND_THE_PLACE.get(machine, {}).items():
        pieces += [(what, box)] if machine == "stacker" else [(what, part) for part in without_the_plate(box, *place, lies)]
    for what, box in pieces:
        name = next(name for name in (what, *(f"{what} {k}" for k in range(2, 99))) if name not in shape)
        shape[name] = box
    if machine == "sealer":                     # the film roll stands out behind and above
        roll = model.film_roll
        low = roll.location
        shape["film roll"] = (low.x, low.y, low.z, low.x + roll.get_size_x(), low.y + roll.get_size_y(), low.z + roll.get_size_z())
    if machine == "centrifuge":
        for side in ("left", "right"):
            shape |= _follow_the_round_body(f"housing {side} of the opening", shape.pop(f"housing {side} of the opening"))
        # in the opening, from the lip up to the roof and in to the axle
        shape[SHUT_DOOR] = (113, 0, 261, 287, 175, 376)
    return shape


def _follow_the_round_body(what: str, box: tuple, r: float = 200) -> dict[str, tuple]:
    """The centrifuge is round, seen from above, and its list has square boxes: their front corners are thin air, where the forearm passes.
    So such a box is cut into slices, and each one is as wide as the body there."""
    x0, _, z0, x1, y1, z1 = box
    inner = max(r - x1, x0 - r)                                     # from the axis to the opening
    first = r - math.sqrt(r ** 2 - inner ** 2)                      # here the round front meets the side of the opening
    steps, pieces = (first, 35, 60, 90, y1), {}
    for k, (near, far) in enumerate(zip(steps, steps[1:]), 1):
        out = math.sqrt(r ** 2 - (r - far) ** 2)
        pieces[f"{what} {k}"] = (r - out, near, z0, x1, far, z1) if x0 < r else (x0, near, z0, r + out, far, z1)
    return pieces
