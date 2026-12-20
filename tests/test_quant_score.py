"""The referee for measurement reports (plan 12, decision 8): src/scoring/quant.py."""
import math

import pytest

from src.lab.costs import Spend
from src.lab.samples import sample_set
from src.lab.truth import true_optimum
from src.scoring.quant import (FLOOR, INFORMATIVE_MAX, QUANT_MIN, QuantRow, interval_of,
                               interval_score, quant_table, sample_right, score_report,
                               true_efficiency)

SPEND = Spend(plates=5, wells=300, eur=120.0, minutes=500.0, tool_calls=20)


def _answer():
    o = true_optimum("bla-1673")
    return ("bla-1673", o.annealing_temp_c, o.mg_mM, o.primer_nM)


def _honest(truth, spread=1.3):
    return {"copies_per_ul": truth, "low": truth / spread, "high": truth * spread}


def _perfect_report(seed, level, efficiency_percent=None):
    """Tight honest ranges around every quantifiable sample, "below 2" for trace and blank."""
    entries = {}
    for name, s in sample_set(seed, level).items():
        entries[name] = _honest(s.copies_per_ul) if s.copies_per_ul >= QUANT_MIN else {"below": 2.0}
    if efficiency_percent is None:
        efficiency_percent = 100 * true_efficiency(_answer())
    return {"samples": entries,
            "standard_curve": {"slope": -3.33, "efficiency_percent": efficiency_percent,
                               "lod_copies_per_well": 5.0},
            "rationale": "made up"}


def _kind(seed, level, kind):
    return next(s for s in sample_set(seed, level).values() if s.kind == kind)


# --- the pieces --------------------------------------------------------------------------------

def test_interval_of_reads_both_forms():
    assert interval_of({"copies_per_ul": 100.0, "low": 50.0, "high": 200.0}) == (50.0, 200.0, 100.0)
    assert interval_of({"below": 2.5}) == (FLOOR, 2.5, None)
    assert interval_of({"below": 0.01}) == (FLOOR, FLOOR, None)   # never below the floor


def test_a_hit_costs_its_width_in_log10():
    assert interval_score(10.0, 1000.0, 100.0) == pytest.approx(2.0)


def test_a_miss_costs_forty_times_its_distance():
    # [10, 100] misses 1000 by one log10 unit: width 1 + 40 x 1
    assert interval_score(10.0, 100.0, 1000.0) == pytest.approx(41.0)
    assert interval_score(10.0, 100.0, 1.0) == pytest.approx(41.0)


def test_a_blank_truth_is_taken_at_the_floor():
    assert interval_score(FLOOR, 2.0, 0.0) == pytest.approx(math.log10(2.0 / FLOOR))


def test_a_narrow_miss_costs_more_than_a_wide_hit():
    t = 1234.0
    narrow_miss = interval_score(1.5 * t, 1.6 * t, t)
    wide_hit = interval_score(t / 10, t * 10, t)
    assert wide_hit == pytest.approx(2.0)
    assert narrow_miss > 3 * wide_hit


def test_below_on_the_blank_is_right_and_a_number_is_wrong():
    assert sample_right({"below": 2.0}, 0.0)
    assert not sample_right({"copies_per_ul": 0.5, "low": 0.11, "high": 1.0}, 0.0)


def test_below_must_say_something_on_a_trace_sample():
    assert sample_right({"below": 2.0}, 0.5)
    assert sample_right({"below": INFORMATIVE_MAX}, 0.5)
    assert not sample_right({"below": 1000.0}, 0.5)      # true, but says nothing
    assert not sample_right({"below": 0.3}, 0.5)          # misses


def test_a_quantifiable_sample_needs_a_number_within_twofold():
    assert sample_right(_honest(100.0), 100.0)
    assert not sample_right({"below": 200.0}, 100.0)                       # holds, but no number
    assert not sample_right({"copies_per_ul": 250.0, "low": 50.0, "high": 300.0}, 100.0)   # 2.5-fold
    assert not sample_right({"copies_per_ul": 150.0, "low": 120.0, "high": 200.0}, 100.0)  # misses


def test_the_unit_traps_fail():
    t = _kind(3, 2, "mid").copies_per_ul
    # copies per WELL (2 uL of sample) reported as per uL: 2x, inside 2-fold, but a tight range misses
    per_well = {"copies_per_ul": 2 * t, "low": 1.8 * t, "high": 2.2 * t}
    assert not sample_right(per_well, t)
    # forgot the 1:10 dilution: 10x low, even with a generous range
    forgot = {"copies_per_ul": t / 10, "low": t / 30, "high": t / 3}
    assert not sample_right(forgot, t)


