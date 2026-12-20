# tests/test_recipe.py
import pytest
from src.lab.recipe import Recipe, Layout, LayoutError, validate_layout

def r(**kw):
    base = dict(annealing_temp_c=55.0, mg_mM=2.0, primer_pair="bla-1673",
                primer_nM=250.0, template_copies=1000.0, cycles=40)
    base.update(kw); return Recipe(**base)

def full(**kw):
    return Layout({f"{row}{c}": r(**kw) for row in "ABCDEFGH" for c in range(1, 13)})

def test_a_full_uniform_plate_is_valid():
    validate_layout(full())

def test_a_single_well_plate_is_valid():
    validate_layout(Layout({"A1": r()}))

def test_all_no_template_is_valid():
    validate_layout(full(template_copies=0.0))

def test_two_temperatures_in_one_row_is_rejected_naming_the_row():
    wells = dict(full().wells); wells["A2"] = r(annealing_temp_c=58.0)
    with pytest.raises(LayoutError, match=r"row A.*55\.0.*58\.0"):
        validate_layout(Layout(wells))

def test_out_of_range_magnesium_is_rejected_naming_the_well_and_the_range():
    wells = dict(full().wells); wells["C7"] = r(mg_mM=12.0)
    with pytest.raises(LayoutError, match=r"C7.*mg_mM.*12\.0.*0\.5.*6\.0"):
        validate_layout(Layout(wells))

def test_unknown_primer_pair_is_rejected():
    with pytest.raises(LayoutError, match=r"nonsense.*bla-1673.*bla-1778"):
        validate_layout(Layout({"A1": r(primer_pair="nonsense")}))

def test_mixed_cycle_counts_are_rejected():
    wells = dict(full().wells); wells["H12"] = r(cycles=30)
    with pytest.raises(LayoutError, match="cycles"):
        validate_layout(Layout(wells))

def test_a_bad_well_id_is_rejected():
    with pytest.raises(LayoutError, match="I13"):
        validate_layout(Layout({"I13": r()}))

def test_an_empty_layout_is_rejected():
    with pytest.raises(LayoutError, match="0"):
        validate_layout(Layout({}))

def test_a_gradient_wider_than_the_block_is_rejected():
    wells = {f"{row}{c}": r(annealing_temp_c=48.0 + 24.0 * i / 7 + (0.5 if i == 7 else 0))
             for i, row in enumerate("ABCDEFGH") for c in range(1, 13)}
    with pytest.raises(LayoutError, match=r"span"):
        validate_layout(Layout(wells))

def test_round_trip_through_dict():
    layout = full()
    assert Layout.from_dict(layout.to_dict()) == layout

@pytest.mark.parametrize("name", ["clean", "dimer"])
def test_descriptive_pair_names_are_not_valid(name):
    # The names are neutral on purpose: "clean"/"dimer" would tell the agent the answer.
    with pytest.raises(LayoutError, match=name):
        validate_layout(Layout({"A1": r(primer_pair=name)}))

def test_importing_the_recipe_never_loads_the_hidden_model():
    # src/agent/ imports this module, so nothing it pulls in may load src.lab.truth*.
    import subprocess, sys
    code = ("import sys; import src.lab.recipe; "
            "print([m for m in sys.modules if m.startswith('src.lab.truth')])")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"


# --- plan 12: sample wells, dilutions, and the locked condition -----------------------------------

from src.lab.recipe import SAMPLE_NAMES, validate_phase  # noqa: E402

_BASE = {"annealing_temp_c": 60.0, "mg_mM": 2.0, "primer_pair": "bla-1673", "primer_nM": 250,
         "template_copies": 0, "cycles": 40}
_LOCK = ("bla-1673", 60.0, 2.0, 250.0)


def test_a_level_one_recipe_round_trips_without_the_new_fields():
    r = Recipe.from_dict(_BASE)
    assert r.sample is None and r.dilution == 1.0
    assert set(r.to_dict()) == set(_BASE)


def test_a_sample_well_keeps_its_sample_and_dilution():
    r = Recipe.from_dict({**_BASE, "sample": "S3", "dilution": 10})
    assert r.sample == "S3" and r.dilution == 10.0
    assert r.to_dict()["sample"] == "S3" and Recipe.from_dict(r.to_dict()) == r


@pytest.mark.parametrize("extra,word", [({"dilution": 10}, "sample well only"),
                                        ({"sample": "X1"}, "not a sample name"),
                                        ({"sample": "S1", "dilution": 0.5}, "dilution"),
                                        ({"sample": "S1", "dilution": 1e5}, "dilution")])
def test_bad_sample_fields_are_refused(extra, word):
    with pytest.raises(LayoutError, match=word):
        validate_layout(Layout.from_dict({"A1": {**_BASE, **extra}}))


def test_samples_before_release_are_refused():
    layout = Layout.from_dict({"A1": {**_BASE, "sample": "S1"}})
    with pytest.raises(LayoutError, match="released"):
        validate_phase(layout, locked=None, samples=())
    validate_phase(layout, locked=_LOCK, samples=SAMPLE_NAMES)


def test_an_unknown_sample_is_refused_by_name():
    layout = Layout.from_dict({"A1": {**_BASE, "sample": "S9"}})
    with pytest.raises(LayoutError, match="S9"):
        validate_phase(layout, locked=_LOCK, samples=SAMPLE_NAMES)


@pytest.mark.parametrize("field,value", [("annealing_temp_c", 61.0), ("mg_mM", 2.5),
                                         ("primer_nM", 300), ("primer_pair", "bla-1778")])
def test_after_the_lock_every_well_uses_the_locked_condition(field, value):
    layout = Layout.from_dict({"B2": {**_BASE, field: value}})
    with pytest.raises(LayoutError, match="B2.*locked"):
        validate_phase(layout, locked=_LOCK, samples=SAMPLE_NAMES)


def test_cycles_stay_free_after_the_lock():
    validate_phase(Layout.from_dict({"A1": {**_BASE, "cycles": 45}}), locked=_LOCK,
                   samples=SAMPLE_NAMES)
