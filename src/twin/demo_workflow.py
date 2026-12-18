"""The Phase 1 workflow as run-panel steps, on the real simulated workcell.

Interim version: the plate moves use the slow-motion carry in `src/lab/slowmo.py`, which asks
the gate before each of its actions ("lower onto the plate", "close the jaws", ...). So Pause,
Step and Stop take effect between actions. Plan Task 2/3 replaces this with motion paced per
5 mm segment, a simulated clock and a run record; the step list the user sees stays the same.
"""

import asyncio
from typing import Optional

from src.lab.slowmo import carry_plate_slowly
from src.lab.workcell import Workcell
from src.twin.workflow import RunContext, Step, Workflow

MASTERMIX_UL = 100_000.0
ANNEALING_C = [48.0, 51.0, 54.0, 57.0, 60.0, 63.0, 66.0, 69.0]
SHOW_SECONDS = 1.0      # how long an instant action (pipetting, sealing) is held on screen


def build_workflow(wc: Workcell, speedup: Optional[float] = None) -> Workflow:
    """The demo protocol. `speedup` fixes the pace (tests); by default the panel's speed is used."""

    def pace(ctx: RunContext) -> float:
        return speedup if speedup is not None else ctx.gate.speed

    async def checkpoint(ctx: RunContext, text: str) -> None:
        await ctx.gate.allow()
        ctx.emit("action", text=text)

    async def hold(ctx: RunContext) -> None:
        await asyncio.sleep(SHOW_SECONDS / pace(ctx))

    def instant(label, kind, params, do):
        async def action(ctx):
            await checkpoint(ctx, label)
            await do()
            await hold(ctx)
        return Step(id=kind + str(len(steps)), label=label, kind=kind, params=params, action=action)

    def carry(label, destination):
        async def action(ctx):
            await carry_plate_slowly(wc, destination, pace(ctx),
                                     checkpoint=lambda text: checkpoint(ctx, text))
        return Step(id="carry" + str(len(steps)), label=label, kind="move_plate",
                    params={"to": destination.name}, action=action)

    tips, column = wc.tips["A1:H1"], wc.plate["A1:H1"]
    steps: list[Step] = []
    steps.append(instant("Pick up tips (column 1)", "pick_up_tips", {"tips": "A1–H1"},
                         lambda: wc.lh.pick_up_tips(tips)))
    steps.append(instant("Draw 20 µL master mix", "aspirate", {"trough": "mastermix", "volume": "20 µL x 8"},
                         lambda: wc.lh.aspirate([wc.troughs["mastermix"]] * 8, vols=[20.0] * 8,
                                                use_channels=list(range(8)))))
    steps.append(instant("Dispense into column 1", "dispense", {"wells": "A1–H1", "volume": "20 µL"},
                         lambda: wc.lh.dispense(column, vols=[20.0] * 8)))
    steps.append(instant("Drop tips back in the rack", "drop_tips", {"tips": "A1–H1"},
                         lambda: wc.lh.drop_tips(tips)))
    steps.append(carry("Carry the plate to the sealer", wc.sealer_dock))
    steps.append(instant("Seal the plate", "seal", {"temperature": "170 °C", "duration": "2 s"},
                         lambda: wc.sealer.seal(temperature=170, duration=2.0)))
    steps.append(carry("Carry the plate to the cycler", wc.cycler))
    steps.append(instant("Run the PCR gradient", "run_pcr",
                         {"annealing": "48–69 °C by row", "cycles": 40},
                         lambda: wc.cycler.run_pcr_profile(
                             denaturation_temp=[95.0] * 8, denaturation_time=15.0,
                             annealing_temp=ANNEALING_C, annealing_time=30.0,
                             extension_temp=[72.0] * 8, extension_time=30.0, num_cycles=40,
                             block_max_volume=25.0, lid_temperature=[105.0] * 8)))
    steps.append(carry("Carry the plate home", wc.home))
    steps.append(instant("Park the arm", "park", {}, lambda: wc.star.iswap.park()))
    return Workflow("Phase 1 demo: fill, seal, cycle", steps)


async def reset_workcell(wc: Workcell) -> None:
    """Put the deck back to its starting state, for Restart, without rebuilding the 3D scene."""
    plate = wc.plate
    try:
        await wc.lh.drop_tips(wc.tips["A1:H1"])      # only does something if a run stopped holding tips
    except Exception:   # noqa: BLE001 — no tips on the channels is the normal case
        pass
    if plate.parent is not wc.home:
        plate.unassign()
        wc.home.assign_child_resource(plate)
    for well in plate.get_all_items():
        well.tracker.set_volume(0.0)
    wc.troughs["mastermix"].tracker.set_volume(MASTERMIX_UL)
    await wc.star.iswap.park()
