"""The quantification baselines of levels 2-3 (plan 12, decision 9): measure six samples once the
assay condition is locked, and report each with an honest 95 % range.

Both baselines run one plate at the locked condition, 40 cycles: a tenfold standard series of the
plasmid (10 to 10^6 copies per well) in triplicate, three no-template controls, and every sample
in triplicate; inner wells first (edge wells lose volume). A standard curve (Cq against log10
copies per well) is fitted by ordinary least squares on the standards that amplified with a clean
melt, and each sample's mean Cq is turned back into copies with the classical calibration
(inverse-prediction) interval: the curve's own error, the replicates' and the distance from the
curve's centre all widen it.

- `TextbookQuant` reads the samples undiluted only.
- `CarefulQuant` also runs every sample at 1:10. A clean sample diluted tenfold moves its Cq by
  |slope| (~3.3 cycles); a sample carrying a PCR inhibitor moves far less, because diluting also
  dilutes the inhibitor. When the step is shorter than |slope| - 1 cycles, the undiluted reading
  is not trusted and the 1:10 one is used.

Units: the curve is in copies per well; the report is in copies per uL of the sample as it came,
so a well's copies are multiplied by its dilution and divided by the SAMPLE_UL uL it received.

Strategies reason only from what the instrument reports (`PlateRecord`), as in development.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from statistics import mean, stdev
from typing import Protocol

from src.lab.recipe import COLUMNS, ROWS, SAMPLE_UL, Layout, Recipe
from src.strategies.base import CYCLES, PlateRecord

# Two-sided 95 %: t(0.975, df) for df 1-30; 1.96 beyond (Student's table).
_T975 = (12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228,
         2.201, 2.179, 2.160, 2.145, 2.131, 2.120, 2.110, 2.101, 2.093, 2.086,
         2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042)

STANDARDS = (10.0, 100.0, 1e3, 1e4, 1e5, 1e6)   # copies per well
REPLICATES = 3
NTC_WELLS = 3
CAREFUL_DILUTION = 10.0
LOD_COPIES_PER_WELL = 3.0    # the classic Poisson limit: 3 copies give a 95 % chance of >= 1
LOQ_COPIES_PER_WELL = 10.0   # the lowest standard: under it, molecules are too few to count
INHIBITION_MARGIN_CQ = 1.0   # a tenfold step short of |slope| by more than this flags inhibition
MIN_CURVE_POINTS = 3
THEORETICAL_SLOPE = -1.0 / math.log10(2.0)      # -3.32: 100 % efficiency
NO_CURVE_BELOW = 1e8         # copies per uL: "below" that says nothing, when no curve could be fit

# Inner wells (rows B-G, columns 2-11), column by column so a triplicate shares a column; then
# the edge wells, if a layout needs more than 60.
_INNER = [f"{r}{c}" for c in COLUMNS[1:-1] for r in ROWS[1:-1]]
_EDGE = [f"{r}{c}" for c in COLUMNS for r in ROWS if f"{r}{c}" not in set(_INNER)]
WELL_ORDER = _INNER + _EDGE

Condition = tuple[str, float, float, float]   # (primer_pair, annealing_temp_c, mg_mM, primer_nM)


def t975(df: int) -> float:
    """Student's t, 0.975 quantile, `df` degrees of freedom (>= 1)."""
    if df < 1:
        raise ValueError(f"t needs at least 1 degree of freedom, got {df}")
    return _T975[df - 1] if df <= len(_T975) else 1.96


# --- The standard curve and the calibration interval ---

@dataclass(frozen=True)
class Curve:
    """Cq = intercept + slope * log10(copies per well), fitted by least squares."""
    slope: float
    intercept: float
    sd: float          # residual standard deviation, n - 2 degrees of freedom
    n: int
    mean_x: float
    sxx: float
    mean_y: float

    @property
    def efficiency(self) -> float:
        """Fraction per cycle: 1.0 is a perfect doubling (slope -3.32)."""
        return 10.0 ** (-1.0 / self.slope) - 1.0


def fit_curve(points: list[tuple[float, float]]) -> Curve:
    """Ordinary least squares of Cq on log10 copies; `points` is [(log10 copies, Cq), ...]."""
    n = len(points)
    if n < MIN_CURVE_POINTS:
        raise ValueError(f"a standard curve needs at least {MIN_CURVE_POINTS} points, got {n}")
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    mx, my = mean(xs), mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx <= 0:
        raise ValueError("a standard curve needs at least two different amounts")
    slope = sum((x - mx) * (y - my) for x, y in points) / sxx
    intercept = my - slope * mx
    sse = sum((y - intercept - slope * x) ** 2 for x, y in points)
    return Curve(slope=slope, intercept=intercept, sd=math.sqrt(sse / (n - 2)), n=n,
                 mean_x=mx, sxx=sxx, mean_y=my)


