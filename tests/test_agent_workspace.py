"""The sealed run root: its folders, launchers, settings and audit."""

import json
import subprocess

import pytest

from src.agent.workspace import PROJECT, VERSIONS, WorkspaceError, audit_workspace, make_workspace


@pytest.fixture
def paths(tmp_path):
    return make_workspace("v3", tmp_path / "run")


def _settings(paths):
    return json.loads(paths.settings.read_text(encoding="utf-8"))


def test_the_run_root_is_outside_the_project(tmp_path):
    with pytest.raises(WorkspaceError):
        make_workspace("v0", PROJECT / "x")
    for v in VERSIONS:
        p = make_workspace(v, tmp_path / v)
        assert PROJECT not in p.root.resolve().parents


def test_an_unknown_version_is_refused(tmp_path):
    with pytest.raises(WorkspaceError):
        make_workspace("v9", tmp_path / "r")


def test_the_lab_folder_is_not_inside_the_workspace(paths):
    assert paths.workspace not in paths.lab.parents and paths.lab != paths.workspace
    assert not paths.lab.exists()


def test_every_version_denies_the_project_and_the_truth(tmp_path):
    for v in VERSIONS:
        deny = _settings(make_workspace(v, tmp_path / v))["permissions"]["deny"]
        posix = PROJECT.as_posix()
        rule = f"//{posix[0].lower()}{posix[2:]}/**"
        for tool in ("Read", "Edit"):
            assert f"{tool}({rule})" in deny
            assert f"{tool}(**/truth*)" in deny
        assert "Edit(./lab.cmd)" in deny


def test_only_v3_gets_scratch_and_python(tmp_path):
    for v in VERSIONS:
        p = make_workspace(v, tmp_path / v)
        allow = _settings(p)["permissions"]["allow"]
        assert "Bash(./lab.cmd *)" in allow
        if v == "v3":
            assert (p.workspace / "scratch").is_dir() and (p.workspace / "py.cmd").is_file()
            assert "Bash(./py.cmd scratch/*)" in allow
        else:
            assert not (p.workspace / "scratch").exists()
            assert not (p.workspace / "py.cmd").exists()
            assert not any("python" in a or "py.cmd" in a for a in allow)


def test_the_guard_is_wired_as_a_bash_hook(paths):
    entry = _settings(paths)["hooks"]["PreToolUse"][0]
    assert entry["matcher"] == "Bash"
    command = entry["hooks"][0]["command"]
    assert "guard.py" in command and command.endswith(" v3")
    assert paths.guard.is_file()


def test_auto_memory_is_off(paths):
    assert _settings(paths)["autoMemoryEnabled"] is False


def test_the_launchers_use_crlf_and_quote_paths(paths):
    raw = (paths.workspace / "lab.cmd").read_bytes()
    assert b"\r\n" in raw and b"\n" not in raw.replace(b"\r\n", b"")
    assert f'"{PROJECT}\\.venv\\Scripts\\python.exe"'.encode() in raw
    assert f'--run-dir "{paths.lab}"'.encode() in raw


def test_lab_cmd_runs_from_a_folder_whose_path_has_an_ampersand(tmp_path):
    paths = make_workspace("v0", tmp_path / "a & b")
    done = subprocess.run(["cmd", "/c", ".\\lab.cmd", "status", "--seed", "3", "--strategy", "v0"],
                          cwd=paths.workspace, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert '"seed": 3' in done.stdout
    assert (paths.lab / "state.json").exists()


def test_an_existing_root_is_refused(tmp_path):
    make_workspace("v0", tmp_path / "r")
    with pytest.raises(WorkspaceError):
        make_workspace("v0", tmp_path / "r")


def test_the_audit_is_clean_on_a_fresh_workspace(paths):
    assert audit_workspace(paths) == []


def test_the_audit_catches_a_scratch_file_that_reached_for_the_truth(paths):
    (paths.workspace / "scratch" / "sneaky.py").write_text("import src.lab.truth\n", encoding="utf-8")
    (paths.workspace / "scratch" / "honest.py").write_text("import numpy\nprint(1)\n", encoding="utf-8")
    problems = audit_workspace(paths)
    assert len(problems) == 1 and "sneaky.py" in problems[0]


def test_the_audit_catches_the_project_path_in_scratch(paths):
    (paths.workspace / "scratch" / "p.py").write_text(
        f"open('{PROJECT.as_posix()}/README.md')\n", encoding="utf-8")
    assert any("p.py" in p for p in audit_workspace(paths))


def test_the_audit_catches_an_edited_launcher(paths):
    with open(paths.workspace / "lab.cmd", "a", encoding="utf-8") as f:
        f.write("type ..\\lab\\state.json\r\n")
    assert any("lab.cmd" in p for p in audit_workspace(paths))
