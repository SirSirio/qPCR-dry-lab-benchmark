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

from typing import TYPE_CHECKING

from src.lab.contents import WellContents
from src.lab.recipe import PRIMER_PAIR_NAMES
from src.lab.truth import (REFERENCE_CYCLES, REFERENCE_TEMPLATE_COPIES, assay_passes,
                           true_optimum, well_truth)

if TYPE_CHECKING:   # typing only: the referee does not import the strategies at runtime
    from src.strategies.base import StrategyResult


def regret_of(primer_pair: str, annealing_temp_c: float, mg_mM: float, primer_nM: float) -> float:
    """Cycles lost by answering this condition, against the best pair's true optimum. Works on a
    bare answer, so an agent's answer read from its state file scores the same way."""
    if assay_passes(primer_pair, annealing_temp_c, mg_mM, primer_nM):
        cq = well_truth(WellContents(annealing_temp_c, mg_mM, primer_pair, primer_nM,
                                     REFERENCE_TEMPLATE_COPIES, REFERENCE_CYCLES)).cq
    else:
        cq = float(REFERENCE_CYCLES)
    best = min(true_optimum(p).cq for p in PRIMER_PAIR_NAMES)
    return max(cq - best, 0.0)


def regret(result: StrategyResult) -> float:
    """Cycles lost against the best pair's true optimum; 0.0 is as good as it gets."""
    return regret_of(*result.answer)
