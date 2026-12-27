"""Where each machine must stand, so that its own plate place lies where the arm goes.

The layout of the room was drawn before we knew the machines well. The 3D models (src/plr_models) are measured, and with them
several plate places turned out to be up to 73 mm from where the drawing had them. The ways of the arm are checked, so they stay:
the machine moves instead, and its shelf, table or frame with it. All numbers come from the spec.json of the model, so after a
correction of a model nobody has to type a new one: run `python -m src.cell.rooms.export`, then src/plr_models/container_room/build.py.

This file only reads JSON. The program puts the models themselves with `turn_of` and the plate place, see control/machines.py.
"""

import json
import math
import pathlib
from dataclasses import dataclass

MODELS = pathlib.Path(__file__).resolve().parents[2] / "plr_models"
STACKER_REACH, STACKER_SEAT = 140, 280      # mm: from the stacker's side to the middle of the plate, and from its feet to the plate.
#                                             Its arms are level for a seat of 267 to 372 mm, and reach 153 mm there: 13 mm to spare


@dataclass(frozen=True)
class Stand:
    """`box`: the machine's name in the room files. `turn`: degrees, seen from above, against the drawing of the model."""
    place: str
    folder: str
    nest: str
    box: str
    turn: int = 0


STANDS = {
    "incubator": Stand("incubator", "cytomat", "station", "cytomat_warm"),
    "cold": Stand("cold", "cytomat/c425", "station", "cytomat_cold"),
    "centrifuge": Stand("centrifuge.bucket1", "microspin", "plate_1", "microspin", 180),
    "camera_reader": Stand("camera_reader", "cytation5", "plate", "cytation5"),
    "tecan": Stand("tecan", "tecan_infinite", "plate", "tecan"),
    "sealer": Stand("sealer", "a4s_sealer", "plate_on_adapter", "sealer", 90),
    "capper": Stand("capper", "intellixcap96", "rack", "intellixcap", 180),
    "freezer": Stand("freezer", "liconic_stx44", "transfer", "freezer"),
    "stacker": Stand("stacker", "benchcel_4r", "", "benchcel"),
}


def turn_of(machine: str, version: str) -> int:
    """In room F the picture reader stands beside the pipetting robot and looks along the room."""
    return 90 if (machine, version) == ("camera_reader", "f") else STANDS[machine].turn


def spec_of(machine: str) -> dict:
    return json.loads((MODELS / STANDS[machine].folder / "spec.json").read_text(encoding="utf-8"))


def plate_place(machine: str) -> tuple[float, float, float]:
    """The middle of the underside of a plate at the hand-over place, in the frame of the machine. A tray is out."""
    spec = spec_of(machine)
    if machine == "stacker":                    # its robot has no fixed place: we choose one within its reach
        line = next(feature["value"] for feature in spec["features"] if feature["what"] == "centre line from front")
        return -STACKER_REACH, line, STACKER_SEAT
    nest = next(entry for entry in spec["hand_over"] if entry["name"] == STANDS[machine].nest)
    x, y, z = nest["at"]
    for motion in spec["motions"]:
        if motion["part"] == nest.get("on") and motion["kind"] == "slide":
            way = motion["to"] - motion.get("drawn_at", motion["from"])
            x, y, z = (at + way * axis for at, axis in zip((x, y, z), _direction(motion["axis"])))
    return x, y, z


def _direction(axis) -> tuple:
    if not isinstance(axis, str):
        return tuple(axis)
    return tuple((-1 if axis.startswith("-") else 1) * (letter == axis[-1]) for letter in "xyz")


def turned(x: float, y: float, turn: int) -> tuple[float, float]:
    """The point (x, y) after a turn by 0, 90, 180 or 270 degrees about the corner of the machine."""
    c, s = round(math.cos(math.radians(turn))), round(math.sin(math.radians(turn)))
    return c * x - s * y, s * x + c * y


def box_in_the_room(corner: tuple, turn: int, low: tuple, high: tuple) -> list[float]:
    """A box of a machine (two opposite corners in its own frame) as x, y, z, width, depth, height in the room."""
    ends = [turned(x, y, turn) for x, y in (low[:2], high[:2])]
    (x0, x1), (y0, y1) = (sorted(values) for values in zip(*ends))
    return [round(v, 2) for v in (corner[0] + x0, corner[1] + y0, corner[2] + low[2], x1 - x0, y1 - y0, high[2] - low[2])]


