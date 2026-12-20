# tests/test_run.py
import asyncio, pytest
from src.lab.recipe import Recipe, Layout, LayoutError
from src.lab.run import (open_lab, run_plate, read_plate, sequence_wells, declare_criteria,
                         submit_answer, Answer, UnknownRunError, plate_outcome)

def run(coro): return asyncio.run(coro)

def gradient_plate(pair="bla-1673", mg=1.75, template=1000.0):
    temps = [48.0, 51.0, 54.0, 57.0, 60.0, 63.0, 66.0, 69.0]
    return Layout({f"{row}{c}": Recipe(temps[i], mg, pair, 250.0, template, 40)
                   for i, row in enumerate("ABCDEFGH") for c in range(1, 13)})

def test_run_plate_returns_only_an_id_and_the_log():
    async def go():
        lab = await open_lab(seed=11)
        result = await run_plate(lab, gradient_plate())
        assert result.run_id and result.wells_used == 96
        assert not hasattr(result, "cq") and not hasattr(result, "measurements")
        measured = read_plate(lab, result.run_id)
        assert set(measured) == set(gradient_plate().wells)
        return measured
    measured = run(go())
    assert all(20.0 <= m.cq <= 40.0 for m in measured.values())

def test_the_plate_really_was_pipetted():
    async def go():
        lab = await open_lab(seed=11)
        await run_plate(lab, gradient_plate())
        return lab.workcell.plate.get_item("A1").tracker.get_used_volume()
    assert run(go()) == pytest.approx(25.0, rel=0.1)

def test_dimer_pair_looks_good_on_cq_and_bad_on_melt_at_low_temperature():
    async def go():
        lab = await open_lab(seed=12)
        # 100 copies: the truth model hides the trap at 1000 (see the ledger's Task 6 rulings).
        result = await run_plate(lab, gradient_plate(pair="bla-1778", template=100.0))
        return read_plate(lab, result.run_id)
    m = run(go())
    assert m["A1"].cq < m["H1"].cq          # row A is 48 C: more product
    assert m["A1"].melt in {"dimer", "mixed"}   # ...of the wrong thing

def test_the_same_seed_reproduces_the_plate():
    async def go(seed):
        lab = await open_lab(seed=seed)
        result = await run_plate(lab, gradient_plate())
        return read_plate(lab, result.run_id)
    assert run(go(21)) == run(go(21))
    assert run(go(21)) != run(go(22))

def test_read_plate_on_an_unknown_run_id_names_it():
    async def go():
        lab = await open_lab(seed=11)
        with pytest.raises(UnknownRunError, match="plate-does-not-exist"):
            read_plate(lab, "plate-does-not-exist")
    run(go())

def test_sequencing_is_definitive():
    async def go():
        lab = await open_lab(seed=13)
        result = await run_plate(lab, gradient_plate(pair="bla-1778", template=100.0))
        return sequence_wells(lab, result.run_id, ["A1", "E1", "H1"])
    truth = run(go())
    # Row A is 48 C, row E 60 C; row H (69 C) is past where either pair amplifies at all.
    assert truth["A1"] in {"dimer", "mixed"} and truth["E1"] == "clean" and truth["H1"] == "none"

def test_a_faulted_well_is_in_the_log_and_nowhere_else():
    async def go():
        for seed in range(60):
            lab = await open_lab(seed=seed)
            result = await run_plate(lab, gradient_plate())
            if result.faults:
                well = result.faults[0].well
                assert any(well in line for line in result.log)
                return read_plate(lab, result.run_id)[well]
        pytest.skip("no fault in 60 seeds")
    m = run(go())
    assert m.melt == "none"


# --- Added beyond the plan's seven (see the ledger's rulings). ---

def test_reading_twice_gives_the_same_numbers():
    # Task 4's note: readings are drawn once, inside run_plate; a second read is not a repeat.
    async def go():
        lab = await open_lab(seed=11)
        result = await run_plate(lab, gradient_plate())
        return read_plate(lab, result.run_id), read_plate(lab, result.run_id)
    first, second = run(go())
    assert first == second

def test_run_ids_count_up_and_each_plate_starts_empty():
    async def go():
        lab = await open_lab(seed=11)
        a = await run_plate(lab, gradient_plate())
        b = await run_plate(lab, gradient_plate())
        volume = lab.workcell.plate.get_item("A1").tracker.get_used_volume()
        return a.run_id, b.run_id, volume, lab.workcell.plate.parent is lab.workcell.home
    first, second, volume, home = run(go())
    assert (first, second) == ("plate-01", "plate-02")
    assert volume == pytest.approx(25.0, rel=0.1)       # not 50: the reused plate was emptied
    assert home                                         # the plate came back to its carrier

