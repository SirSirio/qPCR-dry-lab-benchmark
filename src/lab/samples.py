"""The unknown samples of levels 2 and 3. HIDDEN: nothing under src/agent/ or src/strategies/ may
import this module; the referee (src/scoring/) may.

Six samples per run (plan 12, decision 3), in copies per uL of sample: one high, two mid, one low,
one trace (below any honest limit of detection) and one blank (an extraction blank, 0 copies).
Values come from `default_rng([seed, SAMPLE_STREAM])`, the same at levels 2 and 3, and the names
S1-S6 are shuffled per seed, so a name says nothing about the kind. At level 3 one of the two mid
samples carries a PCR inhibitor left over from DNA extraction (decision 2): every draw is made at
both levels, only applied at level 3, so the two levels differ in that one thing.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from src.lab.recipe import SAMPLE_NAMES

SAMPLE_STREAM = 7919
INHIBITOR_LOAD = 0.45        # undiluted: ~+3.7 cycles; 1:10 leaves 0.045, ~nothing
INHIBITED_LEVEL = 3

# kind -> (low, high) copies per uL, drawn log-uniformly; the blank is 0.
KIND_RANGES = {
    "high": (2e4, 2e5),
    "mid": (2e2, 2e4),
    "low": (10.0, 40.0),
    "trace": (0.3, 1.0),
}
KINDS = ("high", "mid", "mid", "low", "trace", "blank")


@dataclass(frozen=True)
class HiddenSample:
    name: str
    kind: str              # "high", "mid", "low", "trace" or "blank"
    copies_per_ul: float
    inhibitor_load: float  # inhibitor in the undiluted sample (relative units, 1.0 = half activity)


def sample_set(seed: int, level: int) -> dict[str, HiddenSample]:
    """The run's six samples by name, or {} at level 1."""
    if level < 2:
        return {}
    rng = np.random.default_rng([seed, SAMPLE_STREAM])
    values = []
    for kind in KINDS:
        if kind == "blank":
            values.append(0.0)
        else:
            lo, hi = KIND_RANGES[kind]
            values.append(float(10 ** rng.uniform(np.log10(lo), np.log10(hi))))
    order = rng.permutation(len(KINDS))          # sample i of KINDS gets name SAMPLE_NAMES[order[i]]
    inhibited = int(rng.integers(2))             # which of the two mid samples, drawn at every level
    mids = [i for i, k in enumerate(KINDS) if k == "mid"]
    out = {}
    for i, kind in enumerate(KINDS):
        load = INHIBITOR_LOAD if level >= INHIBITED_LEVEL and i == mids[inhibited] else 0.0
        name = SAMPLE_NAMES[order[i]]
        out[name] = HiddenSample(name, kind, values[i], load)
    return dict(sorted(out.items()))
