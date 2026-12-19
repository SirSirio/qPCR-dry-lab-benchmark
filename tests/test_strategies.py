# tests/test_strategies.py
import inspect

import pytest

from src.lab.costs import Spend
from src.lab.recipe import MG_RANGE, PRIMER_PAIR_NAMES, PRIMER_RANGE_NM, TA_RANGE
from src.strategies.base import StrategyResult, run_strategy
from src.strategies.gp import GaussianProcessBO
from src.strategies.random_search import RandomSearch
from src.strategies.textbook import TextbookProtocol
from tests.conftest import run

STRATEGIES = [RandomSearch, TextbookProtocol, GaussianProcessBO]


@pytest.mark.parametrize("make", STRATEGIES)
def test_every_strategy_finishes_inside_its_budget_and_answers(make):
    result = run(run_strategy(make(seed=3), seed=3))
    assert result.spend.plates <= 3
    pair, ta, mg, primer_nM = result.answer
    assert pair in PRIMER_PAIR_NAMES
    assert TA_RANGE[0] <= ta <= TA_RANGE[1] and MG_RANGE[0] <= mg <= MG_RANGE[1]
    assert PRIMER_RANGE_NM[0] <= primer_nM <= PRIMER_RANGE_NM[1]
    assert result.rationale


@pytest.mark.parametrize("make", STRATEGIES)
def test_every_strategy_is_reproducible(make):
    a = run(run_strategy(make(seed=4), seed=4))
    b = run(run_strategy(make(seed=4), seed=4))
    assert a.answer == b.answer and a.spend == b.spend


@pytest.mark.parametrize("make", STRATEGIES)
def test_every_strategy_screens_both_primer_pairs(make):
    result = run(run_strategy(make(seed=6), seed=6))
    tried = {r.primer_pair for rec in result.history for r in rec.layout.wells.values()}
    assert tried == set(PRIMER_PAIR_NAMES)


@pytest.mark.parametrize("make", STRATEGIES)
def test_every_plate_uses_the_reference_template_and_cycles(make):
    result = run(run_strategy(make(seed=7), seed=7))
    recipes = [r for rec in result.history for r in rec.layout.wells.values()]
    assert {r.template_copies for r in recipes} == {0.0, 100.0}
    assert {r.cycles for r in recipes} == {40}


def test_spend_counts_every_plate_and_every_lab_call():
    result = run(run_strategy(TextbookProtocol(seed=5), seed=5))
    plates = len(result.history)
    wells = sum(len(rec.layout.wells) for rec in result.history)
    assert result.spend.plates == plates == 3
    assert result.spend.wells == wells
    assert result.spend.eur == pytest.approx(wells * 0.40)
    # declare_criteria + (run_plate + read_plate) per plate + submit_answer
    assert result.spend.tool_calls == 1 + 2 * plates + 1


def test_the_textbook_protocol_spends_wells_on_controls_and_replicates():
    result = run(run_strategy(TextbookProtocol(seed=5), seed=5))
    first = result.history[0]
    assert any(r.template_copies == 0.0 for r in first.layout.wells.values())
    last = result.history[-1]
    recipes = [tuple(sorted(vars(r).items())) for r in last.layout.wells.values()]
    assert max(recipes.count(x) for x in set(recipes)) >= 3


def test_the_textbook_protocol_declares_its_criteria_before_plate_one():
    assert TextbookProtocol(seed=0).criteria()


@pytest.mark.slow
def test_the_gp_beats_random_search_on_average_over_ten_seeds():
    from src.scoring.score import regret

    def mean(make):
        rs = [run(run_strategy(make(seed=s), seed=s)) for s in range(10)]
        return sum(regret(r) for r in rs) / 10

    assert mean(GaussianProcessBO) < mean(RandomSearch)


def test_no_strategy_imports_the_truth_for_its_own_decisions():
    import src.strategies.gp, src.strategies.random_search, src.strategies.textbook
    for mod in (src.strategies.gp, src.strategies.random_search, src.strategies.textbook):
        assert "truth" not in inspect.getsource(mod)