def corner_of(machine: str, version: str, spot: dict) -> tuple[float, float, float]:
    """Where the machine's own corner (left, front, bottom) must be in the room."""
    x, y, z = plate_place(machine)
    x, y = turned(x, y, turn_of(machine, version))
    return spot["x"] - x, spot["y"] - y, spot["seat"] - z


TRAYS = ("sealer_tray", "tecan_tray", "cytation5_tray", "reader_tray", "intellixcap_tray")


def fit(version: str, spots: dict, boxes: dict) -> dict:
    """The boxes of the drawing with every machine at its true place, and with all that carries it.

    The trays are left out: they are parts of the models. A shelf ends less than 1 mm below the feet of its machine, at a whole mm.
    """
    corners = {machine: corner_of(machine, version, spots[stand.place]) for machine, stand in STANDS.items()}
    new = {name: list(box) for name, box in boxes.items() if name not in (*TRAYS, "freezer_base")}      # the freezer has its own base
    for machine, stand in STANDS.items():
        new[stand.box] = box_in_the_room(corners[machine], turn_of(machine, version), (0, 0, 0), spec_of(machine)["size"])
    feet = {machine: math.floor(z + 1e-6) for machine, (_, _, z) in corners.items()}

    def carry(machine: str, name: str, called: str = "") -> None:
        """This shelf goes up or down until it carries the machine. It keeps its thickness. Shelves are called by their height."""
        box = new.pop(name)
        box[2] = feet[machine] - box[5]
        new[f"{called}{feet[machine]}" if called else name] = box

    carry("sealer", "rackA_shelf900", "rackA_shelf")
    carry("capper", "rackB_shelf1000", "rackB_shelf")
    carry("centrifuge", "microspin_frame")
    frame, body = new["microspin_frame"], new["microspin"]
    frame[0], frame[1] = body[0] + (body[3] - frame[3]) / 2, body[1] + body[4] - frame[4]       # both end at the same line in front
    carry("stacker", "benchcel_table")
    new["benchcel_table"][:2] = new["benchcel"][:2]
    _carry_the_cytomats(new)
    if version == "g":
        carry("camera_reader", "rackC_shelf900", "rackC_shelf")
        carry("tecan", "rackC_shelf400", "rackC_shelf")
    else:
        carry("tecan", "rackD_shelf900", "rackD_shelf")
        _make_room_beside_the_tecan(new)
        carry("camera_reader", "reader_table")
        for k in range(4):
            new[f"reader_leg{k}"][5] = new["reader_table"][2]
    return new


def _carry_the_cytomats(boxes: dict) -> None:
    """Skid, shelf and posts go along. The right post at the back would then stand in the freezer: so it goes behind the cabinet,
    beside its plugs, and the shelf reaches back to it."""
    left, front, _, wide, deep, _ = boxes["cytomat_cold"]
    for name in ("cytomat_skid", "cytomat_shelf"):
        boxes[name][0] = left
    post = boxes["cyto_post0"][3]
    for k, x in enumerate((left - 5 - post, left + wide + 5) * 2):
        boxes[f"cyto_post{k}"][0] = x
    shelf, last = boxes["cytomat_shelf"], boxes["cyto_post3"]
    last[0], last[1], last[5] = left + wide - 25, front + deep + 1, shelf[2]
    shelf[4] = last[1] + post - shelf[1]


def _make_room_beside_the_tecan(boxes: dict) -> None:
    """Room F: the reader stands between two posts of the rack, and needs a little more than there was on its left."""
    more = math.ceil(boxes["rackC_post1"][0] + boxes["rackC_post1"][3] + 5 - boxes["tecan"][0])
    if more <= 0:
        return
    for name, box in boxes.items():
        if name in ("rackC_post1", "rackC_post3"):
            box[0] -= more
        elif name.startswith("rackC_shelf"):
            box[3] -= more
        elif name.startswith("rackD_shelf"):
            box[0], box[3] = box[0] - more, box[3] + more
