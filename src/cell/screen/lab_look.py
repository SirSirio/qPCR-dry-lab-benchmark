"""How our lab is shown in PyLabRobot's 3D viewer: the first view, and good names for the machines. The look itself: src/plr_look."""

from src.plr_look import View, better_look

MACHINES = ((0, 0, 0), (3950, 2290, 2050))      # they stand in the first 4 m of the room, behind them is only floor
NAMES = {"incubator": "Incubator", "cold": "Cold store", "centrifuge": "Centrifuge", "robot": "Pipetting robot", "arm": "Robot arm",
         "camera_reader": "Picture reader", "tecan": "Tecan reader", "sealer": "Sealer", "capper": "Capper", "freezer": "Freezer",
         "plate_stacker": "Plate stacker", "cooler": "Cooler of the cold store",
         # the same as plain blocks, while they have no model
         "cytation5 (box)": "Picture reader", "tecan (box)": "Tecan reader", "intellixcap (box)": "Capper", "benchcel (box)": "Plate stacker",
         "waste_bin (box)": "Waste", "chiller (box)": "Cooler"}
SIDES = {"arm": (-1, -0.1, 0.3)}                # along its rail

LAB_LOOK = better_look(View("Whole lab", box=MACHINES, from_=(-0.5, -1, 0.48)), names=NAMES, sides=SIDES)
