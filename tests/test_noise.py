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
    cq, melt = perturb_reading(truth, np.random.default_rng(5), m)
    assert cq != truth.cq and abs(cq - truth.cq) < 1.0
    assert melt == truth.melt

# Added beyond the plan (ruling in the ledger): a well that never crossed the
# threshold has no Cq to jitter; a real instrument says "undetermined", not 40 +/- 0.15.
def test_a_well_with_no_signal_gets_no_read_noise():
    m = NoiseModel.default()
    truth = well_truth(WellContents(55.0, 1.75, PAIR, 0.0, 0.0, 40))
    assert truth.melt == "none"
    cq, melt = perturb_reading(truth, np.random.default_rng(5), m)
    assert cq == truth.cq and melt == "none"
