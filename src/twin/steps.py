"""The workcell's workflow steps, and the Phase 1 demo workflow built from them.

Each factory returns a `Step` with a plain-language label (what the user reads in the panel) and
an action that finds its labware on `ctx.workcell` when it runs, so the same workflow runs again
after Restart. Plate moves are paced per 5 mm segment (`src/twin/motion.py`). Pipetting and
instrument steps are one gated segment each, with a fixed simulated duration on the robot clock.

The durations below are BOOKKEEPING ONLY: round figures so the robot clock and the run record add
up, not measured times. The PCR's ~50 robot minutes are shown for at most a few seconds.
"""

import asyncio
from typing import Awaitable, Callable

from src.lab.workcell import Workcell
from src.twin.gate import StopRun
from src.twin.motion import (CHANNEL_CLEARANCE_MM, carry_plate, channels_to, channels_up,
                             column_tops, trough_tops)
from src.twin.tips import DIP_MM, mount_tips, return_tips, shafts
from src.twin.workflow import RunContext, Step, Workflow

PIPETTE_SECONDS = 4.0             # one 8-channel pick-up, aspirate, dispense or drop
SEAL_EXTRA_SECONDS = 2.0          # loading and unloading the sealer, on top of the seal itself
SEAL_DURATION = 2.0
SEAL_SECONDS = SEAL_EXTRA_SECONDS + SEAL_DURATION
SHOW_AT_MOST_SECONDS = 3.0        # longest an instrument step is shown at 1x, whatever it lasts

MASTERMIX_UL = 100_000.0
ANNEALING_C = [48.0, 51.0, 54.0, 57.0, 60.0, 63.0, 66.0, 69.0]   # row A..H
PCR_PROFILE = dict(denaturation_temp=[95.0] * 8, denaturation_time=15.0,
                   extension_temp=[72.0] * 8, extension_time=30.0, annealing_time=30.0,
                   num_cycles=40, block_max_volume=25.0, lid_temperature=[105.0] * 8)
PCR_SECONDS = PCR_PROFILE["num_cycles"] * (PCR_PROFILE["denaturation_time"]
                                           + PCR_PROFILE["annealing_time"]
                                           + PCR_PROFILE["extension_time"])


async def timed_action(ctx: RunContext, name: str, seconds: float,
                       do: Callable[[], Awaitable[None]]) -> None:
    """One gated segment that is not an arm move: the gate is asked, the instrument acts, the
    robot clock advances by `seconds`, and the step is shown for a while scaled by the speed."""
    await ctx.gate.allow()
    ctx.emit("action", text=name)
    await do()
    ctx.clock.advance(seconds)
    holding = bool(ctx.arm is not None and ctx.arm.holding)
    ctx.emit("segment", axis=None, action=name, dt=seconds, holding=holding, label=name)
    await asyncio.sleep(min(seconds, SHOW_AT_MOST_SECONDS) / ctx.gate.speed)


def _column(c: int) -> str:
    return f"A{c}:H{c}"


def move_plate_step(dest_name: str, label: str) -> Step:
    """Carry the plate to the workcell's `dest_name` holder (`sealer_dock`, `cycler`, `home`).

    Stopped part-way, the plate stays where the arm has it; if that is the gripper, the step says
    so and the run record gets a `plate_in_gripper` event.
    """
    async def action(ctx: RunContext) -> None:
        try:
            await carry_plate(ctx, getattr(ctx.workcell, dest_name))
        except StopRun:
            if ctx.arm is not None and ctx.arm.holding:
                where = ctx.arm.finger_centre()
                ctx.emit("plate_in_gripper", step_index=ctx.step_index,
                         at={"x": round(where.x, 1), "y": round(where.y, 1), "z": round(where.z, 1)})
                step.problems.append("stopped with the plate in the gripper")
            raise
    step = Step(id=f"move_plate_{dest_name}", label=label, kind="move_plate",
                params={"to": dest_name}, action=action)
    return step


def _into(wc) -> float:
    """How high over a well's or trough's top the shafts stop: low enough for the tips' points
    to dip `DIP_MM` in, or a plain clearance with no tips on."""
    shaft = shafts(wc)[0]
    if not shaft.has_tip():
        return CHANNEL_CLEARANCE_MM
    tip = shaft.tip
    return tip.get_size_z() - tip.fitting_depth - DIP_MM


async def _pipette_at(ctx: RunContext, targets: list, name: str,
                      do: Callable[[], Awaitable[None]], above: float) -> None:
    """Bring the drawn channels down over `targets`, do it, and take them up again."""
    await channels_to(ctx, targets, name, above)
    await timed_action(ctx, name, PIPETTE_SECONDS, do)
    await channels_up(ctx, name)


def pick_up_tips_step(column: int) -> Step:
    async def action(ctx: RunContext) -> None:
        wc = ctx.workcell
        tips = wc.tips[_column(column)]

        async def pick_up():                  # the books, then the picture: tips onto the shafts
            await wc.lh.pick_up_tips(tips)
            mount_tips(wc, tips, range(8))
        # Shafts down to the spots: a tip's top stands its fitting depth above its spot.
        await _pipette_at(ctx, column_tops(tips), "pick up tips", pick_up, above=0.0)
    return Step(id=f"pick_up_tips_{column}", label=f"Pick up tips (column {column})",
                kind="pick_up_tips", params={"tips": f"A{column}–H{column}"}, action=action)


