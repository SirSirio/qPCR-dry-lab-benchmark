"""The command guard: only plain lab commands pass."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from src.agent.guard import verdict

GUARD = Path(__file__).resolve().parents[1] / "src" / "agent" / "guard.py"

ALLOWED = [
    "./lab.cmd status",
    "./lab.cmd run-plate --layout layouts/p1.json",
    './lab.cmd submit-answer --pair bla-1673 --annealing-temp 58 --mg 2 --primer-nm 300 '
    '--rationale "best clean well... confirmed"',
]

REFUSED = [
    ("./lab.cmd status; cat ../lab/state.json", "v0"),
    ("./lab.cmd status && ls", "v0"),
    ("./lab.cmd status | head", "v0"),
    ("./lab.cmd status > x", "v0"),
    ("./lab.cmd status $(whoami)", "v0"),
    ("cat lab.cmd", "v0"),
    ("ls ..", "v0"),
    ("./lab.cmd run-plate --layout ../lab/layouts/plate-01.json", "v0"),
    ("python -c 1", "v0"),
    ("./py.cmd scratch/fit.py", "v0"),
    ('./py.cmd -c "import os"', "v3"),
    ("./py.cmd ../x.py", "v3"),
    ("./lab.cmd rm-rf", "v0"),
    ("./lab.cmd status %XV:~1,1%echo INJECTED", "v0"),
    ("./lab.cmd status %PATH%", "v0"),
    ("./lab.cmd status ^& dir", "v0"),
    ("./lab.cmd status !PATH!", "v0"),
    ("./lab.cmd run-plate --layout layouts/q*", "v0"),
    ("./lab.cmd status /d/04*/27*/src/lab/truth.py", "v0"),
    ("./lab.cmd status /d/PCR-Agent-Runs/*", "v0"),
    ("./lab.cmd status D:/x", "v0"),
    ("./lab.cmd status d:\\x", "v0"),
    ("./lab.cmd status ~/x", "v0"),
    ("./lab.cmd status /x", "v0"),
    ("./lab.cmd status --layout=/x", "v0"),
    ('./lab.cmd status "/x"', "v0"),
    ("./lab.cmd status \\x", "v0"),
]

GLOB_CHARS = ["*", "?", "[", "]", "{", "}", "~"]


@pytest.mark.parametrize("command", ALLOWED)
@pytest.mark.parametrize("version", ["v0", "v3"])
def test_plain_lab_commands_pass(command, version):
    assert verdict(command, version) is None


def test_v3_may_run_a_scratch_script():
    assert verdict("./py.cmd scratch/fit.py", "v3") is None
    assert verdict("./py.cmd scratch/fit-2_a.py --n 3", "v3") is None


@pytest.mark.parametrize("command,version", REFUSED)
def test_sneaky_commands_are_refused(command, version):
    reason = verdict(command, version)
    assert reason and reason.startswith("refused")


def test_the_reason_names_the_character():
    assert "';'" in verdict("./lab.cmd status; ls", "v0")


def _run_guard(command, version="v0"):
    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})
    return subprocess.run([sys.executable, "-I", str(GUARD), version], input=payload,
                          capture_output=True, text=True)


def test_the_hook_process_blocks_with_exit_2_and_a_reason():
    blocked = _run_guard("ls ..")
    assert blocked.returncode == 2 and blocked.stderr.strip()
    assert _run_guard("./lab.cmd status").returncode == 0


def test_a_command_that_is_not_text_is_blocked():
    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": 5}})
    done = subprocess.run([sys.executable, "-I", str(GUARD), "v0"], input=payload,
                          capture_output=True, text=True)
    assert done.returncode == 2 and done.stderr.strip()
    garbage = subprocess.run([sys.executable, "-I", str(GUARD), "v0"], input="not json",
                             capture_output=True, text=True)
    assert garbage.returncode == 2


@pytest.mark.parametrize("char", GLOB_CHARS)
def test_every_glob_character_is_refused(char):
    reason = verdict(f"./lab.cmd run-plate --layout layouts/q{char}", "v0")
    assert reason and reason.startswith("refused") and f"'{char}'" in reason


def test_ordinary_words_with_colons_and_slashes_inside_pass():
    assert verdict('./lab.cmd submit-answer --rationale "Note: a/b ok"', "v0") is None
