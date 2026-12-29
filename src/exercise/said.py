"""What PyLabRobot writes into its log while a script runs, in plain sentences for the page.

PyLabRobot says one line for each channel, for whoever programs. Eight channels at a trough that runs short are 16 lines in the terminal, and the page said
nothing. Here the lines of one step are put together. A sentence that we do not know stays as it is.
"""

import logging
import re
from typing import Dict, List, Tuple

NUMBER = r"([\d.]+)"
SHARED = re.compile(rf"channel (\d+) draws {NUMBER} uL from (.+), which holds {NUMBER} uL: by that count it reaches about {NUMBER} uL, the rest is air")
ONE_BY_ONE = re.compile(rf"channel (\d+) draws {NUMBER} uL from (.+), which holds {NUMBER} uL; the rest is air")      # the version from the internet
GIVES = re.compile(rf"channel (\d+) dispenses {NUMBER} uL into (.+) from a tip holding {NUMBER} uL; the rest is air")
STAYS = re.compile(rf"about {NUMBER} uL stay in (.+?); (with less than about .+)")
CAPPED = re.compile(rf"the tip in (.+) is capped at .+ mm: immersion depth {NUMBER} -> {NUMBER} mm, .+")
WELL = re.compile(r"(.+)_well_([A-P]\d+)")
NOTHING_FOUND = re.compile(r"channel (\d+) found no liquid in (.+)")


class Said(logging.Handler):
    """Add it to the logger "pylabrobot". `take` gives what came since the last time."""

    def __init__(self) -> None:
        super().__init__(logging.WARNING)
        self.lines: List[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(record.getMessage())

    def take(self) -> Tuple[List[str], List[str]]:
        """The warnings, and what is only worth a note."""
        lines, self.lines = self.lines, []
        return _sentences(lines)


def plain(error: str) -> str:
    """The text of an error."""
    found = NOTHING_FOUND.fullmatch(error)
    return f"There is no liquid left in {found[2]}: channel {found[1]} searched for it down to the floor." if found else error


def _sentences(lines: List[str]) -> Tuple[List[str], List[str]]:
    shared: Dict[tuple, int] = {}               # (vessel, asked, there, each) -> tips
    first_come: Dict[tuple, list] = {}          # (vessel, asked) -> [(channel, what it gets)]
    wells: Dict[tuple, list] = {}               # (plate, asked, gets) -> names of wells
    others, notes = [], []
    for line in lines:
        if found := SHARED.fullmatch(line):
            key = (found[3], *map(_uL, (found[2], found[4], found[5])))
            shared[key] = shared.get(key, 0) + 1
        elif found := ONE_BY_ONE.fullmatch(line):
            first_come.setdefault((found[3], _uL(found[2])), []).append((int(found[1]), _uL(found[4])))
        elif found := GIVES.fullmatch(line):
            well = WELL.fullmatch(found[3])
            plate, name = (well[1], well[2]) if well else ("", found[3])
            wells.setdefault((plate, _uL(found[2]), _uL(found[4])), []).append(name)
        elif found := STAYS.fullmatch(line):
            others.append(f"Now {found[2]} is empty." if float(found[1]) == 0 else f"About {_uL(found[1])} uL stay in {found[2]}. {found[3][:1].upper()}{found[3][1:]}.")
        elif found := CAPPED.fullmatch(line):
            notes.append(f"The tips stop at the floor of {found[1]}: they are {found[3]} mm deep in the liquid, not {found[2]} mm.")
        else:
            others.append(plain(line))
    warnings = [f"Not enough liquid in {vessel}: {tips} tips want {asked} uL each, but only {there} uL are there. Each gets about {each} uL and draws air for the rest."
                if tips > 1 else f"Not enough liquid in {vessel}: a tip wants {asked} uL, but gets about {each} uL and draws air for the rest."
                for (vessel, asked, there, each), tips in shared.items()]
    warnings += [_first_come(vessel, asked, channels) for (vessel, asked), channels in first_come.items()]
    for (plate, asked, gets), names in wells.items():
        one = len(names) == 1
        place = f"{plate} {_row(names)}".strip()
        warnings.append(f"{len(names)} {'well gets' if one else 'wells get'} {gets} uL and not {asked} uL, because the {'tip holds' if one else 'tips hold'} no more: {place}.")
    return list(dict.fromkeys(warnings + others)), list(dict.fromkeys(notes))


def _first_come(vessel: str, asked: str, channels: List[Tuple[int, str]]) -> str:
    some = [f"channel {channel} gets {gets} uL and not {asked} uL" for channel, gets in channels if gets != "0"]
    none = [channel for channel, gets in channels if gets == "0"]
    if none:
        in_a_row = none == list(range(none[0], none[-1] + 1))
        some.append(f"channel {none[0]} gets nothing" if len(none) == 1 else
                    f"channels {f'{none[0]} to {none[-1]}' if in_a_row else ', '.join(map(str, none))} get nothing")
    return f"Not enough liquid in {vessel}: {', '.join(some)}. They draw air for the rest."


def _row(names: List[str]) -> str:
    letters, columns = [ord(name[0]) for name in names], {name[1:] for name in names}
    in_a_row = len(names) > 2 and len(columns) == 1 and letters == list(range(letters[0], letters[0] + len(names)))
    return f"{names[0]} to {names[-1]}" if in_a_row else ", ".join(names)


def _uL(number: str) -> str:
    return f"{float(number):.1f}".removesuffix(".0")
