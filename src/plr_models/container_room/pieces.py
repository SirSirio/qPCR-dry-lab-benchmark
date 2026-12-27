"""From a room file to the things that are drawn: which stand, made of which pieces, how big, and where.

The room file (src/cell/rooms/g.json, f.json) stays the truth. Its "boxes" are every solid thing in the room. This file
sorts them by name: posts, shelves and nests are ours and become a few stands; machines and labware are left to others.
`build.py` draws one GLB for each stand, `resource.py` puts the stands into the room. Plain Python, because both Blender
and PyLabRobot read it. All lengths are mm in the frame of the room.
"""

import functools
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
BRACKET = 40                    # mm, both sides of the angle under a loaded shelf
NEAR = 6                        # so far a post may stand from the end of a shelf and still be meant to hold it
OWN_LEGS = ("microspin_frame", "benchcel_table", "chiller")     # the room file shows them without anything below
FAR_FROM_ARM = 3280             # mm along the room: the arm's plate reaches 3269 at most, so legs may stand from here on
FEET = 600                      # mm across the room: the feet of the narrow table of the plate stacker, or it would tip over
GUIDES = (137, 95, 3)           # outer size of the four corner guides around a plate, see `guides` in build.py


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


@functools.lru_cache(maxsize=1)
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
    """The places of the room file that belong to the room and not to a machine: turning, rescue and hand-over places."""
    ours = ("robot.", "turn.", "rescue", "stacker")
    return [PlatePlace(name, (spot["x"], spot["y"], spot["seat"]), _turn_of(spot))
            for name, spot in room["spots"].items() if name.startswith(ours)]


def _labware_places(room: dict) -> List[PlatePlace]:
    """Where tips, tubes and spare plates stand. They get corner guides, but no plate place of their own."""
    return [PlatePlace(name.replace(" ", "_"), (x + w / 2, y + d / 2, z), 0 if w > d else 90)
            for name, (x, y, z, w, d, _) in room["boxes"].items() if kind_of(name) == "labware"]


def _turn_of(spot: dict) -> int:
    """Jaws on the short sides come in across the long side: that tells how the plate lies."""
    grip, ways = next(iter(spot["grips"].items()))
    along_y = ways[0]["inward"][1] != 0
    return 0 if along_y == (grip == "short") else 90


# ---------------------------------------------------------------------------------------------- the stands
def stands(room: dict) -> List[Stand]:
    """Everything between the walls that is not a machine, without the arm's rail."""
    return list(_stands(json.dumps({"boxes": room["boxes"], "spots": room["spots"]})))


@functools.lru_cache(maxsize=8)
def _stands(room_as_text: str) -> Tuple[Stand, ...]:
    """Worked out once for each room: every stand asks for it."""
    room = json.loads(room_as_text)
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
    return tuple(made)


def solid_parts(room: dict, rail_at: Optional[float] = None) -> Dict[str, Tuple[float, ...]]:
    """The real solid boxes of all stands, for a check of collisions: name -> (x, y, z, width, depth, height).

    The boxes of the room file as they are, and the pieces that the room file does not know. A plate at its place touches none of
    them but the shelf below. The rail and its carriage are things of the arm and stand under it, so they are only there on demand:
    `rail_at` is the place of the carriage, as the arm's driver counts it.
    """
    solid: Dict[str, Tuple[float, ...]] = {}
    for stand in stands(room):
        solid.update({box: tuple(room["boxes"][box]) for box in stand.replaces})
        for piece in stand.pieces:
            if piece.kind.startswith("guides"):
                solid.update(_guide_boxes(piece))
            elif piece.extra:
                low, high = piece.corners()
                solid[piece.name] = (*low, *(h - l for l, h in zip(low, high)))
    if rail_at is not None:
        body, carriage, travel = rail(room)
        if not -travel / 2 <= rail_at <= travel / 2:
            raise ValueError(f"the carriage goes from {-travel / 2:g} to {travel / 2:g}, not to {rail_at:g}")
        x, y, z = carriage.at
        solid["rail"] = (*body.at, *body.size)
        solid["rail_carriage"] = (x + travel / 2 + rail_at, y, z, *carriage.size)
    return solid


