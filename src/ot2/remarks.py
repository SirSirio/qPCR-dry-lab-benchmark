"""What the check of the ways has found, in plain words. One event is one sentence; its numbers are lines of their own, for whoever asks.

    A collision:    The tips on nozzles 1 to 8 would go 19.1 mm into the strip rack 1, on the way to strip 1.
    A light touch:  At the tube of loading buffer the pipette brushes the tubes of ladder 1 and ladder 2, and the tip slides down the wall.
"""

from dataclasses import dataclass

TIPS, NOZZLES = "the tip on nozzle", "nozzle"


@dataclass(frozen=True)
class Touch:
    """One part of the pipette and one thing on the deck, in one move."""
    part: str                               # "the tip on nozzle 3", "nozzle 8", "the ejector of the pipette"
    thing: str
    kind: str                               # collision, touch, near
    how: str = ""                           # for a touch: wall, floor, gel (a tip in its own tube or well) or brush
    gap: float = 0.0                        # mm of air; below 0 so deep they would meet, seen from above
    numbers: str = ""                       # what is known about it, for people who want to know more
    at: tuple = (0.0, 0.0, 0.0)             # mm on the deck
    share: float = 0.0                      # at which part of the move

    @property
    def family(self) -> str:
        return next((family for family in (TIPS, NOZZLES) if self.part.startswith(family + " ")), self.part)


def together(family: str, parts: list[str]) -> str:
    """the tip on nozzle 3; the tips on nozzles 1 to 8; nozzles 2, 5 and 8"""
    if len(parts) == 1:
        return parts[0]
    numbers = sorted(int(part.rsplit(" ", 1)[1]) for part in parts)
    row = numbers == list(range(numbers[0], numbers[-1] + 1)) and len(numbers) > 2
    told = f"{numbers[0]} to {numbers[-1]}" if row else listed([str(number) for number in numbers])
    return f"the tips on nozzles {told}" if family == TIPS else f"nozzles {told}"


def listed(words: list[str]) -> str:
    """a, b and c"""
    return ", ".join(words[:-1]) + " and " + words[-1] if len(words) > 1 else "".join(words)


def sentence(text: str) -> str:
    return text[:1].upper() + text[1:] + "."


def collision(touches: list[Touch], goal: str) -> str:
    """`touches`: of one family with one thing, the deepest first."""
    first = touches[0]
    way = f", on the way to {goal}" if goal else ""
    return sentence(f"{together(first.family, [one.part for one in touches])} would go {-first.gap:.1f} mm into {first.thing}{way}")


HOW = {"wall": "slide{s} down the wall of {its} tube", "floor": "press{es} on the floor of {its} tube",
       "gel": "touch{es} the gel at the edge of {its} well"}


def light(touches: list[Touch], goal: str) -> str:
    """One sentence about all that one move touches lightly."""
    parts = []
    if brushed := sorted({one.thing for one in touches if one.how == "brush"}):
        parts.append(f"the pipette brushes {_things(brushed)}")
    for how, words in HOW.items():
        count = len([one for one in touches if one.how == how])
        if count:
            one = count == 1
            said = words.format(s="s" * one, es="es" * one, its="its" if one else "their")
            parts.append(f"the tip{'s' * (not one)} {said}")
    return sentence((f"at {goal} " if goal else "") + listed(parts))


def _things(names: list[str]) -> str:
    """the tubes of ladder 1 and ladder 2, instead of: the tube of ladder 1 and the tube of ladder 2"""
    same = "the tube of "
    if len(names) > 1 and all(name.startswith(same) for name in names):
        return "the tubes of " + listed([name[len(same):] for name in names])
    return listed(names)


def number_lines(touches: list[Touch], place: str, time: str) -> list[str]:
    """`place` and `time`: of the first of them, in words."""
    lines = {}
    for one in touches:
        lines.setdefault((one.family, one.thing, one.kind, one.numbers), []).append(one)
    told = []
    for (family, thing, kind, numbers), those in lines.items():
        who = together(family, [one.part for one in those])
        least = min(one.gap for one in those)
        what = numbers or {"collision": f"{-least:.1f} mm deep", "touch": "less than 0.5 mm"}.get(kind, f"{least:.1f} mm of air")
        told.append(f"{who}, {thing}: {what}")
    return [*told, place, time]
