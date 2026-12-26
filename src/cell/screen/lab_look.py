"""How our lab is shown in PyLabRobot's 3D viewer: the views with a button, and the names on the blocks. The look itself: src/plr_look."""

from src.plr_look import View, better_look

MACHINES = ((0, 0, 0), (3950, 2290, 2050))      # they stand in the first 4 m of the room, behind them is only floor

LAB_LOOK = better_look(
    [View("Whole lab", box=MACHINES, from_=(-0.5, -1, 0.48)),
     View("Centrifuge", ["centrifuge"], from_=(0.5, 1, 0.12)),
     View("Pipetting robot", ["robot"], from_=(-0.15, -1, 0.95)),
     View("Arm", ["arm_z_column", "arm_link_1", "arm_link_2"], from_=(-1, -0.1, 0.3))],
    names={"incubator": "Incubator", "cold": "Cold store", "chiller (box)": "Chiller", "sealer (box)": "Sealer",
           "intellixcap (box)": "IntelliXcap", "freezer (box)": "Freezer", "freezer_base (box)": "Freezer base",
           "waste_bin (box)": "Waste", "benchcel (box)": "BenchCel", "power_cabinet (box)": "Power cabinet",
           "cytation5 (box)": "Cytation 5", "tecan (box)": "Tecan reader"})
