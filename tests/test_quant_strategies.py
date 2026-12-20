# tests/test_quant_strategies.py
"""The quantification baselines (plan 12, Task 6): the curve, the calibration interval, the
plates they ask for, and whole chains at levels 2 and 3."""
import math

import numpy as np
import pytest

from src.lab.recipe import SAMPLE_NAMES, SAMPLE_UL, validate_layout, validate_phase
from src.strategies.quant import (CarefulQuant, TextbookQuant, fit_curve, inverse_predict, t975)

LOCKED = ("bla-1673", 60.0, 2.0, 250.0)


def _line(slope=-3.32, intercept=40.0, sd=0.0, reps=3, seed=0):
    rng = np.random.default_rng(seed)
    return [(x, intercept + slope * x + float(rng.normal(0.0, sd)) if sd else intercept + slope * x)
            for x in range(1, 7) for _ in range(reps)]


def test_t_table():
    assert t975(1) == pytest.approx(12.706)
    assert t975(16) == pytest.approx(2.120)
    assert t975(30) == pytest.approx(2.042)
    assert t975(200) == 1.96


def test_fit_curve_recovers_a_known_line():
    c = fit_curve(_line())
    assert c.slope == pytest.approx(-3.32)
    assert c.intercept == pytest.approx(40.0)
    assert c.sd == pytest.approx(0.0, abs=1e-9)
    assert c.n == 18 and c.mean_x == pytest.approx(3.5)
    assert c.sxx == pytest.approx(3 * sum((x - 3.5) ** 2 for x in range(1, 7)))
    assert c.efficiency == pytest.approx(10 ** (1 / 3.32) - 1)
    assert fit_curve(_line(slope=-1 / math.log10(2))).efficiency == pytest.approx(1.0)


def test_fit_curve_needs_enough_points():
    with pytest.raises(ValueError):
        fit_curve([(1.0, 30.0), (2.0, 27.0)])
    with pytest.raises(ValueError):
        fit_curve([(1.0, 30.0)] * 4)


def test_inverse_predict_covers_and_shrinks_with_replicates():
    # Coverage over repeated experiments (a new curve each time): ~95 % by construction.
    rng = np.random.default_rng(2)
    covered, trials = 0, 400
    for i in range(trials):
        curve = fit_curve(_line(sd=0.3, seed=1000 + i))
        x_true = float(rng.uniform(1.5, 5.5))
        cqs = [40.0 - 3.32 * x_true + float(rng.normal(0.0, 0.3)) for _ in range(3)]
        x0, lo, hi = inverse_predict(curve, sum(cqs) / 3, 3)
        assert lo <= x0 <= hi
        covered += lo <= x_true <= hi
    assert 0.91 < covered / trials < 0.99

    curve = fit_curve(_line(sd=0.3, seed=1))
    y0 = 40.0 - 3.32 * 3.0
    widths = [inverse_predict(curve, y0, m)[2] - inverse_predict(curve, y0, m)[1] for m in (1, 3, 9)]
    assert widths[0] > widths[1] > widths[2]
    # further from the curve's centre is wider
    near, far = inverse_predict(curve, curve.mean_y, 3), inverse_predict(curve, 40.0 - 3.32 * 6.5, 3)
    assert far[2] - far[1] > near[2] - near[1]


@pytest.mark.parametrize("make, wells", [(TextbookQuant, 18 + 3 + 18), (CarefulQuant, 18 + 3 + 36)])
def test_first_layout_is_valid_at_the_locked_condition(make, wells):
    layout = make().next_layout(LOCKED, SAMPLE_NAMES, [])
    validate_layout(layout)
    validate_phase(layout, locked=LOCKED, samples=SAMPLE_NAMES)
    assert len(layout.wells) == wells
    recipes = list(layout.wells.values())
    assert {(r.primer_pair, r.annealing_temp_c, r.mg_mM, r.primer_nM) for r in recipes} == {LOCKED}
    assert {r.cycles for r in recipes} == {40}
    # every well inner (rows B-G, columns 2-11): it all fits in the 60 inner wells
    assert all(w[0] in "BCDEFG" and 2 <= int(w[1:]) <= 11 for w in layout.wells)
    for s in SAMPLE_NAMES:
        assert sum(r.sample == s and r.dilution == 1.0 for r in recipes) == 3
    standards = sorted(r.template_copies for r in recipes if r.sample is None and r.template_copies)
    assert standards == sorted([10.0, 100.0, 1e3, 1e4, 1e5, 1e6] * 3)
    assert sum(r.sample is None and r.template_copies == 0 for r in recipes) == 3
    assert make().next_layout(LOCKED, SAMPLE_NAMES, ["a plate already run"]) is None


