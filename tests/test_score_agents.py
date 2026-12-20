"""Scoring agent run roots (plan 12, Task 8): src/scoring/agents.py, on fake run roots."""
import json

from src.lab.samples import sample_set
from src.lab.truth import true_optimum
from src.scoring.agents import load_runs, main, render
from src.scoring.quant import QUANT_MIN, true_efficiency

SPEND = {"plates": 3, "wells": 204, "wells_sequenced": 0, "eur": 81.6, "minutes": 307.9,
         "tool_calls": 9}


def _answer():
    o = true_optimum("bla-1673")
    return {"primer_pair": "bla-1673", "annealing_temp_c": o.annealing_temp_c, "mg_mM": o.mg_mM,
            "primer_nM": o.primer_nM, "rationale": "made up"}


def _true_report(seed, level):
    a = _answer()
    samples = {}
    for name, s in sample_set(seed, level).items():
        t = s.copies_per_ul
        samples[name] = ({"copies_per_ul": t, "low": t / 1.5, "high": t * 1.5} if t >= QUANT_MIN
                         else {"below": 3.0})
    eff = 100 * true_efficiency((a["primer_pair"], a["annealing_temp_c"], a["mg_mM"], a["primer_nM"]))
    return {"samples": samples,
            "standard_curve": {"slope": -3.35, "efficiency_percent": eff, "lod_copies_per_well": None},
            "rationale": "made up"}


def _run(root, name, record, state):
    (root / name / "control").mkdir(parents=True)
    (root / name / "lab").mkdir(parents=True)
    (root / name / "control" / "record.json").write_text(json.dumps(record), encoding="utf-8")
    (root / name / "lab" / "state.json").write_text(json.dumps(state), encoding="utf-8")


def _fake_root(tmp_path):
    root = tmp_path / "runs"
    # level 1, answered; no "level" key at all (a run from before plan 12)
    _run(root, "v0-seed0-20261219-144935",
         {"version": "v0", "seed": 0, "model": "sonnet", "outcome": "answered", "voided": False},
         {"seed": 0, "strategy": "v0", "answer": _answer(), "spend": SPEND})
    # level 2, reported from the true samples
    _run(root, "v1-seed4-20261220-101500",
         {"version": "v1", "seed": 4, "model": "sonnet", "outcome": "reported", "voided": False,
          "level": 2},
         {"seed": 4, "strategy": "v1", "level": 2, "answer": _answer(), "spend": SPEND,
          "samples": ["S1", "S2", "S3", "S4", "S5", "S6"], "report": _true_report(4, 2)})
    # voided: listed, never scored
    _run(root, "v3-seed1-20261220-110000",
         {"version": "v3", "seed": 1, "model": "opus", "outcome": "voided", "voided": True,
          "level": 3},
         {"seed": 1, "strategy": "v3", "level": 3, "answer": None, "spend": SPEND, "report": None})
    # not a run root: no record.json
    (root / "probe-v0-1" / "lab").mkdir(parents=True)
    return root


def _lines(text, start):
    return [l for l in text.splitlines() if l.startswith(start)]


def test_load_runs_reads_every_run_root_and_defaults_the_level(tmp_path):
    runs = load_runs(_fake_root(tmp_path))
    assert [r.folder for r in runs] == ["v0-seed0-20261219-144935", "v1-seed4-20261220-101500",
                                        "v3-seed1-20261220-110000"]
    assert [r.level for r in runs] == [1, 2, 3]
    assert [r.voided for r in runs] == [False, False, True]
    assert runs[0].answer == ("bla-1673",) + tuple(_answer()[k] for k in
                                                    ("annealing_temp_c", "mg_mM", "primer_nM"))
    assert runs[2].answer is None


def test_the_tables_score_development_and_measurement(tmp_path):
    text = render(_fake_root(tmp_path))
    assert "## Level 1" in text and "## Level 2" in text
    assert "## Level 3" not in text                        # its only run is voided
    level1 = text[text.index("## Level 1"):text.index("## Level 2")]
    level2 = text[text.index("## Level 2"):text.index("## Voided")]
    assert "median regret" in level1 and "median interval score" not in level1
    assert "median regret" in level2 and "median interval score" in level2
    dev = [l for l in _lines(level1, "| v0 ")]
    assert dev and "| 1 | 100% |" in dev[0]                 # one run, a success
    quant = [l for l in _lines(level2, "| v1 ") if "/ 6" in l]
    assert quant and "| 1 | 100% | 6.0 / 6 |" in quant[0]


def test_the_per_run_lines_and_the_voided_list(tmp_path):
    text = render(_fake_root(tmp_path))
    v0 = _lines(text, "| v0-seed0-20261219-144935 ")
    v1 = _lines(text, "| v1-seed4-20261220-101500 ")
    assert len(v0) == 1 and len(v1) == 1
    v0_cells = [c.strip() for c in v0[0].strip("|").split("|")]
    v1_cells = [c.strip() for c in v1[0].strip("|").split("|")]
    assert v0_cells[:6] == ["v0-seed0-20261219-144935", "v0", "sonnet", "0", "1", "answered"]
    assert v0_cells[6] == "0.00" and v0_cells[7] == "yes" and v0_cells[8] == "—"
    assert v1_cells[:6] == ["v1-seed4-20261220-101500", "v1", "sonnet", "4", "2", "reported"]
    assert v1_cells[8] == "6/6"
    voided = text[text.index("## Voided"):]
    assert "v3-seed1-20261220-110000" in voided and "| v3 " not in text[:text.index("## Voided")]


def test_main_writes_the_file_and_prints_it(tmp_path, capsys):
    out = tmp_path / "out" / "agents.md"
    main([str(_fake_root(tmp_path))], out=out)
    written = out.read_text(encoding="utf-8")
    assert "## Level 2" in written
    assert written.strip() in capsys.readouterr().out


def test_an_empty_root_says_so(tmp_path):
    (tmp_path / "empty").mkdir()
    assert "No agent runs" in render(tmp_path / "empty")
