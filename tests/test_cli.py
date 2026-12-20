import json
import pathlib
import subprocess

import pytest

from src.lab.cli import main
from src.lab.recipe import Layout
from src.lab.run import plate_outcome

PY = r".venv\Scripts\python.exe"
ROWS = "ABCDEFGH"


def cli(*args):
    """The CLI as the agent runs it: a new process per command."""
    return subprocess.run([PY, "-m", "src.lab.cli", *args],
                          capture_output=True, text=True, cwd=pathlib.Path.cwd())


def call(capsys, *args):
    """The CLI in this process: (exit code, parsed stdout). Faster; same code path."""
    code = main(list(args))
    out = capsys.readouterr().out
    return code, json.loads(out)


def well(ta=55.0, mg=1.75, pair="bla-1673", nm=250.0, template=1000.0, cycles=40):
    return dict(annealing_temp_c=ta, mg_mM=mg, primer_pair=pair, primer_nM=nm,
                template_copies=template, cycles=cycles)


def gradient_wells(pair="bla-1673", template=1000.0):
    return {f"{r}{c}": well(ta=48.0 + 3.0 * i, pair=pair, template=template)
            for i, r in enumerate(ROWS) for c in range(1, 13)}


def write_layout(path, wells):
    path.write_text(json.dumps({"wells": wells}), encoding="utf-8")
    return str(path)


def started(capsys, tmp_path, seed=9):
    d = str(tmp_path / "run")
    assert call(capsys, "status", "--run-dir", d, "--seed", str(seed), "--strategy", "v0")[0] == 0
    return d


def folder_bytes(d):
    return {p.relative_to(d).as_posix(): p.read_bytes()
            for p in pathlib.Path(d).rglob("*") if p.is_file()}


# --- the plan's tests, as real processes -------------------------------------------------------

def test_run_plate_then_read_plate_through_the_cli(tmp_path):
    layout = write_layout(tmp_path / "layout.json", gradient_wells())
    d = str(tmp_path / "run")
    assert cli("status", "--run-dir", d, "--seed", "9", "--strategy", "v0").returncode == 0
    out = cli("run-plate", "--run-dir", d, "--layout", layout)
    assert out.returncode == 0, out.stdout + out.stderr
    run_id = json.loads(out.stdout)["run_id"]
    read = json.loads(cli("read-plate", "--run-dir", d, "--run-id", run_id).stdout)
    assert len(read["wells"]) == 96 and "cq" in read["wells"]["A1"]


def test_an_invalid_layout_exits_1_with_a_reason(tmp_path):
    layout = write_layout(tmp_path / "bad.json", {"A1": well(mg=99.0)})
    out = cli("run-plate", "--run-dir", str(tmp_path / "run2"), "--layout", layout)
    assert out.returncode == 1 and "mg_mM" in json.loads(out.stdout)["error"]


def test_the_cli_never_prints_the_truth(tmp_path):
    """Run a whole plate and grep every byte the agent could see: what the commands print and
    every file in the run folder."""
    layout = write_layout(tmp_path / "layout.json", gradient_wells(pair="bla-1778", template=100.0))
    d = str(tmp_path / "run")
    outs = [cli("status", "--run-dir", d, "--seed", "4", "--strategy", "v0"),
            cli("run-plate", "--run-dir", d, "--layout", layout)]
    run_id = json.loads(outs[-1].stdout)["run_id"]
    outs += [cli("read-plate", "--run-dir", d, "--run-id", run_id),
             cli("sequence-wells", "--run-dir", d, "--run-id", run_id, "--wells", "A1,E1"),
             cli("declare-criteria", "--run-dir", d, "--text", "single clean peak, Cq < 32"),
             cli("submit-answer", "--run-dir", d, "--pair", "bla-1778", "--annealing-temp", "60",
                 "--mg", "1.75", "--primer-nm", "250", "--rationale", "row E was clean"),
             cli("status", "--run-dir", d)]
    assert all(o.returncode == 0 for o in outs), [o.stdout for o in outs]
    seen = "".join(o.stdout + o.stderr for o in outs).lower()
    seen += "".join(b.decode("utf-8") for b in folder_bytes(d).values()).lower()
    for secret in ("efficiency", "dimer_share", "primers_clean", "primers_dimer", "optimum",
                   "truth", "welltruth"):
        assert secret not in seen, secret


