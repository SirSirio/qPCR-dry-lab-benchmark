import pytest

from src.lab.truth import CLEAN_PAIR, assay_passes, primer_tm, true_optimum


def test_the_clean_pair_optimum_lands_where_the_literature_says():
    o = true_optimum("bla-1673")                       # prototype: 55.5 °C, 1.70 mM, Cq 30.13
    assert 1.5 <= o.mg_mM <= 2.0
    assert 1.0 <= primer_tm(CLEAN_PAIR, o.mg_mM, 250.0) - o.annealing_temp_c <= 5.0
    assert o.cq <= 31.0


def test_the_dimer_pair_must_run_hotter_and_pays_for_it():
    clean, dimer = true_optimum("bla-1673"), true_optimum("bla-1778")   # dimer: 60.0 °C, 2.00 mM, 33.47
    assert dimer.annealing_temp_c >= clean.annealing_temp_c + 2.0
    assert dimer.cq >= clean.cq + 2.0


def test_each_optimum_passes_the_assay_checks():
    for name in ("bla-1673", "bla-1778"):
        o = true_optimum(name)
        assert assay_passes(name, o.annealing_temp_c, o.mg_mM)


def test_the_dimer_pair_fails_the_assay_checks_where_the_clean_pair_is_best():
    o = true_optimum("bla-1673")
    assert not assay_passes("bla-1778", o.annealing_temp_c, o.mg_mM)   # its NTC glows there


def test_the_optimum_is_cached_and_stable():
    assert true_optimum("bla-1673") is true_optimum("bla-1673")


def test_an_unknown_pair_is_refused():
    with pytest.raises(ValueError, match="bla-1673"):
        true_optimum("nonsense")
