"""What goes wrong while a script runs, told once for each cause and in plain words.

    story = Story()
    story.hear(step, lines, findings)       # what PyLabRobot has logged and what the collision check has found, for one command
    story.stop(step, error, line)           # the script ended with this error
    story.told                              # Told, one for each cause, in the order in which they began
    story.notes()                           # what is only worth a line in the event log

A trough that runs dry is the reason for the example: PyLabRobot logs a line for each channel, the wells get too little, the tips press on the floor, and one round
later the script ends. That is one thing that happened, so it is one entry, and it grows.
"""

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

NUMBER = r"([\d.]+)"
SHARED = re.compile(rf"channel (\d+) draws {NUMBER} uL from (.+), which holds {NUMBER} uL: by that count it reaches about {NUMBER} uL, the rest is air")
ONE_BY_ONE = re.compile(rf"channel (\d+) draws {NUMBER} uL from (.+), which holds {NUMBER} uL; the rest is air")      # the version from the internet
GIVES = re.compile(rf"channel (\d+) dispenses {NUMBER} uL into (.+) from a tip holding {NUMBER} uL; the rest is air")
STAYS = re.compile(rf"about {NUMBER} uL stay in (.+?); (with less than about .+)")
CAPPED = re.compile(rf"the tip in (.+) is capped at .+ mm: immersion depth {NUMBER} -> {NUMBER} mm, .+")
WELL = re.compile(r"(.+)_well_([A-P]\d+)")
NOTHING_FOUND = re.compile(r"channel (\d+) found no liquid in (.+)")
FOUND = re.compile(r"(on the way (?:up|across|down)) (.+), at (x -?\d+, y -?\d+, height -?\d+ mm on the deck)", re.S)
ROW = re.compile(r" [A-P]\d+(?: to [A-P]\d+)?$")                # plate A1 to H1 -> plate

ERROR, WARNING = "error", "warning"


@dataclass
class Told:
    key: str
    level: str                          # ERROR: a real robot would break something, or the script has ended. WARNING: look at it
    title: str
    text: str
    step: Optional[int]                 # the step of the script where it began
    help: str = ""
    small: str = ""                     # numbers for who wants them
    finding: Optional[object] = None    # of the collision check: where the picture is marked
    quiet: bool = False                 # it stands in the list, but opens no window
    also: Tuple[int, ...] = ()          # later steps that it touches, such as the wells that get too little

    def __str__(self) -> str:
        return " ".join(filter(None, (f"{self.title}.", self.text, self.help)))


@dataclass
class _Dry:
    """A vessel that runs short."""
    vessel: str
    drawn: str = ""                     # the first time
    later: str = ""                     # and the rounds after it
    deep: bool = True                   # false: there would be enough, but the tips stand too high for it
    wells: Dict[tuple, List[str]] = field(default_factory=dict)        # (plate, asked, gets) -> their names
    short: List[int] = field(default_factory=list)      # the steps in which wells get too little
    pressed: List[str] = field(default_factory=list)
    breaks: bool = False                # a tip goes through its floor or its wall
    end: str = ""


@dataclass
class _Hit:
    text: str
    places: List[str]