def test_two_plates_started_at_once_become_plate_01_and_plate_02(tmp_path):
    """An agent may run two commands in parallel. They take turns on the run folder."""
    layout = write_layout(tmp_path / "layout.json", {"A1": well()})
    d = str(tmp_path / "run")
    assert cli("status", "--run-dir", d, "--seed", "9", "--strategy", "v0").returncode == 0
    procs = [subprocess.Popen([PY, "-m", "src.lab.cli", "run-plate", "--run-dir", d,
                               "--layout", layout], stdout=subprocess.PIPE, text=True)
             for _ in range(2)]
    outs = [json.loads(p.communicate()[0]) for p in procs]
    assert sorted(o["run_id"] for o in outs) == ["plate-01", "plate-02"]
    state = json.loads((pathlib.Path(d) / "state.json").read_text(encoding="utf-8"))
    assert state["spend"]["plates"] == 2 and state["spend"]["tool_calls"] == 3


# --- the same code path, in process ------------------------------------------------------------

def test_the_readings_are_the_plate_s_own_replayed_from_the_seed(tmp_path, capsys):
    d = started(capsys, tmp_path, seed=9)
    wells = gradient_wells()
    call(capsys, "run-plate", "--run-dir", d, "--layout", write_layout(tmp_path / "l.json", wells))
    code, read = call(capsys, "read-plate", "--run-dir", d, "--run-id", "plate-01")
    expected = plate_outcome(Layout.from_dict(wells), 9, 0).measured
    assert code == 0
    for w, m in expected.items():
        shown = read["wells"][w]
        assert shown["melt"] == m.melt
        assert shown["cq"] is None if m.melt == "none" else shown["cq"] == round(m.cq, 2)


def test_a_well_that_never_crossed_reads_undetermined(tmp_path, capsys):
    d = started(capsys, tmp_path)
    layout = write_layout(tmp_path / "l.json", {"A1": well(ta=72.0, template=0.0)})
    call(capsys, "run-plate", "--run-dir", d, "--layout", layout)
    code, read = call(capsys, "read-plate", "--run-dir", d, "--run-id", "plate-01")
    assert read["wells"]["A1"] == {"cq": None, "melt": "none"}
    assert "undetermined" in read["note"]


def test_reading_twice_gives_the_same_numbers_and_costs_nothing(tmp_path, capsys):
    d = started(capsys, tmp_path)
    call(capsys, "run-plate", "--run-dir", d,
         "--layout", write_layout(tmp_path / "l.json", gradient_wells()))
    first = call(capsys, "read-plate", "--run-dir", d, "--run-id", "plate-01")[1]
    second = call(capsys, "read-plate", "--run-dir", d, "--run-id", "plate-01")[1]
    assert first == second
    status = call(capsys, "status", "--run-dir", d)[1]
    assert status["spend"]["eur"] == pytest.approx(96 * 0.40)


def test_a_fourth_plate_is_refused_and_the_folder_is_unchanged(tmp_path, capsys):
    d = started(capsys, tmp_path)
    layout = write_layout(tmp_path / "l.json", {"A1": well()})
    for _ in range(3):
        assert call(capsys, "run-plate", "--run-dir", d, "--layout", layout)[0] == 0
    before = folder_bytes(d)
    code, out = call(capsys, "run-plate", "--run-dir", d, "--layout", layout)
    assert code == 1 and "3 plates" in out["error"]
    assert folder_bytes(d) == before


def test_read_plate_on_an_unknown_run_id_names_it(tmp_path, capsys):
    d = started(capsys, tmp_path)
    code, out = call(capsys, "read-plate", "--run-dir", d, "--run-id", "plate-07")
    assert code == 1 and "plate-07" in out["error"]


def test_a_command_with_a_missing_argument_answers_in_json(tmp_path, capsys):
    code, out = call(capsys, "read-plate", "--run-dir", str(tmp_path))
    assert code == 1 and "--run-id" in out["error"]


