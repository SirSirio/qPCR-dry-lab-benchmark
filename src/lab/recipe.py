"""The well recipe, the plate layout, and the validator that rejects impossible layouts.

Pure data and validation: no PyLabRobot, and no `truth.py`. `src/agent/` will import this
module, so the primer pair names come from the public `src/lab/primers.py`, never from the
hidden model.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, fields
from typing import Any, Mapping

from src.lab.primers import PRIMER_PAIRS

ROWS = "ABCDEFGH"
COLUMNS = tuple(range(1, 13))

TA_RANGE = (48.0, 72.0)
TA_SPAN_MAX = 24.0
MG_RANGE = (0.5, 6.0)
PRIMER_RANGE_NM = (50.0, 1000.0)
TEMPLATE_RANGE = (0.0, 1e6)
CYCLES_RANGE = (20, 45)

# Levels 2-3 (plan 12): six sample tubes, released once the assay condition is submitted. Each
# sample well takes SAMPLE_UL of the sample after its dilution in water.
SAMPLE_UL = 2.0
SAMPLE_NAMES = ("S1", "S2", "S3", "S4", "S5", "S6")
DILUTION_RANGE = (1.0, 10000.0)

# Neutral names (bla-1673, bla-1778) on purpose: "clean"/"dimer" would tell the agent which
# pair is the bad one.
PRIMER_PAIR_NAMES = tuple(PRIMER_PAIRS)
MAX_WELLS = len(ROWS) * len(COLUMNS)

_RANGES = {
    "annealing_temp_c": TA_RANGE,
    "mg_mM": MG_RANGE,
    "primer_nM": PRIMER_RANGE_NM,
    "template_copies": TEMPLATE_RANGE,
    "cycles": CYCLES_RANGE,
}
_WELL_ID = re.compile(r"^([A-H])(1[0-2]|[1-9])$")


class LayoutError(ValueError):
    """A layout the lab cannot run. The message names the well or row and what is wrong."""


_OPTIONAL = ("sample", "dilution")
_SAMPLE_ID = re.compile(r"^S[1-9]$")


@dataclass(frozen=True)
class Recipe:
    annealing_temp_c: float
    mg_mM: float
    primer_pair: str
    primer_nM: float
    template_copies: float
    cycles: int
    sample: str | None = None     # levels 2-3: SAMPLE_UL of this sample, after `dilution`
    dilution: float = 1.0         # n-fold in water before the SAMPLE_UL go in; 1 = undiluted

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "Recipe":
        if not isinstance(d, Mapping):
            raise LayoutError(f"a recipe must be a mapping of its six fields, got {d!r}")
        names = [f.name for f in fields(cls) if f.name not in _OPTIONAL]
        missing = [n for n in names if n not in d]
        unknown = [k for k in d if k not in names and k not in _OPTIONAL]
        if missing or unknown:
            raise LayoutError(
                f"a recipe has exactly the fields {', '.join(names)} (and, for a sample well, "
                f"sample and dilution); missing: {missing or 'none'}, unknown: {unknown or 'none'}"
            )
        values: dict[str, Any] = {}
        for name in names + [k for k in _OPTIONAL if k in d]:
            v = d[name]
            if name in ("primer_pair", "sample"):
                values[name] = v
                continue
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                raise LayoutError(f"{name} must be a number, got {v!r}")
            if name == "cycles":
                if v != int(v):
                    raise LayoutError(f"cycles must be a whole number, got {v!r}")
                values[name] = int(v)
            else:
                values[name] = float(v)
        return cls(**values)

    def to_dict(self) -> dict[str, Any]:
        """The six fields, plus sample and dilution only when the well takes a sample (so a level-1
        layout reads, stores and hashes exactly as before plan 12)."""
        d = asdict(self)
        if self.sample is None and self.dilution == 1.0:
            del d["sample"], d["dilution"]
        return d

    def condition(self) -> tuple[str, float, float, float]:
        return (self.primer_pair, self.annealing_temp_c, self.mg_mM, self.primer_nM)


@dataclass(frozen=True)
class Layout:
    wells: dict[str, Recipe]

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "Layout":
        if not isinstance(d, Mapping):
            raise LayoutError(f"a layout must be a mapping of well id to recipe, got {d!r}")
        wells = {}
        for well, recipe in d.items():
            try:
                wells[well] = Recipe.from_dict(recipe)
            except LayoutError as e:
                raise LayoutError(f"{well}: {e}") from None
        return cls(wells)

    def to_dict(self) -> dict[str, dict[str, Any]]:
        return {well: recipe.to_dict() for well, recipe in self.wells.items()}


def validate_layout(layout: Layout) -> None:
    """Raise `LayoutError` on the first problem found; return None if the plate can run.

    Order: well ids, one temperature per row, the gradient's span, field ranges, one cycle
    count, primer pair names, well count. The span check comes before the field ranges
    because TA_RANGE is exactly TA_SPAN_MAX wide: any span over the limit also puts a well
    out of range, so checked afterwards the span message could never be reached.
    """
    wells = layout.wells

    for well in wells:
        if not isinstance(well, str) or not _WELL_ID.match(well):
            raise LayoutError(f"well id {well!r} is not on the plate; ids run A1 to H12")

    row_temp: dict[str, tuple[str, float]] = {}
    for well, recipe in wells.items():
        row = well[0]
        if row not in row_temp:
            row_temp[row] = (well, recipe.annealing_temp_c)
            continue
        first_well, first_temp = row_temp[row]
        if recipe.annealing_temp_c != first_temp:
            raise LayoutError(
                f"row {row} asks for two annealing temperatures, {first_temp} °C ({first_well}) "
                f"and {recipe.annealing_temp_c} °C ({well}); the gradient block sets one "
                f"temperature per row"
            )

    if row_temp:
        (low_well, low), (high_well, high) = (
            min(row_temp.values(), key=lambda wt: wt[1]),
            max(row_temp.values(), key=lambda wt: wt[1]),
        )
        span = high - low
        if span > TA_SPAN_MAX:
            raise LayoutError(
                f"row temperatures span {span:.1f} °C (row {low_well[0]} {low} °C to row "
                f"{high_well[0]} {high} °C); the gradient block spans at most {TA_SPAN_MAX} °C"
            )

    for well, recipe in wells.items():
        for name, (lo, hi) in _RANGES.items():
            value = getattr(recipe, name)
            if not lo <= value <= hi:
                raise LayoutError(
                    f"{well}: {name} = {value} is outside its range {lo} to {hi}"
                )

    cycles = {}
    for well, recipe in wells.items():
        cycles.setdefault(recipe.cycles, well)
    if len(cycles) > 1:
        listed = ", ".join(f"{n} ({w})" for n, w in cycles.items())
        raise LayoutError(
            f"cycles differ between wells: {listed}; one plate is one qPCR run, so every "
            f"well must use the same number of cycles"
        )

    for well, recipe in wells.items():
        if recipe.sample is not None and (not isinstance(recipe.sample, str)
                                          or not _SAMPLE_ID.match(recipe.sample)):
            raise LayoutError(f"{well}: sample {recipe.sample!r} is not a sample name like S1")
        if recipe.sample is None and recipe.dilution != 1.0:
            raise LayoutError(f"{well}: a dilution applies to a sample well only; this well has no sample")
        lo, hi = DILUTION_RANGE
        if not lo <= recipe.dilution <= hi:
            raise LayoutError(f"{well}: dilution = {recipe.dilution:g} is outside its range "
                              f"{lo:g} to {hi:g}")

    for well, recipe in wells.items():
        if recipe.primer_pair not in PRIMER_PAIR_NAMES:
            raise LayoutError(
                f"{well}: primer pair {recipe.primer_pair!r} is unknown; valid pairs are "
                f"{', '.join(repr(p) for p in PRIMER_PAIR_NAMES)}"
            )

    if not 1 <= len(wells) <= MAX_WELLS:
        raise LayoutError(
            f"the layout has {len(wells)} wells; a plate takes between 1 and {MAX_WELLS}"
        )


def validate_phase(layout: Layout, *, locked: tuple[str, float, float, float] | None,
                   samples: tuple[str, ...]) -> None:
    """Levels 2-3: the rules that depend on where the run is. Samples only once released and only
    released names; once the condition is locked, every well uses exactly it (cycles stay free)."""
    for well, recipe in sorted(layout.wells.items()):
        if recipe.sample is not None:
            if not samples:
                raise LayoutError(f"{well}: no samples are available in this run yet; they are "
                                  "released when the assay condition is submitted, in a run that "
                                  "has a measuring part")
            if recipe.sample not in samples:
                raise LayoutError(f"{well}: sample {recipe.sample!r} is unknown; the samples are "
                                  f"{', '.join(samples)}")
        if locked is not None and recipe.condition() != tuple(locked):
            pair, ta, mg, primer = locked
            raise LayoutError(
                f"{well}: the assay condition is locked at {pair}, {ta:g} °C, {mg:g} mM Mg2+, "
                f"{primer:g} nM primer; this well asks for {recipe.primer_pair}, "
                f"{recipe.annealing_temp_c:g} °C, {recipe.mg_mM:g} mM, {recipe.primer_nM:g} nM")
