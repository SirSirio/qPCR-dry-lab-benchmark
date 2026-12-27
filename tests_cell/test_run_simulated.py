"""`python -m src.cell run ... --simulated`: the same command, experiments and table, without world and mock servers.

The comparison with a real run: `python -m pytest tests_cell -m slow`
"""

import json

import pytest
from websockets.sync.client import connect

from src.cell import __main__ as command_line
from src.cell.control.journal import PlateList
from src.cell.control.simulated import Simulation
from tests_cell.run_bench import ONE_ROUND, Run, command, write        # noqa: F401
from tests_cell.test_run_page import NOTHING, news_until

FULL_LIMIT = 500    # real seconds


def test_one_round_without_mock_servers(command, write):
    run = command(write(ONE_ROUND), "--room", "f", "--speed", "200", "--no-page", "--simulated")
    code, output = run.end()
    assert code == 0, output
    assert run.folder.name.endswith("-mine-simulated") and run.private.name.endswith("-mine-simulated")
    assert Simulation.CANNOT_SHOW in output and "lost answer" in Simulation.CANNOT_SHOW
    table = [line.split() for line in output.splitlines()[-2:]]
    assert [(row[0], row[1], row[-1]) for row in table] == [("P1", "incubator.slot1", "2"), ("P2", "incubator.slot2", "2")]
    assert "Going to bucket" not in output and output.count("\n") < 15, output
    assert set(run.ports()) == {"clock"} and not (run.private / "world.jsonl").exists() and run.nothing_left()


def test_the_page_says_that_it_is_simulated_and_the_viewer_opens(command, write):
    run = command(write(NOTHING), "--simulated", "--viewer")
    said = [run.process.stdout.readline() for _ in range(6)]
    assert said[3].startswith("PyLabRobot's own viewer is at http://127.0.0.1:"), said
    assert said[4] == "Press Play there.\n" and said[5].startswith("(Our older, simpler page: http://127.0.0.1:"), "the first address is the one to use"
    viewer, lab = (said[k].split("http://")[1].split("/")[0] for k in (3, 5))
    assert viewer != lab
    with connect(f"ws://{lab}/ws", proxy=None) as page:
        assert news_until(page, "waiting")["message"] == f"{Simulation.NOTE} The lab is ready."
        page.send(json.dumps({"type": "start"}))
        assert news_until(page, "finished").get("message", Simulation.NOTE) == Simulation.NOTE
    run.press_ctrl_c()
    code, output = run.end()
    assert "Traceback" not in output, output
    assert run.nothing_left()


@pytest.mark.parametrize("options", [["--viewer"], ["--viewer", "--simulated", "--no-page"]])
def test_the_viewer_needs_the_simulated_version_and_the_page(options, capsys):
    with pytest.raises(SystemExit) as end:
        command_line.main(["run", "tour", *options])
    assert end.value.code == 2 and "--viewer needs --simulated" in capsys.readouterr().err


@pytest.mark.slow
@pytest.mark.parametrize("experiment, room", [("spin_rounds", "g"), ("tour", "f")])
def test_the_same_result_as_with_the_mock_servers(command, experiment, room):
    options = (experiment, "--room", room, "--speed", "200", "--no-page")
    real, simulated = command(*options, limit=FULL_LIMIT), command(*options, "--simulated", limit=FULL_LIMIT)
    for run in (simulated, real):
        code, output = run.end()
        assert code == 0, output
    assert places(simulated) == places(real)                # every place of every plate, in the same order
    for (plate, minutes), (_, minutes_real) in zip(outside(simulated), outside(real), strict=True):
        assert minutes == pytest.approx(minutes_real, rel=0.15), plate


def places(run: Run) -> dict[str, list[str]]:
    found = {}
    for line in run.lines():
        if line["kind"] in ("appeared", "in_hand", "placed"):
            found.setdefault(line["plate"], []).append(line.get("at", "arm"))
    return found


def outside(run: Run) -> list[tuple[str, float]]:
    lines = run.lines()
    plates = PlateList(lines)
    return [(plate, plates.longest_outside(plate, lines[-1]["t"])) for plate in plates.names()]
