"""The textbook protocol: what a bench scientist does with two new primer pairs and three plates.

The only strategy with PCR knowledge written in, following docs/OVERVIEW.md's four steps:

0. Declare the pass criteria before any data (`criteria`).
1. Predict Tm from the primer sequences with its own primer3 call, in the plan's standard buffer
   (50 mM monovalent, 0.2 mM dNTPs, 1.5 mM Mg2+, 250 nM primer). Plate 1: a gradient of eight
   annealing temperatures centred on that Tm (2 degC apart), crossed with four Mg2+ levels at
   250 nM primer, for both pairs, plus a no-template-control column per pair at the highest Mg2+
   (more Mg2+ steadies primer-primer duplexes, so a control that is dark there is dark below it).
2. Plate 2: a factorial around the best passing condition for the leading pair: eight
   temperatures 1 degC apart, three Mg2+ levels, three primer amounts, each primer amount with
   its own control column. If that pair's controls lit up anywhere on plate 1, the primer amounts
   go down (50, 100, 250 nM), the textbook fix for primer dimers; otherwise 100, 250, 500 nM.
3. Plate 3: the top three candidates in triplicate, each beside three no-template controls at
   exactly its condition, in inner wells (edge wells evaporate).
4. Answer the confirmed candidate that meets the criteria declared before plate 1.

"Best" is the scientist's rule: the lowest Cq, and among conditions within 0.25 cycles of it the
warmest annealing temperature (the most specific), then the least primer, then the least Mg2+.
"""
from __future__ import annotations

import primer3

from src.lab.primers import PRIMER_PAIRS
from src.lab.recipe import MG_RANGE, PRIMER_PAIR_NAMES, ROWS, TA_RANGE, Layout
from src.strategies.base import Condition, Observed, PlateRecord, observed_conditions, recipe

# The plan's standard buffer for primer3, at textbook defaults for Mg2+ and primer.
MV_MM = 50.0
DNTP_MM = 0.2
DEFAULT_MG_MM = 1.5
DEFAULT_PRIMER_NM = 250.0

PLATE1_OFFSETS_C = (-7.0, -5.0, -3.0, -1.0, 1.0, 3.0, 5.0, 7.0)
PLATE1_MG_MM = (1.0, 1.5, 2.0, 3.0)
PLATE2_OFFSETS_C = (-4.0, -3.0, -2.0, -1.0, 0.0, 1.0, 2.0, 3.0)
PLATE2_MG_STEP_MM = 0.25
PLATE2_PRIMERS_NM = (100.0, 250.0, 500.0)
PLATE2_PRIMERS_DIMER_NM = (50.0, 100.0, 250.0)
CANDIDATES = 3
REPLICATES = 3
PLATE3_ROWS = "BCD"             # inner rows and columns: no edge evaporation
PLATE3_FIRST_COLUMN = 2
TIE_CQ = 0.25

CRITERIA = (
    "A condition passes if every template well (100 copies) shows a single clean melt peak and "
    "every no-template control at that condition shows no amplification within 40 cycles. Among "
    "passing conditions the one with the lowest mean Cq wins; conditions within 0.25 cycles of it "
    "count as equal, and of those the warmest annealing temperature wins, then the least primer, "
    "then the least Mg2+. The answer is taken from the triplicate confirmation on plate 3."
)


def predicted_tm(pair: str, mg_mM: float = DEFAULT_MG_MM,
                 primer_nM: float = DEFAULT_PRIMER_NM) -> float:
    """The cooler primer's Tm from primer3's nearest-neighbour model, deg C."""
    p = PRIMER_PAIRS[pair]
    buffer = dict(mv_conc=MV_MM, dv_conc=mg_mM, dntp_conc=DNTP_MM, dna_conc=primer_nM)
    return min(primer3.calc_tm(p.forward, **buffer), primer3.calc_tm(p.reverse, **buffer))


def _clamp(x: float, lo_hi: tuple[float, float]) -> float:
    return min(max(x, lo_hi[0]), lo_hi[1])


def _half_degree(x: float) -> float:
    return round(x * 2.0) / 2.0


def _default_condition() -> Condition:
    """Where a textbook starts when nothing has worked: the first pair at its predicted Tm."""
    pair = PRIMER_PAIR_NAMES[0]
    return (pair, _clamp(_half_degree(predicted_tm(pair)), TA_RANGE), DEFAULT_MG_MM,
            DEFAULT_PRIMER_NM)


def ranked(scored: list[tuple[Condition, float]]) -> list[Condition]:
    """Best first by the scientist's rule: repeatedly take, of the conditions within TIE_CQ of
    the lowest Cq left, the warmest (then least primer, then least Mg2+)."""
    left = sorted(scored, key=lambda cs: cs[1])
    out = []
    while left:
        floor = left[0][1]
        near = [cs for cs in left if cs[1] <= floor + TIE_CQ]
        pick = max(near, key=lambda cs: (cs[0][1], -cs[0][3], -cs[0][2]))
        out.append(pick[0])
        left.remove(pick)
    return out


def _covering_controls(history: list[PlateRecord]) -> dict[tuple[str, float, float], list]:
    """No-template controls of every plate given, by (pair, Ta, primer): [(Mg, melt), ...]."""
    out: dict[tuple[str, float, float], list] = {}
    for record in history:
        faulted = {f.well for f in record.faults}
        for well, r in record.layout.wells.items():
            if r.template_copies == 0 and well not in faulted:
                out.setdefault((r.primer_pair, r.annealing_temp_c, r.primer_nM), []).append(
                    (r.mg_mM, record.measurements[well].melt))
    return out


