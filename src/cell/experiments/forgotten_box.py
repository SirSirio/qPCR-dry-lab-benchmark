"""Somebody has left a box beside a turning place: the arm stops before it. Only with --simulated."""

from src.cell.control.lab import Lab

PLATES = {"P1": "incubator"}

# Things that should not be there: name -> x, y, height of its underside, width, depth, height. In mm, as in src/cell/rooms/g.json.
OBSTACLES = {"forgotten box": (1560, 1500, 500, 60, 80, 120)}


async def main(lab: Lab) -> None:
    await lab.move("P1", "centrifuge.bucket1")          # over the turning place "turn.middle", and the box stands in the way
    await lab.centrifuge.spin(g=300, duration=60)       # never reached
