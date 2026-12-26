"""From a room file to a list of pieces: what to draw, how big, and where.

The room file (src/cell/rooms/g.json, f.json) stays the truth. Its "boxes" are every solid thing in the room. This file
sorts them by name: posts, shelves and places are ours to draw; machines and labware are left to others. `build.py` makes
one GLB for each different piece, `resource.py` puts the pieces into the room. Plain Python, because both Blender and
PyLabRobot read it. All lengths are mm in the frame of the room.
"""

import json
import pathlib
import re
from typing import Dict, List, NamedTuple, Optional, Tuple

HERE = pathlib.Path(__file__).resolve().parent
ROOMS = HERE.parents[1] / "cell" / "rooms"
Point = Tuple[float, float, float]

# What a box of the room file is, by its name. The first match counts.
KINDS = (
    (r"(_post|_leg)\d+$", "post"),
    (r"_shelf\d*$|^under_shelf|_table$|^microspin_frame$", "shelf"),
    (r"^freezer_base$|^cytomat_skid$", "stand"),
    (r"^nest_|^starlet_nest$|^benchcel_nest$|^turning_nest", "nest"),
    (r"^chiller$", "cooler"), (r"^power_cabinet$", "cabinet"), (r"^waste_bin$", "bin"), (r"^rail$", "rail"),
    (r"^(buffer|tips|plates|empty.tubes|filled.tubes)_\d+$", "labware"),
    (r"^(sealer|microspin|intellixcap|cytomat_(cold|warm)|freezer|starlet|benchcel|cytation5|tecan|reader)(_tray)?$", "machine"),
)
STRUT, BOARD = 30, 10           # the two layers of a shelf; the same numbers stand in spec.json
NEST_BOARD = 10                 # the flat top of a nest
AIR = 2                         # between a holder and the table it is screwed to
FAR_FROM_ARM = 3280             # mm along the room: the arm's plate reaches 3269 at most, so legs may stand from here on


class Piece(NamedTuple):
    """One thing to draw. `glb` is the file name; equal pieces have the same one."""
    name: str
    kind: str
    size: Point
    at: Point                   # left, front, bottom corner, after the turn
    turn: int = 0               # degrees about z
    extra: str = ""             # why it is there although the room file has no box for it

    @property
    def glb(self) -> str:
        return f"{self.kind}_{'x'.join(f'{v:g}' for v in self.size)}.glb"

    @property
    def glass(self) -> str:
        """The see-through twin, for the parts of the container."""
        return f"glass_{'x'.join(f'{v:g}' for v in self.size)}.glb"


class PlatePlace(NamedTuple):
    """Where a plate can stand: the middle of its underside, and the turn of its long side against x."""
    name: str
    middle: Point
    turn: int


def load_room(room) -> dict:
    """The content of a room file: give "g", "f", a path, or the content itself."""
    if isinstance(room, dict):
        return room
    path = ROOMS / f"{room}.json" if re.fullmatch(r"\w+", str(room)) else pathlib.Path(room)
    return json.loads(path.read_text(encoding="utf-8"))


def kind_of(name: str) -> Optional[str]:
    return next((kind for pattern, kind in KINDS if re.search(pattern, name)), None)


def boxes_of_others(room: dict) -> Dict[str, str]:
    """The boxes that are not drawn here: name -> "machine", "labware" or "unknown"."""
    kinds = {name: kind_of(name) or "unknown" for name in room["boxes"]}
    return {name: kind for name, kind in kinds.items() if kind in ("machine", "labware", "unknown")}


def furniture(room: dict) -> List[Piece]:
    """Everything between the walls that is not a machine, with the holders that the room file does not know."""
    boxes = {name: tuple(box) for name, box in room["boxes"].items()}
    made: List[Piece] = []
    for name, (x, y, z, w, d, h) in boxes.items():
        kind = kind_of(name)
        if kind in ("post", "shelf", "stand", "cooler", "cabinet", "bin"):
            made.append(Piece(name, kind, (w, d, h), (x, y, z)))
        elif kind == "nest" and h > NEST_BOARD:     # a flat nest without height is only its corner guides, see below
            made.append(Piece(name, "nest", (w, d, NEST_BOARD), (x, y, z + h - NEST_BOARD)))
            made += _nest_holder(name, boxes)
    made += _legs(boxes) + _half_shelf_supports(boxes)
    made += [_guides(place) for place in plate_places(room)]
    return made


