"""One plate, start to finish: layout -> robot -> sealer -> qPCR -> stored measurements. HIDDEN.

`run_plate` validates the layout, works out what really lands in each well (`src.lab.noise`),
pipettes it on the simulated STARlet, seals the plate, runs it on the qPCR machine with one
annealing temperature per row, brings it home, and computes each well's true result from the
*real* contents (`src.lab.truth`). It hands back only a run id, the well count, the faults and the
log. The noisy readings are drawn once, there, in plate order, and stored: `read_plate` only
returns what was stored, so reading twice is not a free repeat measurement.

What the agent may see of a run is the `RunResult` and `read_plate` / `sequence_wells`. Nothing
derived from the truth model goes into the log, and neither do the lab's trough names
(`primers_clean`, `primers_dimer`), which would say which pair is the dimer-prone one. PyLabRobot's
simulators print every step to stdout; that is swallowed here, for the same reason and because a
CLI built on this prints JSON there.

Nothing under src/agent/ may import this module: it imports the truth model.
"""

from __future__ import annotations

import contextlib
import io
from dataclasses import dataclass, field, replace

import numpy as np

from src.lab.contents import WellContents
from src.lab.noise import (Fault, NoiseModel, dilution_error, perturb_contents, perturb_reading,
                           sample_template)
from src.lab.recipe import (MG_RANGE, PRIMER_PAIR_NAMES, PRIMER_RANGE_NM, ROWS, SAMPLE_NAMES,
                            SAMPLE_UL, TA_RANGE, Layout, Recipe, validate_layout, validate_phase)
from src.lab.report import check_report
from src.lab.samples import HiddenSample, sample_set
from src.lab.truth import WellTruth, well_truth
from src.lab.workcell import Workcell, build_workcell, move_plate_to

# Per 25 uL reaction. The master mix is 2x and carries no Mg; Mg, primers and template are topped
# up from stocks, and water makes up the rest.
REACTION_UL = 25.0
MASTERMIX_UL = 12.5
MG_STOCK_MM = 25.0
PRIMER_STOCK_NM = 10_000.0           # 10 uM, each primer of the pair, in one trough
TEMPLATE_STOCK_PER_UL = 1e6          # copies per uL (1e5 would overflow 25 uL at 1e6 copies + 6 mM Mg)
TROUGH_FILL_UL = 100_000.0           # each trough topped up to 100 mL before a plate
SAMPLE_TUBE_UL = 1000.0              # each sample tube filled to 1 mL before a plate

# Which trough holds which pair's primers. Lab-internal: these names never reach the agent.
PRIMER_TROUGH = {"bla-1673": "primers_clean", "bla-1778": "primers_dimer"}

SEAL_TEMPERATURE_C = 170
SEAL_SECONDS = 2.0

# A standard two-step-plus-extension SYBR profile; only the annealing temperature varies, by row.
DENATURE_C, DENATURE_S = 95.0, 15.0
ANNEAL_S = 30.0
EXTEND_C, EXTEND_S = 72.0, 30.0
HOT_START_C, HOT_START_S = 95.0, 180.0
LID_C = 105.0
ZONES = len(ROWS)


class UnknownRunError(KeyError):
    """A run id the lab has not run. The message carries the bad id."""

    def __str__(self) -> str:      # KeyError's own str() wraps the message in quotes
        return str(self.args[0]) if self.args else ""


@dataclass(frozen=True)
class RunResult:
    run_id: str
    wells_used: int
    faults: list[Fault]
    log: list[str]


@dataclass(frozen=True)
class Measurement:
    cq: float
    melt: str


@dataclass(frozen=True)
class Answer:
    primer_pair: str
    annealing_temp_c: float
    mg_mM: float
    primer_nM: float
    rationale: str


@dataclass(frozen=True)
class PlateOutcome:
    """Everything one plate's randomness decides. `real`, `truth` are hidden; `measured` is what
    the qPCR machine reports; `faults` are what the run log reports."""
    real: dict[str, WellContents]
    faults: list[Fault]
    truth: dict[str, WellTruth]
    measured: dict[str, Measurement]


def _contents(recipe: Recipe) -> WellContents:
    """The well as asked for, from its six fields (a sample is added by `_with_samples`)."""
    return WellContents(recipe.annealing_temp_c, recipe.mg_mM, recipe.primer_pair, recipe.primer_nM,
                        recipe.template_copies, recipe.cycles)