def _guide_boxes(piece: Piece) -> Dict[str, Tuple[float, ...]]:
    """The two legs of each corner guide, as they are drawn. A plate stands between them with a little play."""
    v = spec_values()
    thick, leg, tall = v["guide thickness"], v["guide leg"] + v["guide thickness"], v["guide height"]
    long, short = (side + 2 * (v["guide play"] + thick) for side in v["plate footprint"])
    if piece.turn:
        long, short = short, long
    low, high = piece.corners()
    x0, y0 = (low[0] + high[0] - long) / 2, (low[1] + high[1] - short) / 2
    found = {}
    for k, (right, back) in enumerate(((0, 0), (1, 0), (0, 1), (1, 1))):
        for way, w, d in (("along", leg, thick), ("across", thick, leg)):
            found[f"{piece.name}, corner {k + 1} {way}"] = (x0 + right * (long - w), y0 + back * (short - d), low[2], w, d, tall)
    return found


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
    made += _legs(boxes) + _shelf_holders(boxes) + _table_beams(boxes) + _rack_tops(boxes)
    made += [angle for angle in _brackets(boxes) if not any(_overlap(angle, piece) for piece in made)]     # the bar of a nest may be there
    for place in plate_places(room) + _labware_places(room):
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
        return [Piece(f"{name} arm {i}", "strut", (STRUT, d, STRUT), (at, y, under - STRUT), name)
                for i, at in enumerate((x + 10, x + w - 10 - STRUT))] + [
                Piece(f"{name} bar", "strut", (right[0] - start, STRUT, STRUT), (start, y + d, under - STRUT), name, 0,
                      "carries the nest between two posts")]
    tables = [b for n, b in boxes.items() if n.endswith("_table") and b[1] <= y + d / 2 <= b[1] + b[4]]
    table = min(tables, key=lambda b: max(b[0] - x - w, x - b[0] - b[3]))
    middle, why = y + d / 2 - STRUT / 2, "carries the nest from the edge of the table"
    if table[0] < x:
        raise ValueError(f"{name}: only a nest on the left side of a table is known here")
    post = table[0] - STRUT
    return [Piece(f"{name} arm", "strut", (post - x - 10, STRUT, STRUT), (x + 10, middle, under - STRUT), name, 0, why),
            Piece(f"{name} upright", "strut", (STRUT, STRUT, under - table[2]), (post, middle, table[2]), name, 0, why)]


def _strut(name: str, box: str, low: Point, high: Point, why: str) -> Piece:
    return Piece(name, "strut", tuple(b - a for a, b in zip(low, high)), low, box, 0, why)


def _legs(boxes: dict) -> List[Piece]:
    """What stands under the frames that the room file shows without anything below them."""
    made = []
    if "microspin_frame" in boxes:
        name, (x, y, z, w, d, _), low, why = "microspin_frame", boxes["microspin_frame"], 80, "the room file shows no legs"
        made += [Piece(f"{name} leg {i}", "post", (POST, POST, z), (px, py, 0), name, 0, why)
                 for i, (px, py) in enumerate(((x, y), (x + w - POST, y), (x, y + d - POST), (x + w - POST, y + d - POST)))]
        for i, side in enumerate((x, x + w - STRUT)):       # it shakes: struts between the legs near the floor
            made.append(_strut(f"{name} brace {i}", name, (side, y + POST, low), (side + STRUT, y + d - POST, low + STRUT), why))
        for i, side in enumerate((y, y + d - STRUT)):
            made.append(_strut(f"{name} brace {i + 2}", name, (x + POST, side, low), (x + w - POST, side + STRUT, low + STRUT), why))
    if "benchcel_table" in boxes:
        name, (x, y, z, w, d, _), why = "benchcel_table", boxes["benchcel_table"], "the room file shows no legs"
        for i, side in enumerate((y, y + d - POST)):
            made.append(_strut(f"{name} beam {i}", name, (x, side, z - POST), (x + w, side + POST, z), "carries the end that hangs free"))
            made += [_strut(f"{name} leg {2 * i + k}", name, (px, side, POST), (px + POST, side + POST, z - POST), why)
                     for k, px in enumerate((max(x, FAR_FROM_ARM), x + w - POST))]
        middle = y + d / 2
        made += [_strut(f"{name} foot {k}", name, (px, middle - FEET / 2, 0), (px + POST, middle + FEET / 2, POST), "so that the narrow table stands safely")
                 for k, px in enumerate((max(x, FAR_FROM_ARM), x + w - POST))]
    if "chiller" in boxes:
        x, y, z, w, d, _ = boxes["chiller"]
        made.append(Piece("chiller foot frame", "shelf", (w, d, z), (x, y, 0), "chiller", 0, "the cooler stands above the floor"))
    return made


