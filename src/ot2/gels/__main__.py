"""Shows the plan of a run and tries it out against a robot on paper. Nothing moves and nothing is sent anywhere:

    python -m src.ot2.gels
    python -m src.ot2.gels --strips 6 --in-tube 10 --to-load 6
    python -m src.ot2.gels --strips 12 --ladder none --buffer in_samples
"""

import argparse
import asyncio
import sys

from pylabrobot.resources import set_volume_tracking

from ..protocol.recorder import recorded_ot2
from .in_lab import Gels
from .load import main
from .plan import LADDER_NAMES, Plan
from .tips import MEMORY, Tips


def picture(plan: Plan) -> str:
    """The gels as text: the number of the sample in each well, the front at the left."""
    told, lines = plan.to_json(), []
    for one in told["ladders"]:
        samples = [well["sample"] for well in told["wells"] if (well["gel"], well["line"]) == (one["gel"], one["line"])]
        row = " ".join(f"{sample or '.':>2}" for sample in samples)
        lines.append(f"  gel {one['gel']}, line {one['line']}:  {row}   {LADDER_NAMES.get(one['ladder'], '')}".rstrip())
    return "\n".join(lines)


async def show(gels: Gels, choices) -> None:
    plan = gels.plan(choices)
    print(f"In the gel, from the front to the back:\n{picture(plan)}\n\nOn the deck:")
    for thing in plan.to_json()["deck"]:
        print(f"  slot {thing['slot']:2}: {thing['what']}, {thing['amount']}" + f"  ({thing['note']})" * bool(thing["note"]))
    print("\nThe steps:")
    for step in plan.steps:
        tips = step.tips[0] if len(step.tips) == 1 else f"{step.tips[0]} to {step.tips[-1]}"
        print(f"  {step.n:2}  {step.text}  (tips: slot {step.slot}, {tips})")
    set_volume_tracking(True)
    deck = gels.deck(choices)
    robot, recorder = await recorded_ot2(deck)
    await main(robot, deck, plan, gels.tips.copy(), say=lambda text: None)
    print(f"\nTried out on paper: {len(recorder.steps)} commands, all right. The real robot would need about {plan.seconds / 60:.0f} minutes.")


def run(arguments: list[str] | None = None) -> int:
    gels = Gels()
    parser = argparse.ArgumentParser(prog="python -m src.ot2.gels", description="Shows the plan of a gel run and tries it out on paper.")
    gels.options(parser)
    wanted = parser.parse_args(arguments)
    try:
        gels.tips = Tips.load(MEMORY)
        choices = gels.choose(wanted)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 2
    for note in gels.notes(choices):
        print(f"Note: {note}\n")
    asyncio.run(show(gels, choices))
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(run())