def _parts(curve: Curve, mean_cq: float, m: int,
           sample_sd: float | None) -> tuple[float, float, float]:
    """(x0, curve variance, sample variance) of an inverse prediction, in log10 copies squared."""
    if m < 1:
        raise ValueError(f"need at least one reading, got {m}")
    b = curve.slope
    x0 = (mean_cq - curve.intercept) / b
    curve_var = (curve.sd / b) ** 2 * (1.0 / curve.n
                                       + (mean_cq - curve.mean_y) ** 2 / (b * b * curve.sxx))
    rep_sd = curve.sd if sample_sd is None else sample_sd
    return x0, curve_var, (rep_sd / b) ** 2 / m


def inverse_predict(curve: Curve, mean_cq: float, m: int, *,
                    sample_sd: float | None = None) -> tuple[float, float, float]:
    """(log10 copies, low, high) for a sample read `m` times with mean Cq `mean_cq`: the classical
    calibration interval x0 +- t * s/|b| * sqrt(1/m + 1/n + (y0 - ybar)^2 / (b^2 Sxx)).

    `sample_sd` (cycles), when given, replaces s in the 1/m term only: the sample's own replicate
    scatter, which at low copy numbers is wider than the curve's (Poisson)."""
    x0, curve_var, sample_var = _parts(curve, mean_cq, m, sample_sd)
    half = t975(curve.n - 2) * math.sqrt(curve_var + sample_var)
    return x0, x0 - half, x0 + half


# --- The quantification strategy protocol ---

class QuantStrategy(Protocol):
    name: str

    def next_layout(self, answer: Condition, samples: tuple[str, ...],
                    history: list[PlateRecord]) -> Layout | None: ...

    def report(self, answer: Condition, samples: tuple[str, ...],
               history: list[PlateRecord]) -> dict: ...


@dataclass
class _Readings:
    """What the plates said, grouped: standards by copies, samples by (name, dilution); every
    entry a list of (cq, melt) of the wells that were dispensed (faulted wells left out)."""
    standards: dict[float, list[tuple[float, str]]]
    ntc: list[tuple[float, str]]
    samples: dict[tuple[str, float], list[tuple[float, str]]]


def _readings(history: list[PlateRecord]) -> _Readings:
    out = _Readings({}, [], {})
    for record in history:
        faulted = {f.well for f in record.faults}
        for well, r in record.layout.wells.items():
            if well in faulted:
                continue
            m = record.measurements[well]
            reading = (m.cq, m.melt)
            if r.sample is not None:
                out.samples.setdefault((r.sample, float(r.dilution)), []).append(reading)
            elif r.template_copies > 0:
                out.standards.setdefault(float(r.template_copies), []).append(reading)
            else:
                out.ntc.append(reading)
    return out


def _usable(reading: tuple[float, str]) -> bool:
    cq, melt = reading
    return melt == "clean" and cq is not None and cq < CYCLES


def _lit(reading: tuple[float, str]) -> bool:
    return reading[1] != "none"


def _well(condition: Condition, *, copies: float = 0.0, sample: str | None = None,
          dilution: float = 1.0) -> Recipe:
    pair, ta, mg, primer_nM = condition
    extra = {"sample": sample, "dilution": dilution} if sample is not None else {}
    return Recipe(annealing_temp_c=ta, mg_mM=mg, primer_pair=pair, primer_nM=primer_nM,
                  template_copies=copies, cycles=CYCLES, **extra)


def _layout(groups: list[list[Recipe]]) -> Layout:
    """Each group's wells side by side, inner wells first."""
    recipes = [r for group in groups for r in group]
    if len(recipes) > len(WELL_ORDER):
        raise ValueError(f"{len(recipes)} wells do not fit one plate")
    return Layout(dict(zip(WELL_ORDER, recipes)))


def _per_ul_shift(dilution: float) -> float:
    """log10 of the factor from copies per well to copies per uL of the sample as it came."""
    return math.log10(dilution / SAMPLE_UL)