def _posts_at(boxes: dict, name: str, side: int) -> List[tuple]:
    """The posts that hold the left (0) or right (1) end of a shelf, from front to back."""
    x, y, z, w, d, _ = boxes[name]
    edge = x + side * w
    return sorted((b for n, b in boxes.items() if kind_of(n) == "post" and b[0] - NEAR <= edge <= b[0] + b[3] + NEAR
                   and y - 1 <= b[1] <= y + d + 100 and b[2] <= z and b[2] + b[5] >= z - 1), key=lambda b: b[1])


def _holds(post: tuple, shelf: tuple) -> bool:
    """Whether a post stands right at the shelf, or right under it."""
    gaps = [max(post[i], shelf[i]) - min(post[i] + post[i + 3], shelf[i] + shelf[i + 3]) for i in range(3)]
    return max(gaps) <= 1


def _overlap(one: Piece, two: Piece) -> bool:
    (a, b), (c, d) = one.corners(), two.corners()
    return all(min(b[i], d[i]) - max(a[i], c[i]) > 1 for i in range(3))


def _shelf_holders(boxes: dict) -> List[Piece]:
    """What a shelf needs where no post touches it. Without posts at one end: struts below, down to the next shelf or to the floor.
    With posts that stand a little beside it or further back: a beam along that end, from post to post."""
    made = []
    shelves = {n: b for n, b in boxes.items() if kind_of(n) == "shelf" and n not in OWN_LEGS}
    for name, shelf in shelves.items():
        x, y, z, w, d, h = shelf
        for side in (0, 1):
            posts, edge = _posts_at(boxes, name, side), x + side * w
            if len(posts) < 2:
                below = max((b[2] + b[5] for b in shelves.values() if b[0] == x and b[1] == y and b[2] < z), default=0)
                left = edge - side * STRUT
                made += [_strut(f"{name} support {i}", name, (left, py, below), (left + STRUT, py + STRUT, z),
                                "the free end of a shelf that does not reach the next post") for i, py in enumerate((y, y + d - STRUT))]
            elif not (_holds(posts[0], shelf) and _holds(posts[-1], shelf)):
                front, back = posts[0], posts[-1]
                end = back[1] if back[2] + back[5] > z + 1 else back[1] + back[4]       # a lower post carries the beam on its head
                left = edge if side else edge - STRUT
                made.append(_strut(f"{name} beam {side}", name, (left, front[1] + front[4], z), (left + STRUT, end, z + STRUT),
                                   "holds a shelf that its posts do not touch"))
    return made


