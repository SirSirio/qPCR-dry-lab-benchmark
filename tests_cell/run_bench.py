"""The whole command `python -m src.cell run ...` with all its processes, for several test files."""

import json
import pathlib
import subprocess
import sys
import threading

import pytest

from src.cell.control.journal import PlateList, read_journal
from tests_cell.test_supervisor import PRESS_CTRL_C, ROOT, SOON, all_free, wait_until

# A program that was started in the background can have Ctrl-C switched off, and hands that on. So switch it on first.
# The other differences to `python -m src.cell`: both folders of the run are in the test's own folder, and no browser opens.
COMMAND = """
import ctypes, pathlib, sys
from src.cell.__main__ import main
from src.cell.referee.supervisor import Supervisor
ctypes.windll.kernel32.SetConsoleCtrlHandler(None, False)
runs, private, *arguments = sys.argv[1:]
if "--no-page" not in arguments:
    run_child = Supervisor.run_child
    Supervisor.run_child = lambda self, name, module, *more, **how: run_child(self, name, "tests_cell.workflow_child", *more, **how)
sys.exit(main(arguments, pathlib.Path(runs), pathlib.Path(private)))
"""
ONE_ROUND = '''
"""One pair, one round."""
from src.cell.experiments.spin_rounds import spin_pair

PLATES = {"P1": "incubator", "P2": "incubator"}

async def main(lab):
    await spin_pair(lab, "P1", "P2")
'''
LIMIT = 100         # real seconds until a run that hangs is ended; a slow test gives more


class Run:
    """One run in a hidden console of its own."""

    def __init__(self, tmp_path: pathlib.Path, experiment, *options: str, limit: float = LIMIT):
        self.process = subprocess.Popen(
            [sys.executable, "-c", COMMAND, str(tmp_path / "runs"), str(tmp_path / "private"), "run",
             str(experiment), *options], cwd=ROOT, text=True,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW)
        self.too_late = threading.Timer(limit, self.process.kill)       # so that no read waits for ever
        self.too_late.start()
        self.first = [self.process.stdout.readline() for _ in range(3)]
        told = dict(line.strip().split(": ") for line in self.first if ": " in line)
        self.folder = pathlib.Path(told["Run folder"]) if "Run folder" in told else None
        self.private = pathlib.Path(told["Private logs"]) if "Private logs" in told else None

    def end(self) -> tuple[int, str]:
        """Exit code and all it printed. Comes back when the last process that could print has ended."""
        output = "".join(self.first) + self.process.stdout.read()
        return self.process.wait(), output

    def press_ctrl_c(self) -> None:
        subprocess.run([sys.executable, "-c", PRESS_CTRL_C, str(self.process.pid)], check=True, timeout=2 * SOON,
                       creationflags=subprocess.CREATE_NO_WINDOW)

    def ports(self) -> dict[str, int]:
        """Every process of the run that told its port: clock, world and the machines."""
        found = {}
        for log in (self.private / "private").glob("*.log"):
            for line in log.read_text(encoding="utf-8").splitlines():
                if line.startswith('{"ready"'):
                    found[log.stem] = json.loads(line)["port"]
        return found

    def nothing_left(self) -> bool:
        """Has every process ended? The workflow has, when `end` comes back: it held the other side of our pipe."""
        return wait_until(lambda: all_free(self.ports().values()), SOON)

    def lines(self) -> list[dict]:
        """What the program believed."""
        return read_journal(self.folder / "journal.jsonl")

    def truth(self) -> list[dict]:
        """What really happened."""
        return read_journal(self.private / "world.jsonl")

    def tidy_up(self) -> None:
        self.too_late.cancel()
        self.process.kill()
        self.process.wait()
        self.process.stdout.close()


@pytest.fixture
def command(tmp_path):
    """`command(experiment, "--no-page", ...)` starts a run."""
    runs = []

    def start(*arguments, **how) -> Run:
        runs.append(Run(tmp_path, *arguments, **how))
        return runs[-1]

    yield start
    for run in runs:
        run.tidy_up()


@pytest.fixture
def write(tmp_path):
    """`write(text)` makes an experiment file and gives its path."""
    def file(text: str, name: str = "mine.py") -> pathlib.Path:
        path = tmp_path / name
        path.write_text(text, encoding="utf-8")
        return path
    return file


def assert_nothing_left(run: Run) -> None:
    assert set(run.ports()) == {"clock", "world", "arm", "incubator", "cold", "microspin", "standins"}
    assert run.nothing_left()


def assert_journal_equals_world(run: Run) -> None:
    """Whenever the program wrote down a place, the plate really was there; and it missed no place."""
    truth = {}                                  # plate -> [(lab time, place)]
    for act in run.truth():
        if act["act"] == "expose" or act["plate"] is None:      # a door, or empty jaws that close while homing
            continue
        assert act["result"] in ("placed", "gripped", "moved"), act
        truth.setdefault(act["plate"], []).append((act["t"] or 0, act["to"]))
    lines = run.lines()
    assert [line["t"] for line in lines] == sorted(line["t"] for line in lines)
    believed = {}
    for line in lines:
        assert line["kind"] not in ("uncertain", "error"), line
        if line["kind"] in ("appeared", "in_hand", "placed"):
            place = line.get("at", "arm")
            really = [there for t, there in truth[line["plate"]] if t <= line["t"]][-1]
            assert really == place, line
            believed.setdefault(line["plate"], []).append(place)
    seen_by_program = {plate: [place for _, place in places if not place.endswith(".shovel")]
                       for plate, places in truth.items()}
    assert believed == seen_by_program


def longest_outside(run: Run) -> dict[str, float]:
    """Minutes, for each plate."""
    lines = run.lines()
    plates = PlateList(lines)
    return {plate: plates.longest_outside(plate, lines[-1]["t"]) for plate in plates.names()}


def one_round(command, write, room: str) -> None:
    """The whole test of test_one_round_g.py and test_one_round_f.py. It takes half a minute, so each room has a file."""
    run = command(write(ONE_ROUND), "--room", room, "--speed", "200", "--no-page")
    code, output = run.end()
    assert code == 0, output
    assert_journal_equals_world(run)
    assert max(longest_outside(run).values()) < 30
    table = [line.split() for line in output.splitlines()[-2:]]
    assert [(row[0], row[1], row[-1]) for row in table] == [("P1", "incubator.slot1", "2"), ("P2", "incubator.slot2", "2")]
    assert_nothing_left(run)
