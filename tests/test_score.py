import pytest
from src.lab.truth import true_optimum
from src.scoring.score import (regret, regret_of, is_success, ta_margin_of, score,
                               comparison_table, CYCLER_TA_TOLERANCE_C, score_answer)
from src.lab.truth import assay_passes, best_passing_cq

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

def _cells(table, strategy):
    lines = [l for l in table.splitlines() if l.startswith("|")]
    head = [c.strip() for c in lines[0].strip("|").split("|")]
    row = next(l for l in lines[2:] if l.strip("| ").startswith(strategy + " "))
    return dict(zip(head, [c.strip() for c in row.strip("|").split("|")]))


def test_the_table_has_one_row_per_strategy_and_reports_success_and_fragility(some_results):
    rows = score(some_results)
    table = comparison_table(rows)
    table_lines = [l for l in table.splitlines() if l.startswith("|")]
    assert len(table_lines) == len({r.strategy for r in rows}) + 2
    assert "success" in table.lower() and "fragile" in table.lower()
    assert "lower bound" in table


def test_fail_assay_and_near_miss_are_separate_columns(some_results):
    table = comparison_table(score(some_results))
    rs = _cells(table, "random_search")
    assert rs["runs"] == "3" and rs["success rate"] == "33%"
    assert rs["fail assay"] == "1" and rs["near miss"] == "1" and rs["fragile"] == "0"
    assert "failures" not in table
    gp = _cells(table, "gp")
    assert gp["success rate"] == "100%" and gp["fragile"] == "1"
    assert gp["fail assay"] == "0" and gp["near miss"] == "0"
    assert gp["min Ta margin (C)"] == "0.2"
    assert _cells(table, "textbook")["median wells sequenced"] == "0"


def test_a_strategy_with_no_successes_shows_a_dash_for_margins(some_results):
    rows = [r for r in score(some_results) if r.seed == 1]   # the fail-assay run only
    cells = _cells(comparison_table(rows), "random_search")
    assert cells["median Ta margin (C)"] == "—" and cells["min Ta margin (C)"] == "—"


def test_success_means_on_the_plateau_not_regret_under_a_quarter():
    near = ("bla-1673", 54.0, 1.5, 100.0)
    assert assay_passes(*near) and regret_of(*near) <= 0.25   # the old rule called this a success
    assert not is_success(*near)
    assert is_success("bla-1673", 50.0, 1.5, 250.0)   # cooler than the key, still on the plateau


def test_the_plateau_is_measured_from_the_lowest_passing_cq():
    lowest = min(best_passing_cq(p) for p in ("bla-1673", "bla-1778"))
    assert lowest < true_optimum("bla-1673").cq
    assert is_success("bla-1673", 54.0, 2.0, 250.0)


def test_rows_split_failures_into_fail_assay_and_near_miss(some_results):
    rows = score(some_results)
    bad = next(r for r in rows if r.seed == 1)
    near = next(r for r in rows if r.strategy == "random_search" and r.seed == 2)
    assert not bad.passes and not bad.success
    assert near.passes and not near.success
    assert near.wells_sequenced == 0   # the fixture's made-up bill


def test_the_margin_is_capped_at_the_cap():
    from src.scoring.score import TA_MARGIN_CAP_C
    assert ta_margin_of("bla-1673", 50.0, 1.5, 250.0) == TA_MARGIN_CAP_C
    o = true_optimum("bla-1673")
    assert ta_margin_of("bla-1673", o.annealing_temp_c, o.mg_mM, o.primer_nM) <= TA_MARGIN_CAP_C


def test_scoring_nothing_gives_no_rows():
    assert score([]) == []


def test_no_answer_scores_as_a_failed_assay():
    from src.lab.costs import Spend
    row = score_answer("agent", 3, None, Spend(plates=1, wells=12, eur=4.8, minutes=100.0, tool_calls=4))
    assert not row.passes and not row.success and not row.fragile
    assert row.ta_margin_c == 0.0
    assert row.regret == pytest.approx(40.0 - min(true_optimum(p).cq for p in ("bla-1673", "bla-1778")))
    assert row.plates == 1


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
