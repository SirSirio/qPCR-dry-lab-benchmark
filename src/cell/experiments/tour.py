"""One plate visits the machines of the lab, one after the other, and goes home. A good first file to read.

At the end a new plate shows the last two places: it comes from the stacker and goes into the waste bin.
"""

from src.cell.control.lab import Lab

PLATES = {"P1": "incubator", "P2": "incubator"}     # P1 makes the tour. P2 is only the counterweight in the centrifuge


async def main(lab: Lab) -> None:
    await lab.move("P1", "centrifuge.bucket1")
    await lab.move("P2", "centrifuge.bucket2")  # one plate alone would be out of balance
    await lab.centrifuge.spin(g=300, duration=60)
    await lab.move("P2", "incubator")

    await lab.move("P1", "robot.in")            # the pipetting robot takes plates in here ...
    await lab.robot.take_in("P1")
    await lab.robot.put_out("P1")               # ... and hands them out at "robot.out"

    await lab.move("P1", "camera_reader")
    await lab.camera_reader.picture("P1")

    await lab.move("P1", "tecan")
    await lab.tecan.measure("P1")

    await lab.move("P1", "sealer")
    await lab.sealer.seal("P1")

    await lab.move("P1", "capper")              # only a visit: it opens tubes, and a plate has none

    await lab.move("P1", "freezer")
    await lab.freezer.store("P1")
    await lab.freezer.fetch("P1")

    await lab.move("P1", "cold")                # the second incubator, a cold one
    await lab.move("P1", "incubator")

    new = await lab.stacker.next()              # gives the name of the new plate: "N1"
    await lab.move(new, "waste")
