"""Four plates go to the centrifuge three times: now, after 8 hours and after 16 hours.

The centrifuge has two buckets, so the plates go in pairs. After each spin they go back to the incubator,
because no plate may stay outside for more than 30 minutes.
"""

from src.cell.control.lab import Lab

HOUR = 3600     # lab time is counted in seconds

PLATES = {"P1": "incubator", "P2": "incubator", "P3": "incubator", "P4": "incubator"}


async def main(lab: Lab) -> None:
    for hour in (0, 8, 16):
        await lab.sleep_until(hour * HOUR)
        await spin_pair(lab, "P1", "P2")
        await spin_pair(lab, "P3", "P4")


async def spin_pair(lab: Lab, a: str, b: str) -> None:
    """Two plates go to the centrifuge and back."""
    await lab.together(lab.move(a, "centrifuge.bucket1"), lab.move(b, "centrifuge.bucket2"))
    await lab.centrifuge.spin(g=300, duration=300)
    await lab.together(lab.move(a, "incubator"), lab.move(b, "incubator"))
