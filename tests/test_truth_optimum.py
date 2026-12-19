import pytest

from src.lab.truth import PRIMER_GRID, CLEAN_PAIR, assay_passes, primer_tm, true_optimum


def test_the_clean_pair_optimum_lands_where_the_literature_says():
    o = true_optimum("bla-1673")                       # 56.0 °C, 1.65 mM, 400 nM, Cq 30.13
    assert 1.5 <= o.mg_mM <= 2.0
    assert 1.0 <= primer_tm(CLEAN_PAIR, o.mg_mM, o.primer_nM) - o.annealing_temp_c <= 5.0
    assert o.cq <= 31.0


def test_the_answer_includes_the_primer_amount():
    for name in ("bla-1673", "bla-1778"):
        assert true_optimum(name).primer_nM in PRIMER_GRID


def test_less_primer_rescues_the_dimer_pair_but_the_clean_pair_still_wins():
    clean, dimer = true_optimum("bla-1673"), true_optimum("bla-1778")   # dimer: 55.5 °C, 1.70 mM, 50 nM, Cq 31.24
    assert dimer.primer_nM == min(PRIMER_GRID)
    assert dimer.cq >= clean.cq + 0.5
    assert not assay_passes("bla-1778", dimer.annealing_temp_c, dimer.mg_mM, 250.0)


def test_each_optimum_passes_the_assay_checks():
    for name in ("bla-1673", "bla-1778"):
        o = true_optimum(name)
        assert assay_passes(name, o.annealing_temp_c, o.mg_mM, o.primer_nM)


def test_the_dimer_pair_fails_the_assay_checks_where_the_clean_pair_is_best():
    o = true_optimum("bla-1673")
    assert not assay_passes("bla-1778", o.annealing_temp_c, o.mg_mM, o.primer_nM)   # its NTC glows there


def test_the_optimum_is_cached_and_stable():
    assert true_optimum("bla-1673") is true_optimum("bla-1673")


def test_an_unknown_pair_is_refused():
    with pytest.raises(ValueError, match="bla-1673"):
        true_optimum("nonsense")