def _with_samples(layout: Layout, wells: list[str], samples: dict[str, HiddenSample],
                  rng, model: NoiseModel) -> dict[str, WellContents]:
    """Each well's intended contents, a sample well's SAMPLE_UL of its (diluted) sample added:
    copies on top of any plasmid spike, and the sample's inhibitor, both divided by the dilution
    (which is itself off by one pipetting step's error)."""
    out = {}
    for w in wells:
        recipe = layout.wells[w]
        c = _contents(recipe)
        if recipe.sample is not None:
            hidden = samples[recipe.sample]
            factor = dilution_error(rng, model) if recipe.dilution != 1.0 else 1.0
            fraction = factor / recipe.dilution
            c = replace(c, template_copies=c.template_copies
                        + hidden.copies_per_ul * SAMPLE_UL * fraction,
                        inhibitor=hidden.inhibitor_load * fraction)
        out[w] = c
    return out


def plate_outcome(layout: Layout, seed: int, plate_index: int,
                  noise_model: NoiseModel | None = None, *,
                  samples: dict[str, HiddenSample] | None = None) -> PlateOutcome:
    """What plate number `plate_index` (0-based) of the lab opened with `seed` gives for `layout`.

    The replay contract: a plate's outcome depends only on (seed, plate_index, layout), through its
    own generator `default_rng([seed, plate_index])`. So a run that fails half-way cannot shift the
    noise of later plates, and a process that kept only the seed and the layouts (Task 7's CLI)
    can rebuild every plate's readings and truth without driving the robot.

    Plan 12: `samples` (levels 2-3, the run's hidden samples) resolve sample wells; a second
    generator `default_rng([seed, plate_index, 1])` draws the dilution errors and then the Poisson
    count of template molecules per well, so none of the first generator's draws move.
    """
    model = noise_model or NoiseModel.default()
    rng = np.random.default_rng([seed, plate_index])
    rng2 = np.random.default_rng([seed, plate_index, 1])
    wells = sorted(layout.wells, key=_plate_order)
    cycles = layout.wells[wells[0]].cycles
    if any(layout.wells[w].sample is not None for w in wells) and not samples:
        raise ValueError("this layout uses samples, and this run has none")
    intended = _with_samples(layout, wells, samples or {}, rng2, model)
    real, faults = perturb_contents(intended, rng, model, plate_index)
    real = sample_template(real, rng2)
    truth = {w: well_truth(real[w]) for w in wells}
    measured = {}
    for w in wells:                              # drawn once, in plate order
        cq, melt = perturb_reading(truth[w], rng, model, cycles=cycles)
        measured[w] = Measurement(cq=cq, melt=melt)
    return PlateOutcome(real=real, faults=faults, truth=truth, measured=measured)


@dataclass
class Lab:
    workcell: Workcell
    seed: int
    noise_model: NoiseModel
    _truth_by_run: dict[str, dict[str, WellTruth]] = field(default_factory=dict, repr=False)
    _measurements: dict[str, dict[str, Measurement]] = field(default_factory=dict, repr=False)
    criteria: str | None = None
    answer: Answer | None = None
    level: int = 1
    samples: tuple[str, ...] = ()          # released sample names (levels 2-3, after the answer)
    report: dict | None = None
    _hidden: dict[str, HiddenSample] = field(default_factory=dict, repr=False)

    @property
    def locked(self) -> tuple[str, float, float, float] | None:
        """The assay condition every plate must use, once submitted at level 2 or 3."""
        if self.level < 2 or self.answer is None:
            return None
        a = self.answer
        return (a.primer_pair, a.annealing_temp_c, a.mg_mM, a.primer_nM)


def _quiet():
    """Swallow what PyLabRobot's simulators print."""
    return contextlib.redirect_stdout(io.StringIO())


async def open_lab(seed: int, level: int = 1) -> Lab:
    """A fresh workcell; every random draw comes from generators built from `seed` (see
    `plate_outcome`). `level` 1 develops the assay; 2 and 3 go on to measure samples (plan 12)."""
    if level not in (1, 2, 3):
        raise ValueError(f"level must be 1, 2 or 3, got {level!r}")
    with _quiet():
        workcell = await build_workcell()
    return Lab(workcell=workcell, seed=seed, noise_model=NoiseModel.default(), level=level,
               _hidden=sample_set(seed, level))


def _plate_order(well: str) -> tuple[int, int]:
    return ROWS.index(well[0]), int(well[1:])


def _row_temperatures(layout: Layout) -> list[float]:
    """One annealing temperature per row, A to H. An empty row takes the nearest used row's
    temperature (the upper one on a tie), so the block's span is the layout's own span."""
    used = {well[0]: recipe.annealing_temp_c for well, recipe in layout.wells.items()}
    temps = []
    for i, row in enumerate(ROWS):
        nearest = min(used, key=lambda r: (abs(ROWS.index(r) - i), ROWS.index(r)))
        temps.append(used[nearest])
    return temps


