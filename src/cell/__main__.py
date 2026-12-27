"""The command that runs an experiment in the digital model:

    python -m src.cell list
    python -m src.cell run spin_rounds --room g --speed 20
    python -m src.cell run my_folder/my_experiment.py --no-page
    python -m src.cell run spin_rounds --simulated --viewer

This side knows the truth: it starts the clock, the hidden world and all machines, and puts the plates in
their places. The experiment runs in a process of its own (workflow/run.py), which gets only the addresses of
the machines and the port of the clock.

So a run has two folders. The run folder, in runs/cell, belongs to the experiment's side and holds its journal.
The private folder holds the logs of the machines and the world's own journal, which tell where the plates really
are. It lies outside the project, and the workflow is never told where.

With --simulated there is no hidden world and no machine to start, only the clock: the workflow then plays all machines itself
with PyLabRobot's own simulators (control/simulated.py). --viewer opens PyLabRobot's own 3D picture of them, too.
"""

import argparse
import asyncio
import json
import os
import pathlib
import secrets
import signal
import sys
import time

from .clock.server import AUTO, FASTEST, SLOWEST, checked_speed
from .control.places import PlaceError, start_places
from .referee.supervisor import INTERRUPTED, ROOT, Supervisor
from .rooms.room import VERSIONS, Room
from .workflow.experiment import Experiment, ExperimentError, names, place
from .world.client import WorldClient

RUNS = ROOT / "runs" / "cell"           # not in git
PRIVATE = pathlib.Path(os.environ.get("LOCALAPPDATA") or pathlib.Path.home()) / "cell-lab"
STOPPED = "\nStopped by Ctrl-C."        # the workflow has the same sentence
AGAIN = 75                              # the workflow's exit code when the player pressed "Run again"
MACHINES = pathlib.Path(__file__).parent / "machines.json"
MOCKS = {                               # name in machines.json -> what plays this machine
    "microspin": ("src.cell.mocks.microspin", ()),
    "incubator": ("src.cell.mocks.cytomat", ("--name", "incubator")),
    "cold": ("src.cell.mocks.cytomat", ("--name", "cold")),
    "arm": ("src.cell.mocks.pf400", ()),
    "standins": ("src.cell.mocks.standin", ())}


def main(arguments: list[str] | None = None, runs: pathlib.Path = RUNS, private: pathlib.Path = PRIVATE) -> int:
    """`runs` and `private`: where the two folders of a run are made. Only tests change them."""
    wanted = read_arguments(arguments)
    before = signal.signal(signal.SIGINT, only_once)
    try:
        if wanted.command == "list":
            return show_list()
        while (code := run(wanted, runs, private)) == AGAIN:
            print("\nOnce more, with the file as it is now.\n", flush=True)
        return code
    except ExperimentError as error:
        print(error, file=sys.stderr)
        return 2
    except KeyboardInterrupt:           # while the machines start; later the workflow says it
        print(STOPPED)
        return INTERRUPTED
    finally:
        if signal.getsignal(signal.SIGINT) is only_once:
            signal.signal(signal.SIGINT, before)


