"""From a room file to the things that are drawn: which stand, made of which pieces, how big, and where.

The room file (src/cell/rooms/g.json, f.json) stays the truth. Its "boxes" are every solid thing in the room. This file
sorts them by name: posts, shelves and nests are ours and become a few stands; machines and labware are left to others.
`build.py` draws one GLB for each stand, `resource.py` puts the stands into the room. Plain Python, because both Blender
and PyLabRobot read it. All lengths are mm in the frame of the room.
"""

import hashlib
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
# Which boxes are one thing for the eye and for the mouse. Racks that share posts are one frame.
STANDS = (
    ("racks_ab", r"^rack[AB]_|^turning_nest_left$"), ("racks_cd", r"^rack[CD]_|^turning_nest_right$"), ("rack_e", r"^rackE_"),
    ("centrifuge_stand", r"^microspin_frame$"), ("cytomat_stand", r"^cytomat_(skid|shelf)$|^cyto_post"), ("freezer_stand", r"^freezer_base$"),
    ("robot_table", r"^starlet_(table|leg|nest)|^under_shelf|^nest_"), ("reader_table", r"^reader_(table|leg)"),
    ("stacker_table", r"^benchcel_(table|nest)$"), ("cooler", r"^chiller$"), ("waste_bin", r"^waste_bin$"), ("power_cabinet", r"^power_cabinet$"),
)
POST, STRUT, NEST_BOARD = 45, 30, 10    # mm; the first two also stand in spec.json, with their source
AIR = 2                         # between a holder and the table it is screwed to
FAR_FROM_ARM = 3280             # mm along the room: the arm's plate reaches 3269 at most, so legs may stand from here on
GUIDES = (137, 95, 5)           # outer size of the four corner guides around a plate, see `guides` in build.py


class Piece(NamedTuple):
    """One shape: a post, a shelf, a nest. `box` is the box of the room file it belongs to."""
    name: str
    kind: str
    size: Point                 # before the turn
    at: Point                   # left, front, bottom corner, after the turn
    box: str
    turn: int = 0               # degrees about z
    extra: str = ""             # why it is there although the room file has no box for it

    def corners(self) -> Tuple[Point, Point]:
        w, d, h = self.size
        if self.turn in (90, 270):
            w, d = d, w
        return self.at, (self.at[0] + w, self.at[1] + d, self.at[2] + h)


class PlatePlace(NamedTuple):
    """Where a plate can stand: the middle of its underside, and the turn of its long side against x."""
    name: str
    middle: Point
    turn: int


class Stand(NamedTuple):
    """One rack, table or box of the room with all that belongs to it."""
    name: str
    pieces: List[Piece]
    replaces: List[str]         # the boxes of the room file that it stands for
    places: List[PlatePlace]
    at: Point
    size: Point

    @property
    def glb(self) -> str:
        """The same stand has the same file in every room. The number changes when any piece of it changes."""
        shape = [(p.kind, p.size, [round(a - b, 2) for a, b in zip(p.at, self.at)], p.turn) for p in self.pieces]
        return f"{self.name}-{hashlib.md5(json.dumps(shape).encode()).hexdigest()[:6]}.glb"


# ---------------------------------------------------------------------------------------------- reading the room
def load_room(room) -> dict:
    """The content of a room file: give "g", "f", a path, or the content itself."""
    if isinstance(room, dict):
        return room
    path = ROOMS / f"{room}.json" if re.fullmatch(r"\w+", str(room)) else pathlib.Path(room)
    return json.loads(path.read_text(encoding="utf-8"))


def spec_values() -> dict:
    """What -> value of every feature in spec.json."""
    spec = json.loads((HERE / "spec.json").read_text(encoding="utf-8"))
    return {feature["what"]: feature["value"] for feature in spec["features"]}


def _first(table, name: str) -> Optional[str]:
    return next((found for found, pattern in table if re.search(pattern, name)), None)


def kind_of(name: str) -> Optional[str]:
    return _first([(kind, pattern) for pattern, kind in KINDS], name)


def boxes_of_others(room: dict) -> Dict[str, str]:
    """The boxes that are not drawn here: name -> "machine", "labware" or "unknown"."""
    kinds = {name: kind_of(name) or "unknown" for name in room["boxes"]}
    return {name: kind for name, kind in kinds.items() if kind in ("machine", "labware", "unknown")}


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