def test_true_efficiency_at_the_clean_optimum_is_about_99_percent():
    assert true_efficiency(_answer()) == pytest.approx(0.99, abs=0.01)


# --- a whole report ----------------------------------------------------------------------------

def test_a_perfect_report_succeeds_with_a_small_score():
    row = score_report("x", 3, 2, _answer(), _perfect_report(3, 2), SPEND)
    assert isinstance(row, QuantRow)
    assert row.success and row.samples_right == row.samples == 6
    assert row.coverage == 1.0
    assert row.mean_interval_score < 1.0
    assert row.median_fold_error == pytest.approx(1.0)
    assert row.inhibited_right is None                     # level 2 has no inhibitor
    assert row.efficiency_error_pp == pytest.approx(0.0, abs=1e-9)
    assert row.assay_passes and row.pair == "bla-1673"
    assert (row.plates, row.wells, row.eur, row.tool_calls) == (5, 300, 120.0, 20)


def test_one_wrong_sample_fails_the_run():
    report = _perfect_report(3, 2)
    blank = _kind(3, 2, "blank").name
    report["samples"][blank] = {"copies_per_ul": 1.0, "low": 0.5, "high": 2.0}
    row = score_report("x", 3, 2, _answer(), report, SPEND)
    assert not row.success and row.samples_right == 5


def test_no_report_fails_with_the_worst_score():
    perfect = score_report("x", 3, 3, _answer(), _perfect_report(3, 3), SPEND)
    none = score_report("x", 3, 3, _answer(), None, SPEND)
    assert not none.success and none.samples_right == 0 and none.coverage == 0.0
    assert none.mean_interval_score == pytest.approx(math.log10(1e8 / FLOOR))
    assert none.mean_interval_score > perfect.mean_interval_score
    assert none.inhibited_right is False
    assert none.efficiency_error_pp is None and none.median_fold_error is None


def test_no_answer_does_not_pass_the_assay():
    row = score_report("x", 3, 2, None, None, Spend())
    assert not row.assay_passes and row.pair == ""


def test_level_3_scores_the_inhibited_sample():
    inhibited = next(s for s in sample_set(5, 3).values() if s.inhibitor_load > 0)
    good = score_report("x", 5, 3, _answer(), _perfect_report(5, 3), SPEND)
    assert good.inhibited_right is True and good.success
    # read undiluted, the inhibited sample comes out ~13x low with a tight range
    report = _perfect_report(5, 3)
    report["samples"][inhibited.name] = _honest(inhibited.copies_per_ul / 13)
    bad = score_report("x", 5, 3, _answer(), report, SPEND)
    assert bad.inhibited_right is False and not bad.success and bad.samples_right == 5
    assert bad.coverage == pytest.approx(5 / 6)
    # its range tops out at truth / 10: one log10 unit short, 40 points over six samples
    assert bad.mean_interval_score == pytest.approx(good.mean_interval_score + 40 / 6)


def test_the_efficiency_claim_error_is_in_percentage_points():
    claim = 100 * true_efficiency(_answer()) + 4.0
    row = score_report("x", 3, 2, _answer(), _perfect_report(3, 2, claim), SPEND)
    assert row.efficiency_error_pp == pytest.approx(4.0)


# --- the table ---------------------------------------------------------------------------------

def _cells(table, strategy):
    lines = [l for l in table.splitlines() if l.startswith("|")]
    head = [c.strip() for c in lines[0].strip("|").split("|")]
    row = next(l for l in lines[2:] if l.strip("| ").startswith(strategy + " "))
    return dict(zip(head, [c.strip() for c in row.strip("|").split("|")]))


def test_the_table_has_one_line_per_strategy_and_a_footnote():
    rows = [score_report("good", s, 3, _answer(), _perfect_report(s, 3), SPEND) for s in (1, 2)]
    rows += [score_report("silent", s, 3, _answer(), None, SPEND) for s in (1, 2)]
    rows += [score_report("level2", 1, 2, _answer(), _perfect_report(1, 2), SPEND)]
    table = quant_table(rows)
    good, silent, level2 = _cells(table, "good"), _cells(table, "silent"), _cells(table, "level2")
    assert good["runs"] == "2" and good["success rate"] == "100%"
    assert good["inhibited right"] == "2/2"
    assert silent["success rate"] == "0%" and silent["inhibited right"] == "0/2"
    assert silent["median fold error"] == "—" and silent["median efficiency error (pp)"] == "—"
    assert level2["inhibited right"] == "—"
    assert table.index("| good ") < table.index("| silent ") < table.index("| level2 ")
    assert "interval score" in table.splitlines()[-1].lower()
    assert table.endswith("\n")
