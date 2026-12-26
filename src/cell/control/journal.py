"""The program's diary: one line for every step, and the list of plates that follows from it.

A physical act has a line before it and a line after it. Each line is on the disk before the program goes on,
so even after a crash the file tells where every plate was, and what was about to happen. An example:

    {"n": 7, "t": 31.2, "kind": "planned", "plate": "P1", "from": "incubator", "to": "arm"}
    {"n": 8, "t": 38.9, "kind": "in_hand", "plate": "P1", "from": "incubator"}

The kinds of lines:

    appeared    "at"                    a plate is there at the start, or is new
    planned     "from", "to"            the next act. "to": "arm" means that the arm takes the plate
    in_hand     "from"                  the jaws hold it, both signs say so
    placed      "at"                    it stands there now ("gone": in the waste bin). If the arm brought it, also
                                        "grip": the sides by which the jaws held it, "long" or "short"
    uncertain   "places"                it can be at any of these
    spin, spun  "plates", "g", "duration"       before and after a spin. "plates" is bucket -> plate
    error       "error"                 the first error, word for word

"t" is the lab time in seconds.
"""

import dataclasses
import json
import os
import pathlib

from .places import STORES, is_inside


@dataclasses.dataclass
class Plate:
    places: list[str]                   # one place; more than one if it is uncertain
    outside_since: float | None = None  # lab time; None while it is in the incubator or the cold store
    longest: float = 0                  # seconds, of the trips that are over
    grip: str | None = None             # how the arm held it when it put it down here; None if somebody else did


class PlateList:
    """Where every plate is, as far as the program knows. It is worked out here, from the journal's lines only."""

    def __init__(self, lines=()):
        self._plates: dict[str, Plate] = {}
        for line in lines:
            self.add(line)

    def add(self, line: dict) -> None:
        match line["kind"]:
            case "appeared":
                self._plates[line["plate"]] = Plate([])
                self._now_at(line, [line["at"]])
            case "in_hand":
                self._now_at(line, ["arm"])
            case "placed":
                self._now_at(line, [line["at"]])
            case "uncertain":
                self._now_at(line, line["places"])

    def _now_at(self, line: dict, places: list[str]) -> None:
        plate = self._plates[line["plate"]]
        plate.places, plate.grip = list(places), line.get("grip")
        if all(place == "gone" or (is_inside(place) and place.split(".")[0] in STORES) for place in places):
            if plate.outside_since is not None:
                plate.longest = max(plate.longest, line["t"] - plate.outside_since)
            plate.outside_since = None
        elif plate.outside_since is None:
            plate.outside_since = line["t"]

    # ---- questions

    def names(self) -> list[str]:
        return list(self._plates)

    def places(self, plate: str) -> list[str]:
        """One place, or all the possible ones."""
        return self._plates[plate].places

    def is_certain(self, plate: str) -> bool:
        return len(self.places(plate)) == 1

    def where(self, plate: str) -> str:
        """For people: "tecan", or "uncertain: arm or tecan"."""
        text = " or ".join(self.places(plate))
        return text if self.is_certain(plate) else f"uncertain: {text}"

    def at(self, place: str) -> str | None:
        """The plate that certainly stands there."""
        return next((name for name, plate in self._plates.items() if plate.places == [place]), None)

    def perhaps_at(self, place: str) -> str | None:
        """An uncertain plate that could be there."""
        return next((name for name, plate in self._plates.items() if len(plate.places) > 1 and place in plate.places), None)

    def grip(self, plate: str) -> str | None:
        """By which sides the arm held it when it put it down where it is now. None if the arm did not bring it."""
        return self._plates[plate].grip

    def outside_since(self, plate: str) -> float | None:
        return self._plates[plate].outside_since

    def minutes_outside(self, plate: str, t: float) -> float:
        since = self.outside_since(plate)
        return 0 if since is None else (t - since) / 60

    def longest_outside(self, plate: str, t: float) -> float:
        """Minutes: the longest trip so far. A trip that goes on counts too."""
        return max(self._plates[plate].longest / 60, self.minutes_outside(plate, t))


class Journal:
    """The file, and `plates`: the list that belongs to it. Without a path only the list, for a rehearsal."""

    def __init__(self, path):
        self._count, self.plates, self._file = 0, PlateList(), None
        if path is None:
            return
        path = pathlib.Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._file = open(path, "x", encoding="utf-8", newline="\n")      # "x": never write over an old journal

    def write(self, t: float, kind: str, plate: str | None, **facts) -> dict:
        self._count += 1
        line = {"n": self._count, "t": t, "kind": kind, "plate": plate, **facts}
        if self._file:
            self._file.write(json.dumps(line, ensure_ascii=False) + "\n")
            self._file.flush()
            os.fsync(self._file.fileno())   # out of Windows' memory too: a power cut must not lose it
        self.plates.add(line)
        return line

    def close(self) -> None:
        if self._file:
            self._file.close()


def read_journal(path) -> list[dict]:
    """All lines of a journal, also of a program that was killed. `PlateList(lines)` tells where the plates were."""
    whole = pathlib.Path(path).read_text(encoding="utf-8").split("\n")[:-1]     # what has no line end is not a line
    return [json.loads(line) for line in whole]
