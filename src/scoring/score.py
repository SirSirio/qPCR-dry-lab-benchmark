"""Scoring a strategy's answer against the hidden truth model.

This module imports `src.lab.truth` ON PURPOSE: the scorer is the referee, not a player. It is the
one place outside the lab and the tests allowed to, so do not "fix" it. Strategies and agents
never import it for their own decisions.

Regret (docs/specs/03-truth-model.md sections 5 and 10) is in cycles: the true Cq of the answered
condition at the reference (100 copies, 40 cycles, no noise) minus the best Cq either pair can
reach. An answer whose melt is not clean or whose no-template control lights up counts as
undetermined (40 cycles). Clamped at zero: the optimum is the *warmest* point within 0.25 cycles
of the lowest Cq, so a cooler answer on the plateau can sit a fraction of a cycle below it.
"""
from __future__ import annotations

from src.lab.contents import WellContents
from src.lab.recipe import PRIMER_PAIR_NAMES
from src.lab.truth import (REFERENCE_CYCLES, REFERENCE_TEMPLATE_COPIES, assay_passes,
                           true_optimum, well_truth)
from src.strategies.base import StrategyResult


def regret(result: StrategyResult) -> float:
    """Cycles lost against the best pair's true optimum; 0.0 is as good as it gets."""
    pair, ta, mg, primer_nM = result.answer
    if assay_passes(pair, ta, mg, primer_nM):
        cq = well_truth(WellContents(ta, mg, pair, primer_nM, REFERENCE_TEMPLATE_COPIES,
                                     REFERENCE_CYCLES)).cq
    else:
        cq = float(REFERENCE_CYCLES)
    best = min(true_optimum(p).cq for p in PRIMER_PAIR_NAMES)
    return max(cq - best, 0.0)