@dataclass(frozen=True)
class Estimate:
    """One sample's value in log10 copies per uL of the sample, with its two error parts
    (variances in log10 units): the shared standard curve's, and the sample's own replicates'."""
    log10: float
    curve_var: float
    sample_var: float
    t: float
    mean_cq: float
    per_well: float           # copies per well, at the dilution read

    @property
    def half(self) -> float:
        return self.t * math.sqrt(self.curve_var + self.sample_var)

    @property
    def low(self) -> float:
        return self.log10 - self.half

    @property
    def high(self) -> float:
        return self.log10 + self.half

    def entry(self) -> dict:
        return {"copies_per_ul": 10.0 ** self.log10, "low": 10.0 ** self.low,
                "high": 10.0 ** self.high}


def combine(a: Estimate, b: Estimate) -> Estimate:
    """Two dilutions of one sample read on one curve: weighted by their own replicate errors; the
    curve's error is shared, so it is not averaged away (the larger of the two is kept); and if
    the two disagree by more than their replicates explain, the disagreement itself is the error."""
    wa, wb = 1.0 / a.sample_var, 1.0 / b.sample_var
    x = (wa * a.log10 + wb * b.log10) / (wa + wb)
    sample_var = max(1.0 / (wa + wb), ((a.log10 - b.log10) / 2.0) ** 2)
    return Estimate(x, max(a.curve_var, b.curve_var), sample_var, max(a.t, b.t), a.mean_cq,
                    a.per_well)


class TextbookQuant:
    """Standards in triplicate beside every sample undiluted in triplicate, one plate."""
    name = "textbook"
    dilutions: tuple[float, ...] = (1.0,)

    def __init__(self, seed: int = 0):
        self.seed = seed   # nothing here is random; kept for a uniform constructor

    # -- the plate --

    def next_layout(self, answer: Condition, samples: tuple[str, ...],
                    history: list[PlateRecord]) -> Layout | None:
        if history:
            return None
        groups = [[_well(answer, copies=c)] * REPLICATES for c in STANDARDS]
        groups.append([_well(answer)] * NTC_WELLS)
        for dilution in self.dilutions:
            for s in samples:
                groups.append([_well(answer, sample=s, dilution=dilution)] * REPLICATES)
        return _layout(groups)

    # -- the reading --

    def curve(self, readings: _Readings) -> Curve | None:
        points = [(math.log10(copies), cq) for copies, reads in readings.standards.items()
                  for cq, melt in reads if _usable((cq, melt))]
        try:
            curve = fit_curve(points)
        except ValueError:
            return None
        return curve if curve.slope < 0 else None

    @staticmethod
    def lod_copies_per_well(readings: _Readings) -> float | None:
        """The lowest standard whose every replicate amplified with a clean melt."""
        full = [c for c, reads in readings.standards.items() if reads and all(map(_usable, reads))]
        return min(full) if full else None

    @staticmethod
    def estimate(curve: Curve, reads: list[tuple[float, str]], dilution: float) -> Estimate:
        """The calibration estimate, with the replicate error the larger of what the replicates
        show and what a well holding this many copies must show: the curve's read error plus
        Poisson sampling of the molecules (sd of log10 N is 1 / (ln 10 sqrt N))."""
        cqs = [cq for cq, _ in reads]
        y0 = mean(cqs)
        x0 = (y0 - curve.intercept) / curve.slope
        per_well = 10.0 ** x0
        poisson_cq = abs(curve.slope) / (math.log(10.0) * math.sqrt(max(per_well, 1.0)))
        model_sd = math.sqrt(curve.sd ** 2 + poisson_cq ** 2)
        rep_sd = max(model_sd, stdev(cqs)) if len(cqs) > 1 else model_sd
        x0, curve_var, sample_var = _parts(curve, y0, len(cqs), rep_sd)
        return Estimate(x0 + _per_ul_shift(dilution), curve_var, sample_var, t975(curve.n - 2),
                        y0, per_well)

    @staticmethod
    def below(reads: list[tuple[float, str]], dilution: float = 1.0) -> dict:
        """Nothing lit: under the Poisson limit. Some lit: under ~10 copies per well."""
        per_well = LOQ_COPIES_PER_WELL if any(map(_lit, reads)) else LOD_COPIES_PER_WELL
        return {"below": per_well * dilution / SAMPLE_UL}

    @staticmethod
    def under_loq(est: Estimate, dilution: float = 1.0) -> dict:
        """Read in every replicate but under the lowest standard: too few molecules to count
        (Poisson), so say "below" the range's upper end, never under the limit itself."""
        return {"below": max(10.0 ** est.high, LOQ_COPIES_PER_WELL * dilution / SAMPLE_UL)}

    @staticmethod
    def full(reads: list[tuple[float, str]]) -> bool:
        return bool(reads) and all(map(_usable, reads))

    def sample_entry(self, curve: Curve, readings: _Readings, name: str) -> tuple[dict, str]:
        reads = readings.samples.get((name, 1.0), [])
        if self.full(reads):
            est = self.estimate(curve, reads, 1.0)
            if est.per_well < LOQ_COPIES_PER_WELL:
                return self.under_loq(est), (f"{name}: mean Cq {est.mean_cq:.2f}, about "
                                             f"{est.per_well:.1f} copies per well: under the "
                                             f"lowest standard, reported as below")
            return est.entry(), f"{name}: mean Cq {est.mean_cq:.2f} undiluted"
        entry = self.below(reads)
        return entry, f"{name}: {sum(map(_lit, reads))} of {len(reads)} replicates lit"

    def report(self, answer: Condition, samples: tuple[str, ...],
               history: list[PlateRecord]) -> dict:
        readings = _readings(history)
        curve = self.curve(readings)
        if curve is None:
            return {"samples": {s: {"below": NO_CURVE_BELOW} for s in samples},
                    "standard_curve": {"slope": THEORETICAL_SLOPE, "efficiency_percent": 100.0,
                                       "lod_copies_per_well": None},
                    "rationale": f"{self.name}: no usable standard curve (fewer than "
                                 f"{MIN_CURVE_POINTS} clean standards); nothing can be quantified"}
        entries, notes = {}, []
        for s in samples:
            entry, note = self.sample_entry(curve, readings, s)
            entries[s] = entry
            notes.append(note)
        lit_ntc = sum(map(_lit, readings.ntc))
        why = (f"{self.name}: standard curve on {curve.n} clean standard wells, slope "
               f"{curve.slope:.3f}, efficiency {100 * curve.efficiency:.1f} %, residual sd "
               f"{curve.sd:.2f} cycles; {lit_ntc} of {len(readings.ntc)} no-template controls lit; "
               f"95 % calibration intervals with Poisson-aware replicate error; "
               + "; ".join(notes))
        return {"samples": entries,
                "standard_curve": {"slope": curve.slope,
                                   "efficiency_percent": 100.0 * curve.efficiency,
                                   "lod_copies_per_well": self.lod_copies_per_well(readings)},
                "rationale": why}


