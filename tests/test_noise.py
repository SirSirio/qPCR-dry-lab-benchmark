# tests/test_noise.py
import numpy as np, pytest
from src.lab.contents import WellContents
from src.lab.noise import NoiseModel, perturb_contents, perturb_reading
from src.lab.truth import well_truth

# The plan wrote "clean"; the real pair names are neutral (src/lab/primers.py).
# bla-1673 is the well-behaved pair. Noise itself does not care which pair it is.
PAIR = "bla-1673"

def layout96(**kw):
    base = dict(annealing_temp_c=55.0, mg_mM=2.0, primer_pair=PAIR,
                primer_nM=250.0, template_copies=1000.0, cycles=40)
    base.update(kw)
    return {f"{r}{c}": WellContents(**base) for r in "ABCDEFGH" for c in range(1, 13)}

def test_same_seed_gives_identical_perturbation():
    m = NoiseModel.default()
    a, fa = perturb_contents(layout96(), np.random.default_rng(7), m, 0)
    b, fb = perturb_contents(layout96(), np.random.default_rng(7), m, 0)
    assert a == b and fa == fb

def test_different_seeds_differ():
    m = NoiseModel.default()
    a, _ = perturb_contents(layout96(), np.random.default_rng(1), m, 0)
    b, _ = perturb_contents(layout96(), np.random.default_rng(2), m, 0)
    assert a != b

def test_edge_wells_are_concentrated_and_centre_wells_are_not():
    # The plan checked A1 alone on one seed; 3 % dispense scatter sinks a single well below
    # the 1.05 line on ~13 % of seeds (seed 3 among them). Averages over the 36 edge and 60
    # centre wells test the same claim without depending on one draw. (Ruling in the ledger.)
    m = NoiseModel.default()
    got, _ = perturb_contents(layout96(), np.random.default_rng(3), m, 0)
    edge = [w for w in got if w[0] in "AH" or w[1:] in ("1", "12")]
    centre = [w for w in got if w not in edge]
    assert len(edge) == 36 and len(centre) == 60
    assert np.mean([got[w].mg_mM for w in edge]) > 2.0 * 1.05
    assert np.mean([got[w].primer_nM for w in edge]) > 250.0 * 1.05
    assert np.mean([got[w].mg_mM for w in centre]) == pytest.approx(2.0, rel=0.02)
    assert got["D6"].mg_mM == pytest.approx(2.0, rel=0.10)

def test_plate_drift_shifts_every_annealing_temperature_by_one_offset():
    m = NoiseModel.default()
    got, _ = perturb_contents(layout96(), np.random.default_rng(4), m, plate_index=2)
    offsets = {round(w.annealing_temp_c - 55.0, 9) for w in got.values()}
    assert len(offsets) == 1 and 0.0 not in offsets

def test_failed_tip_pickup_is_reported_and_empties_its_well():
    m = NoiseModel.default()
    # 1-in-200 over 96 wells: sweep seeds until one fires, then assert on it
    for seed in range(200):
        got, faults = perturb_contents(layout96(), np.random.default_rng(seed), m, 0)
        if faults:
            f = faults[0]
            assert f.kind == "tip_pickup_failed"
            assert got[f.well].template_copies == 0.0
            assert got[f.well].primer_nM == 0.0
            return
    pytest.fail("no tip pickup failure in 200 seeds; the rate is wrong")

def test_read_noise_moves_cq_but_not_far():
    m = NoiseModel.default()
    truth = well_truth(WellContents(55.0, 1.75, PAIR, 250.0, 1000.0, 40))
    cq, melt = perturb_reading(truth, np.random.default_rng(5), m, cycles=40)
    assert cq != truth.cq and abs(cq - truth.cq) < 1.0
    assert melt == truth.melt

# Added beyond the plan (ruling in the ledger): a well that never crossed the
# threshold has no Cq to jitter; a real instrument says "undetermined", not 40 +/- 0.15.
def test_a_well_with_no_signal_gets_no_read_noise():
    m = NoiseModel.default()
    truth = well_truth(WellContents(55.0, 1.75, PAIR, 0.0, 0.0, 40))
    assert truth.melt == "none"
    cq, melt = perturb_reading(truth, np.random.default_rng(5), m, cycles=40)
    assert cq == truth.cq and melt == "none"

# --- Added after the final review: tests that a broken implementation would pass before ---

def test_a_noisy_read_never_reports_a_cq_beyond_the_run():
    # True Cq 39.89 on a 40-cycle run: jitter used to push 22 % of reads past 40 with a melt.
    m = NoiseModel.default()
    c = WellContents(61.85, 1.75, PAIR, 250.0, 1000.0, 40)
    truth = well_truth(c)
    assert truth.melt != "none" and 39.0 < truth.cq < 40.0
    rng = np.random.default_rng(11)
    reads = [perturb_reading(truth, rng, m, cycles=c.cycles) for _ in range(500)]
    assert all(cq <= 40.0 for cq, _ in reads)
    assert all(melt == "none" for cq, melt in reads if cq == 40.0)
    assert any(melt == "none" for _, melt in reads)       # some did cross the line
    assert any(melt == truth.melt for _, melt in reads)   # and some did not

def test_the_result_does_not_depend_on_the_order_the_layout_was_written_in():
    m = NoiseModel.default()
    forward = layout96()
    backward = dict(reversed(list(forward.items())))
    a, fa = perturb_contents(forward, np.random.default_rng(7), m, 0)
    b, fb = perturb_contents(backward, np.random.default_rng(7), m, 0)
    assert a == b and fa == fb

def test_dispense_error_has_mean_one_and_three_percent_cv():
    m = NoiseModel.default()
    rng = np.random.default_rng(21)
    centre = [f"{r}{c}" for r in "BCDEFG" for c in range(2, 12)]
    f = np.array([got[w].template_copies / 1000.0
                  for got in (perturb_contents(layout96(), rng, m, 0)[0] for _ in range(300))
                  for w in centre if got[w].template_copies > 0])
    assert f.mean() == pytest.approx(1.0, abs=0.002)
    assert f.std() / f.mean() == pytest.approx(0.03, abs=0.002)

def test_plate_drift_is_about_four_tenths_of_a_degree():
    m = NoiseModel.default()
    offsets = [perturb_contents(layout96(), np.random.default_rng(s), m, 0)[0]["D6"].annealing_temp_c - 55.0
               for s in range(800)]
    assert np.std(offsets) == pytest.approx(0.4, abs=0.04)
    assert abs(np.mean(offsets)) < 0.05

def test_tip_failures_are_about_one_in_two_hundred_and_only_hit_their_own_well():
    m = NoiseModel.default()
    rng = np.random.default_rng(31)
    faulted = total = 0
    for _ in range(400):
        got, faults = perturb_contents(layout96(), rng, m, 0)
        bad = {f.well for f in faults}
        faulted += len(bad); total += len(got)
        for w, c in got.items():
            if w not in bad:
                assert c.primer_nM > 0 and c.template_copies > 0, w
    assert faulted / total == pytest.approx(1 / 200, rel=0.25)
