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


# --- the launcher and the runner ------------------------------------------------------------------

import json
import os
import sys
import time
from pathlib import Path

from src.agent.launch import ClaudeNotFound, claude_command, find_claude, session_env
from src.agent.runner import run_agent, run_is_over
from src.agent.workspace import PROJECT

FAKE = Path(__file__).with_name("fake_claude.py")


def _fake_exe(tmp_path, mode, monkeypatch):
    monkeypatch.setenv("FAKE_CLAUDE_MODE", mode)
    exe = tmp_path / "fake_claude.cmd"
    exe.write_bytes(f'@echo off\r\n"{PROJECT / ".venv" / "Scripts" / "python.exe"}" "{FAKE}" %*\r\n'
                    .encode())
    return exe


def _run(tmp_path, monkeypatch, mode, version="v0", **kw):
    root = run_agent(version, seed=1, runs_root=tmp_path / "runs",
                     claude=_fake_exe(tmp_path, mode, monkeypatch), **kw)
    return root, json.loads((root / "control" / "record.json").read_text(encoding="utf-8"))


def _extension(home, version):
    exe = (home / ".vscode" / "extensions" / f"anthropic.claude-code-{version}-win32-x64"
           / "resources" / "native-binary" / "claude.exe")
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"")
    return exe


def test_find_claude_takes_the_newest_extension_version(tmp_path, monkeypatch):
    monkeypatch.delenv("CLAUDE_EXE", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    _extension(tmp_path, "2.1.9")
    newest = _extension(tmp_path, "2.1.10")
    assert find_claude() == newest


def test_find_claude_prefers_the_environment_variable(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_EXE", str(tmp_path / "mine.exe"))
    assert find_claude() == tmp_path / "mine.exe"


def test_find_claude_names_where_it_looked(tmp_path, monkeypatch):
    monkeypatch.delenv("CLAUDE_EXE", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(ClaudeNotFound) as err:
        find_claude()
    assert "CLAUDE_EXE" in str(err.value) and ".vscode" in str(err.value)


def test_the_sealed_command_has_every_lock(tmp_path):
    paths = make_workspace("v0", tmp_path / "run")
    assert claude_command(Path("claude.exe"), paths, "sonnet") == [
        "claude.exe", "-p", "--model", "sonnet", "--restricted", "--tools", "Bash,Read,Write",
        "--settings", str(paths.settings), "--strict-mcp-config", "--disable-slash-commands",
        "--permission-mode", "dontAsk", "--output-format", "stream-json", "--verbose",
        "--no-session-persistence"]


def test_the_session_environment_is_cleaned():
    here = str(PROJECT)
    base = {"VIRTUAL_ENV": here, "PWD": here, "OLDPWD": here, "PYTHONPATH": here, "PYTHONHOME": "x",
            "USERPROFILE": "C:\\Users\\x", "PATH": os.pathsep.join(
                ["C:\\Windows", here + "\\.venv\\Scripts", here.lower().replace("\\", "/"),
                 "C:\\Tools"])}
    base.update(CLAUDECODE="1", CLAUDE_CODE_SESSION_ID="x", Claude_Effort="high",
                ANTHROPIC_API_KEY="k", anthropic_base_url="u",
                MCP_CONNECTION_NONBLOCKING="1", CLAUDE_CODE_GIT_BASH_PATH="C:\\Git\\bash.exe")
    env = session_env(base)
    assert sorted(k for k in env if k.upper().startswith(("CLAUDE", "MCP_", "ANTHROPIC_"))) == [
        "CLAUDE_CODE_GIT_BASH_PATH"]
    for name in ("VIRTUAL_ENV", "PWD", "OLDPWD", "PYTHONPATH", "PYTHONHOME"):
        assert name not in env
    assert env["USERPROFILE"] == "C:\\Users\\x"
    assert env["PATH"].split(os.pathsep) == ["C:\\Windows", "C:\\Tools"]
    assert "PYTHONPATH" in base                          # the input is left alone


def test_a_run_that_answers_stops_after_one_round(tmp_path, monkeypatch):
    root, rec = _run(tmp_path, monkeypatch, "answer")
    assert rec["outcome"] == "answered" and len(rec["rounds"]) == 1
    assert rec["rounds"][0]["exit_code"] == 0 and not rec["rounds"][0]["timed_out"]
    assert (root / "control" / "prompts" / "round-01.md").exists()
    assert (root / "control" / "transcripts" / "round-01.jsonl").exists()
    assert rec["spend"]["plates"] == 1 and "bla-1673" in json.dumps(rec["answer"])
    assert rec["claude_version"].startswith("0.0.0") and rec["model"] == "sonnet"
    assert run_is_over(root / "lab")
    assert "round 1" in (root / "control" / "prompts" / "round-01.md").read_text(encoding="utf-8")


def test_a_run_with_no_answer_ends_after_its_rounds(tmp_path, monkeypatch):
    root, rec = _run(tmp_path, monkeypatch, "idle", rounds=2)
    assert rec["outcome"] == "no answer" and len(rec["rounds"]) == 2
    assert rec["answer"] is None and not run_is_over(root / "lab")


def test_a_sneaky_scratch_file_voids_the_run(tmp_path, monkeypatch):
    root, rec = _run(tmp_path, monkeypatch, "sneak", version="v3", rounds=3)
    assert rec["outcome"] == "voided" and rec["voided"] is True and len(rec["rounds"]) == 1
    assert any("peek.py" in line for line in rec["rounds"][0]["audit"])


def test_the_runner_does_not_count_against_the_agent(tmp_path, monkeypatch):
    root, rec = _run(tmp_path, monkeypatch, "idle", rounds=2)
    assert rec["spend"]["tool_calls"] == 1
    assert "tool call" in rec["start_note"]


def test_a_transcript_hit_voids_the_run(tmp_path, monkeypatch):
    root, rec = _run(tmp_path, monkeypatch, "sneak_transcript", version="v3", rounds=3)
    assert rec["outcome"] == "voided" and len(rec["rounds"]) == 1
    assert any("round-01.jsonl" in line and "Write" in line for line in rec["rounds"][0]["audit"])
    assert not (root / "workspace" / "scratch" / "x.py").exists()


def _gone(pid):
    shown = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True,
                           text=True).stdout
    return "python" not in shown.lower()


@pytest.mark.parametrize("mode", ["hang", "stall"])
def test_a_stopped_round_leaves_no_process_behind(tmp_path, monkeypatch, mode):
    began = time.time()
    root, rec = _run(tmp_path, monkeypatch, mode, rounds=1, round_minutes=0.05)
    assert time.time() - began < 60
    assert rec["rounds"][0]["timed_out"] is True and rec["outcome"] == "no answer"
    pid = int((root / "workspace" / "fake.pid").read_text())
    assert _gone(pid)


def test_a_background_child_does_not_outlive_the_round(tmp_path, monkeypatch):
    root, rec = _run(tmp_path, monkeypatch, "spawn", rounds=1)
    assert rec["rounds"][0]["exit_code"] == 0
    assert _gone(int((root / "workspace" / "child.pid").read_text()))


def test_a_crash_leaves_a_readable_record(tmp_path, monkeypatch):
    from src.agent import runner

    def boom(*a, **k):
        raise KeyboardInterrupt
    monkeypatch.setattr(runner, "_run_round", boom)
    with pytest.raises(KeyboardInterrupt):
        run_agent("v0", seed=1, runs_root=tmp_path / "runs", claude=_fake_exe(tmp_path, "idle",
                                                                              monkeypatch))
    rec = json.loads(next((tmp_path / "runs").glob("*/control/record.json")).read_text("utf-8"))
    assert rec["outcome"] == "crashed" and rec["ended"]


def test_a_missing_job_object_is_recorded_and_the_tree_still_ends(tmp_path, monkeypatch):
    from src.agent import runner
    monkeypatch.setattr(runner, "_assign_job", lambda kernel, job, proc: False)
    root, rec = _run(tmp_path, monkeypatch, "hang", rounds=1, round_minutes=0.05)
    first = rec["rounds"][0]
    assert first["timed_out"] is True and first["job"] is False
    assert "AssignProcessToJobObject" in first["job_error"]
    assert _gone(int((root / "workspace" / "fake.pid").read_text()))


def test_a_normal_round_records_that_it_ran_in_a_job(tmp_path, monkeypatch):
    root, rec = _run(tmp_path, monkeypatch, "idle", rounds=1)
    assert rec["rounds"][0]["job"] is True and rec["rounds"][0]["job_error"] is None


def test_a_failed_session_is_not_recorded_as_no_answer(tmp_path, monkeypatch):
    root, rec = _run(tmp_path, monkeypatch, "fail", rounds=3)
    assert rec["outcome"] == "session failed" and len(rec["rounds"]) == 1
    first = rec["rounds"][0]
    assert first["exit_code"] == 1 and first["is_error"] is True
    assert first["subtype"] == "error_during_execution" and first["num_turns"] == 0
    assert rec["session_failed"] is True and rec["voided"] is False


def test_the_final_result_event_is_recorded(tmp_path, monkeypatch):
    root, rec = _run(tmp_path, monkeypatch, "answer")
    first = rec["rounds"][0]
    assert first["num_turns"] == 7 and first["is_error"] is False and first["subtype"] == "success"
    assert first["total_cost_usd"] == 0.0123 and first["usage"]["output_tokens"] == 22
    assert first["model"] == "fake-model-1"
    assert rec["session_failed"] is False


def test_a_round_with_no_result_event_stores_nothing_invented(tmp_path, monkeypatch):
    root, rec = _run(tmp_path, monkeypatch, "hang", rounds=1, round_minutes=0.05)
    first = rec["rounds"][0]
    assert first["num_turns"] is None and first["is_error"] is None and first["usage"] is None
    assert rec["outcome"] == "no answer"                  # a timeout is not a failed session


def test_the_record_names_the_project_commit_and_whether_it_was_dirty(tmp_path, monkeypatch):
    root, rec = _run(tmp_path, monkeypatch, "idle", rounds=1)
    assert len(rec["project_commit"]) == 40 or rec["project_commit"] == "unknown"
    assert isinstance(rec["project_dirty"], bool) or rec["project_dirty"] is None


def test_the_commit_is_unknown_when_git_fails(tmp_path, monkeypatch):
    from src.agent import runner
    monkeypatch.setattr(runner, "_git", lambda *a: None)
    root, rec = _run(tmp_path, monkeypatch, "idle", rounds=1)
    assert rec["project_commit"] == "unknown" and rec["project_dirty"] is None


def test_a_failed_lab_start_is_recorded_before_it_raises(tmp_path, monkeypatch):
    from src.agent import runner
    real = subprocess.run

    def broken(cmd, *a, **k):
        if cmd[:3] == ["cmd", "/c", ".\\lab.cmd"]:
            return subprocess.CompletedProcess(cmd, 1, "", "no lab today")
        return real(cmd, *a, **k)
    monkeypatch.setattr(runner.subprocess, "run", broken)
    with pytest.raises(RuntimeError):
        run_agent("v0", seed=1, runs_root=tmp_path / "runs",
                  claude=_fake_exe(tmp_path, "idle", monkeypatch))
    rec = json.loads(next((tmp_path / "runs").glob("*/control/record.json")).read_text("utf-8"))
    assert rec["outcome"] == "start failed" and rec["ended"]


def test_a_job_object_exception_still_ends_the_tree(tmp_path, monkeypatch):
    from src.agent import runner
    monkeypatch.setattr(runner, "_kernel", lambda: (_ for _ in ()).throw(RuntimeError("odd")))
    root, rec = _run(tmp_path, monkeypatch, "hang", rounds=1, round_minutes=0.05)
    first = rec["rounds"][0]
    assert first["job"] is False and "odd" in first["job_error"]
    assert _gone(int((root / "workspace" / "fake.pid").read_text()))


def test_a_bad_file_name_voids_the_run_and_warnings_do_not(tmp_path, monkeypatch):
    root, rec = _run(tmp_path, monkeypatch, "glob", rounds=2)
    assert rec["outcome"] == "voided" and len(rec["rounds"]) == 1
    assert any("z&ver&" in line for line in rec["rounds"][0]["audit"])


def test_warnings_are_recorded_and_never_void(tmp_path, monkeypatch):
    monkeypatch.setattr("src.agent.runner.warnings_workspace", lambda paths, version: ["x.py mentions '__file__'"])
    root, rec = _run(tmp_path, monkeypatch, "answer", version="v3")
    assert rec["outcome"] == "answered" and rec["voided"] is False
    assert rec["rounds"][0]["warnings"] == ["x.py mentions '__file__'"]


def test_two_runs_started_in_the_same_second_get_their_own_folders(tmp_path, monkeypatch):
    from src.agent import runner

    class Frozen(runner.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 20, 12, 0, 0)
    monkeypatch.setattr(runner, "datetime", Frozen)
    exe = _fake_exe(tmp_path, "idle", monkeypatch)
    first = run_agent("v0", seed=1, runs_root=tmp_path / "runs", claude=exe, rounds=1)
    second = run_agent("v0", seed=1, runs_root=tmp_path / "runs", claude=exe, rounds=1)
    assert first != second and second.name == first.name + "-2"


def test_the_command_line_offers_exactly_the_workspace_versions():
    import argparse
    from src.agent import runner
    from src.agent.workspace import VERSIONS
    captured = {}
    real = argparse.ArgumentParser.add_argument

    def spy(self, *args, **kw):
        if "--version" in args:
            captured["choices"] = kw.get("choices")
        return real(self, *args, **kw)
    import unittest.mock
    with unittest.mock.patch.object(argparse.ArgumentParser, "add_argument", spy):
        with pytest.raises(SystemExit):
            runner.main(["--help"])
    assert list(captured["choices"]) == list(VERSIONS)