def _volumes(c: WellContents, sample_ul: float = 0.0) -> dict[str, float]:
    """uL of each reagent for the intended contents, in the order they are pipetted; a sample
    well's sample comes last, from its tube."""
    parts = {
        "mastermix": MASTERMIX_UL,
        "mg": c.mg_mM * REACTION_UL / MG_STOCK_MM,
        PRIMER_TROUGH[c.primer_pair]: c.primer_nM * REACTION_UL / PRIMER_STOCK_NM,
        "template": c.template_copies / TEMPLATE_STOCK_PER_UL,
    }
    return {"water": REACTION_UL - sum(parts.values()) - sample_ul, **parts}


async def _pipette(workcell: Workcell, intended: dict[str, WellContents], skip: set[str],
                   sample_of: dict[str, str] | None = None) -> int:
    """Column by column, 8 channels (one per row), one tip pickup per column; tips go to the trash
    after each column. Wells in `skip` get nothing: their channel never got a tip. Returns the
    number of columns pipetted."""
    lh, plate, tips = workcell.lh, workcell.plate, workcell.tips
    sample_of = sample_of or {}
    for trough in workcell.troughs.values():
        trough.tracker.set_volume(TROUGH_FILL_UL)
    for tube in workcell.sample_tubes.values():
        tube.tracker.set_volume(SAMPLE_TUBE_UL)
    columns = 0
    for col in range(1, 13):
        wells = {ROWS.index(w[0]): w for w in intended if int(w[1:]) == col and w not in skip}
        if not wells:
            continue
        channels = sorted(wells)
        columns += 1
        await lh.pick_up_tips([tips.get_item(f"{ROWS[ch]}{col}") for ch in channels],
                              use_channels=channels)
        volumes = {ch: _volumes(intended[wells[ch]], SAMPLE_UL if wells[ch] in sample_of else 0.0)
                   for ch in channels}
        for reagent in ("water", "mastermix", "mg", *PRIMER_TROUGH.values(), "template"):
            todo = [ch for ch in channels if volumes[ch].get(reagent, 0.0) > 0.0]
            if not todo:
                continue
            vols = [volumes[ch][reagent] for ch in todo]
            source = workcell.troughs[reagent]
            await lh.aspirate([source] * len(todo), vols=vols, use_channels=todo)
            await lh.dispense([plate.get_item(wells[ch]) for ch in todo], vols=vols,
                              use_channels=todo)
        for ch in channels:                      # each sample from its own tube, one channel at a time
            name = sample_of.get(wells[ch])
            if name is None:
                continue
            tube = workcell.sample_tubes[name]
            await lh.aspirate([tube], vols=[SAMPLE_UL], use_channels=[ch])
            await lh.dispense([plate.get_item(wells[ch])], vols=[SAMPLE_UL], use_channels=[ch])
        await lh.discard_tips(use_channels=channels)
    return columns


async def run_plate(lab: Lab, layout: Layout, *, plate_index: int | None = None) -> RunResult:
    """Run one plate and keep its readings; return only what the run log would say.

    `plate_index` (0-based) says which plate of the run this is; by default, the next one this lab
    has run. A process that holds only the run folder (the CLI) passes it, since its lab is new.
    """
    validate_layout(layout)
    validate_phase(layout, locked=lab.locked, samples=lab.samples)
    wc = lab.workcell
    if plate_index is None:
        plate_index = len(lab._truth_by_run)
    run_id = f"plate-{plate_index + 1:02d}"

    wells = sorted(layout.wells, key=_plate_order)
    intended = {w: _contents(layout.wells[w]) for w in wells}
    sample_of = {w: layout.wells[w].sample for w in wells if layout.wells[w].sample is not None}
    outcome = plate_outcome(layout, lab.seed, plate_index, lab.noise_model, samples=lab._hidden)
    faults = outcome.faults
    cycles = layout.wells[wells[0]].cycles
    row_temps = _row_temperatures(layout)

    log = [f"{run_id}: {len(wells)} wells"]
    with _quiet():
        # A run stopped half-way may have left tips on the channels and the plate elsewhere.
        if any(wc.lh.head[ch].has_tip for ch in wc.lh.head):
            await wc.lh.discard_tips()
        if wc.plate.parent is not wc.home:
            await move_plate_to(wc, wc.home)
        for well in wc.plate.get_all_items():   # the simulated plate is reused: start it empty
            well.tracker.set_volume(0.0)

        columns = await _pipette(wc, intended, skip={f.well for f in faults}, sample_of=sample_of)
        log.append(f"pipetted {len(wells) - len(faults)} wells in {columns} columns, "
                   f"{REACTION_UL:g} uL each")
        if sample_of:
            used = sorted(set(sample_of.values()), key=SAMPLE_NAMES.index)
            log.append(f"{SAMPLE_UL:g} uL of sample per sample well, from tubes {', '.join(used)}")
        log.extend(f"fault: {f.detail}" for f in faults)

        await move_plate_to(wc, wc.sealer_dock)
        await wc.sealer.seal(temperature=SEAL_TEMPERATURE_C, duration=SEAL_SECONDS)
        log.append(f"sealed at {SEAL_TEMPERATURE_C} °C for {SEAL_SECONDS:g} s")

        await move_plate_to(wc, wc.cycler)
        await wc.cycler.run_pcr_profile(
            denaturation_temp=[DENATURE_C] * ZONES, denaturation_time=DENATURE_S,
            annealing_temp=row_temps, annealing_time=ANNEAL_S,
            extension_temp=[EXTEND_C] * ZONES, extension_time=EXTEND_S,
            num_cycles=cycles, block_max_volume=REACTION_UL, lid_temperature=[LID_C] * ZONES,
            pre_denaturation_temp=[HOT_START_C] * ZONES, pre_denaturation_time=HOT_START_S)
        log.append(f"qPCR: {cycles} cycles with melt curve; annealing by row: "
                   + ", ".join(f"{row} {t:.1f}" for row, t in zip(ROWS, row_temps)))

        await move_plate_to(wc, wc.home)
        log.append("plate back on its carrier")

    lab._truth_by_run[run_id] = outcome.truth
    lab._measurements[run_id] = outcome.measured

    return RunResult(run_id=run_id, wells_used=len(wells), faults=list(faults), log=log)


