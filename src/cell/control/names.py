"""What people call the things of the room. In the drawing and in rooms/*.json they have short names like "rackB_shelf1000".

A thing that is not in here keeps its own name. A piece of a machine is called "tecan: open flap" (machine_models.py), and becomes
"the Tecan reader (open flap)"; a piece of the furniture is called "microspin_frame leg 1".
"""

import re

NAMES = [       # a pattern for the whole name -> the words. The first one that fits counts
    (r"rack([A-Z])_shelf(\d+)", r"the shelf at \2 mm in rack \1"), (r"rack([A-Z])_post\d", r"a post of rack \1"), (r"rack([A-Z])", r"rack \1"),
    (r"incubator", "the incubator"), (r"cold", "the cold store"), (r"cytomat_\w+", "the shelf of the incubators"), (r"cyto_post\d", "a post of the incubators"),
    (r"centrifuge_door", "the centrifuge's door"), (r"centrifuge(_\w+)?|microspin", "the centrifuge"), (r"microspin_frame", "the frame under the centrifuge"),
    (r"intellixcap|capper", "the capper"),
    (r"cytation5|camera_reader", "the picture reader"), (r"reader_(table|leg\d)", "the table of the picture reader"),
    (r"tecan", "the Tecan reader"), (r"sealer", "the sealer"),
    (r"freezer(_base)?", "the freezer"), (r"benchcel_nest", "the plate spot of the stacker"), (r"benchcel|stacker|plate_stacker", "the stacker"), (r"benchcel_table", "the table of the stacker"),
    (r"robot|starlet", "the pipetting robot"), (r"starlet_(table|leg\d)", "the table of the pipetting robot"),
    (r"nest_in|starlet_nest", "the plate spot robot.in"), (r"nest_out", "the plate spot robot.out"),
    (r"under_shelf(_low)?", "the shelf under the pipetting robot"), (r"turning_nest_(left|right)", r"the \1 turning place"),
    (r"waste_bin", "the waste bin"), (r"rail", "the rail of the arm"), (r"chiller", "the chiller"), (r"power_cabinet", "the power cabinet"),
    (r"tips_\d", "a box of tips"), (r"(empty|filled)[_ ]tubes_\d", r"a rack of \1 tubes"), (r"plates_\d", "a stack of plates"),
    (r"buffer_\d", "a plate spot on the shelf under the pipetting robot"),
    (r"wall at y 0", "the front wall"), (r"wall at y \d+", "the back wall"), (r"wall at x 0", "the end wall"), (r"wall at x \d+", "the wall with the door"),
    (r"floor|ceiling", r"the \g<0>")]


def readable(name: str) -> str | None:
    if place := re.fullmatch(r"guides of (\S+), corner .*", name):
        return f"a corner guide of {place[1]}"
    if ": " in name or re.match(r"[a-zA-Z]+_\w+ ", name):              # a piece of something
        whole, piece = name.split(": " if ": " in name else " ", 1)
        return f"{readable(whole) or whole} ({re.sub(r' [0-9]+$', '', piece)})"
    for pattern, words in NAMES:
        if found := re.fullmatch(pattern, name):
            return found.expand(words)
    return None