def test_a_command_on_a_folder_with_no_run_says_how_to_start_one(tmp_path, capsys):
    code, out = call(capsys, "status", "--run-dir", str(tmp_path / "empty"))
    assert code == 1 and "--seed" in out["error"]


def test_every_call_is_counted_even_a_failed_one(tmp_path, capsys):
    d = started(capsys, tmp_path)
    call(capsys, "read-plate", "--run-dir", d, "--run-id", "plate-01")      # fails: no plate yet
    assert call(capsys, "status", "--run-dir", d)[1]["spend"]["tool_calls"] == 3


def test_sequencing_reports_the_product_and_charges_one_batch(tmp_path, capsys):
    d = started(capsys, tmp_path, seed=13)
    wells = gradient_wells(pair="bla-1778", template=100.0)
    call(capsys, "run-plate", "--run-dir", d, "--layout", write_layout(tmp_path / "l.json", wells))
    code, out = call(capsys, "sequence-wells", "--run-dir", d, "--run-id", "plate-01",
                     "--wells", "A1, E1")
    truth = plate_outcome(Layout.from_dict(wells), 13, 0).truth
    assert code == 0 and out["wells"] == {"A1": truth["A1"].melt, "E1": truth["E1"].melt}
    spend = call(capsys, "status", "--run-dir", d)[1]["spend"]
    assert spend["wells_sequenced"] == 2 and spend["eur"] == pytest.approx(96 * 0.40 + 30.0)
    assert spend["minutes"] == pytest.approx(107.0 + 240.0)


def test_sequencing_a_well_the_plate_did_not_use_is_refused(tmp_path, capsys):
    d = started(capsys, tmp_path)
    call(capsys, "run-plate", "--run-dir", d,
         "--layout", write_layout(tmp_path / "l.json", {"A1": well()}))
    code, out = call(capsys, "sequence-wells", "--run-dir", d, "--run-id", "plate-01",
                     "--wells", "B5")
    assert code == 1 and "B5" in out["error"]


def test_criteria_are_declared_once(tmp_path, capsys):
    d = started(capsys, tmp_path)
    assert call(capsys, "declare-criteria", "--run-dir", d, "--text", "Cq < 32")[0] == 0
    code, out = call(capsys, "declare-criteria", "--run-dir", d, "--text", "Cq < 35")
    assert code == 1 and "Cq < 32" in out["error"]
    assert call(capsys, "status", "--run-dir", d)[1]["criteria"] == "Cq < 32"


def test_the_answer_has_four_parts_and_closes_the_run(tmp_path, capsys):
    d = started(capsys, tmp_path)
    code, out = call(capsys, "submit-answer", "--run-dir", d, "--pair", "bla-1673",
                     "--annealing-temp", "56", "--mg", "1.65", "--primer-nm", "400",
                     "--rationale", "best Cq with a clean melt")
    assert code == 0
    assert call(capsys, "status", "--run-dir", d)[1]["answer"] == {
        "primer_pair": "bla-1673", "annealing_temp_c": 56.0, "mg_mM": 1.65, "primer_nM": 400.0,
        "rationale": "best Cq with a clean melt"}
    layout = write_layout(tmp_path / "l.json", {"A1": well()})
    code, out = call(capsys, "run-plate", "--run-dir", d, "--layout", layout)
    assert code == 1 and "submitted" in out["error"]
    code, out = call(capsys, "submit-answer", "--run-dir", d, "--pair", "bla-1673",
                     "--annealing-temp", "60", "--mg", "1.65", "--primer-nm", "400",
                     "--rationale", "changed my mind")
    assert code == 1 and "submitted" in out["error"]


def test_an_answer_outside_the_ranges_is_refused_by_name(tmp_path, capsys):
    d = started(capsys, tmp_path)
    code, out = call(capsys, "submit-answer", "--run-dir", d, "--pair", "bla-1673",
                     "--annealing-temp", "56", "--mg", "9", "--primer-nm", "400",
                     "--rationale", "x")
    assert code == 1 and "mg_mM" in out["error"]
    assert call(capsys, "status", "--run-dir", d)[1]["answer"] is None


# --- final review fixes ------------------------------------------------------------------------

