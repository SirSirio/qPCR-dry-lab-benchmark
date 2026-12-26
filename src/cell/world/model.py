"""The hidden world: where every plate really is. The logic only, no sockets and no clock.

Only the machines' mocks and the referee's side may ask it. The arm's mock tells it "jaws closed here"
and "jaws opened here" in coordinates of the room; the other machines name the places inside them.

Every plate is at exactly one place:

    a place of the room     "tecan", "turn.left", "centrifuge.bucket1", see rooms/room.py
    inside a machine        "incubator.slot7", "tecan.inside", see `inner_places`
    "arm"                   between the jaws
    "floor", "gone"         fallen, or thrown away. Only these two can hold more than one plate.

What happens to a plate that the arm lets go of:

    "placed"    it stands at a place now (in the waste bin: it is "gone")
    "crash"     a place is there, but it is full, behind a shut door, or the plate lies crosswise. The
                jaws are open, so the plate ends on the floor. A plate that stood there stays.
    "fell"      there is no place below it. It ends on the floor.

If a machine cannot finish a transfer ("crash"), its plate stays where it was: nothing has let go of it.
"""

import math

from ..rooms.room import GRIP_ABOVE_SEAT, Room, Spot, UnknownPlace

NEAR = 2            # mm in x, in y and in height: closer than this counts as "at the place"
NEAR_TURN = 2       # degrees, the same for the direction
MANY = ("floor", "gone")
NOTHING = "nothing there"
DOORS = {"centrifuge": ("centrifuge.bucket1", "centrifuge.bucket2")}    # one hand-over point, several places behind it


def inner_places() -> list[str]:
    """Places inside machines. They have no coordinates, so the arm cannot reach them.

    A new stand-in adds its places here. Numbers of places without a source are an estimate.
    """
    numbered = {"incubator.slot": 32, "cold.slot": 32,
                "freezer.slot": 44,         # estimate: from the model name STX44
                "robot.deck": 5,            # estimate: one plate carrier
                "stacker.stack": 20}        # estimate: new plates that wait in the stacker
    single = ["incubator.shovel", "cold.shovel", "camera_reader.inside", "tecan.inside", "sealer.inside", "capper.inside"]
    return single + [f"{name}{k}" for name, count in numbered.items() for k in range(1, count + 1)]


