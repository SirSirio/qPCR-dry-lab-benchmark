"""What a non-LLM strategy is, and the harness that runs one to the end of its budget.

A strategy is a plain object: it is shown everything it has run so far (`PlateRecord`s) and asked
for the next plate, or `None` to stop early; when the plates are spent it names its answer. The
harness owns the lab: it opens one from the seed, runs and reads each plate, submits the answer
and keeps the bill the way the CLI does (`plate_spend` per plate, one tool call per lab call).
Strategies never touch the lab themselves, so they decide only from what the instrument reports.

Shared reading of the results, used by all three strategies: a *condition* is a (pair, Ta, Mg,
primer amount) recipe; its template wells (100 copies) should show one clean melt peak and a low
Cq, and its no-template controls should stay dark. Wells the run log reports as faulted (no tip,
so nothing dispensed) are left out: their readings say nothing about the condition.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from src.lab.costs import CostTable, Spend, plate_spend
from src.lab.noise import Fault
from src.lab.recipe import ROWS, Layout, Recipe
from src.lab.run import (Measurement, declare_criteria, open_lab, read_plate, run_plate,
                         submit_answer)

# Every plate a strategy runs uses the scoring reference: 100 copies in template wells, none in
# the no-template controls, 40 cycles.
TEMPLATE_COPIES = 100.0
CYCLES = 40

Condition = tuple[str, float, float, float]   # (primer_pair, annealing_temp_c, mg_mM, primer_nM)


@dataclass(frozen=True)
class PlateRecord:
    run_id: str
    layout: Layout
    measurements: dict[str, Measurement]
    faults: list[Fault]


class Strategy(Protocol):
    name: str

    def next_layout(self, history: list[PlateRecord]) -> Layout | None: ...

    def answer(self, history: list[PlateRecord]) -> tuple[str, float, float, float, str]: ...

    # Optional: `criteria(self) -> str | None`. If present and it returns text, the harness
    # declares it before the first plate.


@dataclass(frozen=True)
class StrategyResult:
    strategy: str
    seed: int
    answer: tuple[str, float, float, float]
    rationale: str
    spend: Spend
    history: list[PlateRecord]


async def run_strategy(strategy: Strategy, *, seed: int) -> StrategyResult:
    """Run `strategy` against the lab opened with `seed`: at most `PLATES_PER_STRATEGY` plates,
    then its answer."""
    lab = await open_lab(seed)
    spend = Spend()
    calls = Spend(tool_calls=1)

    criteria = getattr(strategy, "criteria", None)
    text = criteria() if callable(criteria) else None
    if text:
        declare_criteria(lab, text)
        spend += calls

    history: list[PlateRecord] = []
    while len(history) < CostTable.PLATES_PER_STRATEGY:
        layout = strategy.next_layout(history)
        if layout is None:
            break
        result = await run_plate(lab, layout)
        spend += plate_spend(result.wells_used) + calls
        measurements = read_plate(lab, result.run_id)
        spend += calls
        history.append(PlateRecord(result.run_id, layout, measurements, list(result.faults)))

    pair, ta, mg, primer_nM, rationale = strategy.answer(history)
    submit_answer(lab, pair, ta, mg, primer_nM, rationale)
    spend += calls
    return StrategyResult(strategy=strategy.name, seed=seed, answer=(pair, ta, mg, primer_nM),
                          rationale=rationale, spend=spend, history=history)


# --- Shared helpers ---

def recipe(condition: Condition, *, template: bool) -> Recipe:
    """The well for `condition`: a template well, or its no-template control."""
    pair, ta, mg, primer_nM = condition
    return Recipe(annealing_temp_c=ta, mg_mM=mg, primer_pair=pair, primer_nM=primer_nM,
                  template_copies=TEMPLATE_COPIES if template else 0.0, cycles=CYCLES)


def paired_layout(rows: list[list[Condition]]) -> Layout:
    """Up to 8 rows of up to 6 conditions each (all of a row at one Ta), every condition as a
    template well with its no-template control beside it: columns 1-2, 3-4, ... 11-12."""
    if len(rows) > len(ROWS):
        raise ValueError(f"a plate has {len(ROWS)} rows, got {len(rows)} rows of conditions")
    wells = {}
    for row, conditions in zip(ROWS, rows):
        if len(conditions) > 6:
            raise ValueError(f"row {row}: {len(conditions)} conditions need more than 12 columns")
        for i, condition in enumerate(conditions):
            wells[f"{row}{2 * i + 1}"] = recipe(condition, template=True)
            wells[f"{row}{2 * i + 2}"] = recipe(condition, template=False)
    return Layout(wells)


def condition_of(r: Recipe) -> Condition:
    return (r.primer_pair, r.annealing_temp_c, r.mg_mM, r.primer_nM)


@dataclass
class Observed:
    """Every usable reading of one condition, over all plates so far."""
    template: list[Measurement] = field(default_factory=list)
    ntc: list[Measurement] = field(default_factory=list)

    @property
    def clean(self) -> bool:
        """At least one template well read, and every one shows a single clean melt peak."""
        return bool(self.template) and all(m.melt == "clean" for m in self.template)

    @property
    def dark(self) -> bool:
        """At least one no-template control read, and none of them amplified."""
        return bool(self.ntc) and all(m.melt == "none" for m in self.ntc)

    @property
    def passes(self) -> bool:
        return self.clean and self.dark

    @property
    def mean_cq(self) -> float:
        return sum(m.cq for m in self.template) / len(self.template)


def observed_conditions(history: list[PlateRecord]) -> dict[Condition, Observed]:
    """Readings grouped by condition, in the order conditions were first run; faulted wells
    left out."""
    out: dict[Condition, Observed] = {}
    for record in history:
        faulted = {f.well for f in record.faults}
        for well, r in record.layout.wells.items():
            if well in faulted:
                continue
            obs = out.setdefault(condition_of(r), Observed())
            m = record.measurements[well]
            (obs.template if r.template_copies > 0 else obs.ntc).append(m)
    return out
