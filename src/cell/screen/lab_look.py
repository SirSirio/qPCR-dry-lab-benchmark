"""How our lab is shown in PyLabRobot's 3D viewer: the first view, and good names for the machines. The look itself: src/plr_look."""

from src.plr_look import LookInto, Row, View, better_look

MACHINES = ((0, 0, 0), (3950, 2290, 2050))      # they stand in the first 4 m of the room, behind them is only floor.
# The view goes along the arm's rail, from the end where the front of the arm is seen: its links, its hand and the plate in it.
NAMES = {"incubator": "Incubator", "cold": "Cold store", "centrifuge": "Centrifuge", "robot": "Pipetting robot", "arm": "Robot arm",
         "camera_reader": "Picture reader", "tecan": "Tecan reader", "sealer": "Sealer", "capper": "Capper", "freezer": "Freezer",
         "plate_stacker": "Plate stacker", "cooler": "Cooler of the cold store"}
# Where the camera shall stand, if the front is not the good side: the arm from along its rail, some machines from where the arm hands over.
SIDES = {"arm": (1, 0.25, 0.4), "freezer": (0.3, 1, 0.5), "capper": (0.8, 1, 0.5), "sealer": (1, 0.8, 0.6), "centrifuge": (0.5, 1, 0.12),
         "incubator": (-0.7, 1, 0.45), "cold": (0.35, 1, 0.9)}   # these two so that one sees the shovel behind the glass
# The deck with the tips, the plates and the eight channels above them. The arm of the robot hangs over it, so one must look from low down.
PIPETTING = LookInto(["robot_tips", "robot_plates", "robot_troughs"], from_=(-0.45, -1, 0.42), above=110, keep=330)
IN_ROOM = {"g": {}, "f": {"camera_reader": (0.6, -0.6, 0.8)}}         # in room F it looks at the pipetting robot, not at the arm

# Not quite from above: from exactly there PyLabRobot changes to a plan, in which the arm is seen through.
TOP = View("Top", box=MACHINES, from_=(0, -0.06, 1))
ROWS = [Row("Front wall", from_=(0, 1, 0.12), note="The machines at the back wall are not shown."),
        Row("Back wall", from_=(0, -1, 0.12), note="The machines at the front wall are not shown.")]
SPARE = ("new plate", "plates", "buffer")               # they wait on a shelf or in the stacker. A new plate gets a name, N1, when it comes out


def lab_look(version: str):
    """The look of room "g" or "f"."""
    return better_look(View("Whole lab", box=MACHINES, from_=(1, 0.05, 0.8)), names=NAMES, sides=SIDES | IN_ROOM[version], look_into={"robot": PIPETTING},
                       more=[TOP], rows=ROWS, spare=SPARE)