class Story:
    def __init__(self) -> None:
        self._told: Dict[str, Told] = {}
        self._dry: Dict[str, _Dry] = {}
        self._hits: Dict[str, _Hit] = {}
        self._notes: List[str] = []
        self._noted: set = set()                # a note comes once, and not again for each column
        self._latest: Optional[str] = None      # the vessel that ran short last: the wells after it get too little because of it

    @property
    def told(self) -> List[Told]:
        return list(self._told.values())

    def notes(self) -> List[str]:
        notes, self._notes = self._notes, []
        return notes

    def _note(self, key: tuple, text: str) -> None:
        if key not in self._noted:
            self._noted.add(key)
            self._notes.append(text)

    def of_step(self, step: int) -> List[Told]:
        return [one for one in self._told.values() if step in (one.step, *one.also)]

    # ------------------------------------------------------------ what is heard
    def hear(self, step: Optional[int], lines: Sequence[str] = (), findings: Sequence[object] = ()) -> List[Told]:
        """What is new or has changed."""
        before = {key: str(one) for key, one in self._told.items()}
        shared: Dict[tuple, int] = {}                   # (vessel, asked, there, each) -> tips
        first_come: Dict[tuple, list] = {}              # (vessel, asked) -> [(channel, what it gets)]
        wells: Dict[tuple, list] = {}                   # (plate, asked, gets) -> names of wells
        capped: Dict[tuple, list] = {}                  # (plate or trough, wanted, is) -> names of wells
        column = _columns(lines)                        # eight wells of a plate are one place to draw from
        for line in lines:
            if found := SHARED.fullmatch(line):
                key = (column.get(found[3], found[3]), *map(_uL, (found[2], found[4], found[5])))
                shared[key] = shared.get(key, 0) + 1
            elif found := ONE_BY_ONE.fullmatch(line):
                first_come.setdefault((column.get(found[3], found[3]), _uL(found[2])), []).append((int(found[1]), _uL(found[4])))
            elif found := GIVES.fullmatch(line):
                well = WELL.fullmatch(found[3])
                plate, name = (well[1], well[2]) if well else ("", found[3])
                wells.setdefault((plate, _uL(found[2]), _uL(found[4])), []).append(name)
            elif found := STAYS.fullmatch(line):
                if float(found[1]):                     # it is still enough, so it is no warning. An empty one is told below, when somebody wants more
                    self._note(("stays", found[2]), f"About {_uL(found[1])} uL stay in {found[2]}. {found[3][:1].upper()}{found[3][1:]}.")
            elif found := CAPPED.fullmatch(line):
                well = WELL.fullmatch(found[1])
                capped.setdefault((well[1] if well else found[1], found[2], found[3]), []).append(well[2] if well else "")
            else:
                self.say(step, line)
        for (place, wanted, is_), names in capped.items():
            self._note((place, wanted, is_), f"The tips stop at the floor of {f'{place} {_row(names)}'.strip() if names[0] else place}: they are {is_} mm deep in the liquid, not {wanted} mm.")
        for (vessel, asked, there, each), tips in shared.items():
            in_wells = vessel in column.values()
            self._draw(vessel, each == "0", deep=not in_wells or float(asked) > float(there), text=(
                f"{tips} tips want {asked} uL each. There are {there} uL in each well, but the tips reach only about {each} uL of it, and draw air for the rest."
                if in_wells and tips > 1 else
                f"{tips} tips want {asked} uL each, but only {there} uL are there: each gets about {each} uL, and air for the rest." if tips > 1 else
                f"A tip wants {asked} uL, but only {there} uL are there: it gets air for the rest."))
        for (vessel, asked), channels in first_come.items():
            self._draw(vessel, all(gets == "0" for _, gets in channels), _first_come(asked, channels))
        for (plate, asked, gets), names in wells.items():
            if self._latest is None:
                self.say(step, _wells(plate, asked, gets, names), "Too little in the wells")
            else:
                known = self._dry[self._latest].wells.setdefault((plate, asked, gets), [])
                known += [name for name in names if name not in known]
                self._dry[self._latest].short.append(step)
        for finding in findings:
            self._found(step, finding)
        for vessel in self._dry:
            self._tell_dry(vessel, step)
        return [one for key, one in self._told.items() if before.get(key) != str(one)]

    def say(self, step: Optional[int], text: str, title: str = "Look at this", level: str = WARNING) -> None:
        """Something that we have no better words for."""
        self._told.setdefault(text, Told(text, level, title, text[:1].upper() + text[1:] + ("" if text[-1:] in ".!?" else "."), step))

    def stop(self, step: Optional[int], error: str, line: Optional[int] = None) -> List[Told]:
        """`error`: its text, with the name of its class if that says something."""
        found = NOTHING_FOUND.search(error)
        at = f"line {line}" if line else "this place"
        if found is None:
            self.say(step, error, f"The script has ended at {at}" if line else "The script has ended", ERROR)
            return [self._told[error]]
        vessel = next((dry.vessel for dry in self._dry.values() if _holds(dry.vessel, found[2])), found[2])
        dry = self._short(vessel)
        dry.end = f"Nothing is left {'in the next round' if dry.drawn else 'in it'}: channel {found[1]} finds no liquid, and the script ends at {at}."
        self._tell_dry(vessel, step)
        return [self._told[f"dry {vessel}"]]

    # ------------------------------------------------------------ a vessel that runs short
    def _short(self, vessel: str) -> _Dry:
        self._latest = vessel
        return self._dry.setdefault(vessel, _Dry(vessel))

    def _draw(self, vessel: str, nothing: bool, text: str, deep: bool = True) -> None:
        dry = self._short(vessel)
        if not dry.drawn:
            dry.drawn, dry.deep = text, deep
        elif nothing and text != dry.drawn:
            dry.later = "After that they get only air."

    def _tell_dry(self, vessel: str, step: Optional[int]) -> None:
        dry, key = self._dry[vessel], f"dry {vessel}"
        finding = None
        for hit in [one for one in self._told.values() if one.key != key and one.finding is not None and _about(one.finding, vessel)]:       # the tips are at its floor because it is dry
            del self._told[hit.key]
            dry.breaks |= hit.level == ERROR
            finding, part = finding or hit.finding, hit.finding.part
            wall = "wall" in hit.finding.thing
            dry.pressed.append((f"{part} {'also hit' if part.startswith('the tips') else 'also hits'} its wall" if wall else "the tips go down to its floor and press on it"))
        known = self._told.get(key)
        pressed = sorted(dict.fromkeys(dry.pressed), key=lambda one: "wall" in one)
        parts = [dry.drawn, dry.later, _sentence(", and ".join(pressed)), *(_wells(*key, names) for key, names in dry.wells.items()), dry.end]
        self._told[key] = Told(key, ERROR if dry.end or dry.breaks else WARNING, f"The liquid in {vessel} runs out" if dry.deep else f"The tips do not reach enough liquid in {vessel}", " ".join(filter(None, parts)),
                               known.step if known else step, f"Put more liquid into {vessel} before the start, or draw less." if dry.deep else "Go deeper into the wells, with liquid_heights, or put more liquid in.", finding=(known and known.finding) or finding, also=tuple(dict.fromkeys(dry.short)))

    # ------------------------------------------------------------ the collision check
    def _found(self, step: Optional[int], finding) -> None:
        said = FOUND.fullmatch(finding.text)
        way, text, small = said.groups() if said else ("", finding.text, "")
        text = re.sub(r"touch, [^,]+, ", "touch ", text)
        place = ROW.search(finding.thing)
        same = f"{step} {finding.level} {finding.part} {ROW.sub('', finding.thing)} {way}"
        hit = self._hits.get(same)
        if hit is None:
            hit = self._hits[same] = _Hit(_sentence(f"{text}, {way}" if way else text), [])
        hit.places.append(place[0].strip() if place else "")
        more = hit.places[1:]
        again = "" if not more else "The same once more" if len(more) == 1 else f"The same {len(more)} times more"
        where = more and more[-1]
        again += f"{', the last at' if len(more) > 1 else ' at'} {where}." if where else "." if more else ""
        known = self._told.get(same)
        title, help_ = _title_and_help(finding, text)
        self._told[same] = Told(same, finding.level, title, " ".join(filter(None, (hit.text, again))), step, help_, small, known.finding if known else finding,
                                quiet=finding.level == WARNING)