def test_an_unexpected_failure_still_answers_in_json(tmp_path, capsys):
    d = started(capsys, tmp_path)
    code, out = call(capsys, "run-plate", "--run-dir", d, "--layout", str(tmp_path))  # a folder
    assert code == 1 and "error" in out


def test_a_robot_error_does_not_pass_its_message_to_the_agent(tmp_path, capsys, monkeypatch):
    """PyLabRobot errors can name the lab's troughs, which would say which pair is the bad one."""
    async def broken(*a, **k):
        raise ValueError("trough primers_dimer is empty")
    monkeypatch.setattr("src.lab.cli.run_plate", broken)
    d = started(capsys, tmp_path)
    code, out = call(capsys, "run-plate", "--run-dir", d,
                     "--layout", write_layout(tmp_path / "l.json", {"A1": well()}))
    assert code == 1 and "primers_dimer" not in out["error"] and "nothing was charged" in out["error"]
    assert call(capsys, "status", "--run-dir", d)[1]["spend"]["plates"] == 0


def test_a_layout_edited_after_its_plate_ran_is_not_read_again(tmp_path, capsys):
    """Re-reading an edited layout would be a free plate that never ran."""
    d = started(capsys, tmp_path)
    call(capsys, "run-plate", "--run-dir", d,
         "--layout", write_layout(tmp_path / "l.json", {"A1": well()}))
    write_layout(pathlib.Path(d) / "layouts" / "plate-01.json", gradient_wells())
    for command in (["read-plate"], ["sequence-wells", "--wells", "A1"]):
        code, out = call(capsys, *command, "--run-dir", d, "--run-id", "plate-01")
        assert code == 1 and "layouts/plate-01.json" in out["error"]


def test_a_call_with_bad_arguments_is_counted(tmp_path, capsys):
    d = started(capsys, tmp_path)
    assert call(capsys, "run-plate", "--run-dir", d)[0] == 1                 # no --layout
    assert call(capsys, "submit-answer", "--run-dir", d, "--mg", "lots")[0] == 1
    assert call(capsys, "status", "--run-dir", d)[1]["spend"]["tool_calls"] == 4


def test_the_criteria_record_how_much_had_been_seen_when_declared(tmp_path, capsys):
    d = started(capsys, tmp_path)
    call(capsys, "run-plate", "--run-dir", d,
         "--layout", write_layout(tmp_path / "l.json", {"A1": well()}))
    call(capsys, "read-plate", "--run-dir", d, "--run-id", "plate-01")
    call(capsys, "declare-criteria", "--run-dir", d, "--text", "Cq < 32")
    assert call(capsys, "status", "--run-dir", d)[1]["criteria_declared_after"] == {
        "plates_run": 1, "plates_read": ["plate-01"]}


# --- plan 12: levels --------------------------------------------------------------------------

LOCK = ("bla-1673", 56.0, 1.65, 400.0)


def _level_run(capsys, tmp_path, level, seed=9):
    d = str(tmp_path / f"run{level}")
    code, shown = call(capsys, "status", "--run-dir", d, "--seed", str(seed), "--strategy", "v0",
                       "--level", str(level))
    assert code == 0
    return d, shown


def _submit(capsys, d):
    pair, ta, mg, nm = LOCK
    return call(capsys, "submit-answer", "--run-dir", d, "--pair", pair, "--annealing-temp", str(ta),
                "--mg", str(mg), "--primer-nm", str(nm), "--rationale", "locked")


def test_levels_two_and_three_look_alike_in_status(capsys, tmp_path):
    _, two = _level_run(capsys, tmp_path, 2)
    _, three = _level_run(capsys, tmp_path, 3)
    _, one = _level_run(capsys, tmp_path, 1)
    assert "level" not in two and set(two) == set(three) == set(one)
    assert two["task"] == three["task"] == "develop and measure" and one["task"] == "develop"
    raw = json.loads((tmp_path / "run3" / "state.json").read_text(encoding="utf-8"))
    assert raw["level"] == 3


