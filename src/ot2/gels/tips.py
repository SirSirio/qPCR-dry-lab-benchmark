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
import time

ROWS = "ABCDEFGH"                       # A is at the back
COLUMNS = [str(number) for number in range(1, 13)]
PATIENCE = 2.0                          # seconds: on Windows a file cannot be replaced or read while another program has it open
MEMORY = pathlib.Path(__file__).resolve().parents[3] / "runs" / "ot2" / "tips.json"     # not in git
STRIP_TIPS, SINGLE_TIPS = 10, 11      # the slots: 10 has columns for the strips; 11 single tips for buffer and ladders


class NoTips(Exception):
    """`slot`: the rack in which too few are left."""

    def __init__(self, slot: int):
        super().__init__(f"Too few tips are left in slot {slot}")
        self.slot = slot


class Tips:
    def __init__(self, gone: dict[int, set[str]] | None = None, path: pathlib.Path | None = None):
        self._gone = {slot: set((gone or {}).get(slot, ())) for slot in (STRIP_TIPS, SINGLE_TIPS)}
        self._path = path
        self._late = {STRIP_TIPS: set(), SINGLE_TIPS: set()}        # used, but not in the file yet

    @classmethod
    def load(cls, path) -> "Tips":
        return cls(read(pathlib.Path(path)), pathlib.Path(path))

    def copy(self) -> "Tips":
        """The same memory, but without the file: for a rehearsal."""
        return Tips(self._gone)

    def used(self, slot: int, *names: str) -> None:
        """They are taken now. ValueError if one of them was gone already: then two runs have planned with the same tips."""
        names = {check(name) for name in names}
        self.read_again()
        if twice := sorted(names & self._gone[slot]):
            raise ValueError(f"The tips {', '.join(twice)} in slot {slot} were used already, perhaps by another run. Make a new plan.")
        self._gone[slot] |= names
        try:
            self._write()
        except PermissionError:                             # a run must not end for that: it goes on, and tries again later
            self._late[slot] |= names

    def read_again(self) -> None:
        """What another program (the page, another run) has written since."""
        if self._path is not None:
            try:
                self._gone = read(self._path)
            except PermissionError:
                return                                      # locked: then what we know has to do
            for slot, names in self._late.items():
                self._gone[slot] |= names

    def write_late(self) -> str:
        """Writes what could not be written before. If that is still not possible: what the person should know."""
        if not any(self._late.values()):
            return ""
        self.read_again()
        try:
            self._write()
        except PermissionError:
            told = "; ".join(f"slot {slot}: {', '.join(sorted(names))}" for slot, names in self._late.items() if names)
            return f"The memory of the tips could not be written: another program keeps {self._path} open. These tips are used, too: {told}."
        return ""

    def not_used(self, slot: int, *names: str) -> None:
        """The robot has refused to take them, before it moved."""
        self._late[slot] -= set(names)
        self._change(slot, lambda gone: gone - set(names))

    def new_rack(self, slot: int) -> None:
        before = {number: set(names) for number, names in self._gone.items()}, {number: set(names) for number, names in self._late.items()}
        self._late[slot] = set()
        try:
            self._change(slot, lambda gone: set())
        except PermissionError:                             # it was not written down, so it did not happen
            self._gone, self._late = before
            raise

    def is_there(self, slot: int, name: str) -> bool:
        return check(name) not in self._gone[slot]

    def gone(self, slot: int) -> list[str]:
        """In reading order: A1, A2, ..., H12."""
        return sorted(self._gone[slot], key=lambda name: (name[0], int(name[1:])))

    def columns_left(self, halves: int = 0) -> int:
        """Complete columns in slot 10. Two halves that earlier runs have left count as one, if the run has `halves` to load with them."""
        complete, begun = self.columns()
        return len(complete) + min(len(begun), halves) // 2

    def singles_left(self) -> int:
        """In slot 11."""
        return 96 - len(self._gone[SINGLE_TIPS])

    def columns(self) -> tuple[list[list[str]], list[list[str]]]:
        """In slot 10: the complete columns, and the halves of others: a front half or a back half that stands alone in its column."""
        complete, begun = [], []
        for number in range(1, 13):
            names = column(number)
            back, front = ([name for name in half if self.is_there(STRIP_TIPS, name)] for half in (names[:4], names[4:]))
            if len(back) == len(front) == 4:
                complete.append(names)
            elif len(front) == 4 and not back:
                begun.append(front)
            elif len(back) == 4 and not front:
                begun.append(back)
        return complete, begun

    def _change(self, slot: int, change) -> None:
        self.read_again()
        self._gone[slot] = change(self._gone[slot])
        self._write()

    def _write(self) -> None:
        if self._path is None:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        new = self._path.with_suffix(f".{os.getpid()}.new")     # first a new file, then in one go over the old one: never half a file
        new.write_text(json.dumps({str(slot): self.gone(slot) for slot in self._gone}), encoding="utf-8")
        patiently(lambda: os.replace(new, self._path))
        self._late = {slot: set() for slot in self._late}


