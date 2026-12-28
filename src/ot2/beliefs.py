"""What the program believes, against what is there.

PyLabRobot notes what is in each tube. While the robot still pumps, the new volume is only "pending": so during a stroke one can read from the
program's own deck which tubes it means. The lab knows which ones really stand under the tips. If the two are not the same, a place is wrong, and
without this nobody would notice: a real robot has no eyes for it.
"""

from pylabrobot.resources import Container, Resource, Trash


class Beliefs:
    """`deck`: the program's. `thing`: name of a tube -> what people call it."""

    def __init__(self, deck: Resource, thing):
        self.thing = thing
        tubes = [one for one in deck.get_all_children() if isinstance(one, Container) and not isinstance(one, Trash) and hasattr(one, "tracker")]
        self._tubes = sorted(tubes, key=lambda one: -one.get_location_wrt(deck).y)      # 8 wells of a gel may belong to two lanes

    def meant(self) -> list[str]:
        """The names of the tubes that the program pumps from or into just now, those of a strip from the back to the front. None: the air."""
        return [tube.name for tube in self._tubes if abs(tube.tracker.pending_volume - tube.tracker.volume) > 1e-9]

    def called(self, names: list[str]) -> str:
        """gel 1, left row, lane 1 and the loading buffer strip"""
        return " and ".join(dict.fromkeys(self.thing(name) for name in names))

    def wrong_place(self, drawing: bool, there: list[str | None]) -> str:
        """`there`: what is under each tip. A sentence, or nothing if all is right. Tips with nothing under them are not told here."""
        meant, real = self.meant(), [name for name in there if name]
        pairs = zip(meant, there) if len(meant) == len(there) else ((name if name in meant else "", name) for name in there)     # both from the back
        if all(name is None or name == wanted for wanted, name in pairs):
            return ""
        how = "draws from" if drawing else "gives into"
        if not meant:
            return f"The program means to {'draw' if drawing else 'give'} air, but the tips stand in {self.called(real)}"
        if self.called(meant) == self.called(real):
            return f"The program {how} {self.called(meant)}, but the tips stand in other tubes of {self.called(real)}"
        return f"The program {how} {self.called(meant)}, but the tips stand in {self.called(real)}"


def tips(count: int) -> str:
    return f"{count} tip{'s' * (count != 1)}"
