"""The two pages in docs/cell show real files and real commands. These tests notice when the code moves on without them."""

import re
import shlex

import pytest

from src.cell.__main__ import read_arguments
from src.cell.workflow.experiment import EXPERIMENTS, Experiment
from tests_cell.conftest import ROOT

PAGES = [ROOT / "docs" / "cell" / name for name in ("README.md", "first-experiment.md")]
COMMAND = re.compile(r"python -m src\.cell(?=\s)([^`#\n]*)")         # in a block or inside a line; a comment may follow
COMMANDS = [(page.name, found.strip()) for page in PAGES if page.exists()
            for found in COMMAND.findall(page.read_text(encoding="utf-8"))]


def python_blocks() -> list[str]:
    return re.findall(r"^```python\n(.*?)^```$", PAGES[1].read_text(encoding="utf-8"), re.DOTALL | re.MULTILINE)


def test_the_quoted_experiment_is_the_real_file():
    assert (EXPERIMENTS / "spin_rounds.py").read_text(encoding="utf-8") in python_blocks()


def test_the_solution_is_an_experiment(tmp_path):
    path = tmp_path / "to_tecan.py"
    path.write_text(python_blocks()[-1], encoding="utf-8")
    assert Experiment.read(str(path)).plates == {"P1": "incubator"}


def test_both_pages_show_commands():
    assert {page for page, _ in COMMANDS} == {page.name for page in PAGES}


@pytest.mark.parametrize("page, command", COMMANDS)
def test_every_command_is_accepted(page, command):
    # posix=False: a Windows path keeps its backslashes
    wanted = read_arguments(shlex.split(command, posix=False))      # a wrong one ends in SystemExit
    if wanted.command == "run" and not wanted.experiment.startswith("my_experiments"):
        Experiment.read(wanted.experiment)