def _brackets(boxes: dict) -> List[Piece]:
    """Angles under both ends of every rack shelf that carries a machine."""
    made = []
    machines = [b for n, b in boxes.items() if kind_of(n) == "machine"]
    for name, shelf in boxes.items():
        x, y, z, w, d, h = shelf
        if not re.match(r"rack\w+_shelf", name) or not any(
                -1 <= b[2] - z - h <= 3 and x <= b[0] + b[3] / 2 <= x + w and y <= b[1] + b[4] / 2 <= y + d for b in machines):
            continue
        for side in (0, 1):
            posts = [p for p in _posts_at(boxes, name, side) if _holds(p, shelf)]
            made += [Piece(f"{name} bracket {2 * side + i}", "bracket", (BRACKET, STRUT, BRACKET),
                           (x + side * (w - BRACKET), p[1] + (p[4] - STRUT) / 2, z - BRACKET), name, 180 * side, "under a shelf with a machine on it")
                     for i, p in enumerate(posts)]
    return made


def _table_beams(boxes: dict) -> List[Piece]:
    """The pipetting robot weighs 135 kg. Its table gets beams at both sides and at the back; the front stays free for the arm."""
    if "starlet_table" not in boxes:
        return []
    name, (x, y, z, w, d, _), tall, why = "starlet_table", boxes["starlet_table"], 2 * POST, "carries the table between its legs"
    return [_strut(f"{name} beam 0", name, (x, y + POST, z - tall), (x + POST, y + d - POST, z), why),
            _strut(f"{name} beam 1", name, (x + w - POST, y + POST, z - tall), (x + w, y + d - POST, z), why),
            _strut(f"{name} beam 2", name, (x + POST, y + d - POST, z - tall), (x + w - POST, y + d, z), why)]


def _rack_tops(boxes: dict) -> List[Piece]:
    """Struts that join the posts of a rack at the top, so that it cannot sway."""
    made, why = [], "joins the posts at the top"
    for stand, pattern in STANDS:
        posts = [(n, b) for n, b in boxes.items() if re.search(pattern, n) and re.match(r"rack\w+_post", n)]
        for name, (x, y, z, w, d, h) in posts:
            top = z + h
            right = min((b for _, b in posts if b[1] == y and b[0] > x), default=None)
            back = min((b for _, b in posts if b[0] == x and b[1] > y), key=lambda b: b[1], default=None)
            if right:
                made.append(_strut(f"{name} top to the right", name, (x + w, y, top - STRUT), (right[0], y + STRUT, top), why))
            if back:
                made.append(_strut(f"{name} top to the back", name, (x, y + d, top - STRUT), (x + STRUT, back[1], top), why))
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
    """The rail, its carriage where it is drawn (at the end without sockets, the driver's lowest number), and the travel.

    The arm looks towards the end with the sockets (rail manual, p. 24 and 26), so that end is at the door. The box in the room file was
    drawn the other way round, and the two ends are not alike: so the rail stands 22 mm nearer to the door than its box. Then the arm's
    shoulder is exactly where the ways of the arm were checked.
    """
    v, (x, y, z, w, d, _) = spec_values(), room["boxes"]["rail"]
    travel = w - v["rail longer than travel"]
    if travel not in (1000, 1500, 2000):
        raise ValueError(f"the maker has rails with 1000, 1500 and 2000 mm of travel, not {travel:g}")
    (cw, cd), bottom, at_sockets = v["carriage size"], v["carriage bottom"], v["carriage start from the socket end"]
    at_the_other = v["rail longer than travel"] - cw - at_sockets
    x += at_sockets - at_the_other
    return (Piece("rail", "rail", (w, v["rail width"], v["rail height"]), (x, y, z), "rail", 180),
            Piece("carriage", "carriage", (cw, cd, v["carriage top"] - bottom), (x + at_the_other, y + (d - cd) / 2, z + bottom), "", 180), travel)


def files(room: dict) -> Dict[str, str]:
    """Which GLB files a room needs: what -> file name."""
    size = "x".join(f"{v:g}" for v in room["size"])
    return {"container_open": f"container_open_{size}.glb", "container_closed": f"container_closed_{size}.glb",
            "door_front": f"door_front_{size}.glb", "door_back": f"door_back_{size}.glb",
            "rail": f"rail_{room['boxes']['rail'][3]:g}.glb", "carriage": "carriage.glb", **{s.name: s.glb for s in stands(room)}}