def test_an_invalid_layout_is_refused_before_anything_runs():
    async def go():
        lab = await open_lab(seed=11)
        bad = Layout({"A1": Recipe(55.0, 1.75, "bla-1673", 250.0, 1000.0, 40),
                      "A2": Recipe(58.0, 1.75, "bla-1673", 250.0, 1000.0, 40)})
        with pytest.raises(LayoutError, match="row A"):
            await run_plate(lab, bad)
        return lab
    lab = run(go())
    with pytest.raises(UnknownRunError):
        read_plate(lab, "plate-01")

def test_the_cycler_gets_one_annealing_temperature_per_row():
    async def go():
        lab = await open_lab(seed=11)
        layout = Layout({"A1": Recipe(50.0, 1.75, "bla-1673", 250.0, 1000.0, 40),
                         "C5": Recipe(60.0, 1.75, "bla-1673", 250.0, 1000.0, 40)})
        result = await run_plate(lab, layout)
        return result
    result = run(go())
    assert result.wells_used == 2
    # Empty rows take the nearest used row's temperature, so the gradient stays in its span.
    expected = "annealing by row: A 50.0, B 50.0, C 60.0, D 60.0, E 60.0, F 60.0, G 60.0, H 60.0"
    assert any(expected in line for line in result.log)

def test_nothing_the_agent_sees_names_the_dimer_prone_pair():
    # The lab's troughs are called primers_clean / primers_dimer; that must not reach the agent.
    async def go():
        lab = await open_lab(seed=11)
        return await run_plate(lab, gradient_plate(pair="bla-1778"))
    result = run(go())
    seen = " ".join(result.log).lower()
    assert "dimer" not in seen and "clean" not in seen

def test_the_run_prints_nothing(capsys):
    # PyLabRobot's simulators print every step; a later CLI prints JSON on stdout.
    async def go():
        lab = await open_lab(seed=11)
        await run_plate(lab, gradient_plate())
    run(go())
    assert capsys.readouterr().out == ""

def test_sequencing_an_unknown_run_or_well_is_refused_by_name():
    async def go():
        lab = await open_lab(seed=11)
        result = await run_plate(lab, Layout({"A1": Recipe(60.0, 1.75, "bla-1673", 250.0, 1000.0, 40)}))
        with pytest.raises(UnknownRunError, match="plate-09"):
            sequence_wells(lab, "plate-09", ["A1"])
        with pytest.raises(ValueError, match="B2"):
            sequence_wells(lab, result.run_id, ["B2"])
    run(go())

def test_declared_criteria_and_the_answer_are_kept():
    async def go():
        lab = await open_lab(seed=11)
        declare_criteria(lab, "clean melt in all three replicates, Cq within 0.5")
        answer = submit_answer(lab, primer_pair="bla-1673", annealing_temp_c=60.0, mg_mM=2.0,
                               primer_nM=250.0, rationale="best clean Cq")
        return lab, answer
    lab, answer = run(go())
    assert lab.criteria == "clean melt in all three replicates, Cq within 0.5"
    assert answer == Answer("bla-1673", 60.0, 2.0, 250.0, "best clean Cq")
    assert lab.answer == answer

def test_an_answer_outside_the_lab_s_ranges_is_refused():
    async def go():
        lab = await open_lab(seed=11)
        with pytest.raises(ValueError, match="mg_mM"):
            submit_answer(lab, primer_pair="bla-1673", annealing_temp_c=60.0, mg_mM=9.0,
                          primer_nM=250.0, rationale="")
        with pytest.raises(ValueError, match="no-such-pair"):
            submit_answer(lab, primer_pair="no-such-pair", annealing_temp_c=60.0, mg_mM=2.0,
                          primer_nM=250.0, rationale="")
        return lab
    assert run(go()).answer is None


# --- Final review fixes. ---

def test_a_run_that_fails_half_way_leaves_the_lab_usable_and_its_numbers_unchanged():
    async def go():
        lab = await open_lab(seed=11)
        real_dispense = lab.workcell.lh.dispense
        async def broken(*a, **k):
            raise RuntimeError("simulated channel error")
        lab.workcell.lh.dispense = broken
        with pytest.raises(RuntimeError):
            await run_plate(lab, gradient_plate())
        lab.workcell.lh.dispense = real_dispense
        result = await run_plate(lab, gradient_plate())     # tips left on the channels must not stop it
        fresh = await open_lab(seed=11)
        again = await run_plate(fresh, gradient_plate())
        return read_plate(lab, result.run_id), read_plate(fresh, again.run_id)
    after_failure, fresh = run(go())
    assert after_failure == fresh

def test_a_plate_s_readings_can_be_rebuilt_from_the_seed_and_its_number():
    # Task 7's CLI runs each command in a new process: it rebuilds a plate from (seed, number, layout).
    async def go():
        lab = await open_lab(seed=21)
        await run_plate(lab, gradient_plate())
        second = await run_plate(lab, gradient_plate(pair="bla-1778", template=100.0))
        return read_plate(lab, second.run_id), sequence_wells(lab, second.run_id, ["A1", "E1"])
    measured, sequenced = run(go())
    outcome = plate_outcome(gradient_plate(pair="bla-1778", template=100.0), seed=21, plate_index=1)
    assert outcome.measured == measured
    assert {w: outcome.truth[w].melt for w in ("A1", "E1")} == sequenced