def _screen(history: list[PlateRecord]) -> tuple[list[tuple[Condition, float]],
                                                 list[tuple[Condition, float]]]:
    """Every condition run so far judged by the criteria, with the controls at the same pair, Ta
    and primer and at least as much Mg2+ standing in for the exact one (plates 1-2 run one
    control column per Mg2+ series). Returns (passing, clean-but-unproven), each as
    (condition, mean Cq)."""
    controls = _covering_controls(history)
    passing, clean = [], []
    for cond, obs in observed_conditions(history).items():
        if not obs.clean:
            continue
        pair, ta, mg, primer_nM = cond
        cover = [melt for c_mg, melt in controls.get((pair, ta, primer_nM), []) if c_mg >= mg]
        (passing if cover and all(m == "none" for m in cover) else clean).append(
            (cond, obs.mean_cq))
    return passing, clean


class TextbookProtocol:
    name = "textbook"

    def __init__(self, seed: int):
        self.seed = seed   # nothing here is random; kept for a uniform constructor

    def criteria(self) -> str:
        return CRITERIA

    def next_layout(self, history: list[PlateRecord]) -> Layout | None:
        if len(history) == 0:
            return self._plate1()
        if len(history) == 1:
            return self._plate2(history)
        if len(history) == 2:
            return self._plate3(history)
        return None

    def _plate1(self) -> Layout:
        centre = sum(predicted_tm(p) for p in PRIMER_PAIR_NAMES) / len(PRIMER_PAIR_NAMES)
        wells = {}
        col = 1
        for pair in PRIMER_PAIR_NAMES:
            for i, row in enumerate(ROWS):
                ta = _clamp(_half_degree(centre + PLATE1_OFFSETS_C[i]), TA_RANGE)
                for j, mg in enumerate(PLATE1_MG_MM):
                    wells[f"{row}{col + j}"] = recipe((pair, ta, mg, DEFAULT_PRIMER_NM),
                                                      template=True)
                wells[f"{row}{col + len(PLATE1_MG_MM)}"] = recipe(
                    (pair, ta, max(PLATE1_MG_MM), DEFAULT_PRIMER_NM), template=False)
            col += len(PLATE1_MG_MM) + 1
        return Layout(wells)

    def _plate2(self, history: list[PlateRecord]) -> Layout:
        passing, clean = _screen(history)
        best = ranked(passing or clean)
        pair, ta, mg, _ = best[0] if best else _default_condition()
        lit = any(melt != "none" for (p, _, _), ctrls in _covering_controls(history).items()
                  if p == pair for _, melt in ctrls)
        primers = PLATE2_PRIMERS_DIMER_NM if lit else PLATE2_PRIMERS_NM
        mgs = [round(_clamp(mg + k * PLATE2_MG_STEP_MM, MG_RANGE), 2) for k in (-1, 0, 1)]
        wells = {}
        for i, row in enumerate(ROWS):
            t = _clamp(ta + PLATE2_OFFSETS_C[i], TA_RANGE)
            col = 1
            for primer_nM in primers:
                for m in mgs:
                    wells[f"{row}{col}"] = recipe((pair, t, m, primer_nM), template=True)
                    col += 1
            for primer_nM in primers:
                wells[f"{row}{col}"] = recipe((pair, t, max(mgs), primer_nM), template=False)
                col += 1
        return Layout(wells)

    def _candidates(self, history: list[PlateRecord]) -> list[Condition]:
        passing, clean = _screen(history)
        return ranked(passing)[:CANDIDATES] or ranked(clean)[:CANDIDATES]

    def _last_resort(self, history: list[PlateRecord],
                     confirmed: dict[Condition, Observed]) -> list[Condition]:
        passing, clean = _screen(history)
        if passing:
            return ranked(passing)
        disproved = {c for c, o in confirmed.items() if not o.passes}
        order = ranked(clean)
        return [c for c in order if c not in disproved] + [c for c in order if c in disproved]

    def _plate3(self, history: list[PlateRecord]) -> Layout:
        candidates = self._candidates(history) or [_default_condition()]
        wells = {}
        for row, cond in zip(PLATE3_ROWS, candidates):
            for k in range(REPLICATES):
                wells[f"{row}{PLATE3_FIRST_COLUMN + k}"] = recipe(cond, template=True)
                wells[f"{row}{PLATE3_FIRST_COLUMN + REPLICATES + k}"] = recipe(cond,
                                                                               template=False)
        return Layout(wells)

    def answer(self, history: list[PlateRecord]) -> tuple[str, float, float, float, str]:
        confirmed = observed_conditions(history[2:3]) if len(history) >= 3 else {}
        passing = [(c, o.mean_cq) for c, o in confirmed.items() if o.passes]
        if passing:
            cond = ranked(passing)[0]
            obs = confirmed[cond]
            why = (f"passed the declared criteria in triplicate on plate 3 (mean Cq "
                   f"{obs.mean_cq:.2f}, clean melt, dark controls), the best of "
                   f"{len(passing)} confirmed of {len(confirmed)} candidates")
        else:
            # Judged with every plate's controls. Last resort, when nothing passes anywhere: the
            # best clean condition, with those plate 3 just disproved placed after the others.
            screened = self._last_resort(history, confirmed)
            if screened:
                cond = screened[0]
                why = ("no candidate passed confirmation on plate 3; the best condition left "
                       "standing after all three plates")
            else:
                cond = _default_condition()
                why = "nothing amplified cleanly; the textbook default at the predicted Tm"
        pair, ta, mg, primer_nM = cond
        return pair, ta, mg, primer_nM, why