def _turn_of(spot: dict) -> int:
    """Jaws on the short sides come in across the long side: that tells how the plate lies."""
    grip, ways = next(iter(spot["grips"].items()))
    along_y = ways[0]["inward"][1] != 0
    return 0 if along_y == (grip == "short") else 90


# ---------------------------------------------------------------------------------------------- the stands
def stands(room: dict) -> List[Stand]:
    """Everything between the walls that is not a machine, without the arm's rail."""
    pieces: Dict[str, List[Piece]] = {}
    for piece in _furniture(room):
        pieces.setdefault(_first(STANDS, piece.box), []).append(piece)
    places: Dict[str, List[PlatePlace]] = {}
    for place in plate_places(room):
        places.setdefault(_first(STANDS, _box_below(place, room["boxes"])), []).append(place)
    made = []
    for name, _ in STANDS:
        if name in pieces:
            low, high = zip(*(piece.corners() for piece in pieces[name]))
            at = tuple(min(p[i] for p in low) for i in range(3))
            size = tuple(max(p[i] for p in high) - at[i] for i in range(3))
            replaced = [box for box in room["boxes"] if _first(STANDS, box) == name]
            made.append(Stand(name, pieces[name], replaced, places.get(name, []), at, size))
    return made


def solid_parts(room: dict) -> Dict[str, Tuple[float, ...]]:
    """The real solid boxes of all stands, for a check of collisions: name -> (x, y, z, width, depth, height).

    The boxes of the room file as they are, and those pieces that the room file does not know.
    """
    solid = {box: tuple(room["boxes"][box]) for stand in stands(room) for box in stand.replaces}
    for stand in stands(room):
        for piece in stand.pieces:
            if piece.extra:
                low, high = piece.corners()
                solid[piece.name] = (*low, *(h - l for l, h in zip(low, high)))
    return solid


def _furniture(room: dict) -> List[Piece]:
    boxes = {name: tuple(box) for name, box in room["boxes"].items()}
    made: List[Piece] = []
    for name, (x, y, z, w, d, h) in boxes.items():
        kind = kind_of(name)
        if kind in ("post", "shelf", "stand", "cooler", "cabinet", "bin"):
            made.append(Piece(name, kind, (w, d, h), (x, y, z), name))
        elif kind == "nest" and h > NEST_BOARD:     # a flat nest without height is only its corner guides
            made.append(Piece(name, "nest", (w, d, NEST_BOARD), (x, y, z + h - NEST_BOARD), name))
            made += _nest_holder(name, boxes)
    made += _legs(boxes) + _half_shelf_supports(boxes)
    for place in plate_places(room):
        (x, y, z), (w, d, _) = place.middle, GUIDES
        if place.turn:
            w, d = d, w
        kind = "guides_red" if place.name == "rescue" else "guides"
        made.append(Piece(f"guides of {place.name}", kind, GUIDES, (x - w / 2, y - d / 2, z), _box_below(place, boxes), place.turn,
                          "corner guides of a plate place"))
    return made


def _box_below(place: PlatePlace, boxes: dict) -> str:
    """The shelf or nest that carries a plate place."""
    x, y, seat = place.middle
    for name, (bx, by, bz, w, d, h) in boxes.items():
        if kind_of(name) in ("shelf", "nest") and bx <= x <= bx + w and by <= y <= by + d and abs(bz + h - seat) < 1:
            return name
    raise ValueError(f"nothing carries the place {place.name} at {place.middle}")


def _nest_holder(name: str, boxes: dict) -> List[Piece]:
    """What carries a nest that hangs in front of a rack or beside a table."""
    x, y, z, w, d, h = boxes[name]
    under = z + h - NEST_BOARD
    behind = [b for n, b in boxes.items() if kind_of(n) == "post" and b[1] == y + d and b[2] <= z and b[2] + b[5] >= z + h]
    left = max((b for b in behind if b[0] + b[3] <= x), default=None)
    right = min((b for b in behind if b[0] >= x + w), default=None)
    if left and right:                              # two arms on a bar between the posts of the rack behind it
        start = left[0] + left[3]
        return [Piece(f"{name} arm {i}", "strut_y", (STRUT, d, STRUT), (at, y, under - STRUT), name)
                for i, at in enumerate((x + 10, x + w - 10 - STRUT))] + [
                Piece(f"{name} bar", "strut_x", (right[0] - start, STRUT, STRUT), (start, y + d, under - STRUT), name, 0,
                      "carries the nest between two posts")]
    tables = [b for n, b in boxes.items() if n.endswith("_table") and b[1] <= y + d / 2 <= b[1] + b[4]]
    table = min(tables, key=lambda b: max(b[0] - x - w, x - b[0] - b[3]))
    middle, why = y + d / 2 - STRUT / 2, "carries the nest from the edge of the table"
    if table[0] < x:
        raise ValueError(f"{name}: only a nest on the left side of a table is known here")
    post = table[0] - AIR - STRUT
    return [Piece(f"{name} arm", "strut_x", (post - x - 10, STRUT, STRUT), (x + 10, middle, under - STRUT), name, 0, why),
            Piece(f"{name} upright", "strut_z", (STRUT, STRUT, under - table[2]), (post, middle, table[2]), name, 0, why)]


