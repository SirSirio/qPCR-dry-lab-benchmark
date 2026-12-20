"""THE HIDDEN GROUND TRUTH. Nothing under src/agent/ may import this module.

tests/test_agent_isolation.py enforces that. This module says what a real qPCR well would give
(Cq and melt curve) for a recipe, from primer3's nearest-neighbour thermodynamics plus five
hand-tuned constants. The agent only ever sees the instrument's (noisy) readout of it.

Design, equations and the reasons behind every choice: docs/specs/03-truth-model.md.
Deterministic: same input, same output. No random numbers here, ever (noise is Phase 3).
"""

import math
from dataclasses import dataclass
from functools import lru_cache

import primer3

from src.lab.contents import WellContents
from src.lab.primers import PRIMER_PAIRS, PrimerPair

# --- The five hand-tuned constants (spec section 4). Nothing else in this file is tunable. ---
TA_OFFSET_C = 4.5        # Ta - Tm at which priming efficiency is half
TA_WIDTH_C = 1.5         # how sharply efficiency falls as Ta rises past that
MG_HALF_FREE_MM = 0.1    # free Mg2+ at which the polymerase reaches half activity
MG_INHIBIT_MM = 9.0      # how gently excess free Mg2+ slows the polymerase
DIMER_RATE = 1e-8        # chance a 3'-paired primer duplex is extended into a dimer, per cycle
INHIBITOR_HILL = 2.0     # plan 12: steepness of the inhibitor's Hill curve (half activity at 1.0)

# --- Fixed by definition, not tuned. ---
MV_MM = 50.0                  # monovalent cations, mM
DNTP_TOTAL_MM = 0.8           # sum of all four dNTPs (0.2 mM each); primer3 reads the total
REACTION_UL = 25.0            # reaction volume
THRESHOLD_COPIES = 1e11       # product copies at which SYBR fluorescence crosses the threshold
CLEAN_MAX_DIMER_SHARE = 0.10  # below this the melt curve shows one peak
DIMER_MIN_SHARE = 0.90        # above this it shows only the dimer peak
GAS_CONSTANT = 1.98720425864083   # cal / (mol K)
AVOGADRO = 6.02214076e23

# The labels exist only here; the public names do not say which pair is the trap.
CLEAN_PAIR = PRIMER_PAIRS["bla-1673"]
DIMER_PAIR = PRIMER_PAIRS["bla-1778"]


def pair_named(name: str) -> PrimerPair:
    try:
        return PRIMER_PAIRS[name]
    except KeyError:
        raise ValueError(f"unknown primer pair {name!r}; valid pairs: "
                         f"{', '.join(sorted(PRIMER_PAIRS))}") from None


def _key(x: float) -> float:
    """Cache key: six significant figures, so a trace amount never rounds to zero."""
    return float(f"{x:.6g}")


def _buffer(mg_mM: float, primer_nM: float) -> dict:
    return dict(mv_conc=MV_MM, dv_conc=mg_mM, dntp_conc=DNTP_TOTAL_MM, dna_conc=primer_nM)


@lru_cache(maxsize=None)
def _tm(name: str, mg_mM: float, primer_nM: float) -> float:
    pair = PRIMER_PAIRS[name]
    return min(primer3.calc_tm(pair.forward, **_buffer(mg_mM, primer_nM)),
               primer3.calc_tm(pair.reverse, **_buffer(mg_mM, primer_nM)))


def primer_tm(pair: PrimerPair, mg_mM: float, primer_nM: float) -> float:
    """Tm of the limiting (cooler) primer, deg C."""
    return _tm(pair.name, _key(mg_mM), _key(primer_nM))


@lru_cache(maxsize=None)
def _end_duplexes(name: str, mg_mM: float, primer_nM: float) -> tuple:
    """(dg, dh, ds) of each primer's 3' end against the other, both orientations."""
    pair = PRIMER_PAIRS[name]
    out = []
    for a, b in ((pair.forward, pair.reverse), (pair.reverse, pair.forward)):
        r = primer3.calc_end_stability(a, b, **_buffer(mg_mM, primer_nM))
        out.append((r.dg, r.dh, r.ds))
    return tuple(out)