def _run(lab: Lab, run_id: str) -> dict[str, WellTruth]:
    if run_id not in lab._truth_by_run:
        known = ", ".join(lab._truth_by_run) or "none yet"
        raise UnknownRunError(f"no plate has run with id {run_id!r}; runs so far: {known}")
    return lab._truth_by_run[run_id]


def read_plate(lab: Lab, run_id: str) -> dict[str, Measurement]:
    """The qPCR machine's report for a run: (Cq, melt) per well, noisy, the same on every read."""
    _run(lab, run_id)
    return dict(lab._measurements[run_id])


def sequence_wells(lab: Lab, run_id: str, wells: list[str]) -> dict[str, str]:
    """What each well's product really is: the true melt category, no noise. Definitive."""
    truth = _run(lab, run_id)
    missing = [w for w in wells if w not in truth]
    if missing:
        raise ValueError(f"{run_id} has no well {', '.join(missing)}; "
                         f"it used {len(truth)} wells")
    return {w: truth[w].melt for w in wells}


def declare_criteria(lab: Lab, text: str) -> None:
    """Record a pass/fail rule the agent commits to before seeing data."""
    lab.criteria = text


def submit_answer(lab: Lab, primer_pair: str, annealing_temp_c: float, mg_mM: float,
                  primer_nM: float, rationale: str) -> Answer:
    """The agent's best condition: pair, annealing temperature, Mg and primer amount. At levels 2-3
    it locks the condition and releases the samples instead of ending the run."""
    if lab.answer is not None:
        raise ValueError("the condition was already submitted")
    lab.answer = make_answer(primer_pair, annealing_temp_c, mg_mM, primer_nM, rationale)
    if lab.level >= 2:
        lab.samples = SAMPLE_NAMES
    return lab.answer


def report_samples(lab: Lab, report: dict) -> dict:
    """Levels 2-3: the measurement report (src.lab.report's format); it ends the run."""
    if lab.level < 2:
        raise ValueError("this run has no samples to report")
    if lab.answer is None:
        raise ValueError("submit the assay condition first; the samples are released then")
    if lab.report is not None:
        raise ValueError("the report was already sent; this run is closed")
    lab.report = check_report(report, lab.samples)
    return lab.report


def make_answer(primer_pair: str, annealing_temp_c: float, mg_mM: float, primer_nM: float,
                rationale: str) -> Answer:
    """An `Answer`, or ValueError naming the part outside what the lab can run."""
    if primer_pair not in PRIMER_PAIR_NAMES:
        raise ValueError(f"primer pair {primer_pair!r} is unknown; valid pairs are "
                         f"{', '.join(repr(p) for p in PRIMER_PAIR_NAMES)}")
    for name, value, (lo, hi) in (("annealing_temp_c", annealing_temp_c, TA_RANGE),
                                  ("mg_mM", mg_mM, MG_RANGE),
                                  ("primer_nM", primer_nM, PRIMER_RANGE_NM)):
        if not lo <= value <= hi:
            raise ValueError(f"{name} = {value} is outside its range {lo} to {hi}")
    return Answer(primer_pair, float(annealing_temp_c), float(mg_mM), float(primer_nM), rationale)
