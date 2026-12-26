"""What people call the things of the room. In the drawing and in rooms/*.json they have short names like "rackB_shelf1000".

A thing that is not in here keeps its own name.
"""

import re

NAMES = [       # a pattern for the whole name -> the words. The first one that fits counts
    (r"rack([A-Z])_shelf(\d+)", r"the shelf at \2 mm in rack \1"), (r"rack([A-Z])_post\d", r"a post of rack \1"), (r"rack([A-Z])", r"rack \1"),
    (r"incubator", "the incubator"), (r"cold", "the cold store"), (r"cytomat_\w+", "the shelf of the incubators"), (r"cyto_post\d", "a post of the incubators"),
    (r"centrifuge_door", "the centrifuge's door"), (r"centrifuge(_\w+)?|microspin", "the centrifuge"), (r"microspin_frame", "the frame under the centrifuge"),
    (r"intellixcap_tray", "the tray of the capper"), (r"intellixcap", "the capper"),
    (r"cytation5_tray|reader_tray", "the tray of the picture reader"), (r"cytation5", "the picture reader"), (r"reader_(table|leg\d)", "the table of the picture reader"),
    (r"tecan_tray", "the tray of the Tecan reader"), (r"tecan", "the Tecan reader"), (r"sealer_tray", "the tray of the sealer"), (r"sealer", "the sealer"),
    (r"freezer(_base)?", "the freezer"), (r"benchcel_nest", "the plate spot of the stacker"), (r"benchcel(_table)?", "the stacker"),
    (r"robot|starlet", "the pipetting robot"), (r"starlet_(table|leg\d)", "the table of the pipetting robot"),
    (r"nest_in|starlet_nest", "the plate spot robot.in"), (r"nest_out", "the plate spot robot.out"),
    (r"under_shelf(_low)?", "the shelf under the pipetting robot"), (r"turning_nest_(left|right)", r"the \1 turning place"),
    (r"waste_bin", "the waste bin"), (r"rail", "the rail of the arm"), (r"chiller", "the chiller"), (r"power_cabinet", "the power cabinet"),
    (r"tips_\d", "a box of tips"), (r"(empty|filled)[_ ]tubes_\d", r"a rack of \1 tubes"), (r"plates_\d", "a stack of plates"),
    (r"buffer_\d", "a plate spot on the shelf under the pipetting robot"),
    (r"wall at y 0", "the front wall"), (r"wall at y \d+", "the back wall"), (r"wall at x 0", "the end wall"), (r"wall at x \d+", "the wall with the door"),
    (r"floor|ceiling", r"the \g<0>")]


def readable(name: str) -> str | None:
    name = name.removesuffix(" (box)")
    for pattern, words in NAMES:
        if found := re.fullmatch(pattern, name):
            return found.expand(words)
    return None