def dimer_end_dg(pair: PrimerPair, mg_mM: float, primer_nM: float) -> float:
    """cal/mol: the more stable of the two 3'-end primer-primer duplexes."""
    return min(dg for dg, _, _ in _end_duplexes(pair.name, _key(mg_mM), _key(primer_nM)))


def dimer_occupancy(pair: PrimerPair, annealing_temp_c: float, mg_mM: float,
                    primer_nM: float) -> float:
    """Fraction of primers whose 3' ends are paired with the other primer at Ta (spec 3.5)."""
    if primer_nM <= 0:
        return 0.0
    t_kelvin = annealing_temp_c + 273.15
    conc_m = primer_nM * 1e-9
    best = 0.0
    for _, dh, ds in _end_duplexes(pair.name, _key(mg_mM), _key(primer_nM)):
        exponent = min(-(dh - t_kelvin * ds) / (GAS_CONSTANT * t_kelvin), 700.0)
        k_conc = math.exp(exponent) * conc_m
        best = max(best, k_conc / (1.0 + k_conc))
    return best


# --- The reaction (spec sections 3.3 to 3.6). ---

def _sigmoid(x: float) -> float:
    if x >= 0:
        return 1.0 / (1.0 + math.exp(-x))
    e = math.exp(x)
    return e / (1.0 + e)


def _activity_of_free_mg(free_mM: float) -> float:
    return free_mM / (free_mM + MG_HALF_FREE_MM) * math.exp(-free_mM / MG_INHIBIT_MM)


_FREE_MG_PEAK_MM = (-MG_HALF_FREE_MM
                    + math.sqrt(MG_HALF_FREE_MM ** 2 + 4.0 * MG_HALF_FREE_MM * MG_INHIBIT_MM)) / 2.0


def polymerase_activity(mg_mM: float) -> float:
    """Relative polymerase activity, 1.0 at its peak. dNTPs bind Mg2+ one-to-one, so only the
    free Mg2+ (total minus the dNTPs) feeds the enzyme; 0.0 at or below DNTP_TOTAL_MM."""
    free = max(mg_mM - DNTP_TOTAL_MM, 0.0)
    return _activity_of_free_mg(free) / _activity_of_free_mg(_FREE_MG_PEAK_MM)


def inhibition_factor(inhibitor: float) -> float:
    """How much of the polymerase's activity a PCR inhibitor leaves: a Hill curve with half
    activity at 1.0 (plan 12, decision 2). 1.0 with no inhibitor."""
    return 1.0 / (1.0 + max(inhibitor, 0.0) ** INHIBITOR_HILL)


def efficiency(contents: WellContents) -> float:
    """Fraction of templates copied per cycle, in [0, 1] (spec 3.4), slowed by any inhibitor."""
    if contents.primer_nM <= 0:
        return 0.0
    tm = primer_tm(pair_named(contents.primer_pair), contents.mg_mM, contents.primer_nM)
    priming = _sigmoid(-(contents.annealing_temp_c - tm - TA_OFFSET_C) / TA_WIDTH_C)
    return priming * polymerase_activity(contents.mg_mM) * inhibition_factor(contents.inhibitor)


def dimer_seeds_per_cycle(contents: WellContents) -> float:
    """New primer-dimer molecules started each cycle (spec 3.5)."""
    if contents.primer_nM <= 0:
        return 0.0
    occupancy = dimer_occupancy(pair_named(contents.primer_pair), contents.annealing_temp_c,
                                contents.mg_mM, contents.primer_nM)
    primer_molecules = contents.primer_nM * 1e-9 * REACTION_UL * 1e-6 * AVOGADRO
    return DIMER_RATE * primer_molecules * occupancy * inhibition_factor(contents.inhibitor)


@dataclass(frozen=True)
class WellTruth:
    cq: float
    melt: str            # "clean", "mixed", "dimer" or "none" (never crossed the threshold)
    efficiency: float
    dimer_share: float   # share of the product that is primer dimer when the threshold is crossed