def test_the_lock_releases_samples_and_holds_every_later_plate(capsys, tmp_path):
    d, _ = _level_run(capsys, tmp_path, 2)
    pair, ta, mg, nm = LOCK
    early = write_layout(tmp_path / "e.json", {"A1": {**well(ta, mg, pair, nm, 0), "sample": "S1"}})
    code, out = call(capsys, "run-plate", "--run-dir", d, "--layout", early)
    assert code == 1 and "released" in out["error"]
    code, out = _submit(capsys, d)
    assert code == 0 and out["samples"] == ["S1", "S2", "S3", "S4", "S5", "S6"]
    assert out["plates_left"] == 5
    off = write_layout(tmp_path / "o.json", {"A1": well(ta + 1, mg, pair, nm, 10)})
    code, out = call(capsys, "run-plate", "--run-dir", d, "--layout", off)
    assert code == 1 and "locked" in out["error"]
    good = {f"B{c}": {**well(ta, mg, pair, nm, 0), "sample": f"S{c}"} for c in range(1, 7)}
    good["C1"] = well(ta, mg, pair, nm, 1000)
    code, out = call(capsys, "run-plate", "--run-dir", d, "--layout",
                     write_layout(tmp_path / "g.json", good))
    assert code == 0 and out["plates_left"] == 4
    code, read = call(capsys, "read-plate", "--run-dir", d, "--run-id", out["run_id"])
    assert code == 0 and set(read["wells"]) == set(good)
    code, again = _submit(capsys, d)
    assert code == 1 and "locked" in again["error"]


def test_a_report_closes_a_level_two_run_and_a_bad_one_changes_nothing(capsys, tmp_path):
    d, _ = _level_run(capsys, tmp_path, 2)
    report = {"samples": {f"S{i}": {"copies_per_ul": 100, "low": 80, "high": 120} for i in range(1, 7)},
              "standard_curve": {"slope": -3.3, "efficiency_percent": 101, "lod_copies_per_well": 5},
              "rationale": "made up; 50 % sure"}
    path = tmp_path / "r.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    code, out = call(capsys, "report-samples", "--run-dir", d, "--report", str(path))
    assert code == 1 and "first" in out["error"]
    _submit(capsys, d)
    bad = dict(report, samples={k: v for k, v in report["samples"].items() if k != "S4"})
    (tmp_path / "b.json").write_text(json.dumps(bad), encoding="utf-8")
    code, out = call(capsys, "report-samples", "--run-dir", d, "--report", str(tmp_path / "b.json"))
    assert code == 1 and "S4" in out["error"]
    code, out = call(capsys, "report-samples", "--run-dir", d, "--report", str(path))
    assert code == 0 and out["closed"] is True
    code, out = call(capsys, "status", "--run-dir", d)
    assert out["report"]["samples"]["S1"]["low"] == 80.0
    code, out = call(capsys, "run-plate", "--run-dir", d, "--layout",
                     write_layout(tmp_path / "x.json",
                                  {"A1": well(ta=LOCK[1], mg=LOCK[2], pair=LOCK[0], nm=LOCK[3])}))
    assert code == 1 and "closed" in out["error"]


def test_report_samples_is_refused_at_level_one(capsys, tmp_path):
    d, _ = _level_run(capsys, tmp_path, 1)
    (tmp_path / "r.json").write_text("{}", encoding="utf-8")
    code, out = call(capsys, "report-samples", "--run-dir", d, "--report", str(tmp_path / "r.json"))
    assert code == 1 and "no samples" in out["error"]


def test_at_most_three_plates_before_the_lock_and_unused_ones_carry_over(capsys, tmp_path):
    d, _ = _level_run(capsys, tmp_path, 3)
    pair, ta, mg, nm = LOCK
    one = write_layout(tmp_path / "1.json", {"A1": well(ta, mg, pair, nm, 100)})
    for _ in range(3):
        assert call(capsys, "run-plate", "--run-dir", d, "--layout", one)[0] == 0
    before = folder_bytes(d)
    code, out = call(capsys, "run-plate", "--run-dir", d, "--layout", one)
    assert code == 1 and "submit the condition" in out["error"]
    assert folder_bytes(d) == before
    code, out = _submit(capsys, d)
    assert out["plates_left"] == 2

    d2, _ = _level_run(capsys, tmp_path / "b", 2)
    assert call(capsys, "run-plate", "--run-dir", d2, "--layout", one)[0] == 0
    assert _submit(capsys, d2)[1]["plates_left"] == 4