def patiently(do):
    """Tries again for a while: somebody else has the file open, only for a moment."""
    end = time.monotonic() + PATIENCE
    while True:
        try:
            return do()
        except PermissionError:
            if time.monotonic() > end:
                raise
            time.sleep(0.02)


def read(path: pathlib.Path) -> dict[int, set[str]]:
    if not path.exists():
        return {STRIP_TIPS: set(), SINGLE_TIPS: set()}
    try:
        told = json.loads(patiently(lambda: path.read_text(encoding="utf-8")))
        return {slot: {check(name) for name in told[str(slot)]} for slot in (STRIP_TIPS, SINGLE_TIPS)}
    except (ValueError, KeyError, TypeError) as error:
        raise ValueError(f"The memory of the tips cannot be read ({error}). Delete {path} and put two new racks on the deck.") from error


def check(name: str) -> str:
    if name[:1] not in ROWS or name[1:] not in COLUMNS:
        raise ValueError(f"there is no tip {name!r}")
    return name


class NextTips:
    """Chooses tips for one run, without touching the memory."""

    def __init__(self, tips: Tips):
        self._tips = tips.copy()

    def single(self) -> list[str]:
        """1 tip of slot 11: the front one of the first column that has any, beginning at the right."""
        for name in (f"{row}{number}" for number in range(12, 0, -1) for row in reversed(ROWS)):
            if self._tips.is_there(SINGLE_TIPS, name):
                self._tips.used(SINGLE_TIPS, name)
                return [name]
        raise NoTips(SINGLE_TIPS)

    def for_loads(self, kinds: list[str]) -> list[list[str]]:
        """Tips of slot 10 for all strips and halves of a run, in this order. A "strip" gets the next complete column. A "half" gets the rest of a column that
        was begun, or else the front half of a new one.

        "half and one" is a half whose back tip is taken alone, after the other three, on the 4th nozzle. Then the first three nozzles reach over the
        spots behind it, and those must be empty, too: so it gets a back half (A to D), or a front half with nothing behind it.
        """
        for new in range(len(kinds) + 1):                       # as few new columns for the halves as possible
            found = self._try(self._tips, kinds, new)
            if found is not None:
                return found
        raise NoTips(STRIP_TIPS)

    def _try(self, tips: Tips, kinds: list[str], new: int) -> list[list[str]] | None:
        """The first way that works, with at most `new` new columns for halves."""
        if not kinds:
            return []
        complete, begun = tips.columns()
        if kinds[0] == "strip":
            ways = [(names, new) for names in complete[:1]]
        else:
            ways = [(names, new) for names in begun] + [(names[4:], new - 1) for names in complete[:1] if new and kinds[0] == "half"]
        for names, still_new in ways:
            after = tips.copy()
            after.used(STRIP_TIPS, *names)
            rest = self._try(after, kinds[1:], still_new)
            if rest is not None:
                return [names, *rest]
        return None


def column(number: int) -> list[str]:
    """The 8 tips of a column, from the back to the front."""
    return [f"{row}{number}" for row in ROWS]
