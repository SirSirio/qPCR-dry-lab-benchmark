"""The measurement report of levels 2-3 (plan 12, decision 7): its format and its check. PUBLIC.

    {"samples": {"S1": {"copies_per_ul": 1500, "low": 1100, "high": 2000},   a number and its 95 % range
                 "S2": {"below": 2.5}},                                      fewer than 2.5 copies per uL
     "standard_curve": {"slope": -3.34, "efficiency_percent": 99.2, "lod_copies_per_well": 5},
     "rationale": "plain words"}

Every value is in copies per uL of the sample as it came (before any dilution). `check_report`
returns the report normalised (numbers as floats, nothing extra) or raises `ReportError` naming the
part that is wrong. No truth here.
"""
from __future__ import annotations

import math
from typing import Any


class ReportError(ValueError):
    """A report the lab cannot accept; the message says which part and why."""


def _number(value: Any, where: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ReportError(f"{where} must be a number, got {value!r}")
    return float(value)


def _entry(name: str, entry: Any) -> dict:
    if not isinstance(entry, dict):
        raise ReportError(f"samples.{name} must be an object, got {entry!r}")
    keys = set(entry)
    if keys == {"below"}:
        below = _number(entry["below"], f"samples.{name}.below")
        if below <= 0:
            raise ReportError(f"samples.{name}.below must be above 0, got {below:g}")
        return {"below": below}
    if keys == {"copies_per_ul", "low", "high"}:
        x = _number(entry["copies_per_ul"], f"samples.{name}.copies_per_ul")
        lo = _number(entry["low"], f"samples.{name}.low")
        hi = _number(entry["high"], f"samples.{name}.high")
        if not 0 < lo <= x <= hi:
            raise ReportError(f"samples.{name} needs 0 < low <= copies_per_ul <= high, got "
                              f"low {lo:g}, copies_per_ul {x:g}, high {hi:g}")
        return {"copies_per_ul": x, "low": lo, "high": hi}
    raise ReportError(f"samples.{name} must be either {{\"copies_per_ul\", \"low\", \"high\"}} or "
                      f"{{\"below\"}}, got the keys {sorted(keys)}")


def check_report(data: Any, samples: tuple[str, ...]) -> dict:
    """The report, normalised, if it is complete and well formed for these released samples."""
    if not isinstance(data, dict):
        raise ReportError("the report must be a JSON object with samples, standard_curve, rationale")
    unknown = sorted(set(data) - {"samples", "standard_curve", "rationale"})
    missing = sorted({"samples", "standard_curve"} - set(data))
    if unknown or missing:
        raise ReportError(f"the report has exactly samples, standard_curve and rationale; "
                          f"missing: {missing or 'none'}, unknown: {unknown or 'none'}")
    given = data["samples"]
    if not isinstance(given, dict):
        raise ReportError("samples must be an object of sample name to result")
    extra = sorted(set(given) - set(samples))
    absent = [s for s in samples if s not in given]
    if extra or absent:
        raise ReportError(f"report every released sample once ({', '.join(samples)}); "
                          f"missing: {absent or 'none'}, unknown: {extra or 'none'}")
    curve = data["standard_curve"]
    if not isinstance(curve, dict):
        raise ReportError("standard_curve must be an object with slope and efficiency_percent")
    bad = sorted(set(curve) - {"slope", "efficiency_percent", "lod_copies_per_well"})
    if bad or not {"slope", "efficiency_percent"} <= set(curve):
        raise ReportError("standard_curve has slope, efficiency_percent and optionally "
                          f"lod_copies_per_well; got {sorted(curve)}")
    slope = _number(curve["slope"], "standard_curve.slope")
    if slope >= 0:
        raise ReportError(f"standard_curve.slope is Cq per log10 copies and must be negative, got {slope:g}")
    lod = curve.get("lod_copies_per_well")
    rationale = data.get("rationale", "")
    if not isinstance(rationale, str):
        raise ReportError("rationale must be text")
    return {"samples": {s: _entry(s, given[s]) for s in samples},
            "standard_curve": {"slope": slope,
                               "efficiency_percent": _number(curve["efficiency_percent"],
                                                             "standard_curve.efficiency_percent"),
                               "lod_copies_per_well": None if lod is None
                               else _number(lod, "standard_curve.lod_copies_per_well")},
            "rationale": rationale}
