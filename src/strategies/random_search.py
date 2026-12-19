"""Random search: the baseline that knows nothing about PCR.

Each plate: eight row temperatures drawn uniformly over the block, then six conditions per row,
each with a random primer pair, Mg2+ (uniform) and primer amount (uniform on a log scale), every
condition run as a template well beside its no-template control. The answer is the condition
with the lowest Cq among those that passed: clean melt and a dark control. It never uses what it
has seen to choose what to run, only to choose what to answer.

Why the controls: the GP optimises the same objective (clean, dark control, low Cq), so the two
differ only in how they choose conditions. Without controls, random search answered a condition
whose control lights up on all ten seeds tried (docs/LOG.md, plan 8): its lowest clean Cq is
almost always a dimer-prone or primer-heavy well that dimers have quietly helped along.
"""
from __future__ import annotations

import math

import numpy as np

from src.lab.recipe import MG_RANGE, PRIMER_PAIR_NAMES, PRIMER_RANGE_NM, ROWS, TA_RANGE, Layout
from src.strategies.base import Condition, PlateRecord, observed_conditions, paired_layout

CONDITIONS_PER_ROW = 6


class RandomSearch:
    name = "random_search"

    def __init__(self, seed: int):
        # Its own generator, apart from the lab's default_rng([seed, plate_index]).
        self.rng = np.random.default_rng([seed, 8_000])

    def _condition(self, ta: float) -> Condition:
        pair = PRIMER_PAIR_NAMES[int(self.rng.integers(len(PRIMER_PAIR_NAMES)))]
        mg = round(float(self.rng.uniform(*MG_RANGE)), 2)
        lo, hi = (math.log(x) for x in PRIMER_RANGE_NM)
        primer_nM = min(max(round(math.exp(float(self.rng.uniform(lo, hi)))), PRIMER_RANGE_NM[0]),
                        PRIMER_RANGE_NM[1])
        return (pair, ta, mg, float(primer_nM))

    def next_layout(self, history: list[PlateRecord]) -> Layout:
        rows = []
        for _ in ROWS:
            ta = round(float(self.rng.uniform(*TA_RANGE)), 1)
            rows.append([self._condition(ta) for _ in range(CONDITIONS_PER_ROW)])
        return paired_layout(rows)

    def answer(self, history: list[PlateRecord]) -> tuple[str, float, float, float, str]:
        observed = observed_conditions(history)
        passing = {c: o for c, o in observed.items() if o.passes}
        if passing:
            (pair, ta, mg, primer_nM), obs = min(passing.items(), key=lambda co: co[1].mean_cq)
            why = (f"lowest Cq ({obs.mean_cq:.2f}) of the {len(passing)} random conditions with a "
                   f"clean melt and a dark no-template control, out of {len(observed)} tried")
        else:
            pair, ta, mg, primer_nM = next(iter(observed))
            why = f"none of the {len(observed)} random conditions passed; the first one tried"
        return pair, ta, mg, primer_nM, why
