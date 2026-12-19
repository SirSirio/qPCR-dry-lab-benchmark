"""The well recipe, the plate layout, and the validator that rejects impossible layouts.

Pure data and validation: no PyLabRobot, and no `truth.py`. `src/agent/` will import this
module, so the primer pair names are written out here as literals rather than read from the
hidden model.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, fields
from typing import Any, Mapping

ROWS = "ABCDEFGH"
COLUMNS = tuple(range(1, 13))

TA_RANGE = (48.0, 72.0)
TA_SPAN_MAX = 24.0
MG_RANGE = (0.5, 6.0)
PRIMER_RANGE_NM = (50.0, 1000.0)
TEMPLATE_RANGE = (0.0, 1e6)
CYCLES_RANGE = (20, 45)

# Neutral names on purpose: "clean"/"dimer" would tell the agent which pair is the bad one.
# They must match the keys of PRIMER_PAIRS in src/lab/primers.py (built on 03-truth-model).
PRIMER_PAIR_NAMES = ("bla-1673", "bla-1778")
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


@dataclass(frozen=True)
class Recipe:
    annealing_temp_c: float
    mg_mM: float
    primer_pair: str
    primer_nM: float
    template_copies: float
    cycles: int

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "Recipe":
        if not isinstance(d, Mapping):
            raise LayoutError(f"a recipe must be a mapping of its six fields, got {d!r}")
        names = [f.name for f in fields(cls)]
        missing = [n for n in names if n not in d]
        unknown = [k for k in d if k not in names]
        if missing or unknown:
            raise LayoutError(
                f"a recipe has exactly the fields {', '.join(names)}; "
                f"missing: {missing or 'none'}, unknown: {unknown or 'none'}"
            )
        values: dict[str, Any] = {}
        for name in names:
            v = d[name]
            if name == "primer_pair":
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
        return asdict(self)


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
        if recipe.primer_pair not in PRIMER_PAIR_NAMES:
            raise LayoutError(
                f"{well}: primer pair {recipe.primer_pair!r} is unknown; valid pairs are "
                f"{', '.join(repr(p) for p in PRIMER_PAIR_NAMES)}"
            )

    if not 1 <= len(wells) <= MAX_WELLS:
        raise LayoutError(
            f"the layout has {len(wells)} wells; a plate takes between 1 and {MAX_WELLS}"
        )
