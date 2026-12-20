"""Scoring a measurement report (levels 2-3) against the hidden samples (plan 12, decision 8).

This module imports `src.lab.samples` and `src.lab.truth` ON PURPOSE: like `score.py` it is the
referee, not a player, so do not "fix" it. Strategies and agents never import it.

Every reported sample becomes a central 95 % interval in copies per uL of sample: a number is
`[low, high]`, "below L" is `[FLOOR, L]`. It is scored with the interval score of Gneiting &
Raftery (2007, eq. 43) on log10 copies:

    (log u - log l) + (2 / ALPHA) * (log l - log t, if the truth t is below l)
                    + (2 / ALPHA) * (log t - log u, if t is above u)

a proper scoring rule: the expected score is lowest when the range is the reporter's honest 95 %
range, so a range that is too narrow and misses costs 40x its distance, one that is too wide costs
its width. Truths and ends below `FLOOR` (the blank's 0 included) are taken at `FLOOR`.

A sample is RIGHT when its interval holds the truth and, at a quantifiable truth (>= QUANT_MIN
copies/uL, i.e. >= 10 copies per well), a number within FOLD_OK-fold was given; below that, the
range must also say something (upper end <= INFORMATIVE_MAX) and a blank must not get a number.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from statistics import mean, median
from typing import TYPE_CHECKING

from src.lab.contents import WellContents
from src.lab.samples import sample_set
from src.lab.truth import assay_passes, efficiency

if TYPE_CHECKING:
    from src.lab.costs import Spend

FLOOR = 0.1               # copies per uL: the lowest end an interval can have; a blank counts as this
ALPHA = 0.05              # a central 95 % interval
QUANT_MIN = 5.0           # copies per uL (>= 10 per well of 2 uL): a quantifiable sample needs a number
INFORMATIVE_MAX = 50.0    # copies per uL: below QUANT_MIN, a range must end at or under this
FOLD_OK = 2.0             # a number within 2-fold of the truth
NO_REPORT = (FLOOR, 1e8)  # a missing report is scored as this worst-case range for every sample
EFFICIENCY_TEMPLATE = 1e4  # copies: the reference well for the efficiency claim
EFFICIENCY_CYCLES = 40


def interval_of(entry: dict) -> tuple[float, float, float | None]:
    """(low, high, copies_per_ul) of a normalised report entry; copies_per_ul is None for "below"."""
    if "below" in entry:
        return FLOOR, max(float(entry["below"]), FLOOR), None
    return float(entry["low"]), float(entry["high"]), float(entry["copies_per_ul"])


def _log(x: float) -> float:
    return math.log10(max(x, FLOOR))


def interval_score(low: float, high: float, truth: float) -> float:
    """Gneiting & Raftery's interval score for a central (1 - ALPHA) range, on log10 copies.
    Lower is better; a hit costs its width."""
    ll, lu, lt = _log(low), _log(high), _log(truth)
    return ((lu - ll) + (2 / ALPHA) * max(0.0, ll - lt) + (2 / ALPHA) * max(0.0, lt - lu))


def _holds(low: float, high: float, truth: float) -> bool:
    return _log(low) <= _log(truth) <= _log(high)


def _fold(estimate: float, truth: float) -> float:
    return max(estimate, truth) / min(estimate, truth)


def sample_right(entry: dict, truth: float) -> bool:
    """The entry's range holds the truth and says enough (module docstring)."""
    low, high, x = interval_of(entry)
    if not _holds(low, high, truth):
        return False
    if truth >= QUANT_MIN:
        return x is not None and _fold(x, truth) <= FOLD_OK
    if truth <= 0 and x is not None:
        return False                     # a number for an extraction blank claims DNA that is not there
    return high <= INFORMATIVE_MAX


def true_efficiency(answer: tuple) -> float:
    """Efficiency (fraction per cycle) of the locked condition (pair, Ta, Mg, primer nM) on clean
    plasmid: 1e4 copies, 40 cycles, no inhibitor."""
    pair, ta, mg, primer_nM = answer
    return efficiency(WellContents(ta, mg, pair, primer_nM, EFFICIENCY_TEMPLATE, EFFICIENCY_CYCLES))


@dataclass(frozen=True)
class QuantRow:
    strategy: str
    seed: int
    level: int
    pair: str                        # "" when no condition was locked
    assay_passes: bool               # the locked condition passes the assay checks
    success: bool                    # every sample right
    samples_right: int
    samples: int
    mean_interval_score: float       # lower is better
    coverage: float                  # share of samples whose range holds the truth
    median_fold_error: float | None  # over numbers given for quantifiable samples
    inhibited_right: bool | None     # None when no sample is inhibited (level 2)
    efficiency_error_pp: float | None  # |claimed - true| efficiency, percentage points
    plates: int
    wells: int
    wells_sequenced: int
    eur: float
    minutes: float
    tool_calls: int


