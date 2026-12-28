"""Runs the original protocol in Opentrons' own simulator and writes down what the robot does. Not a test, and no test needs it.

It needs the public package `opentrons` (8.8.2 is the last kind that still simulates an OT-2 and runs on Python 3.10), in a venv of its own:
    python record_original.py PATH-OF-THE-ORIGINAL.py [name of a case ...]
For each case of cases.py one file in original/. Each line is one step: what, then the place in mm in the frame of the robot, volume, rate, speed.
"""

import asyncio
import json
import pathlib
import sys

from opentrons.cli.analyze import _do_analyze
from opentrons.protocol_engine.execution.gantry_mover import VirtualGantryMover
from opentrons.protocol_reader import ProtocolReader

from cases import CASES
from steps import write

OUT = pathlib.Path(__file__).with_name("original")
ways = []                                       # of every movement: speed and highest point; the simulator itself forgets both
speed_when_not_said = 400                       # mm/s, what the robot does then: the default of its motion system


async def note_the_way(self, pipette_id, waypoints, speed):
    ways.append((speed or speed_when_not_said, max(point.position.z for point in waypoints)))
    return waypoints[-1].position


VirtualGantryMover.move_to = note_the_way


def step(command, way):
    """One command of Opentrons as one step, or None if the robot does nothing."""
    params, result, kind = command.params, command.result, command.commandType
    at = lambda: (result.position.x, result.position.y, result.position.z)
    if kind == "home":
        return ["home"]
    if kind == "pickUpTip":
        return ["pick_up", *at()]
    if kind == "moveToCoordinates":
        speed, top = next(way)
        return ["move", *at(), speed, "direct" if params.forceDirect else top]
    if kind == "moveToAddressableAreaForDropTip":
        speed, top = next(way)
        return ["trash", *at(), speed, top]
    if kind == "dropTipInPlace":
        return ["drop"]
    if kind == "aspirateInPlace":
        return ["aspirate", params.volume, params.flowRate]
    if kind == "dispenseInPlace":
        assert params.pushOut in (None, 0)
        return ["dispense", params.volume, params.flowRate]
    assert kind in ("comment", "loadLabware", "loadPipette"), kind
    return None


async def record(source, choices):
    ways.clear()
    analysis = await _do_analyze(source, choices, {})
    done = [c for c in analysis.commands if c.status.value == "succeeded"]
    kept = [w for w, kind in zip(ways, [c.commandType for c in analysis.commands if c.commandType.startswith(("pickUp", "moveTo"))])
            if kind != "pickUpTip"]
    way = iter(kept)
    steps = [s for s in (step(c, way) for c in done) if s]
    errors = [e.detail for e in analysis.state_summary.errors]
    comments = [c.params.message for c in analysis.commands if c.commandType == "comment"]
    return steps, errors, comments


async def main(original, names):
    source = await ProtocolReader().read_saved(files=[pathlib.Path(original)], directory=None)
    for name in names or CASES:
        steps, errors, comments = await record(source, CASES[name])
        write(OUT / f"{name}.txt", steps, {"choices": CASES[name], "stops_with": errors[0] if errors else None})
        print(f"{name:32} {len(steps):4} steps  {errors[0][:110] if errors else ''}")
        if "-v" in sys.argv:
            print("\n".join(comments))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main(sys.argv[1], [a for a in sys.argv[2:] if a != "-v"]))
