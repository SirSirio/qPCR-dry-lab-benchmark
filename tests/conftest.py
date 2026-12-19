import asyncio


def run(coro):
    """Drive a coroutine from a sync test. pytest-asyncio is deliberately not installed."""
    return asyncio.run(coro)


# --- Scoring fixtures: built from StrategyResult directly, a made-up Spend, no strategy run ------
import pytest  # noqa: E402

from src.lab.costs import Spend  # noqa: E402
from src.lab.recipe import Layout, Recipe  # noqa: E402
from src.lab.truth import true_optimum  # noqa: E402
from src.strategies.base import PlateRecord, StrategyResult  # noqa: E402

_SPEND = Spend(plates=2, wells=96, eur=38.4, minutes=250.0, tool_calls=9)


def _result(strategy, seed, answer, history=None, spend=_SPEND):
    return StrategyResult(strategy=strategy, seed=seed, answer=answer, rationale="made up",
                          spend=spend, history=history or [])


def _optimum_answer(pair):
    o = true_optimum(pair)
    return (pair, o.annealing_temp_c, o.mg_mM, o.primer_nM)


@pytest.fixture
def clean_result_at_optimum():
    return _result("random_search", 0, _optimum_answer("bla-1673"))


@pytest.fixture(params=["optimum", "cool_plateau", "failing"])
def any_result(request):
    o = true_optimum("bla-1673")
    answers = {
        "optimum": _optimum_answer("bla-1673"),
        "cool_plateau": ("bla-1673", o.annealing_temp_c - 1.0, o.mg_mM, o.primer_nM),
        "failing": ("bla-1778", 48.0, 1.5, 250.0),
    }
    return _result("random_search", 1, answers[request.param])


@pytest.fixture
def all_ntc_result():
    """Every well a no-template control: legal, cheap, useless. Scoring reads only the answer."""
    recipe = Recipe(60.0, 2.0, "bla-1673", 250.0, 0.0, 40)
    layout = Layout({f"A{c}": recipe for c in range(1, 13)})
    history = [PlateRecord(run_id="r1", layout=layout, measurements={}, faults=[])]
    return _result("random_search", 2, ("bla-1673", 60.0, 2.0, 250.0), history,
                   Spend(plates=1, wells=12, eur=4.8, minutes=100.0, tool_calls=4))


@pytest.fixture
def some_results():
    good = _optimum_answer("bla-1673")
    bad = ("bla-1778", 48.0, 1.5, 250.0)
    o = true_optimum("bla-1673")
    edge = ("bla-1673", o.annealing_temp_c - 1.4, o.mg_mM, o.primer_nM)   # passes, margin 0.2 C
    near = ("bla-1673", 54.0, 1.5, 100.0)   # passes, Cq 30.30: regret 0.17 but off the plateau
    return [_result("random_search", 0, good), _result("random_search", 1, bad),
            _result("random_search", 2, near),
            _result("textbook", 0, good), _result("gp", 0, edge)]
