import pytest
from src.lab.truth import true_optimum
from src.scoring.score import (regret, regret_of, is_success, ta_margin_of, score,
                               comparison_table, CYCLER_TA_TOLERANCE_C)

def test_the_true_optimum_has_zero_regret_and_succeeds(clean_result_at_optimum):
    assert regret(clean_result_at_optimum) == pytest.approx(0.0, abs=1e-6)
    assert is_success(*clean_result_at_optimum.answer)

def test_regret_is_never_negative(any_result):
    assert regret(any_result) >= 0.0

def test_a_specificity_failure_is_undetermined_and_has_no_margin():
    # the dimer-prone pair at 48 C, 250 nM: its no-template control lights up
    answer = ("bla-1778", 48.0, 1.5, 250.0)
    assert regret_of(*answer) == pytest.approx(40.0 - true_optimum("bla-1673").cq)
    assert not is_success(*answer)
    assert ta_margin_of(*answer) == 0.0

def test_the_clean_optimum_survives_the_cyclers_drift():
    o = true_optimum("bla-1673")
    assert 1.5 <= ta_margin_of("bla-1673", o.annealing_temp_c, o.mg_mM, o.primer_nM) < 2.0

def test_the_dimer_optimum_is_fragile():
    o = true_optimum("bla-1778")
    assert ta_margin_of("bla-1778", o.annealing_temp_c, o.mg_mM, o.primer_nM) < CYCLER_TA_TOLERANCE_C

def test_an_all_ntc_experiment_scores_without_dividing_by_zero(all_ntc_result):
    rows = score([all_ntc_result])
    assert rows[0].regret >= 0.0

def test_the_table_has_one_row_per_strategy_and_reports_success_and_fragility(some_results):
    rows = score(some_results)
    table = comparison_table(rows)
    assert table.count("\n") == len({r.strategy for r in rows}) + 2
    assert "success" in table.lower() and "fragile" in table.lower()


def test_the_margin_is_capped_and_a_row_with_no_successes_reads_zero():
    from src.scoring.score import TA_MARGIN_CAP_C
    o = true_optimum("bla-1673")
    assert ta_margin_of("bla-1673", o.annealing_temp_c, o.mg_mM, o.primer_nM) <= TA_MARGIN_CAP_C
    rows = score([])
    assert rows == []


def test_fragile_means_success_with_a_small_margin(some_results):
    rows = score(some_results)
    gp = next(r for r in rows if r.strategy == "gp")
    assert gp.success and gp.fragile and gp.ta_margin_c < CYCLER_TA_TOLERANCE_C
    failed = next(r for r in rows if r.regret > 0.25 and not r.success)
    assert not failed.fragile


def test_the_plots_write_five_pngs(some_results, tmp_path):
    from src.scoring.plots import regret_vs_cost
    paths = regret_vs_cost(score(some_results), tmp_path)
    assert len(paths) == 5 and all(p.exists() and p.suffix == ".png" for p in paths)