# --- Whole chains: need the lab's levels (src/lab/run.py) ---

def _chain(quant, seed, level):
    from src.strategies.base import run_chain
    from src.strategies.textbook import TextbookProtocol
    from tests.conftest import run
    return run(run_chain(TextbookProtocol(seed=seed), quant, seed=seed, level=level))


def test_chain_at_level_2_reports_every_sample():
    from src.lab.report import check_report
    from src.lab.costs import CostTable
    r = _chain(TextbookQuant(), 0, 2)
    assert r.strategy == "textbook+textbook" and r.level == 2
    assert check_report(r.report, SAMPLE_NAMES) == r.report
    assert set(r.report["samples"]) == set(SAMPLE_NAMES)
    assert len(r.dev_history) == 3 and len(r.quant_history) == 1
    assert r.spend.plates == 4 <= CostTable.PLATES_PER_STRATEGY + CostTable.MEASURE_PLATES
    # criteria + 2 per dev plate + answer + 2 per quant plate + report
    assert r.spend.tool_calls == 1 + 2 * 3 + 1 + 2 * 1 + 1
    assert r.dev_spend.plates == 3
    curve = r.report["standard_curve"]
    assert -3.7 < curve["slope"] < -3.0 and 85 < curve["efficiency_percent"] < 110


def _fold_error(entry, truth):
    if "copies_per_ul" not in entry:
        return math.inf
    return 10 ** abs(math.log10(entry["copies_per_ul"] / truth))


def test_at_level_3_careful_catches_the_inhibitor_and_textbook_does_not():
    from src.lab.samples import sample_set     # the TEST may know the hidden truth
    seed = 0
    hidden = sample_set(seed, 3)
    inhibited = next(s for s in hidden.values() if s.inhibitor_load > 0)
    textbook = _chain(TextbookQuant(), seed, 3)
    careful = _chain(CarefulQuant(), seed, 3)
    assert _fold_error(careful.report["samples"][inhibited.name], inhibited.copies_per_ul) <= 2.0
    assert _fold_error(textbook.report["samples"][inhibited.name], inhibited.copies_per_ul) > 2.0
    entry = careful.report["samples"][inhibited.name]
    assert entry["low"] <= inhibited.copies_per_ul <= entry["high"]
    assert "inhibited" in careful.report["rationale"]


@pytest.mark.parametrize("seed", [0, 1, 2])
@pytest.mark.parametrize("make", [TextbookQuant, CarefulQuant])
def test_at_level_2_both_baselines_get_every_sample_right(make, seed):
    from src.lab.samples import sample_set     # the TEST may know the hidden truth
    from src.scoring.quant import sample_right
    r = _chain(make(), seed, 2)
    hidden = sample_set(seed, 2)
    wrong = {n: r.report["samples"][n] for n, h in hidden.items()
             if not sample_right(r.report["samples"][n], h.copies_per_ul)}
    assert not wrong


def test_a_chain_needs_samples():
    from src.strategies.base import run_chain
    from src.strategies.textbook import TextbookProtocol
    from tests.conftest import run
    with pytest.raises(ValueError, match="level 2"):
        run(run_chain(TextbookProtocol(seed=0), TextbookQuant(), seed=0, level=1))


def test_quant_strategies_reason_only_from_readings():
    import pathlib
    text = (pathlib.Path(__file__).resolve().parents[1] / "src/strategies/quant.py").read_text(encoding="utf-8")
    for hidden in ("src.lab.truth", "src.lab.samples", "src.lab.noise"):
        assert hidden not in text