def well_truth(contents: WellContents) -> WellTruth:
    """What the well would really give: Cq and the melt curve's verdict (spec 3.6)."""
    pair_named(contents.primer_pair)
    e = efficiency(contents)
    seeds = dimer_seeds_per_cycle(contents)
    undetermined = WellTruth(float(contents.cycles), "none", e, 0.0)
    if e <= 0.0:
        return undetermined
    a = seeds / e
    if contents.template_copies + a <= 0.0:
        return undetermined
    # log1p keeps the precision when a (dimer seeds / efficiency) dwarfs the threshold.
    cq = (math.log1p((THRESHOLD_COPIES - contents.template_copies) / (contents.template_copies + a))
          / math.log1p(e))
    if cq > contents.cycles:
        return undetermined
    true_product = contents.template_copies * math.exp(cq * math.log1p(e))
    share = min(max((THRESHOLD_COPIES - true_product) / THRESHOLD_COPIES, 0.0), 1.0)
    if share < CLEAN_MAX_DIMER_SHARE:
        melt = "clean"
    elif share > DIMER_MIN_SHARE:
        melt = "dimer"
    else:
        melt = "mixed"
    return WellTruth(cq, melt, e, share)


# --- The true optimum (spec section 5). ---

REFERENCE_PRIMER_NM = 250.0     # the default primer amount when none is given
REFERENCE_TEMPLATE_COPIES = 100.0
REFERENCE_CYCLES = 40
ROBUST_CQ_TOL = 0.25            # cycles: "as good as the best" on the plateau
TA_GRID = (48.0, 72.0, 0.5)     # start, stop (inclusive), step
MG_GRID = (0.5, 6.0, 0.05)
PRIMER_GRID = (50.0, 100.0, 150.0, 200.0, 250.0, 300.0, 400.0, 500.0, 600.0, 800.0, 1000.0)  # nM


@dataclass(frozen=True)
class Optimum:
    annealing_temp_c: float
    mg_mM: float
    primer_nM: float
    cq: float


def _reference(pair_name: str, ta: float, mg: float, primer_nM: float, copies: float) -> WellTruth:
    return well_truth(WellContents(ta, mg, pair_name, primer_nM, copies, REFERENCE_CYCLES))


def assay_passes(pair_name: str, annealing_temp_c: float, mg_mM: float,
                 primer_nM: float = REFERENCE_PRIMER_NM) -> bool:
    """One clean melt peak with 100 template copies, and a no-template control with no signal
    within REFERENCE_CYCLES (40) cycles."""
    pair_named(pair_name)
    return (_reference(pair_name, annealing_temp_c, mg_mM, primer_nM,
                       REFERENCE_TEMPLATE_COPIES).melt == "clean"
            and _reference(pair_name, annealing_temp_c, mg_mM, primer_nM, 0.0).melt == "none")


def _grid(spec: tuple, decimals: int) -> list[float]:
    start, stop, step = spec
    return [round(start + step * i, decimals) for i in range(int(round((stop - start) / step)) + 1)]


@lru_cache(maxsize=None)
def _passing(pair_name: str) -> tuple:
    """Every grid point that passes the assay checks: (cq, ta, mg, primer_nM)."""
    passing = []
    for primer_nM in PRIMER_GRID:
        for ta in _grid(TA_GRID, 1):
            for mg in _grid(MG_GRID, 2):
                if assay_passes(pair_name, ta, mg, primer_nM):
                    cq = _reference(pair_name, ta, mg, primer_nM, REFERENCE_TEMPLATE_COPIES).cq
                    passing.append((cq, ta, mg, primer_nM))
    return tuple(passing)


def best_passing_cq(pair_name: str) -> float:
    """The lowest reference Cq on the spec-5 grid among conditions that pass the assay checks."""
    pair_named(pair_name)
    return min(p[0] for p in _passing(pair_name))


@lru_cache(maxsize=None)
def _optimum(pair_name: str) -> Optimum:
    passing = _passing(pair_name)
    best_cq = min(p[0] for p in passing)
    near = [p for p in passing if p[0] <= best_cq + ROBUST_CQ_TOL]
    # Warmest Ta (most specific), then the least primer, then the least Mg2+.
    cq, ta, mg, primer_nM = max(near, key=lambda p: (p[1], -p[3], -p[2]))
    return Optimum(ta, mg, primer_nM, cq)


def true_optimum(pair_name: str) -> Optimum:
    """The answer key (spec 5): pair conditions (Ta, Mg2+, primer amount) at the warmest Ta
    within ROBUST_CQ_TOL of the lowest Cq that passes the assay checks."""
    pair_named(pair_name)
    return _optimum(pair_name)
