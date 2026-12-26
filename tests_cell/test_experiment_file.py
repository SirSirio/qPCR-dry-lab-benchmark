"""Finding an experiment and reading its plates, without running it and without any process."""

import pytest

from src.cell import __main__ as command_line
from src.cell.workflow.experiment import EXPERIMENTS, Experiment, ExperimentError
from tests_cell.run_bench import write  # noqa: F401

MAIN = "\nasync def main(lab):\n    pass\n"


@pytest.fixture
def no_run(monkeypatch):
    """A mistake has to show before anything is started or any folder is made."""
    def refuse(*_, **__):
        raise AssertionError("it wanted to start the run")
    monkeypatch.setattr(command_line, "new_folder", refuse)
    monkeypatch.setattr(command_line, "Supervisor", refuse)


def test_the_plates_are_read_without_running_the_file(write):
    path = write('"""My first try.\n\nMore."""\nraise SystemExit("it was run")\nPLATES: dict[str, str] = {"P1": "cold"}' + MAIN)
    experiment = Experiment.read(str(path))
    assert experiment == Experiment(path.resolve(), "My first try.", {"P1": "cold"}, 5)


@pytest.mark.parametrize("text, message", [
    ('PLATES = {f"P{k}": "incubator" for k in range(4)}' + MAIN, "PLATES must be written out as a plain dictionary"),
    ('PLATES = ["P1"]' + MAIN, "PLATES must be written out as a plain dictionary"),
    ('PLATES = {"P1": 7}' + MAIN, "PLATES must be written out as a plain dictionary"),
    ("PLATES = {[]: 1}" + MAIN, "PLATES must be written out as a plain dictionary"),
    (MAIN, "PLATES is missing"),
    ('PLATES = {"P1": "incubator"}\ndef main(lab):\n    pass\n', "async def main(lab)"),
    ("PLATES = {\n" + MAIN, "never closed"),
    ("PLATES = {}\0", "null byte"),
])
def test_a_file_that_cannot_be_used_gives_a_clear_message(write, text, message):
    path = write(text)
    with pytest.raises(ExperimentError, match="mine.py") as error:
        Experiment.read(str(path))
    assert message in str(error.value)


@pytest.mark.parametrize("name, message", [("spin_round", "There are: "), ("nowhere/spin.py", "no file")])
def test_an_unknown_experiment(name, message, no_run, capsys):
    assert command_line.main(["run", name]) == 2
    assert message in capsys.readouterr().err


@pytest.mark.parametrize("plates, message", [
    ({"P1": "fridge"}, "there is no place 'fridge'"),
    ({"P1": "tecan", "P2": "tecan"}, "P2 cannot start at tecan: P1 is there"),
])
def test_a_wrong_start_place_shows_before_anything_starts(write, plates, message, no_run, capsys):
    path = write(f"PLATES = {plates}" + MAIN)
    assert command_line.main(["run", str(path)]) == 2
    errors = capsys.readouterr().err
    assert message in errors and f'File "{path}", line 1' in errors


@pytest.mark.parametrize("options, message", [
    (["--speed", "0.5"], "from 1 to 200"), (["--speed", "201"], "from 1 to 200"),
    (["--speed", "nan"], "from 1 to 200"), (["--speed", "fast"], "from 1 to 200"),
    (["--room", "h"], "'g'")])
def test_wrong_options(options, message, no_run, capsys):
    with pytest.raises(SystemExit) as end:
        command_line.main(["run", "spin_rounds", *options])
    assert end.value.code == 2
    assert message in capsys.readouterr().err


def test_list_shows_every_experiment_with_its_first_line(capsys):
    assert command_line.main(["list"]) == 0
    lines = capsys.readouterr().out.splitlines()
    names = sorted(path.stem for path in EXPERIMENTS.glob("[!_]*.py"))
    assert [line.split()[0] for line in lines] == names
    assert all(Experiment.read(name).about in line for name, line in zip(names, lines))


def test_two_runs_in_the_same_minute_get_two_folders(tmp_path):
    folders = [command_line.new_folder(tmp_path / "runs" / "cell", "tour") for _ in range(3)]
    assert len(set(folders)) == 3 and all(folder.is_dir() for folder in folders)