def test_a_fresh_lab_can_be_told_which_plate_it_is_running():
    """The CLI is one process per command: plate 3 runs in a lab that has run nothing yet."""
    async def go():
        lab = await open_lab(seed=31)
        result = await run_plate(lab, gradient_plate(), plate_index=2)
        return result.run_id, read_plate(lab, result.run_id)
    run_id, measured = run(go())
    assert run_id == "plate-03"
    assert measured == plate_outcome(gradient_plate(), 31, 2).measured


# --- plan 12: levels, samples, the lock, the report ----------------------------------------------

from src.lab.recipe import SAMPLE_NAMES, Layout, LayoutError, Recipe  # noqa: E402
import numpy as np  # noqa: E402
import pytest  # noqa: E402

from src.lab.run import report_samples  # noqa: E402
from src.lab.samples import sample_set  # noqa: E402
from src.lab.truth import true_optimum  # noqa: E402


def _lock_args():
    o = true_optimum("bla-1673")
    return ("bla-1673", o.annealing_temp_c, o.mg_mM, o.primer_nM)


def _at(cond, **kw):
    pair, ta, mg, primer = cond
    base = dict(annealing_temp_c=ta, mg_mM=mg, primer_pair=pair, primer_nM=primer,
                template_copies=0.0, cycles=40)
    base.update(kw)
    return Recipe(**base)


def test_level_one_never_releases_samples():
    async def go():
        lab = await open_lab(seed=3)
        submit_answer(lab, *_lock_args(), "x")
        assert lab.samples == () and lab.locked is None
        with pytest.raises(LayoutError, match="released"):
            await run_plate(lab, Layout({"A1": _at(_lock_args(), sample="S1")}))
    run(go())


def test_level_three_locks_releases_and_shows_the_inhibitor_through_dilution():
    cond = _lock_args()
    hidden = sample_set(5, 3)
    bad = next(n for n, h in hidden.items() if h.inhibitor_load > 0)
    good = next(n for n, h in hidden.items() if h.kind == "mid" and h.inhibitor_load == 0)

    async def go():
        lab = await open_lab(seed=5, level=3)
        with pytest.raises(LayoutError, match="released"):
            await run_plate(lab, Layout({"A1": _at(cond, sample="S1")}))
        submit_answer(lab, *cond, "x")
        assert lab.samples == SAMPLE_NAMES
        with pytest.raises(LayoutError, match="locked"):
            await run_plate(lab, Layout({"A1": _at(cond, template_copies=10.0, mg_mM=3.0)}))
        wells = {}
        for row, name in zip("BC", (bad, good)):
            for col, dil in ((2, 1.0), (3, 1.0), (4, 10.0), (5, 10.0)):
                wells[f"{row}{col}"] = _at(cond, sample=name, dilution=dil)
        result = await run_plate(lab, Layout(wells))
        m = read_plate(lab, result.run_id)
        assert any("from tubes" in line for line in result.log)
        assert all(bad not in line or "tubes" in line for line in result.log)

        def step(row):
            und = (m[f"{row}2"].cq + m[f"{row}3"].cq) / 2
            dil = (m[f"{row}4"].cq + m[f"{row}5"].cq) / 2
            return dil - und
        assert step("B") < 1.5 < 2.8 < step("C")
        report = {"samples": {n: {"below": 1.0} for n in SAMPLE_NAMES},
                  "standard_curve": {"slope": -3.3, "efficiency_percent": 100.0}}
        assert report_samples(lab, report)["samples"]["S1"] == {"below": 1.0}
        with pytest.raises(ValueError, match="closed"):
            report_samples(lab, report)
    run(go())


def test_poisson_leaves_a_ten_copy_well_scattered_and_whole():
    layout = Layout({f"{r}{c}": Recipe(56.0, 1.65, "bla-1673", 400.0, 10.0, 40)
                     for r in "BCDEFG" for c in range(2, 12)})
    outcome = plate_outcome(layout, seed=4, plate_index=0)
    copies = [c.template_copies for w, c in outcome.real.items()
              if w not in {f.well for f in outcome.faults}]
    assert all(c == int(c) for c in copies)
    assert 2.0 < float(np.var(copies)) < 25.0           # Poisson(10): variance about 10


def test_level_one_outcomes_keep_every_old_draw_but_the_template():
    layout = Layout({"A1": Recipe(56.0, 1.65, "bla-1673", 400.0, 0.0, 40),
                     "B2": Recipe(58.0, 1.65, "bla-1673", 400.0, 0.0, 40)})
    a = plate_outcome(layout, seed=9, plate_index=1)
    assert a.real["A1"].template_copies == 0.0
    assert a.real["A1"].annealing_temp_c != 56.0         # the plate drift is still drawn first