def _legs(boxes: dict) -> List[Piece]:
    """Legs of the two frames that the room file shows without legs, and a foot frame under the cooler."""
    made = []
    for name, first in (("microspin_frame", 0), ("benchcel_table", FAR_FROM_ARM)):
        if name in boxes:
            x, y, z, w, d, _ = boxes[name]
            left, right = max(x, first), x + w - POST
            made += [Piece(f"{name} leg {i}", "post", (POST, POST, z), (px, py, 0), name, 0, "the room file shows no legs")
                     for i, (px, py) in enumerate(((left, y), (right, y), (left, y + d - POST), (right, y + d - POST)))]
    if "chiller" in boxes:
        x, y, z, w, d, _ = boxes["chiller"]
        made.append(Piece("chiller foot frame", "shelf", (w, d, z), (x, y, 0), "chiller", 0, "the cooler stands 40 mm above the floor"))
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
        made += [Piece(f"{name} support {i}", "strut_z", (STRUT, STRUT, z - below), (x, py, below), name, 0,
                       "the free end of a shelf that does not reach the next post")
                 for i, py in enumerate((y, y + d - STRUT))]
    return made


# ---------------------------------------------------------------------------------------------- container and rail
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
    return [
        Piece("floor", "floor", (long, v["outside width"], low), (start, -side, -low), ""),
        Piece("wall_front", "wall", (long, side, height + bars), (start, -side, -bars), "", 180),
        Piece("wall_back", "wall", (long, side, height + bars), (start, width, -bars), ""),
        Piece("ceiling", "ceiling", (long, v["outside width"], top + strip), (start, -side, height - strip), ""),
        Piece("end_wall", "end_wall", (unit, width, height), (-unit, 0, 0), ""),
        Piece("frame", "frame", (v["outside length"], v["outside width"], v["outside height"]), (-unit, -side, -low), ""),
    ]


def doors(room: dict) -> List[Piece]:
    """The two leaves of the door end, closed."""
    v, (length, width, height) = spec_values(), room["size"]
    wide, below, above = HARDWARE
    leaf = (v["door end depth"], width / 2 + wide, height + below + above)
    return [Piece("door_front", "door_front", leaf, (length, -wide, -below), ""), Piece("door_back", "door_back", leaf, (length, width / 2, -below), "")]


def rail(room: dict) -> Tuple[Piece, Piece, float]:
    """The rail, its carriage where it is drawn (at the end with the sockets), and the travel."""
    v, (x, y, z, w, d, _) = spec_values(), room["boxes"]["rail"]
    travel = w - v["rail longer than travel"]
    if travel not in (1000, 1500, 2000):
        raise ValueError(f"the maker has rails with 1000, 1500 and 2000 mm of travel, not {travel:g}")
    (cw, cd), bottom = v["carriage size"], v["carriage bottom"]
    return (Piece("rail", "rail", (w, v["rail width"], v["rail height"]), (x, y, z), "rail"),
            Piece("carriage", "carriage", (cw, cd, v["carriage top"] - bottom),
                  (x + v["carriage start from the socket end"], y + (d - cd) / 2, z + bottom), ""), travel)


def files(room: dict) -> Dict[str, str]:
    """Which GLB files a room needs: what -> file name."""
    size = "x".join(f"{v:g}" for v in room["size"])
    return {"container_open": f"container_open_{size}.glb", "container_closed": f"container_closed_{size}.glb",
            "door_front": f"door_front_{size}.glb", "door_back": f"door_back_{size}.glb",
            "rail": f"rail_{room['boxes']['rail'][3]:g}.glb", "carriage": "carriage.glb", **{s.name: s.glb for s in stands(room)}}
