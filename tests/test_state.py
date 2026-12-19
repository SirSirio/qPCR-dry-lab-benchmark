import json

import pytest

from src.lab.costs import plate_spend, sequencing_spend
from src.lab.state import BudgetExhausted, NoRunError, RunState


def test_state_round_trips_through_disk(tmp_path):
    s = RunState.open(tmp_path / "r", seed=5, strategy="v0")
    s.record_plate("plate-01", {"A1": {}}, ["log line"], plate_spend(96)); s.save()
    again = RunState.load(tmp_path / "r")
    assert again.seed == 5 and again.spend.plates == 1


def test_budget_refuses_the_fourth_plate_and_changes_nothing(tmp_path):
    s = RunState.open(tmp_path / "r", seed=5, strategy="v0")
    for i in range(3):
        s.charge(plate_spend(96)); s.save()
    before = (tmp_path / "r" / "state.json").read_bytes()
    with pytest.raises(BudgetExhausted, match="3"):
        s.charge(plate_spend(96))
    assert (tmp_path / "r" / "state.json").read_bytes() == before
    assert s.spend.plates == 3


def test_no_tmp_file_is_left_behind(tmp_path):
    s = RunState.open(tmp_path / "r", seed=5, strategy="v0"); s.save()
    assert list((tmp_path / "r").glob("*.tmp")) == []


def test_saving_twice_leaves_valid_json(tmp_path):
    s = RunState.open(tmp_path / "r", seed=5, strategy="v0")
    s.save(); s.save()
    json.loads((tmp_path / "r" / "state.json").read_text(encoding="utf-8"))


def test_a_plate_leaves_its_layout_and_log_in_the_run_folder(tmp_path):
    s = RunState.open(tmp_path / "r", seed=5, strategy="v0")
    s.record_plate("plate-01", {"A1": {"cycles": 40}}, ["first", "second"], plate_spend(1))
    s.save()
    d = tmp_path / "r"
    assert json.loads((d / "layouts" / "plate-01.json").read_text(encoding="utf-8")) == {
        "wells": {"A1": {"cycles": 40}}}
    assert (d / "logs" / "plate-01.txt").read_text(encoding="utf-8") == "first\nsecond\n"
    assert RunState.load(d).layout("plate-01") == {"A1": {"cycles": 40}}


def test_state_json_says_how_many_plates_are_left(tmp_path):
    s = RunState.open(tmp_path / "r", seed=5, strategy="v0")
    s.record_plate("plate-01", {}, [], plate_spend(96)); s.save()
    state = json.loads((tmp_path / "r" / "state.json").read_text(encoding="utf-8"))
    assert state["plates_left"] == 2 and state["spend"]["plates"] == 1


def test_sequencing_is_charged_and_kept(tmp_path):
    s = RunState.open(tmp_path / "r", seed=5, strategy="v0")
    s.record_plate("plate-01", {}, [], plate_spend(96))
    s.record_sequencing("plate-01", {"A1": "clean"}, sequencing_spend(1)); s.save()
    d = tmp_path / "r"
    assert RunState.load(d).spend.wells_sequenced == 1
    assert json.loads((d / "sequencing" / "plate-01.json").read_text(encoding="utf-8")) == {
        "run_id": "plate-01", "wells": {"A1": "clean"}}


def test_a_read_is_kept(tmp_path):
    s = RunState.open(tmp_path / "r", seed=5, strategy="v0")
    s.record_plate("plate-01", {}, [], plate_spend(96))
    s.record_read("plate-01", {"A1": {"cq": 25.0, "melt": "clean"}}); s.save()
    d = tmp_path / "r"
    assert RunState.load(d).measurements == {"plate-01": {"A1": {"cq": 25.0, "melt": "clean"}}}
    assert json.loads((d / "reads" / "plate-01.json").read_text(encoding="utf-8"))["wells"] == {
        "A1": {"cq": 25.0, "melt": "clean"}}


def test_every_tool_call_is_counted(tmp_path):
    s = RunState.open(tmp_path / "r", seed=5, strategy="v0")
    s.count_call(); s.count_call(); s.save()
    assert RunState.load(tmp_path / "r").spend.tool_calls == 2


def test_loading_a_missing_run_names_the_folder(tmp_path):
    with pytest.raises(NoRunError, match="nowhere"):
        RunState.load(tmp_path / "nowhere")


def test_reopening_a_run_with_another_seed_is_refused(tmp_path):
    RunState.open(tmp_path / "r", seed=5, strategy="v0").save()
    assert RunState.open(tmp_path / "r", seed=5, strategy="v0").seed == 5
    with pytest.raises(ValueError, match="seed"):
        RunState.open(tmp_path / "r", seed=6, strategy="v0")


def test_saving_waits_out_a_reader_that_holds_the_file_open(tmp_path):
    """On Windows a file another process has open cannot be replaced for that moment."""
    import threading, time
    s = RunState.open(tmp_path / "r", seed=5, strategy="v0")
    held = open(tmp_path / "r" / "state.json", "rb")
    threading.Thread(target=lambda: (time.sleep(0.3), held.close())).start()
    s.count_call(); s.save()
    assert RunState.load(tmp_path / "r").spend.tool_calls == 1