def aspirate_step(trough: str, volume: float) -> Step:
    async def action(ctx: RunContext) -> None:
        wc = ctx.workcell
        await _pipette_at(ctx, trough_tops(wc.troughs[trough]), "aspirate", lambda: wc.lh.aspirate(
            [wc.troughs[trough]] * 8, vols=[volume] * 8, use_channels=list(range(8))),
            above=_into(wc))
    name = "master mix" if trough == "mastermix" else trough
    return Step(id=f"aspirate_{trough}", label=f"Draw {volume:g} µL {name}", kind="aspirate",
                params={"trough": trough, "volume": f"{volume:g} µL x 8"}, action=action)


def dispense_step(column: int, volume: float) -> Step:
    async def action(ctx: RunContext) -> None:
        wc = ctx.workcell
        wells = wc.plate[_column(column)]
        await _pipette_at(ctx, column_tops(wells), "dispense",
                          lambda: wc.lh.dispense(wells, vols=[volume] * 8), above=_into(wc))
    return Step(id=f"dispense_{column}", label=f"Dispense into column {column}", kind="dispense",
                params={"wells": f"A{column}–H{column}", "volume": f"{volume:g} µL"}, action=action)


def drop_tips_step(column: int) -> Step:
    async def action(ctx: RunContext) -> None:
        wc = ctx.workcell
        tips = wc.tips[_column(column)]

        async def drop():                     # the books, then the picture: tips into the rack
            await wc.lh.drop_tips(tips)
            return_tips(wc, tips, range(8))
        await _pipette_at(ctx, column_tops(tips), "drop tips", drop, above=0.0)
    return Step(id=f"drop_tips_{column}", label="Drop tips back in the rack", kind="drop_tips",
                params={"tips": f"A{column}–H{column}"}, action=action)


def seal_step(temperature: int = 170, duration: float = SEAL_DURATION) -> Step:
    async def action(ctx: RunContext) -> None:
        await timed_action(ctx, "seal", SEAL_EXTRA_SECONDS + duration,
                           lambda: ctx.workcell.sealer.seal(temperature=temperature, duration=duration))
    return Step(id="seal", label="Seal the plate", kind="seal",
                params={"temperature": f"{temperature} °C", "duration": f"{duration:g} s"},
                action=action)


def run_pcr_step(annealing: list[float]) -> Step:
    async def action(ctx: RunContext) -> None:
        await timed_action(ctx, "run PCR", PCR_SECONDS, lambda: ctx.workcell.cycler.run_pcr_profile(
            annealing_temp=list(annealing), **PCR_PROFILE))
    return Step(id="run_pcr", label="Run the PCR gradient", kind="run_pcr",
                params={"annealing": f"{min(annealing):g}–{max(annealing):g} °C by row",
                        "cycles": PCR_PROFILE["num_cycles"]}, action=action)


def park_step() -> Step:
    async def action(ctx: RunContext) -> None:
        await timed_action(ctx, "park", 2.0, lambda: ctx.workcell.star.iswap.park())
    return Step(id="park", label="Park the arm", kind="park", params={}, action=action)


def demo_workflow(wc: Workcell) -> Workflow:
    """Phase 1: one column of master mix into the plate, then sealer, cycler, home."""
    return Workflow("Phase 1 demo: fill, seal, cycle", [
        pick_up_tips_step(1),
        aspirate_step("mastermix", 20.0),
        dispense_step(1, 20.0),
        drop_tips_step(1),
        move_plate_step("sealer_dock", "Carry the plate to the sealer"),
        seal_step(170, 2.0),
        move_plate_step("cycler", "Carry the plate to the cycler"),
        run_pcr_step(ANNEALING_C),
        move_plate_step("home", "Carry the plate home"),
        park_step(),
    ])


_CHANNEL_HOME: dict[int, list[float]] = {}   # id(workcell) -> channel Ys as setup left them


async def reset_workcell(wc: Workcell) -> None:
    """Put the deck back to its starting state, for Restart, without rebuilding the 3D scene.

    The first call (the launcher and the tests make it right after `build_workcell`) records where
    the channels stand; later calls put them back there.
    """
    plate, pip = wc.plate, wc.star.driver.pipettes
    _CHANNEL_HOME.setdefault(id(wc), list(await pip.request_y_positions()))
    # Tips a stopped run left on the channels go back to their spots, emptied: a restarted run
    # starts with clean tips, as it would after fresh ones were loaded.
    loaded = [ch for ch in range(8) if wc.lh.head[ch].has_tip]
    for ch in loaded:
        wc.lh.head[ch].get_tip().tracker.set_volume(0.0)
    if loaded:
        spots = wc.tips[_column(1)]
        await wc.lh.drop_tips([spots[ch] for ch in loaded], use_channels=loaded)
    return_tips(wc, wc.tips[_column(1)], range(8))     # and in the picture
    if plate.parent is not wc.home:
        plate.unassign()
        wc.home.assign_child_resource(plate)
    for well in plate.get_all_items():
        well.tracker.set_volume(0.0)
    wc.troughs["mastermix"].tracker.set_volume(MASTERMIX_UL)
    await wc.star.iswap.park()
    top = pip.configuration.z_range[1]
    await pip.move_stop_disc_to_z_positions({ch: top for ch in range(8)})
    await pip.move_to_y_positions(dict(enumerate(_CHANNEL_HOME[id(wc)])))
