"""Which tips are left in the two racks. Remembered one by one from run to run, in a small file.

    tips = Tips.load("runs/ot2/tips.json")      # a file that is not there yet means: two new racks
    tips.used(10, "A1", "B1")                   # taken now: written into the file at once, so it is known also after a stopped run
    tips.new_rack(10)                           # the person has put a new rack into slot 10

The pipette has 8 nozzles that only move together. With fewer than 8 tips they sit on the back nozzles, and the other nozzles reach over the spots in
front of them: those must be empty, or the nozzles would take the tips there, too. So single tips are taken from the front of a column (row H) to
its back (row A), and of a column the front half (E to H) before the back half (A to D).
"""

import json
import os
import pathlib

ROWS = "ABCDEFGH"                       # A is at the back
STRIP_TIPS, SINGLE_TIPS = 10, 11      # the slots: 10 has columns for the strips, 11 single tips for buffer and ladders


class NoTips(Exception):
    """`slot`: the rack in which too few are left."""

    def __init__(self, slot: int):
        super().__init__(f"Too few tips are left in slot {slot}")
        self.slot = slot


class Tips:
    def __init__(self, gone: dict[int, set[str]] | None = None, path: pathlib.Path | None = None):
        self._gone = {slot: set((gone or {}).get(slot, ())) for slot in (STRIP_TIPS, SINGLE_TIPS)}
        self._path = path

    @classmethod
    def load(cls, path) -> "Tips":
        path = pathlib.Path(path)
        if not path.exists():
            return cls(path=path)
        try:
            told = json.loads(path.read_text(encoding="utf-8"))
            gone = {slot: {check(name) for name in told[str(slot)]} for slot in (STRIP_TIPS, SINGLE_TIPS)}
        except (ValueError, KeyError, TypeError) as error:
            raise ValueError(f"{path} cannot be read ({error}). Delete it and say which racks are new.") from error
        return cls(gone, path)

    def copy(self) -> "Tips":
        """The same memory, but without the file: for a rehearsal."""
        return Tips(self._gone)

    def used(self, slot: int, *names: str) -> None:
        self._gone[slot] |= {check(name) for name in names}
        self._write()

    def not_used(self, slot: int, *names: str) -> None:
        """The robot has refused to take them, before it moved."""
        self._gone[slot] -= set(names)
        self._write()

    def new_rack(self, slot: int) -> None:
        self._gone[slot] = set()
        self._write()

    def is_there(self, slot: int, name: str) -> bool:
        return check(name) not in self._gone[slot]

    def gone(self, slot: int) -> list[str]:
        """In reading order: A1, A2, ..., H12."""
        return sorted(self._gone[slot], key=lambda name: (name[0], int(name[1:])))

    def _write(self) -> None:
        if self._path is None:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        new = self._path.with_suffix(".new")                # first a new file, then in one go over the old one: never half a file
        new.write_text(json.dumps({str(slot): self.gone(slot) for slot in self._gone}), encoding="utf-8")
        os.replace(new, self._path)


def check(name: str) -> str:
    if name[:1] not in ROWS or not name[1:].isdigit() or not 1 <= int(name[1:]) <= 12:
        raise ValueError(f"there is no tip {name!r}")
    return name


class NextTips:
    """Chooses tips for one run, without touching the memory: `strip()`, `half_strip()` and `single()` give the next free ones."""

    def __init__(self, tips: Tips):
        self._tips = tips.copy()

    def strip(self) -> list[str]:
        """8 tips: the next column that is complete."""
        return self._take(STRIP_TIPS, (column(number) for number in range(1, 13)))

    def half_strip(self) -> list[str]:
        """4 tips: first the rest of a column that was begun, or else the front half of a new one."""
        begun, complete = [], []
        for number in range(1, 13):
            back, front = column(number)[:4], column(number)[4:]
            if self._there(STRIP_TIPS, back + front):
                complete.append(front)
            elif not any(self._tips.is_there(STRIP_TIPS, name) for name in front):
                begun.append(back)
            else:
                begun.append(front)
        return self._take(STRIP_TIPS, begun + complete)

    def single(self) -> list[str]:
        """1 tip: the front one of the first column that has any, beginning at the right."""
        return self._take(SINGLE_TIPS, ([f"{row}{number}"] for number in range(12, 0, -1) for row in reversed(ROWS)))

    def _there(self, slot: int, names: list[str]) -> bool:
        return all(self._tips.is_there(slot, name) for name in names)

    def _take(self, slot: int, groups) -> list[str]:
        for names in groups:
            if self._there(slot, names):
                self._tips.used(slot, *names)
                return names
        raise NoTips(slot)


def column(number: int) -> list[str]:
    """The 8 tips of a column, from the back to the front."""
    return [f"{row}{number}" for row in ROWS]
