"""The four instruction files and the round prompt."""

import subprocess

import pytest

from src.agent.runner import AGENTS, build_prompt
from src.agent.workspace import make_workspace
from src.lab.recipe import PRIMER_PAIR_NAMES

VERSIONS = ["v0", "v1", "v2", "v3"]
FORBIDDEN = ["specificity cliff", "dimer-prone", "evaporat", "drift", "1.75", "optimum is",
             "the answer is", "3' ends", "pair with each other"]
COMMANDS = ["status", "run-plate", "read-plate", "sequence-wells", "declare-criteria",
            "submit-answer"]


def _text(version):
    return (AGENTS / f"{version}.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("version", VERSIONS)
def test_no_version_file_gives_the_answer_away(version):
    text = _text(version).lower()
    for phrase in FORBIDDEN:
        assert phrase not in text, (version, phrase)


def test_the_versions_are_cumulative():
    texts = {v: " ".join(_text(v).lower().split()) for v in VERSIONS}
    assert len(texts["v0"]) < len(texts["v1"]) < len(texts["v2"]) < len(texts["v3"])
    assert "declare-criteria" in texts["v0"]            # a command, described without advice
    assert "before the first" not in texts["v1"]
    assert "before the first" in texts["v2"]
    assert "scratch" in texts["v3"] and "scratch" not in texts["v2"]
    assert "py.cmd" in texts["v3"] and "py.cmd" not in texts["v2"]


@pytest.mark.parametrize("older,newer", list(zip(VERSIONS, VERSIONS[1:])))
def test_each_version_contains_the_one_before_it(older, newer):
    newer_lines = set(_text(newer).splitlines())
    missing = [l for l in _text(older).splitlines() if l.strip() and l not in newer_lines]
    assert missing == []


def test_v0_names_both_pairs_and_every_command():
    text = _text("v0")
    for name in PRIMER_PAIR_NAMES:
        assert name in text
    for command in COMMANDS:
        assert f"./lab.cmd {command}" in text


def test_v0_tells_the_agent_which_characters_to_avoid_in_text():
    text = _text("v0")
    assert "percent" in text and "--rationale" in text


def _started(tmp_path, version):
    paths = make_workspace(version, tmp_path / "run")
    done = subprocess.run(["cmd", "/c", ".\\lab.cmd", "status", "--seed", "1", "--strategy", version],
                          cwd=paths.workspace, capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr
    return paths


def test_the_prompt_carries_the_version_and_the_state(tmp_path):
    paths = _started(tmp_path, "v1")
    first = build_prompt("v1", paths, 1)
    assert _text("v1") in first
    assert "run-plate" in first and '"plates_left": 3' in first and "layouts" in first
    assert "fresh session" not in first
    second = build_prompt("v1", paths, 2)
    assert "fresh session" in second and "notes.md" in second


def test_the_prompt_lists_the_files_and_copes_with_no_run(tmp_path):
    paths = make_workspace("v0", tmp_path / "run")
    (paths.workspace / "notes.md").write_text("x", encoding="utf-8")
    (paths.workspace / "layouts" / "a.json").write_text("{}", encoding="utf-8")
    prompt = build_prompt("v0", paths, 1)
    assert "not started" in prompt
    assert "notes.md" in prompt and "layouts/a.json" in prompt


# --- the examples must not point at the answer --------------------------------------------------

def _example_conditions():
    import json
    import re
    for version in VERSIONS:
        for block in re.findall(r"```json\n(.*?)```", _text(version), re.S):
            for well, recipe in json.loads(block)["wells"].items():
                yield version, well, recipe


def test_layout_examples_are_far_from_each_pairs_best_conditions():
    # Chosen check: no helper gives a Cq margin, so each example differs from true_optimum(pair)
    # by at least 5 C in Ta, or 1.0 mM in Mg, or 150 nM in primer.
    from src.lab.truth import true_optimum
    examples = list(_example_conditions())
    assert examples
    pairs = {r["primer_pair"] for _, _, r in examples}
    assert pairs == set(PRIMER_PAIR_NAMES)               # both pairs, symmetrically
    for version, well, r in examples:
        best = true_optimum(r["primer_pair"])
        far = (abs(r["annealing_temp_c"] - best.annealing_temp_c) >= 5.0
               or abs(r["mg_mM"] - best.mg_mM) >= 1.0
               or abs(r["primer_nM"] - best.primer_nM) >= 150)
        assert far, (version, well, r)


def test_both_pairs_have_template_and_no_template_example_wells_alike():
    for pair in PRIMER_PAIR_NAMES:
        copies = {r["template_copies"] for _, _, r in _example_conditions()
                  if r["primer_pair"] == pair}
        assert 0 in copies and any(c > 0 for c in copies)


@pytest.mark.parametrize("version", VERSIONS)
def test_the_submit_example_names_no_pair(version):
    for line in _text(version).splitlines():
        if "submit-answer" in line:
            assert "--pair bla-" not in line


def test_the_prompt_shows_the_status_view_not_the_raw_state(tmp_path):
    import json
    import re
    paths = _started(tmp_path, "v0")
    layout = {"wells": {f"A{i}": {"annealing_temp_c": 66.0, "mg_mM": 4.0,
                                  "primer_pair": "bla-1673", "primer_nM": 150,
                                  "template_copies": 10000, "cycles": 35}
                        for i in range(1, 13)}}
    (paths.workspace / "layouts" / "a.json").write_text(json.dumps(layout), encoding="utf-8")

    def lab(*args):
        done = subprocess.run(["cmd", "/c", ".\\lab.cmd", *args], cwd=paths.workspace,
                              capture_output=True, text=True)
        assert done.returncode == 0, done.stdout
        return json.loads(done.stdout)

    lab("run-plate", "--layout", "layouts/a.json")
    lab("read-plate", "--run-id", "plate-01")
    prompt = build_prompt("v0", paths, 1)
    where = prompt.split("Where you are")[1]
    assert '"read"' in where and '"measurements"' not in where
    shown = json.loads(re.search(r"```json\n(\{.*?\n\})\n```", where, re.S).group(1))
    assert set(shown) == set(lab("status"))
    assert shown["read"] == ["plate-01"]
