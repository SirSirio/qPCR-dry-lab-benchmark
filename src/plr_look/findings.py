"""What a collision check has found, on the page of one robot: a panel in plain words, and the place marked in the picture.

    show_star(viewer)
    show_findings(viewer, findings)         # Finding of src/plr_collisions; from any thread, before or after the page is open
    show_findings(viewer, [])               # nothing is wrong any more: the panel and the marks go away

The panel, its button "Look at it" and the marks are those of our container lab, src/plr_collisions/static. Here are only the words for a Hamilton STAR.
"""

import re
from typing import Callable, Dict, Optional, Sequence

from pylabrobot.visualizer3D import Viewer3D

from src.plr_collisions.check import Finding
from src.plr_collisions.front import Addon
from src.plr_collisions.viewer import STATIC, CollisionView

WORDS = (                                                       # a name in the tree -> what a person calls it. The first that fits counts
    (r".*pipette_channel_(\d+)_tip_mounting_shaft", r"the end of channel \1"),
    (r".*pipette_channel_(\d+)", r"channel \1"),
    (r".*channel_carriage_(\d+)", r"the holder of channel \1"),
    (r".*sleeve_end_(\d+)", r"the end of channel \1"),
    (r"(.+)_tipspot_([A-P]\d+)#\d+", r"the tip from \2 of \1"),
    (r".*_x_arm", "the arm"),
    (r".*_head96.*", "the 96-head"),
    (r".*_iswap_.*", "the plate gripper"),
    (r".*_waste_block", "the waste block"),
    (r".*_core_grippers?.*", "the small grippers at the waste block"),
    (r".*_teaching_tip_rack.*", "the teaching needles at the waste block"),
    (r".*_autoload_.*", "the loader"),
    (r".*_deck", "the deck"),
)


class Findings:
    """What the page asks for every half second. One for each viewer, made by `show_star`."""

    def __init__(self) -> None:
        self.found: Sequence[Finding] = ()
        self.say: Callable[[Finding], str] = plain_words

    def as_data(self) -> list:
        return as_places(self.found, self.say)

    def addon(self) -> Addon:
        return Addon("collisions", STATIC, {"findings.json": self.as_data})


def as_places(findings: Sequence[Finding], say: Callable[[Finding], str] = str) -> list:
    """Findings as the page needs them. Also for a page with a list of problems of its own: `window.plrCollisions.look(place)` goes there and marks it."""
    view = CollisionView.__new__(CollisionView)                 # only its way to write findings down; it starts no server
    view.found, view.say, view.step_of = findings, say, lambda finding: None
    return [{**one, "part": named(one["part"]), "thing": named(one["thing"]), "title": "Collision: here the robot would hit something"} for one in view.as_data()]


def show_findings(viewer: Viewer3D, findings: Sequence[Finding], say: Optional[Callable[[Finding], str]] = None) -> None:
    """Puts these findings in the place of those before. `say` makes the text of one; without it, see `plain_words`."""
    holder = getattr(viewer, "_findings", None)
    if holder is None:
        raise ValueError("this viewer does not have the page for one robot yet: call show_star(viewer) first")
    holder.say = say or plain_words
    holder.found = tuple(findings)


def named(name: str) -> str:
    """"STARlet_pipette_channel_4" -> "channel 4". What we do not know keeps the name that the script gave it."""
    for pattern, words in WORDS:
        if re.fullmatch(pattern, name):
            return re.sub(f"^{pattern}$", words, name).replace("_", " ")
    return name.replace("_", " ")


def plain_words(finding: Finding) -> str:
    part, thing = named(finding.part), named(finding.thing)
    said: Dict[str, str] = {
        "collision": f"{part} would hit {thing}, {max(1, round(finding.depth))} mm deep.",
        "stands in": f"{part} is inside {thing} already.",
        "touches": f"{part} touches {thing}.",
        "very close": f"{part} comes very close to {thing}: {finding.gap:.1f} mm are left.",
    }
    text = said.get(finding.kind, str(finding))
    return text[:1].upper() + text[1:]