def plate_places(room: dict) -> List[PlatePlace]:
    """The places that belong to the room and not to a machine: turning, buffer, rescue and hand-over places."""
    boxes, places = room["boxes"], []
    ours = ("robot.", "turn.", "rescue", "stacker")
    for name, spot in room["spots"].items():
        if name.startswith(ours):
            places.append(PlatePlace(name, (spot["x"], spot["y"], spot["seat"]), _turn_of(spot)))
    for name, (x, y, z, w, d, _) in boxes.items():
        if kind_of(name) == "labware":
            places.append(PlatePlace(name.replace(" ", "_"), (x + w / 2, y + d / 2, z), 0 if w > d else 90))
    return places


def spec_values() -> dict:
    """What -> value of every feature in spec.json."""
    spec = json.loads((HERE / "spec.json").read_text(encoding="utf-8"))
    return {feature["what"]: feature["value"] for feature in spec["features"]}


HARDWARE = (60, 70, 80)         # how far hinges and bars of a door reach past its leaf: sideways, down, up


def container(room: dict) -> List[Piece]:
    """The container around the room. Its inside is exactly the size of the room file; its outside is a 20 ft box."""
    v, (length, width, height) = spec_values(), room["size"]
    side, door, low = (v["outside width"] - width) / 2, v["door end depth"], v["floor thickness"]
    unit = v["outside length"] - length - door                  # depth of the end with the refrigeration unit
    post = v["corner casting"][0]
    start, long = post - unit, unit - post + length             # floor, long walls and ceiling lie between the end frames
    bars, strip = v["floor bar height"], v["corner strip"]
    top = v["outside height"] - low - height - 6                # the corner castings stand 6 mm above the roof
    wide, below, above = HARDWARE
    leaf = (door, width / 2 + wide, height + below + above)
    return [
        Piece("floor", "floor", (long, v["outside width"], low), (start, -side, -low)),
        Piece("wall_front", "wall", (long, side, height + bars), (start, -side, -bars), 180),
        Piece("wall_back", "wall", (long, side, height + bars), (start, width, -bars)),
        Piece("ceiling", "ceiling", (long, v["outside width"], top + strip), (start, -side, height - strip)),
        Piece("end_wall", "end_wall", (unit, width, height), (-unit, 0, 0)),
        Piece("frame", "frame", (v["outside length"], v["outside width"], v["outside height"]), (-unit, -side, -low)),
        Piece("door_front", "door_front", leaf, (length, -wide, -below)),
        Piece("door_back", "door_back", leaf, (length, width / 2, -below)),
    ]


def rail(room: dict) -> Tuple[Piece, Piece, float]:
    """The rail, its carriage where it is drawn (at the end with the sockets), and the travel."""
    v, (x, y, z, w, d, _) = spec_values(), room["boxes"]["rail"]
    travel = w - v["rail longer than travel"]
    if travel not in (1000, 1500, 2000):
        raise ValueError(f"the maker has rails with 1000, 1500 and 2000 mm of travel, not {travel:g}")
    (cw, cd), bottom = v["carriage size"], v["carriage bottom"]
    return (Piece("rail", "rail", (w, v["rail width"], v["rail height"]), (x, y, z)),
            Piece("carriage", "carriage", (cw, cd, v["carriage top"] - bottom),
                  (x + v["carriage start from the socket end"], y + (d - cd) / 2, z + bottom)), travel)


def _turn_of(spot: dict) -> int:
    """Jaws on the short sides come in across the long side: that tells how the plate lies."""
    grip, ways = next(iter(spot["grips"].items()))
    along_y = ways[0]["inward"][1] != 0
    return 0 if along_y == (grip == "short") else 90


