"""The lab's imperfections: what really ends up in a well, and how noisily it is read. HIDDEN.

Five effects, per docs/OVERVIEW.md and docs/PLAN.md Task 4. Only one of them is ever reported:

| Effect                    | Size                                         | Reported?             |
|---------------------------|----------------------------------------------|-----------------------|
| Dispense volume error     | lognormal, 3 % CV, on each dispensed part    | no, silent            |
| Read noise on Cq          | normal, sigma 0.15 cycles                    | no, silent            |
| Failed tip pickup         | 1 well in 200; that well gets no reagent     | yes, as a `Fault`     |
| Edge-well evaporation     | rows A/H, columns 1/12 lose 8 % of volume    | no, silent            |
| Plate-to-plate drift      | one offset per plate, normal sigma 0.4 degC  | no, silent            |

Volume error changes *concentrations*: a 3 % under-dispense of the Mg stock means mg_mM * 0.97.
Evaporation concentrates Mg and primer by 1 / (1 - 0.08); it does not change the template copy
count, which is a number of molecules, not a concentration.

Reproducibility: every draw comes from the `Generator` passed in, in a fixed order — plate drift,
then volume error per well, then tip faults per well — and wells are always visited in plate order
A1, A2, ..., A12, B1, ..., H12, never in a dict's insertion order.

Plan 12 adds two draws from the plate's SECOND generator (`default_rng([seed, plate_index, 1])`),
so every draw above is unchanged: a diluted sample's dilution error (one lognormal factor, the same
CV) and Poisson sampling of the template molecules each well really receives (`sample_template`).
A well asked for 10 copies gets Poisson(10) of them.

Nothing under src/agent/ may import this module: the size of each effect is part of what the agent
is measured on discovering.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from numpy.random import Generator

from src.lab.contents import WellContents

if TYPE_CHECKING:  # type only: noise does not need the physics to run
    from src.lab.truth import WellTruth

ROWS = "ABCDEFGH"
COLUMNS = range(1, 13)
EDGE_ROWS = ("A", "H")
EDGE_COLUMNS = (1, 12)


@dataclass(frozen=True)
class NoiseModel:
    dispense_cv: float            # coefficient of variation of each dispensed component
    read_sigma_cq: float          # cycles
    tip_failure_rate: float       # per well
    edge_volume_loss: float       # fraction of volume lost by an edge well
    plate_drift_sigma_c: float    # degC, one draw per plate

    @classmethod
    def default(cls) -> "NoiseModel":
        return cls(dispense_cv=0.03, read_sigma_cq=0.15, tip_failure_rate=1 / 200,
                   edge_volume_loss=0.08, plate_drift_sigma_c=0.4)


@dataclass(frozen=True)
class Fault:
    well: str | None
    kind: str        # "tip_pickup_failed"
    detail: str


def _well_key(well: str) -> tuple[int, int]:
    """Plate order: A1, A2, ..., A12, B1, ... H12."""
    row, col = well[:1], well[1:]
    if row not in ROWS or not col.isdigit() or int(col) not in COLUMNS:
        raise ValueError(f"not a 96-well id: {well!r} (expected A1 to H12)")
    return ROWS.index(row), int(col)


def _is_edge(well: str) -> bool:
    row, col = _well_key(well)
    return ROWS[row] in EDGE_ROWS or col in EDGE_COLUMNS


def _lognormal_factor(rng: Generator, cv: float) -> float:
    """A multiplicative error with mean 1 and the given coefficient of variation."""
    sigma = math.sqrt(math.log1p(cv * cv))
    return float(rng.lognormal(mean=-sigma * sigma / 2, sigma=sigma))


def perturb_contents(intended: dict[str, WellContents], rng: Generator, model: NoiseModel,
                     plate_index: int) -> tuple[dict[str, WellContents], list[Fault]]:
    """What is really in each well once the robot has pipetted `intended` onto plate `plate_index`.

    Returns the real contents (same well ids) and the faults the run log reports. `plate_index`
    (0-based) only labels the faults; the plate's drift is drawn from `rng` like everything else.
    """
    wells = sorted(intended, key=_well_key)

    drift_c = float(rng.normal(0.0, model.plate_drift_sigma_c))

    real: dict[str, WellContents] = {}
    concentrate = 1.0 / (1.0 - model.edge_volume_loss)
    for well in wells:
        want = intended[well]
        mg = want.mg_mM * _lognormal_factor(rng, model.dispense_cv)
        primer = want.primer_nM * _lognormal_factor(rng, model.dispense_cv)
        template = want.template_copies * _lognormal_factor(rng, model.dispense_cv)
        if _is_edge(well):
            mg *= concentrate
            primer *= concentrate
        real[well] = replace(want, annealing_temp_c=want.annealing_temp_c + drift_c,
                             mg_mM=mg, primer_nM=primer, template_copies=template)

    faults: list[Fault] = []
    for well in wells:
        if rng.random() < model.tip_failure_rate:
            real[well] = replace(real[well], primer_nM=0.0, template_copies=0.0)
            faults.append(Fault(well=well, kind="tip_pickup_failed",
                                detail=f"plate {plate_index + 1}, well {well}: the channel did not "
                                       f"pick up a tip, so no reagent was dispensed into this well"))

    return real, faults


def perturb_reading(truth: "WellTruth", rng: Generator, model: NoiseModel,
                    *, cycles: int) -> tuple[float, str]:
    """The (Cq, melt) the instrument reports for a well whose true result is `truth`.

    A well that never crossed the threshold (melt "none") has no Cq to jitter: it is reported as it
    is, and no number is drawn for it. A well whose jittered Cq lands past the last cycle did not
    cross within the run either, so it too reads `(cycles, "none")` — never a Cq the run could not
    have measured.

    Call this once per well, when the plate is run, and store the result: drawing again on a
    second read would hand out a free repeat measurement.
    """
    if truth.melt == "none":
        return truth.cq, truth.melt
    cq = truth.cq + float(rng.normal(0.0, model.read_sigma_cq))
    if cq >= cycles:
        return float(cycles), "none"
    return cq, truth.melt


def dilution_error(rng: Generator, model: NoiseModel) -> float:
    """The factor a sample's dilution in water is off by: one pipetting step, the dispense CV."""
    return _lognormal_factor(rng, model.dispense_cv)


def sample_template(real: dict[str, WellContents], rng: Generator) -> dict[str, WellContents]:
    """Each well's template as a whole number of molecules: Poisson around what was dispensed.
    Wells in plate order; one draw per well."""
    out = {}
    for well in sorted(real, key=_well_key):
        c = real[well]
        out[well] = replace(c, template_copies=float(rng.poisson(max(c.template_copies, 0.0))))
    return out
