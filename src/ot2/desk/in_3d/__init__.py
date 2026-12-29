"""The 3D page of a run that was started from the page of the gel run: the same program for the eye. The title and the words of a person, PyLabRobot's
own tools behind one button "More", the step that runs in full, and the gel map of the page in a corner, which fills as the robot works.

Nothing of this is on the 3D page of another protocol, nor in the other lab.
"""

import pathlib

from src.plr_collisions.front import Addon

from ..loaded import in_the_gels

HERE = pathlib.Path(__file__).parent
PAGE = HERE.parent / "page"
WORDS = {"home": "New gel run", "home_done": "To the gel map", "time_label": "Robot time", "light": "Done",
         "leave_text": "The robot stops where it is, and this run cannot go on later. The gel stays half loaded, and the tips that were taken "
                       "count as used.",
         "leave_early": "Nothing is in the gel yet. The run cannot go on later.",
         "hint_end": "Going back is not possible. \u201cNew gel run\u201d stops this run.",
         "hint_over": "This run is over. \u201cTo the gel map\u201d leads back to the page.",
         "gone": "This run is over. If the whole program has ended, start it again before you press \u201cNew gel run\u201d.",
         "list_title": "The robot has tried the run out once, without waiting, before it began."}


def dress(lab, plan, theme: str) -> Addon:
    """`plan`: what this run does. `theme`: dark or light, as the page is."""
    told = plan.to_json()
    return Addon("gelrun", HERE, {"plan.json": lambda: told, "gel.json": lambda: in_the_gels(lab, plan)},
                 files={name: PAGE / name for name in ("draw.js", "picture.css")},
                 changes={"/": (("<title>PyLabRobot Visualizer 3D</title>", "<title>Gel run, simulated</title>"),
                                ("<body>", f'<body class="gel-run" data-theme="{theme}">'))})
