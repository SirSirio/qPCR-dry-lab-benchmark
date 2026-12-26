"""The pipetting robot fills a new plate with samples from P1. The new plate is photographed, measured and thrown away."""

from src.cell.control.lab import Lab

PLATES = {"P1": "incubator"}


async def main(lab: Lab) -> None:
    new = await lab.stacker.next()
    await lab.together(to_robot(lab, "P1"), to_robot(lab, new))
    await lab.robot.pipette(lambda robot: fill(robot, "P1", new))
    await lab.together(back_home(lab, "P1"), read(lab, new))


async def to_robot(lab: Lab, plate: str) -> None:
    await lab.move(plate, "robot.in")
    await lab.robot.take_in(plate)


async def fill(robot, old: str, new: str) -> None:
    """50 microlitres from each well of the old plate to the same well of the new one. `robot` is PyLabRobot's LiquidHandler."""
    tips, source, target = (robot.deck.get_resource(name) for name in ("tips1", old, new))
    for column in range(1, 13):
        wells = f"A{column}:H{column}"          # the robot has 8 channels, one for each row
        await robot.pick_up_tips(tips[wells])
        await robot.aspirate(source[wells], vols=[50] * 8)
        await robot.dispense(target[wells], vols=[50] * 8)
        await robot.discard_tips()


async def back_home(lab: Lab, plate: str) -> None:
    await lab.robot.put_out(plate)
    await lab.move(plate, "incubator")


async def read(lab: Lab, plate: str) -> None:
    await lab.robot.put_out(plate)
    await lab.move(plate, "camera_reader")
    await lab.camera_reader.picture(plate)
    await lab.move(plate, "tecan")
    await lab.tecan.measure(plate)
    await lab.move(plate, "waste")
