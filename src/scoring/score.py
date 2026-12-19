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
                           assay_passes, best_passing_cq, true_optimum, well_truth)

if TYPE_CHECKING:   # typing only: the referee does not import the strategies at runtime
    from src.lab.costs import Spend
    from src.strategies.base import StrategyResult


PLATEAU_TOL_CQ = ROBUST_CQ_TOL      # cycles above the lowest passing Cq that still count as the plateau
CYCLER_TA_TOLERANCE_C = 0.5         # Bio-Rad CFX Opus 96: +-0.2 accuracy + +-0.3 uniformity
TA_MARGIN_STEP_C = 0.1
TA_MARGIN_CAP_C = 3.0


def regret_of(primer_pair: str, annealing_temp_c: float, mg_mM: float, primer_nM: float) -> float:
    """Cycles lost by answering this condition, against the best pair's true optimum. Works on a
    bare answer, so an agent's answer read from its state file scores the same way."""
    if assay_passes(primer_pair, annealing_temp_c, mg_mM, primer_nM):
        cq = _true_cq(primer_pair, annealing_temp_c, mg_mM, primer_nM)
    else:
        cq = float(REFERENCE_CYCLES)
    best = min(true_optimum(p).cq for p in PRIMER_PAIR_NAMES)
    return max(cq - best, 0.0)


def regret(result: StrategyResult) -> float:
    """Cycles lost against the best pair's true optimum; 0.0 is as good as it gets."""
    return regret_of(*result.answer)


def _true_cq(primer_pair: str, annealing_temp_c: float, mg_mM: float, primer_nM: float) -> float:
    return well_truth(WellContents(annealing_temp_c, mg_mM, primer_pair, primer_nM,
                                   REFERENCE_TEMPLATE_COPIES, REFERENCE_CYCLES)).cq


def is_success(primer_pair: str, annealing_temp_c: float, mg_mM: float, primer_nM: float) -> bool:
    """The answer passes the assay checks and sits on the spec-5 plateau: its true Cq (100 copies,
    40 cycles, no noise) is within `PLATEAU_TOL_CQ` of the lowest Cq that passes, over both pairs.
    Not "regret <= 0.25": regret is measured from the answer key, which is the plateau's warmest
    point and about 0.23 cycles above the lowest passing Cq."""
    if not assay_passes(primer_pair, annealing_temp_c, mg_mM, primer_nM):
        return False
    lowest = min(best_passing_cq(p) for p in PRIMER_PAIR_NAMES)
    return _true_cq(primer_pair, annealing_temp_c, mg_mM, primer_nM) <= lowest + PLATEAU_TOL_CQ


def ta_margin_of(primer_pair: str, annealing_temp_c: float, mg_mM: float, primer_nM: float) -> float:
    """How far the annealing temperature can drift either way before the recipe stops passing,
    with Mg and primer amount held. Steps outward by `TA_MARGIN_STEP_C` on both sides; the margin
    is the last step where both sides still pass, capped at `TA_MARGIN_CAP_C`. 0.0 if the answer
    itself fails. Only Ta drifts: Mg and pipetting error are not modelled here. The 48-72 C limit
    bounds the setpoint an agent may ask for, not the well's real temperature, so the margin may
    probe the model below 48 or above 72 on purpose."""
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
    pair: str           # "" when no answer was submitted
    regret: float
    passes: bool        # the answer passes the assay checks
    success: bool       # passes and on the plateau
    ta_margin_c: float
    fragile: bool       # a success whose margin is below CYCLER_TA_TOLERANCE_C
    plates: int
    wells: int
    wells_sequenced: int
    eur: float
    minutes: float
    tool_calls: int


def score_answer(strategy: str, seed: int, answer: tuple | None, spend: Spend) -> ScoreRow:
    """Score one answer and its bill. `answer=None` (nothing submitted) fails the assay: regret
    is 40 cycles minus the best Cq, the margin 0.0 and the pair empty."""
    if answer is None:
        pair, passes, success, margin = "", False, False, 0.0
        regret_value = max(REFERENCE_CYCLES - min(true_optimum(p).cq for p in PRIMER_PAIR_NAMES), 0.0)
    else:
        pair = answer[0]
        passes = assay_passes(*answer)
        success = is_success(*answer)
        margin = ta_margin_of(*answer)
        regret_value = regret_of(*answer)
    return ScoreRow(
        strategy=strategy, seed=seed, pair=pair, regret=regret_value, passes=passes,
        success=success, ta_margin_c=margin, fragile=success and margin < CYCLER_TA_TOLERANCE_C,
        plates=spend.plates, wells=spend.wells, wells_sequenced=spend.wells_sequenced,
        eur=spend.eur, minutes=spend.minutes, tool_calls=spend.tool_calls)


def score(results: Iterable[StrategyResult]) -> list[ScoreRow]:
    """One row per result. Reads only the answer and the bill, never the history."""
    return [score_answer(r.strategy, r.seed, r.answer, r.spend) for r in results]


def _med(values) -> str:
    return f"{round(median(values), 1):g}"


def comparison_table(rows: list[ScoreRow]) -> str:
    """Markdown: header, separator, one line per strategy (in order of first appearance), a
    footnote and a trailing newline. "fail assay" is an answer that does not pass (unclean melt or
    lit no-template control); "near miss" passes but is off the plateau. Margins are over
    successes only, "—" when there are none."""
    header = ["strategy", "runs", "success rate", "fail assay", "near miss", "fragile",
              "median regret", "mean regret", "median Ta margin (C)", "min Ta margin (C)",
              "median plates", "median wells", "median wells sequenced", "median EUR",
              "median minutes", "median tool calls"]
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    for name in dict.fromkeys(r.strategy for r in rows):
        mine = [r for r in rows if r.strategy == name]
        wins = [r for r in mine if r.success]
        margins = [r.ta_margin_c for r in wins]
        cells = [name, str(len(mine)), f"{len(wins) / len(mine):.0%}",
                 str(sum(not r.passes for r in mine)),
                 str(sum(r.passes and not r.success for r in mine)),
                 str(sum(r.fragile for r in mine)),
                 f"{median(r.regret for r in mine):.2f}", f"{mean(r.regret for r in mine):.2f}",
                 _med(margins) if margins else "—", f"{min(margins):g}" if margins else "—",
                 _med(r.plates for r in mine), _med(r.wells for r in mine),
                 _med(r.wells_sequenced for r in mine), f"{median(r.eur for r in mine):.2f}",
                 _med(r.minutes for r in mine), _med(r.tool_calls for r in mine)]
        lines.append("| " + " | ".join(cells) + " |")
    lines.append("")
    lines.append("Baseline tool calls are a lower bound: the CLI also counts `status` and failed calls.")
    return "\n".join(lines) + "\n"
