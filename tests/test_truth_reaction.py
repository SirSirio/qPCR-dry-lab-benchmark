import pytest

from src.lab.contents import WellContents
from src.lab.truth import efficiency, polymerase_activity, well_truth


def well(pair, ta, mg=1.75, nM=250.0, copies=100.0, cycles=40):
    name = {"clean": "bla-1673", "dimer": "bla-1778"}[pair]
    return well_truth(WellContents(ta, mg, name, nM, copies, cycles))


def test_the_clean_pairs_no_template_control_stays_dark_across_the_block():
    for ta in range(48, 73, 2):
        for mg in (1.0, 1.75, 3.0, 6.0):
            t = well("clean", float(ta), mg, copies=0.0)
            assert (t.cq, t.melt) == (40.0, "none"), (ta, mg, t)


def test_the_dimer_pairs_no_template_control_lights_up():
    t = well("dimer", 52.0, copies=0.0)
    assert t.cq < 35.0 and t.melt == "dimer"            # ~33.3 in the prototype


def test_the_dimer_trap_shows_at_low_template_and_hides_at_high_template():
    assert well("dimer", 50.0).melt in {"mixed", "dimer"}
    assert well("dimer", 58.0).melt == "clean"
    assert well("dimer", 50.0, copies=1e4).melt == "clean"


def test_a_tenfold_dilution_costs_about_three_point_three_cycles():
    step = well("clean", 55.5, 1.70, copies=100.0).cq - well("clean", 55.5, 1.70, copies=1000.0).cq
    assert 3.2 <= step <= 3.5                           # 3.35 in the prototype: ~99 % efficient


def test_magnesium_too_low_fails_and_a_little_too_high_is_tolerated():
    best = well("clean", 55.5, 1.70).cq                 # ~30.1
    assert well("clean", 55.5, 0.5).melt == "none"
    assert well("clean", 55.5, 1.0).cq >= best + 3.0    # ~36.6
    assert well("clean", 55.5, 3.0).cq <= best + 3.0    # ~31.9
    assert polymerase_activity(0.8) == 0.0
    assert max(polymerase_activity(m / 100) for m in range(50, 601)) == pytest.approx(1.0, abs=1e-3)


def test_too_warm_never_crosses():
    assert well("clean", 66.0).melt == "none"


def test_less_primer_means_later_dimers():
    cqs = [well("dimer", 54.0, nM=nM, copies=0.0).cq for nM in (500.0, 250.0, 100.0)]
    assert cqs[0] < cqs[1] < cqs[2]                     # ~31.3, 33.4, 36.2


def test_a_well_with_no_primer_is_undetermined_not_an_error():
    t = well("clean", 55.0, nM=0.0)
    assert (t.cq, t.melt, t.efficiency, t.dimer_share) == (40.0, "none", 0.0, 0.0)


def test_efficiency_stays_in_bounds_at_the_extremes():
    for ta in (48.0, 72.0):
        for mg in (0.5, 6.0):
            e = efficiency(WellContents(ta, mg, "bla-1673", 1000.0, 1e6, 45))
            assert 0.0 <= e <= 1.0


def test_well_truth_is_a_pure_function():
    c = WellContents(55.0, 1.75, "bla-1778", 250.0, 100.0, 40)
    assert well_truth(c) == well_truth(c)


def test_an_unknown_pair_is_refused():
    with pytest.raises(ValueError, match="bla-1673"):
        well_truth(WellContents(55.0, 1.75, "nonsense", 250.0, 100.0, 40))


def test_a_trace_of_primer_is_undetermined_not_a_perfect_result():
    for nM in (1e-6, 4.99e-4):
        t = well_truth(WellContents(55.0, 1.75, "bla-1673", nM, 100.0, 40))
        assert t.melt == "none" and t.cq == 40.0, (nM, t)


def test_an_absurdly_hot_well_is_undetermined():
    for name in ("bla-1673", "bla-1778"):
        t = well_truth(WellContents(200.0, 1.75, name, 250.0, 100.0, 40))
        assert t.melt == "none" and t.cq == 40.0, (name, t)