def _about(finding, vessel: str) -> bool:
    return finding.thing in (f"the floor of {vessel}", f"the wall of {vessel}")


def _title_and_help(finding, text: str) -> Tuple[str, str]:
    if "would miss" in text:
        return "They would miss it", "Look on which track it stands in the script and on the deck, and at the offsets."
    if "too low" in text:
        return "Collision on the way", "Go across higher: minimum_traverse_height_start of this command, or minimum_traverse_height_end of the one before."
    if finding.level == WARNING:
        return "The tips touch the floor" if "the floor of" in text else "It touches", "The floor can close a tip. Stay a little higher, with liquid_heights." if "the floor of" in text else ""
    if "the floor of" in text:
        return "Collision with the floor", "Look at liquid_heights, and whether it stands as high on the deck as in the script."
    return "Collision", ""


# ---------------------------------------------------------------- words
def _columns(lines: Sequence[str]) -> Dict[str, str]:
    """plate_well_A1 -> plate A1 to H1, for the wells that this command draws from."""
    names: Dict[str, List[str]] = {}
    for line in lines:
        found = SHARED.fullmatch(line) or ONE_BY_ONE.fullmatch(line)
        well = found and WELL.fullmatch(found[3])
        if well:
            names.setdefault(well[1], []).append(well[2])
    return {f"{plate}_well_{name}": f"{plate} {_row(some)}" for plate, some in names.items() for name in some}


def _holds(place: str, vessel: str) -> bool:
    """Is this vessel, or this well, the place or a part of it?"""
    well, row = WELL.fullmatch(vessel), re.fullmatch(r"(.+) ([A-P])(\d+) to ([A-P])(\d+)", place)
    return place == vessel or bool(well and (place == f"{well[1]} {well[2]}" or row and row[1] == well[1] and row[3] == row[5] == well[2][1:] and row[2] <= well[2][0] <= row[4]))


def _sentence(text: str) -> str:
    return text and text[:1].upper() + text[1:] + "."


def _first_come(asked: str, channels: List[Tuple[int, str]]) -> str:
    some = [f"channel {channel} gets {gets} uL and not {asked} uL" for channel, gets in channels if gets != "0"]
    none = [channel for channel, gets in channels if gets == "0"]
    if none:
        in_a_row = none == list(range(none[0], none[-1] + 1))
        some.append(f"channel {none[0]} gets nothing" if len(none) == 1 else f"channels {f'{none[0]} to {none[-1]}' if in_a_row else ', '.join(map(str, none))} get nothing")
    return _sentence(f"{', '.join(some)}, only air")


def _wells(plate: str, asked: str, gets: str, names: List[str]) -> str:
    return f"{len(names)} {'well gets' if len(names) == 1 else 'wells get'} {gets} uL and not {asked} uL: {f'{plate} {_row(names)}'.strip()}."


def _row(names: List[str]) -> str:
    letters, columns = [ord(name[0]) for name in names], {name[1:] for name in names}
    whole = sorted(map(int, columns)) if all(name[1:].isdigit() for name in names) else []
    if len(whole) > 1 and len(names) == 8 * len(whole) and whole == list(range(whole[0], whole[-1] + 1)):       # the columns of a plate with 96 wells
        return f"columns {whole[0]} to {whole[-1]}" if len(whole) > 2 else f"columns {whole[0]} and {whole[1]}"
    in_a_row = len(names) > 2 and len(columns) == 1 and letters == list(range(letters[0], letters[0] + len(names)))
    return f"{names[0]} to {names[-1]}" if in_a_row else ", ".join(names)


def _uL(number: str) -> str:
    return f"{float(number):.1f}".removesuffix(".0")