def only_once(*_) -> None:
    """The first Ctrl-C ends the run. Later ones do nothing: they would only disturb the tidying up."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    raise KeyboardInterrupt


def read_arguments(arguments: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m src.cell", description="The cell lab as a digital model.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="show the experiments")
    run_it = commands.add_parser("run", help="run an experiment")
    run_it.add_argument("experiment", help="a name from the list, or the path of a .py file")
    run_it.add_argument("--room", type=str.lower, choices=sorted(VERSIONS, reverse=True), default="g", help="version of the room")
    run_it.add_argument("--speed", type=speed,
                        help=f"{SLOWEST} to {FASTEST} times real time, while a machine works (normally 20). With --viewer normally {AUTO}: "
                             "slowly while something moves, and quickly through long waits. "
                             "Times outside can only be compared at the same speed and in the same version; "
                             "the lower the speed, the closer to a real lab")
    run_it.add_argument("--no-page", action="store_true", help="start at once, without the 3D page")
    run_it.add_argument("--simulated", action="store_true",
                        help="without mock servers: PyLabRobot's own simulators play all machines, and collisions of the arm are reported")
    run_it.add_argument("--viewer", action="store_true", help="with --simulated: open PyLabRobot's 3D viewer next to the page")
    wanted = parser.parse_args(arguments)
    if wanted.command == "run" and wanted.viewer and (wanted.no_page or not wanted.simulated):
        run_it.error("--viewer needs --simulated, and does not go together with --no-page")
    if wanted.command == "run":
        if wanted.speed == AUTO and not wanted.viewer:
            run_it.error(f"--speed {AUTO} is only for --viewer: nobody else watches the machines")
        wanted.speed = wanted.speed or (AUTO if wanted.viewer else 20.0)
    return wanted


def speed(text: str) -> float | str:
    try:
        return checked_speed(AUTO if text == AUTO else float(text))
    except ValueError:
        raise argparse.ArgumentTypeError(f"it must be a number from {SLOWEST} to {FASTEST}, or {AUTO}, not {text!r}") from None


def show_list() -> int:
    width = max(map(len, names()))
    for name in names():
        print(f"{name.ljust(width)}   {Experiment.read(name).about}")
    return 0


def run(wanted: argparse.Namespace, runs: pathlib.Path, private: pathlib.Path) -> int:
    """Start everything, run the experiment, stop everything. Returns the exit code."""
    experiment, room = Experiment.read(wanted.experiment), wanted.room
    try:
        plates = start_places(Room.load(room), experiment.plates)
    except PlaceError as error:
        raise ExperimentError(f"PLATES has a mistake: {error}\n{place(experiment.path, experiment.plates_line)}") from None
    if experiment.obstacles and not wanted.simulated:
        raise ExperimentError(f"{experiment.path.name} has OBSTACLES, and only the simulated version can put them into the room. "
                              "Add --simulated")
    name = experiment.path.stem
    folder, private_folder = (new_folder(where, name + "-simulated" * wanted.simulated) for where in (runs, private))
    print(f"{name} in room {room.upper()}, speed {wanted.speed if wanted.speed == AUTO else f'{wanted.speed:g}'}{', simulated' * wanted.simulated}\nRun folder: {folder}\nPrivate logs: {private_folder}", flush=True)
    with Supervisor(private_folder) as processes:
        try:
            ports, token = start_clock(processes) if wanted.simulated else start_lab(processes, room)
        except RuntimeError as error:
            print(f"The lab did not start: {error}")
            return 1
        if not wanted.simulated:
            asyncio.run(put_plates(ports["world"], token, plates))
        # What the workflow gets. Nothing here may lead to the truth: no world, no token, no private folder.
        options = ["--room", room, "--speed", wanted.speed, "--folder", folder] + ["--no-page"] * wanted.no_page \
            + ["--simulated"] * wanted.simulated + ["--viewer"] * wanted.viewer
        told = {"addresses": {} if wanted.simulated else addresses(ports), "clock_port": ports["clock"]}
        try:
            code = processes.run_child("workflow", "src.cell.workflow.run", experiment.path, *options, secret=told)
            if processes.ended_silently:
                print(STOPPED, flush=True)
            if code == AGAIN:
                told = json.loads((folder / "again.json").read_text(encoding="utf-8"))
                wanted.speed = told["speed"]                                # as chosen on the page
                # The page stays open, and finds the next run at the address that it knows.
                os.environ.update({"CELL_LAB_ONCE_MORE": "1", "PLR_FRONT_PORT": str(told["port"])})
            return code
        finally:
            if not wanted.simulated:
                asyncio.run(save_journal(ports["world"], token, private_folder / "world.jsonl"))


def new_folder(where: pathlib.Path, name: str) -> pathlib.Path:
    """A folder that did not exist before: 2026-12-26-1430-spin_rounds, or the same with -2 at the end."""
    first = where / f"{time.strftime('%Y-%m-%d-%H%M')}-{name}"
    folder, count = first, 1
    while True:
        try:
            folder.mkdir(parents=True)
            return folder
        except FileExistsError:
            count += 1
            folder = first.with_name(f"{first.name}-{count}")


def start_clock(processes: Supervisor) -> tuple[dict[str, int], str]:
    """All that the simulated version needs. There is no world, so there is no token either."""
    return processes.start_many({"clock": ("src.cell.clock.server", (), None)}), ""


def start_lab(processes: Supervisor, room: str) -> tuple[dict[str, int], str]:
    """Clock and world first, then all machines side by side. Returns the ports, and the token of the world."""
    token = secrets.token_hex()
    ports = processes.start_many({
        "clock": ("src.cell.clock.server", (), None),
        "world": ("src.cell.world.server", (), {"token": token, "room": room})})
    secret = {"clock_port": ports["clock"], "world_port": ports["world"], "token": token}
    machines = processes.start_many({name: (module, options, secret) for name, (module, options) in MOCKS.items()})
    return ports | machines, token


def addresses(ports: dict[str, int]) -> dict[str, str]:
    """machines.json, with the ports of this run."""
    machines = json.loads(MACHINES.read_text(encoding="utf-8"))
    return {name: machines[name]["address"].replace("{port}", str(ports[name])) for name in MOCKS}


async def put_plates(port: int, token: str, plates: dict[str, str]) -> None:
    async with await WorldClient.connect(port, token) as world:
        for plate, where in plates.items():
            await world.put(plate, where, 0)


async def save_journal(port: int, token: str, path: pathlib.Path) -> None:
    """What really happened, to compare it with the program's journal."""
    async with await WorldClient.connect(port, token) as world:
        acts = await world.journal()
    path.write_text("".join(json.dumps(act) + "\n" for act in acts), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
