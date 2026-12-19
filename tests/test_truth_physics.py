import pytest

from src.lab.truth import (CLEAN_PAIR, DIMER_PAIR, dimer_end_dg, dimer_occupancy,
                           pair_named, primer_tm)


def test_limiting_tm_matches_primer3_for_both_pairs():
    assert primer_tm(CLEAN_PAIR, 1.5, 250.0) == pytest.approx(57.35, abs=0.05)
    assert primer_tm(DIMER_PAIR, 1.5, 250.0) == pytest.approx(57.31, abs=0.05)


def test_magnesium_raises_tm():
    assert primer_tm(CLEAN_PAIR, 0.5, 250.0) == pytest.approx(51.91, abs=0.05)
    assert primer_tm(CLEAN_PAIR, 4.0, 250.0) == pytest.approx(60.22, abs=0.05)


def test_primer_concentration_raises_tm():
    tms = [primer_tm(CLEAN_PAIR, 1.5, nM) for nM in (100.0, 250.0, 500.0)]
    assert tms == pytest.approx([56.05, 57.35, 58.34], abs=0.05)


def test_three_prime_dimer_energies_separate_the_two_pairs():
    assert dimer_end_dg(CLEAN_PAIR, 1.5, 250.0) == pytest.approx(-1912.2, abs=5.0)
    assert dimer_end_dg(DIMER_PAIR, 1.5, 250.0) == pytest.approx(-8268.9, abs=5.0)


def test_dimer_occupancy_falls_with_temperature_and_separates_the_pairs():
    d = [dimer_occupancy(DIMER_PAIR, ta, 1.75, 250.0) for ta in (48.0, 55.0, 62.0)]
    c = [dimer_occupancy(CLEAN_PAIR, ta, 1.75, 250.0) for ta in (48.0, 55.0, 62.0)]
    assert d[0] > d[1] > d[2] and c[0] > c[1] > c[2]
    assert d[1] > 100 * c[1]                     # ~180x at 55 °C in the prototype
    assert 0.0 <= c[2] and d[0] <= 1.0


def test_more_primer_means_more_dimer_occupancy():
    assert dimer_occupancy(DIMER_PAIR, 55.0, 1.75, 500.0) > dimer_occupancy(DIMER_PAIR, 55.0, 1.75, 250.0)
    assert dimer_occupancy(DIMER_PAIR, 55.0, 1.75, 0.0) == 0.0


def test_an_unknown_pair_name_is_refused_naming_the_valid_ones():
    with pytest.raises(ValueError, match=r"nonsense.*bla-1673.*bla-1778"):
        pair_named("nonsense")