class CarefulQuant(TextbookQuant):
    """The textbook plate plus every sample at 1:10: a tenfold step that moves Cq by less than
    |slope| - 1 cycles marks an inhibitor, and then the diluted reading is the one reported. The
    check needs the 1:10 to be countable (at least the lowest standard per well); a sample too
    weak for that is read undiluted, as the textbook does."""
    name = "careful"
    dilutions = (1.0, CAREFUL_DILUTION)

    def sample_entry(self, curve: Curve, readings: _Readings, name: str) -> tuple[dict, str]:
        neat = readings.samples.get((name, 1.0), [])
        diluted = readings.samples.get((name, CAREFUL_DILUTION), [])
        a = self.estimate(curve, neat, 1.0) if self.full(neat) else None
        b = self.estimate(curve, diluted, CAREFUL_DILUTION) if self.full(diluted) else None
        if b is not None and b.per_well < LOQ_COPIES_PER_WELL:
            b = None                    # too few molecules at 1:10 to compare or to count
        if a is not None and b is not None:
            step = b.mean_cq - a.mean_cq
            if step < abs(curve.slope) - INHIBITION_MARGIN_CQ:
                return b.entry(), (f"{name}: 1:10 moved Cq by only {step:.2f} cycles (expected "
                                   f"{abs(curve.slope):.2f}): inhibited, reported from 1:10")
            return combine(a, b).entry(), (f"{name}: 1:1 and 1:10 agree (step {step:.2f} "
                                           f"cycles), combined")
        if b is not None:
            return b.entry(), f"{name}: undiluted not usable, 1:10 read: reported from 1:10"
        if a is not None:
            if a.per_well < LOQ_COPIES_PER_WELL:
                return self.under_loq(a), (f"{name}: about {a.per_well:.1f} copies per well "
                                           f"undiluted: under the lowest standard, below")
            return a.entry(), f"{name}: undiluted only (1:10 under the lowest standard)"
        return self.below(neat), f"{name}: {sum(map(_lit, neat))} of {len(neat)} undiluted lit"
