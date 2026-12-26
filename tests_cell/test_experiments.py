"""Our three experiments. In full, in both rooms side by side: `python -m pytest tests_cell -m slow`

A small run of the same kind is in the normal suite: test_one_round_g.py and test_one_round_f.py.
"""

import pytest

from src.cell.control.journal import PlateList
from src.cell.rooms.room import Room
from src.cell.workflow.experiment import EXPERIMENTS, Experiment
from tests_cell.run_bench import assert_journal_equals_world, assert_nothing_left, command, longest_outside  # noqa: F401

FULL_LIMIT = 500    # real seconds


def test_our_own_experiments_are_found_by_name():
    for path in EXPERIMENTS.glob("[!_]*.py"):
        experiment = Experiment.read(path.stem)
        assert experiment.path == path and experiment.about and experiment.plates


def test_our_own_experiments_stay_short_and_free_of_technical_things():
    paths = list(EXPERIMENTS.glob("[!_]*.py"))
    assert paths
    for path in paths:
        text = path.read_text(encoding="utf-8")
        assert len(text.splitlines()) <= 45, path.name
        assert not [word for word in ("lock", "127.0.0.1", "port", "gather", "rail") if word in text.replace("import", "")]


@pytest.mark.slow
def test_all_rounds_of_spin_rounds(command):
    runs = [command("spin_rounds", "--room", room, "--speed", "200", "--no-page", limit=FULL_LIMIT) for room in "gf"]
    for run in runs:
        code, output = run.end()
        assert code == 0, output
        assert_journal_equals_world(run)
        assert_nothing_left(run)
        assert max(longest_outside(run).values()) < 30
        plates = PlateList(run.lines())
        assert [plates.where(plate) for plate in ("P1", "P2", "P3", "P4")] == [f"incubator.slot{k}" for k in range(1, 5)]
        spins = [line for line in run.lines() if line["kind"] == "spun"]
        assert [round(line["t"] / 3600) for line in spins] == [0, 0, 8, 8, 16, 16]
        assert [sorted(line["plates"].values()) for line in spins] == [["P1", "P2"], ["P3", "P4"]] * 3
        assert all((line["g"], line["duration"]) == (300, 300) for line in spins)


@pytest.mark.slow
def test_the_tour_visits_every_place_of_the_table(command):
    runs = [command("tour", "--room", room, "--speed", "200", "--no-page", limit=FULL_LIMIT) for room in "gf"]
    for run, version in zip(runs, "gf"):
        code, output = run.end()
        assert code == 0, output
        assert_journal_equals_world(run)
        assert_nothing_left(run)
        room = Room.load(version)
        wanted = {room.canonical(place) for place in room.places() if not place.startswith(("turn.", "rescue"))}
        visited = {line["at"] for line in run.lines() if line["kind"] == "placed"}
        assert wanted - {"waste", "centrifuge.bucket2"} <= visited and "gone" in visited
        assert PlateList(run.lines()).where("P1") == "incubator.slot1"


@pytest.mark.slow
def test_sample_and_read(command):
    runs = [command("sample_and_read", "--room", room, "--speed", "200", "--no-page", limit=FULL_LIMIT) for room in "gf"]
    for run in runs:
        code, output = run.end()
        assert code == 0, output
        assert_journal_equals_world(run)
        assert_nothing_left(run)
        plates = PlateList(run.lines())
        assert {plate: plates.where(plate) for plate in plates.names()} == {"P1": "incubator.slot1", "N1": "gone"}
        visited = [line["at"] for line in run.lines() if line["kind"] == "placed" and line["plate"] == "N1"]
        assert visited.index("camera_reader.inside") < visited.index("tecan.inside")