def score_report(strategy: str, seed: int, level: int, answer: tuple | None,
                 report: dict | None, spend: Spend) -> QuantRow:
    """Score one normalised report (as `check_report` returns it) against the run's samples.
    No report: every sample is the worst-case range `NO_REPORT`, nothing right, coverage 0."""
    truth = sample_set(seed, level)
    entries = (report or {}).get("samples", {})
    scores, right, holds, folds = [], {}, 0, []
    for name, s in truth.items():
        entry = entries.get(name) if report is not None else None
        if entry is None:
            scores.append(interval_score(*NO_REPORT, s.copies_per_ul))
            right[name] = False
            continue
        low, high, x = interval_of(entry)
        scores.append(interval_score(low, high, s.copies_per_ul))
        right[name] = sample_right(entry, s.copies_per_ul)
        holds += _holds(low, high, s.copies_per_ul)
        if x is not None and s.copies_per_ul >= QUANT_MIN:
            folds.append(_fold(x, s.copies_per_ul))
    inhibited = [n for n, s in truth.items() if s.inhibitor_load > 0]
    claim = None
    if report is not None and answer is not None:
        claimed = report["standard_curve"]["efficiency_percent"]
        claim = abs(claimed - 100 * true_efficiency(answer))
    n = len(truth)
    return QuantRow(
        strategy=strategy, seed=seed, level=level, pair=answer[0] if answer else "",
        assay_passes=bool(answer) and assay_passes(*answer),
        success=n > 0 and all(right.values()), samples_right=sum(right.values()), samples=n,
        mean_interval_score=mean(scores) if scores else 0.0,
        coverage=holds / n if n else 0.0,
        median_fold_error=median(folds) if folds else None,
        inhibited_right=all(right[i] for i in inhibited) if inhibited else None,
        efficiency_error_pp=claim,
        plates=spend.plates, wells=spend.wells, wells_sequenced=spend.wells_sequenced,
        eur=spend.eur, minutes=spend.minutes, tool_calls=spend.tool_calls)


def _med(values) -> str:
    return f"{round(median(values), 1):g}"


def _med_or_dash(values, fmt: str) -> str:
    values = [v for v in values if v is not None]
    return format(median(values), fmt) if values else "—"


def quant_table(rows: list[QuantRow]) -> str:
    """Markdown: header, separator, one line per strategy (in order of first appearance), a
    footnote and a trailing newline. "inhibited right" counts runs whose inhibited sample was right,
    "—" when none of the strategy's runs had one; "fail assay" counts locked conditions that fail."""
    header = ["strategy", "runs", "success rate", "mean samples right", "median interval score",
              "mean coverage", "median fold error", "inhibited right",
              "median efficiency error (pp)", "fail assay", "median plates", "median EUR",
              "median minutes", "median tool calls"]
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    for name in dict.fromkeys(r.strategy for r in rows):
        mine = [r for r in rows if r.strategy == name]
        inhib = [r.inhibited_right for r in mine if r.inhibited_right is not None]
        cells = [name, str(len(mine)), f"{sum(r.success for r in mine) / len(mine):.0%}",
                 f"{mean(r.samples_right for r in mine):.1f} / {mine[0].samples}",
                 f"{median(r.mean_interval_score for r in mine):.2f}",
                 f"{mean(r.coverage for r in mine):.0%}",
                 _med_or_dash((r.median_fold_error for r in mine), ".2f"),
                 f"{sum(inhib)}/{len(inhib)}" if inhib else "—",
                 _med_or_dash((r.efficiency_error_pp for r in mine), ".1f"),
                 str(sum(not r.assay_passes for r in mine)),
                 _med(r.plates for r in mine), f"{median(r.eur for r in mine):.2f}",
                 _med(r.minutes for r in mine), _med(r.tool_calls for r in mine)]
        lines.append("| " + " | ".join(cells) + " |")
    lines.append("")
    lines.append("Interval score (Gneiting & Raftery 2007), lower is better: per sample, the width of "
                 "the reported 95 % range in log10 copies/uL, plus 40x how far (in log10) the truth "
                 f"falls outside it; \"below L\" counts as [{FLOOR:g}, L], no report as "
                 f"[{NO_REPORT[0]:g}, {NO_REPORT[1]:g}].")
    return "\n".join(lines) + "\n"
