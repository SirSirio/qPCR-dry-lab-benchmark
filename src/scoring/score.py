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

from dataclasses import dataclass
from statistics import mean, median
from typing import TYPE_CHECKING, Iterable

from src.lab.contents import WellContents
from src.lab.recipe import PRIMER_PAIR_NAMES
from src.lab.truth import (REFERENCE_CYCLES, ROBUST_CQ_TOL, REFERENCE_TEMPLATE_COPIES,
                           assay_passes, true_optimum, well_truth)

if TYPE_CHECKING:   # typing only: the referee does not import the strategies at runtime
    from src.strategies.base import StrategyResult


SUCCESS_REGRET = ROBUST_CQ_TOL      # cycles: the same tolerance that defines the plateau
CYCLER_TA_TOLERANCE_C = 0.5         # Bio-Rad CFX Opus 96: +-0.2 accuracy + +-0.3 uniformity
TA_MARGIN_STEP_C = 0.1
TA_MARGIN_CAP_C = 3.0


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


def is_success(primer_pair: str, annealing_temp_c: float, mg_mM: float, primer_nM: float) -> bool:
    """The answer passes the assay checks and is within `SUCCESS_REGRET` cycles of the best."""
    return (assay_passes(primer_pair, annealing_temp_c, mg_mM, primer_nM)
            and regret_of(primer_pair, annealing_temp_c, mg_mM, primer_nM) <= SUCCESS_REGRET)


def ta_margin_of(primer_pair: str, annealing_temp_c: float, mg_mM: float, primer_nM: float) -> float:
    """How far the annealing temperature can drift either way before the recipe stops passing,
    with Mg and primer amount held. Steps outward by `TA_MARGIN_STEP_C` on both sides; the margin
    is the last step where both sides still pass, capped at `TA_MARGIN_CAP_C`. 0.0 if the answer
    itself fails. Only Ta drifts: Mg and pipetting error are not modelled here."""
    if not assay_passes(primer_pair, annealing_temp_c, mg_mM, primer_nM):
        return 0.0
    margin = 0.0
    for i in range(1, round(TA_MARGIN_CAP_C / TA_MARGIN_STEP_C) + 1):
        d = round(i * TA_MARGIN_STEP_C, 1)
        if not (assay_passes(primer_pair, annealing_temp_c - d, mg_mM, primer_nM)
                and assay_passes(primer_pair, annealing_temp_c + d, mg_mM, primer_nM)):
            break
        margin = d
    return margin


@dataclass(frozen=True)
class ScoreRow:
    strategy: str
    seed: int
    pair: str
    regret: float
    success: bool
    ta_margin_c: float
    fragile: bool       # a success whose margin is below CYCLER_TA_TOLERANCE_C
    plates: int
    wells: int
    eur: float
    minutes: float
    tool_calls: int


def score(results: Iterable[StrategyResult]) -> list[ScoreRow]:
    """One row per result. Reads only the answer and the bill, never the history."""
    rows = []
    for r in results:
        answer = r.answer
        success = is_success(*answer)
        margin = ta_margin_of(*answer)
        rows.append(ScoreRow(
            strategy=r.strategy, seed=r.seed, pair=answer[0], regret=regret_of(*answer),
            success=success, ta_margin_c=margin,
            fragile=success and margin < CYCLER_TA_TOLERANCE_C,
            plates=r.spend.plates, wells=r.spend.wells, eur=r.spend.eur,
            minutes=r.spend.minutes, tool_calls=r.spend.tool_calls))
    return rows


def comparison_table(rows: list[ScoreRow]) -> str:
    """Markdown: header, separator, one line per strategy (in order of first appearance), and a
    trailing newline. A failure is a run that is not a success."""
    header = ["strategy", "runs", "success rate", "failures", "fragile", "median regret",
              "mean regret", "median Ta margin (C)", "median plates", "median wells",
              "median EUR", "median minutes", "median tool calls"]
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    for name in dict.fromkeys(r.strategy for r in rows):
        mine = [r for r in rows if r.strategy == name]
        wins = sum(r.success for r in mine)
        cells = [name, str(len(mine)), f"{wins / len(mine):.0%}", str(len(mine) - wins),
                 str(sum(r.fragile for r in mine)),
                 f"{median(r.regret for r in mine):.2f}", f"{mean(r.regret for r in mine):.2f}",
                 f"{median(r.ta_margin_c for r in mine):.1f}",
                 f"{median(r.plates for r in mine):.0f}", f"{median(r.wells for r in mine):.0f}",
                 f"{median(r.eur for r in mine):.2f}", f"{median(r.minutes for r in mine):.0f}",
                 f"{median(r.tool_calls for r in mine):.0f}"]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"