class World:
    """Wrong requests (unknown place, name used twice) raise KeyError or ValueError and change nothing.

    `t` is the lab time of an act, if the caller knows it. It is only written into the journal.
    """

    def __init__(self, room: Room):
        self.room = room
        self.journal: list[dict] = []
        self._inner = set(inner_places())
        self._place: dict[str, str] = {}            # plate -> place, the only record of where plates are
        self._direction: dict[str, float] = {}      # plate -> where its long side points, see `_normal`
        self._held = (0.0, 0.0, 0.0, 0.0)           # the plate in the jaws, seen from the gripper: ahead, left, up, turn
        self._open: dict[str, str | None] = {station: None for station in DOORS}

    # ---- questions

    def canonical(self, place: str) -> str:
        """The one name of a place; KeyError if there is no such place."""
        if place in self._inner or place in MANY or place == "arm":
            return place
        try:
            return self.room.canonical(place)
        except UnknownPlace as error:
            raise UnknownPlace(f"{error}; and places inside machines such as incubator.slot1, tecan.inside") from None

    def at(self, place: str) -> str | None:
        """The plate at a place, as a sensor there would see it."""
        place = self.canonical(place)
        if place in MANY:
            raise ValueError(f"{place!r} can hold many plates; ask where a plate is instead")
        return next((plate for plate, where in self._place.items() if where == place), None)

    def where(self, plate: str) -> str | None:
        """The place of a plate, None if there is no such plate."""
        return self._place.get(plate)

    def held_by(self) -> str | None:
        """The sides of the plate that the jaws touch, "long" or "short"; None if they hold nothing.

        The arm's mock needs it to report how far the jaws are open.
        """
        if self.at("arm") is None:
            return None
        return "long" if _off(self._held[3], 0, 180) <= NEAR_TURN else "short"

    def plates(self) -> dict[str, dict]:
        """Every plate with its place, and "turned": are its two ends the other way round than `put` puts it?

        Turned is no mistake by itself. An arm that takes a plate at one wall and puts it down at the
        other makes half a turn, and which turning place it uses matters too.
        """
        return {plate: {"place": place, "turned": self._direction[plate] >= 180} for plate, place in self._place.items()}

    # ---- acts

    def put(self, plate: str, place: str, t: float | None = None) -> None:
        """A new plate appears: at the start of a run, or a fresh one in the stacker."""
        place = self._for_machines(place)
        if not isinstance(plate, str) or not plate:
            raise ValueError("a plate needs a name")
        if plate in self._place:
            raise ValueError(f"plate {plate} exists already, at {self._place[plate]}")
        if self._full(place):
            raise ValueError(f"{plate} cannot start at {place}: {self.at(place)} is there")
        self._place[plate], self._direction[plate] = place, self._normal(place)
        self._note("put", plate, None, place, "placed", t)

    def grip(self, x: float, y: float, z: float, yaw: float, t: float | None = None) -> str | None:
        """The jaws close at x, y, grip height z, pointing to yaw. Returns the plate between them, or None."""
        if held := self.at("arm"):
            self._note("grip", held, "arm", "arm", "holds it already", t, x, y, z, yaw)
            return held
        spot, _ = self._spot_near(x, y, z - GRIP_ABOVE_SEAT)
        plate = self.at(spot.name) if spot else None
        if plate is None or not _off(self._direction[plate], yaw, 90) <= NEAR_TURN:  # 90: along or across the plate
            self._note("grip", None, None, None, NOTHING, t, x, y, z, yaw)
            return None
        ahead, left = _turned(spot.x - x, spot.y - y, -yaw)
        self._held = ahead, left, spot.seat + GRIP_ABOVE_SEAT - z, self._direction[plate] - yaw
        self._place[plate] = "arm"
        self._note("grip", plate, spot.name, "arm", "gripped", t, x, y, z, yaw)
        return plate

    def release(self, x: float, y: float, z: float, yaw: float, t: float | None = None) -> str:
        """The jaws open. "placed", "crash" or "fell" (see the top of this file), "nothing there" if they were empty."""
        plate = self.at("arm")
        if plate is None:
            self._note("release", None, None, None, NOTHING, t, x, y, z, yaw)
            return NOTHING
        ahead, left, up, turn = self._held
        dx, dy = _turned(ahead, left, yaw)
        direction = (yaw + turn) % 360
        spot, shut = self._spot_near(x + dx, y + dy, z + up - GRIP_ABOVE_SEAT)
        fitting = [d for d in _directions(spot) if _off(direction, d, 180) <= NEAR_TURN] if spot else []
        if fitting and not self._full(spot.name):
            result, place = "placed", self._after_landing(spot.name)
            direction = fitting[0] if _off(direction, fitting[0], 360) <= NEAR_TURN else fitting[0] + 180
        else:
            result, place = "crash" if spot or shut else "fell", "floor"
        self._place[plate], self._direction[plate] = place, direction
        self._note("release", plate, "arm", place, result, t, x, y, z, yaw)
        return result

    def transfer(self, machine: str, src: str, dst: str, t: float | None = None) -> str:
        """A machine moves what is at `src` to `dst`: "moved", "nothing there" or "crash" (`dst` is full)."""
        src, dst = self._for_machines(src), self._for_machines(dst)
        plate = self.at(src)
        if plate is None:
            result = NOTHING
        elif src != dst and self._full(dst):
            result = "crash"
        else:
            result = "moved"
            turned = self._direction[plate] >= 180          # a machine never swaps the ends of a plate
            self._place[plate], self._direction[plate] = dst, self._normal(dst) + 180 * turned
        self._note("transfer", plate, src, dst, result, t, machine=machine)
        return result

    def expose(self, station: str, place: str | None, t: float | None = None) -> None:
        """A door opens in front of one of the places behind it, or shuts (None). At the start all are shut."""
        if station not in DOORS:
            raise UnknownPlace(f"{station!r} has no door. Stations with one: {', '.join(DOORS)}")
        if place is not None and place not in DOORS[station]:
            raise UnknownPlace(f"{place!r} is not behind the door of {station}, only {', '.join(DOORS[station])}")
        self._open[station] = place
        self._note("expose", None, None, place, "open" if place else "shut", t, machine=station)

    # ---- helpers

    def _for_machines(self, place: str) -> str:
        """The name of a place that `put` and `transfer` may use."""
        place = self._after_landing(self.canonical(place))
        if place == "arm":
            raise ValueError("only grip and release move a plate into the jaws or out of them")
        return place

    @staticmethod
    def _after_landing(place: str) -> str:
        return "gone" if place == "waste" else place

    def _full(self, place: str) -> bool:
        return place not in MANY and self.at(place) is not None

    def _normal(self, place: str) -> float:
        """The direction of a plate that is not turned. Inside machines and on the floor it has no meaning."""
        directions = _directions(self.room.spot(place)) if place in self.room.places() else []
        return directions[0] if directions else 0

    def _spot_near(self, x: float, y: float, seat: float) -> tuple[Spot | None, bool]:
        """The spot at these coordinates, and whether there is one behind a shut door."""
        shut = False
        for name in self.room.places():
            spot = self.room.spot(name)
            off = spot.x - x, spot.y - y, spot.seat - seat
            if not spot.grips or not all(abs(d) <= NEAR for d in off):      # "not a number" is near nothing
                continue
            door = next((station for station, places in DOORS.items() if name in places), None)
            if door is None or self._open[door] == name:
                return spot, False
            shut = True
        return None, shut

    def _note(self, act, plate, src, dst, result, t, x=None, y=None, z=None, yaw=None, machine="arm") -> None:
        entry = {"n": len(self.journal) + 1, "t": t, "act": act, "plate": plate, "from": src, "to": dst, "result": result}
        if act in ("grip", "release"):
            entry["gripper"] = [x, y, z, yaw]
        if act != "put":
            entry["machine"] = machine
        self.journal.append(entry)


def _directions(spot: Spot) -> list[float]:
    """How a plate's long side can lie at a spot, 0 to 179 degrees: along the gripper if it is held on
    the long sides, across it if it is held on the short sides."""
    found = []
    for grip, ways in spot.grips.items():
        for way in ways:
            direction = round(way.joints[-1][2] + (90 if grip == "short" else 0)) % 180
            if direction not in found:
                found.append(direction)
    return found


def _off(a: float, b: float, period: float) -> float:
    """Degrees between two directions that count as the same after every `period`."""
    return abs((a - b + period / 2) % period - period / 2)


def _turned(x: float, y: float, degrees: float) -> tuple[float, float]:
    """The arrow (x, y) turned to the left."""
    turn = math.radians(degrees)
    return x * math.cos(turn) - y * math.sin(turn), x * math.sin(turn) + y * math.cos(turn)