GUIDES = (137, 95, 5)           # outer size of the four corner guides around a plate, see `guides` in build.py


def _guides(place: PlatePlace) -> Piece:
    x, y, z = place.middle
    w, d, _ = GUIDES
    if place.turn:
        w, d = d, w
    kind = "guides_red" if place.name == "rescue" else "guides"
    return Piece(f"guides {place.name}", kind, GUIDES, (x - w / 2, y - d / 2, z), place.turn, "corner guides of a plate place")


def _nest_holder(name: str, boxes: dict) -> List[Piece]:
    """What carries a nest that hangs in front of a rack or beside a table."""
    x, y, z, w, d, h = boxes[name]
    under = z + h - NEST_BOARD
    behind = [b for n, b in boxes.items() if kind_of(n) == "post" and b[1] == y + d and b[2] <= z and b[2] + b[5] >= z + h]
    left = max((b for b in behind if b[0] + b[3] <= x), default=None)
    right = min((b for b in behind if b[0] >= x + w), default=None)
    if left and right:                              # two arms on a bar between the posts of the rack behind it
        start = left[0] + left[3]
        return [Piece(f"{name} arm {i}", "strut_y", (STRUT, d, STRUT), (at, y, under - STRUT))
                for i, at in enumerate((x + 10, x + w - 10 - STRUT))] + [
                Piece(f"{name} bar", "strut_x", (right[0] - start, STRUT, STRUT), (start, y + d, under - STRUT), 0,
                      "carries the nest between two posts")]
    tables = [b for n, b in boxes.items() if n.endswith("_table") and b[1] <= y + d / 2 <= b[1] + b[4]]
    table = min(tables, key=lambda b: max(b[0] - x - w, x - b[0] - b[3]))
    middle, why = y + d / 2 - STRUT / 2, "carries the nest from the edge of the table"
    if table[0] < x:
        raise ValueError(f"{name}: only a nest on the left side of a table is known here")
    post = table[0] - AIR - STRUT
    return [Piece(f"{name} arm", "strut_x", (post - x - 10, STRUT, STRUT), (x + 10, middle, under - STRUT), 0, why),
            Piece(f"{name} upright", "strut_z", (STRUT, STRUT, under - table[2]), (post, middle, table[2]), 0, why)]


def _legs(boxes: dict) -> List[Piece]:
    """Legs of the two frames that the room file shows without legs, and a foot frame under the cooler."""
    made, post = [], 45
    for name, first in (("microspin_frame", 0), ("benchcel_table", FAR_FROM_ARM)):
        if name in boxes:
            x, y, z, w, d, _ = boxes[name]
            left, right = max(x, first), x + w - post
            made += [Piece(f"{name} leg {i}", "post", (post, post, z), (px, py, 0), 0, "the room file shows no legs")
                     for i, (px, py) in enumerate(((left, y), (right, y), (left, y + d - post), (right, y + d - post)))]
    if "chiller" in boxes:
        x, y, z, w, d, _ = boxes["chiller"]
        made.append(Piece("chiller foot frame", "shelf", (w, d, z), (x, y, 0), 0, "the cooler stands 40 mm above the floor"))
    return made


def _half_shelf_supports(boxes: dict) -> List[Piece]:
    """A shelf that ends between two posts gets struts under its free end, down to the next shelf or to the floor."""
    made = []
    posts = [b for n, b in boxes.items() if kind_of(n) == "post"]
    shelves = {n: b for n, b in boxes.items() if kind_of(n) == "shelf" and n.startswith("rack")}
    for name, (x, y, z, w, d, _) in shelves.items():
        if any(abs(p[0] + p[3] - x) < 1 and y <= p[1] < y + d for p in posts):
            continue
        below = max((b[2] + b[5] for b in shelves.values() if b[0] == x and b[1] == y and b[2] < z), default=0)
        made += [Piece(f"{name} support {i}", "strut_z", (STRUT, STRUT, z - below), (x, py, below), 0,
                       "the free end of a shelf that does not reach the next post")
                 for i, py in enumerate((y, y + d - STRUT))]
    return made
