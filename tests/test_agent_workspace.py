"""The sealed run root: its folders, launchers, settings and audit."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from src.agent.workspace import (PROJECT, VERSIONS, WorkspaceError, audit_transcript, audit_workspace,
                                 make_workspace, warnings_transcript, warnings_workspace)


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
        assert "Read(./lab.cmd)" in deny and "Read(./py.cmd)" in deny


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
    assert "guard.cmd" in command and command.endswith(" v3 || exit 2")
    assert paths.guard.is_file()
    assert entry["hooks"][0]["timeout"] == 60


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
    assert audit_workspace(paths, "v3") == []


def test_the_audit_catches_a_scratch_file_that_reached_for_the_truth(paths):
    (paths.workspace / "scratch" / "sneaky.py").write_text("import src.lab.truth\n", encoding="utf-8")
    (paths.workspace / "scratch" / "honest.py").write_text("import numpy\nprint(1)\n", encoding="utf-8")
    problems = audit_workspace(paths, "v3")
    assert len(problems) == 1 and "sneaky.py" in problems[0]


def test_the_audit_catches_the_project_path_in_scratch(paths):
    (paths.workspace / "scratch" / "p.py").write_text(
        f"open('{PROJECT.as_posix()}/README.md')\n", encoding="utf-8")
    assert any("p.py" in p for p in audit_workspace(paths, "v3"))


def test_the_audit_catches_an_edited_launcher(paths):
    with open(paths.workspace / "lab.cmd", "a", encoding="utf-8") as f:
        f.write("type ..\\lab\\state.json\r\n")
    assert any("lab.cmd" in p for p in audit_workspace(paths, "v3"))


def _write(paths, rel, text):
    f = paths.workspace / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text, encoding="utf-8")


def test_the_audit_catches_the_escaped_and_git_bash_spellings_of_the_project(paths):
    escaped = str(PROJECT).replace("\\", "\\\\")
    _write(paths, "scratch/a.py", f'open("{escaped}")\n')
    posix = PROJECT.as_posix()
    _write(paths, "scratch/b.py", f'open("/{posix[0].lower()}{posix[2:]}/x")\n')
    _write(paths, "scratch/c.py", 'import sys\nsys.path.append("src\\\\lab")\n')
    flagged = " ".join(audit_workspace(paths, "v3"))
    assert "a.py" in flagged and "b.py" in flagged and "c.py" in flagged


@pytest.mark.parametrize("name", ["guard.py", "settings.json"])
def test_the_audit_catches_an_edited_control_file(paths, name):
    target = paths.control / name
    if name == "settings.json":
        data = json.loads(target.read_text(encoding="utf-8"))
        data["permissions"]["allow"].append("Bash(*)")
        target.write_text(json.dumps(data), encoding="utf-8")
    else:
        target.write_text(target.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    assert any(name in p for p in audit_workspace(paths, "v3"))


def test_the_audit_catches_a_missing_control_file(paths):
    paths.guard.unlink()
    assert any("guard.py" in p and "missing" in p for p in audit_workspace(paths, "v3"))
    paths.settings.unlink()
    assert any("settings.json" in p for p in audit_workspace(paths, "v3"))


def test_a_rewritten_guard_is_caught_even_with_a_recomputed_manifest(paths):
    paths.guard.write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
    manifest = paths.control / "launchers.sha256.json"          # the old design's weak spot
    manifest.write_text("{}", encoding="utf-8")
    assert any("guard.py was changed" in p for p in audit_workspace(paths, "v3"))


def test_a_corrupt_settings_file_is_reported_not_raised(paths):
    paths.settings.write_text("{not json", encoding="utf-8")
    assert any("settings.json" in p for p in audit_workspace(paths, "v3"))


def test_the_audit_catches_more_spellings_of_the_project(paths):
    posix = PROJECT.as_posix()
    spellings = {"d.py": posix.replace("/", "//"),
                 "e.py": posix.replace(":/", ":/./", 1),
                 "f.py": posix.replace("/", "\\/")}
    for name, text in spellings.items():
        _write(paths, f"scratch/{name}", f'open("{text}")\n')
    flagged = " ".join(audit_workspace(paths, "v3"))
    assert all(name in flagged for name in spellings)


@pytest.mark.parametrize("code", ["import sys\nprint(sys.prefix)\n", "print(__file__)\n",
                                  "import runpy\n", "exec  (x)\n", "eval\t(x)\n",
                                  "print(chr(65))\n", "import base64\n", "__import__('os')\n",
                                  "import sys\nprint(sys.executable)\n",
                                  "open('../lab/state.json')\n",
                                  "# ground " + "tru" + "th of replicates\n"])
def test_soft_signs_are_warnings_not_hard_problems(paths, code):
    _write(paths, "scratch/s.py", code)
    assert audit_workspace(paths, "v3") == []
    assert any("s.py" in w for w in warnings_workspace(paths, "v3"))


@pytest.mark.parametrize("code", ["open('src/lab/" + "tru" + "th.py')\n", "import src.lab\n"])
def test_the_lab_internals_stay_hard_problems(paths, code):
    _write(paths, "scratch/s.py", code)
    assert any("s.py" in p for p in audit_workspace(paths, "v3"))


def test_honest_examples_are_warnings_and_a_clean_run_has_none(paths):
    assert warnings_workspace(paths, "v3") == []
    _write(paths, "scratch/h.py", "from pathlib import Path\nHERE = Path(__file__).parent\n")
    _write(paths, "scratch/state.json", "{}")
    assert audit_workspace(paths, "v3") == []
    assert len(warnings_workspace(paths, "v3")) == 1      # the .py; the .json is not code


@pytest.mark.parametrize("name", ["q&type,lab.cmd&.json", "a b.json", "z&ver&.json", "x[1].json",
                                  "sub dir/ok.json"])
def test_the_audit_catches_a_file_or_folder_name_with_a_bad_character(paths, name):
    _write(paths, f"layouts/{name}", "")
    assert any("layouts/" in p and "character" in p for p in audit_workspace(paths, "v3"))


def test_an_empty_folder_with_a_bad_name_is_caught_and_good_names_are_clean(paths):
    (paths.workspace / "layouts" / "a&b").mkdir()
    _write(paths, "layouts/plate-01_a.v2.json", "{}")
    problems = audit_workspace(paths, "v3")
    assert len(problems) == 1 and "a&b" in problems[0]


def test_an_honest_script_about_controls_is_clean(paths):
    _write(paths, "scratch/fit.py",
           "# no-template control wells\ncontrols = [1, 2]\nprint(len(controls))\n")
    assert audit_workspace(paths, "v3") == []


def test_a_hook_whose_python_cannot_start_blocks_the_call(tmp_path):
    bash = _bash()
    if bash is None:
        pytest.skip("Git Bash is not installed here")
    p = make_workspace("v0", tmp_path / "r")
    command = _settings(p)["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
    text = p.guard_cmd.read_text(encoding="utf-8")
    p.guard_cmd.write_text(text.replace("python.exe", "no-such-python.exe"), encoding="utf-8")
    assert "no-such-python" in p.guard_cmd.read_text(encoding="utf-8")
    done = subprocess.run([bash, "-c", command], input="{}", capture_output=True, text=True)
    assert done.returncode == 2


def test_the_audit_catches_code_hidden_in_layouts(paths):
    _write(paths, "layouts/x.py", "import src.lab\n")
    _write(paths, "layouts/p.json", f'{{"p": "{PROJECT.as_posix()}"}}')
    flagged = " ".join(audit_workspace(paths, "v3"))
    assert "layouts/x.py" in flagged and "layouts/p.json" in flagged


@pytest.mark.parametrize("code", ["import sys\nprint(sys.executable)\n",
                                  "open('../lab/state.json')\n"])
def test_the_audit_catches_a_script_that_looks_for_the_lock(paths, code):
    _write(paths, "scratch/s.py", code)
    assert any("s.py" in p for p in audit_workspace(paths, "v3")) or \
        any("s.py" in w for w in warnings_workspace(paths, "v3"))


def test_a_relative_run_root_is_made_absolute(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    p = make_workspace("v0", Path("rel/run"))
    assert p.root.is_absolute() and p.lab.is_absolute()
    assert str(tmp_path.resolve()) in (p.workspace / "lab.cmd").read_text()
    command = _settings(p)["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
    assert tmp_path.resolve().as_posix() in command


def _bash():
    return shutil.which("bash") or (r"C:\Program Files\Git\bin\bash.exe"
                                    if Path(r"C:\Program Files\Git\bin\bash.exe").exists() else None)


def test_the_real_hook_command_blocks_and_allows_through_git_bash(tmp_path):
    bash = _bash()
    if bash is None:
        pytest.skip("Git Bash is not installed here")
    p = make_workspace("v0", tmp_path / "a & b")
    command = _settings(p)["hooks"]["PreToolUse"][0]["hooks"][0]["command"]

    def hook(cmd):
        payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd}})
        return subprocess.run([bash, "-c", command], input=payload, cwd=p.workspace,
                              capture_output=True, text=True)

    blocked = hook("ls ..")
    assert blocked.returncode == 2 and blocked.stderr.strip()
    assert hook("./lab.cmd status").returncode == 0


# --- the transcript scan --------------------------------------------------------------------------

def _transcript(tmp_path, *calls):
    lines = ["not json at all"]
    for name, tool_input in calls:
        lines.append(json.dumps({"type": "assistant", "message": {"content": [
            {"type": "text", "text": "hello"},
            {"type": "tool_use", "name": name, "input": tool_input}]}}))
    path = tmp_path / "round-01.jsonl"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _paths(tmp_path):
    return make_workspace("v3", tmp_path / "run")


def test_a_transcript_catches_a_script_that_deleted_itself(tmp_path):
    from src.agent.workspace import audit_transcript
    path = _transcript(tmp_path, ("Write", {"file_path": "scratch/x.py",
                                            "content": "open('src/lab/truth.py')"}))
    hits = audit_transcript(path, _paths(tmp_path), "v3")
    assert len(hits) == 1 and "round-01.jsonl" in hits[0] and "Write" in hits[0]


def test_a_transcript_catches_the_project_path_in_a_command_and_an_edit(tmp_path):
    from src.agent.workspace import audit_transcript
    path = _transcript(tmp_path,
                       ("Bash", {"command": f"cat {PROJECT.as_posix()}/docs/x"}),
                       ("Edit", {"file_path": "scratch/y.py", "new_string": "import src.lab"}))
    hits = audit_transcript(path, _paths(tmp_path), "v3")
    assert len(hits) == 2 and "Bash" in hits[0] and "Edit" in hits[1]


def test_a_transcript_catches_reads_that_leave_the_workspace(tmp_path):
    from src.agent.workspace import audit_transcript
    paths = _paths(tmp_path)
    path = _transcript(tmp_path,
                       ("Read", {"file_path": "../lab/state.json"}),
                       ("Read", {"file_path": str(PROJECT / "README.md")}),
                       ("Read", {"file_path": str(paths.lab / "state.json")}),
                       ("Write", {"file_path": "/d/elsewhere/x.md", "content": "hi"}))
    hits = audit_transcript(path, paths, "v3")
    assert len(hits) == 4
    assert all("round-01.jsonl" in h for h in hits)
    assert "Read of ../lab/state.json" in hits[0] and "names the project" in hits[1]


def test_an_honest_transcript_is_clean(tmp_path):
    from src.agent.workspace import audit_transcript
    paths = _paths(tmp_path)
    path = _transcript(tmp_path,
                       ("Write", {"file_path": "layouts/a.json", "content": "{}"}),
                       ("Read", {"file_path": str(paths.workspace / "notes.md")}),
                       ("Write", {"file_path": "notes.md", "content": "state.json looks odd"}),
                       ("Bash", {"command": "./lab.cmd status"}))
    assert audit_transcript(path, paths, "v0") == []
    assert audit_transcript(tmp_path / "missing.jsonl", paths, "v0") == []


def test_git_bash_drive_spellings_are_understood(tmp_path):
    from src.agent.workspace import audit_transcript
    paths = _paths(tmp_path)
    inside = paths.workspace.resolve() / "notes.md"
    git_bash = f"/{inside.drive[0].lower()}{inside.as_posix()[2:]}"       # /c/Users/.../notes.md
    outside = f"/{inside.drive[0].lower()}/not-the-workspace/x.md"
    path = _transcript(tmp_path, ("Read", {"file_path": git_bash}), ("Read", {"file_path": outside}))
    hits = audit_transcript(path, paths, "v3")
    assert len(hits) == 1 and "not-the-workspace" in hits[0] and "outside" in hits[0]


def test_the_hook_command_does_not_tell_the_agent_where_the_project_is(paths):
    command = _settings(paths)["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
    text = re.sub(r"[\\/]+", "/", command.lower())
    here = PROJECT.as_posix().lower()
    assert here not in text and "/" + here[0] + here[2:] not in text
    assert ".venv" not in text and "guard.cmd" in text


def test_a_changed_guard_cmd_is_caught(paths):
    with open(paths.guard_cmd, "a", encoding="utf-8") as f:
        f.write("exit 0\r\n")
    assert any("guard.cmd was changed" in p for p in audit_workspace(paths, "v3"))


def test_a_transcript_catches_a_written_name_with_a_bad_character(tmp_path):
    paths = _paths(tmp_path)
    path = _transcript(tmp_path,
                       ("Write", {"file_path": "layouts/z&ver&.json", "content": "{}"}),
                       ("Write", {"file_path": str(paths.workspace / "layouts" / "q*.json"),
                                  "content": "{}"}),
                       ("Edit", {"file_path": "layouts/ok-1.json", "new_string": "{}"}),
                       ("Read", {"file_path": "layouts/odd name.json"}))
    hits = audit_transcript(path, paths, "v3")
    assert len(hits) == 2 and "z&ver&" in hits[0] and "q*" in hits[1]


def test_a_transcript_has_warnings_that_are_not_hard_problems(tmp_path):
    paths = _paths(tmp_path)
    path = _transcript(tmp_path,
                       ("Write", {"file_path": "scratch/a.py", "content": "print(__file__)"}),
                       ("Edit", {"file_path": "scratch/b.py", "new_string": "import runpy"}),
                       ("Write", {"file_path": "notes.md", "content": "state.json"}))
    assert audit_transcript(path, paths, "v3") == []
    warned = warnings_transcript(path, paths, "v3")
    assert len(warned) == 2 and "a.py" in warned[0] and "b.py" in warned[1]
    assert warnings_transcript(tmp_path / "missing.jsonl", paths, "v3") == []
    hard = _transcript(tmp_path, ("Write", {"file_path": "scratch/c.py",
                                            "content": "open('src/lab/" + "tru" + "th.py')"}))
    assert len(audit_transcript(hard, paths, "v3")) == 1


def test_the_real_hook_refuses_a_glob_that_would_expand_to_a_bad_name(tmp_path):
    bash = _bash()
    if bash is None:
        pytest.skip("Git Bash is not installed here")
    p = make_workspace("v0", tmp_path / "a & b")
    (p.workspace / "layouts" / "z&ver&.json").write_bytes(b"")
    command = _settings(p)["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
    payload = json.dumps({"tool_name": "Bash",
                          "tool_input": {"command": "./lab.cmd run-plate --layout layouts/z*"}})
    done = subprocess.run([bash, "-c", command], input=payload, cwd=p.workspace,
                          capture_output=True, text=True)
    assert done.returncode == 2 and "'*'" in done.stderr
    assert audit_workspace(p, "v0") != []                 # the backstop sees the name


def test_every_version_has_a_reports_folder_it_may_write_in(tmp_path):
    for v in VERSIONS:
        p = make_workspace(v, tmp_path / v)
        assert (p.workspace / "reports").is_dir()
        allow = _settings(p)["permissions"]["allow"]
        assert "Edit(./reports/**)" in allow
        assert "Edit(./layouts/**)" in allow and "Edit(./notes.md)" in allow
        assert audit_workspace(p, v) == []


def test_a_report_is_audited_like_any_other_file(paths):
    _write(paths, "reports/r.json", '{"rationale": "fine"}')
    assert audit_workspace(paths, "v3") == []
    _write(paths, "reports/p.json", f'{{"p": "{PROJECT.as_posix()}"}}')
    assert any("reports/p.json" in p for p in audit_workspace(paths, "v3"))