# --- regret (src/scoring/score.py), spec 03 section 10 ---

def _result(pair, ta, mg, primer_nM):
    return StrategyResult(strategy="by-hand", seed=0, answer=(pair, ta, mg, primer_nM),
                          rationale="test", spend=Spend(), history=[])


def test_the_true_optimum_of_the_best_pair_has_zero_regret():
    from src.lab.truth import true_optimum
    from src.scoring.score import regret
    best = min(PRIMER_PAIR_NAMES, key=lambda p: true_optimum(p).cq)
    o = true_optimum(best)
    assert regret(_result(best, o.annealing_temp_c, o.mg_mM, o.primer_nM)) == pytest.approx(0.0)


def test_a_failing_answer_scores_as_undetermined():
    from src.lab.truth import REFERENCE_CYCLES, assay_passes, true_optimum
    from src.scoring.score import regret
    assert not assay_passes("bla-1673", 72.0, 1.75, 250.0)   # far too warm: no product
    best = min(true_optimum(p).cq for p in PRIMER_PAIR_NAMES)
    assert regret(_result("bla-1673", 72.0, 1.75, 250.0)) == pytest.approx(REFERENCE_CYCLES - best)


def test_regret_at_the_other_pairs_own_optimum_is_measured_against_the_best_pair():
    from src.lab.truth import true_optimum
    from src.scoring.score import regret, regret_of
    best = min(true_optimum(p).cq for p in PRIMER_PAIR_NAMES)
    for pair in PRIMER_PAIR_NAMES:
        o = true_optimum(pair)
        expected = max(o.cq - best, 0.0)
        assert regret_of(pair, o.annealing_temp_c, o.mg_mM, o.primer_nM) == pytest.approx(
            expected, abs=1e-6)
        assert regret(_result(pair, o.annealing_temp_c, o.mg_mM, o.primer_nM)) == pytest.approx(
            expected, abs=1e-6)
    worst = max(PRIMER_PAIR_NAMES, key=lambda p: true_optimum(p).cq)
    o = true_optimum(worst)
    assert regret_of(worst, o.annealing_temp_c, o.mg_mM, o.primer_nM) > 1.0


def test_the_referee_does_not_import_the_strategies_at_runtime():
    import src.scoring.score as score
    assert "StrategyResult" not in vars(score)


def test_paired_layout_refuses_rows_it_would_silently_drop():
    from src.strategies.base import paired_layout
    cond = (PRIMER_PAIR_NAMES[0], 55.0, 1.5, 250.0)
    with pytest.raises(ValueError, match="rows"):
        paired_layout([[cond]] * 9)
    with pytest.raises(ValueError, match="columns|conditions"):
        paired_layout([[cond] * 7])
    assert len(paired_layout([[cond] * 6] * 8).wells) == 96


def test_textbook_last_resort_puts_candidates_plate_3_disproved_last():
    from src.lab.recipe import Layout
    from src.lab.run import Measurement
    from src.strategies.base import PlateRecord, recipe
    pair = PRIMER_PAIR_NAMES[0]
    x = (pair, 60.0, 1.5, 250.0)   # lowest Cq, but its controls light up on plate 3
    y = (pair, 58.0, 1.5, 250.0)   # worse Cq, never contradicted
    p1 = Layout({"A1": recipe(x, template=True), "A2": recipe(y, template=True)})
    m1 = {"A1": Measurement(25.0, "clean"), "A2": Measurement(28.0, "clean")}
    p3 = Layout({"B2": recipe(x, template=True), "B5": recipe(x, template=False)})
    m3 = {"B2": Measurement(25.0, "clean"), "B5": Measurement(38.0, "clean")}
    history = [PlateRecord("r1", p1, m1, []), PlateRecord("r2", Layout({}), {}, []),
               PlateRecord("r3", p3, m3, [])]
    answer = TextbookProtocol(seed=0).answer(history)
    assert answer[:4] == (*y,)
