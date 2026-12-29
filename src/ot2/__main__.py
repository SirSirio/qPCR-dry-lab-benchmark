"""The Opentrons OT-2 as a digital model. Without more words it opens the page that prepares a gel run (desk/). With words it shows a protocol:

    python -m src.ot2
    python -m src.ot2 list
    python -m src.ot2 run gel --viewer
    python -m src.ot2 run gel --strips 3 --no-loading-buffer --viewer
    python -m src.ot2 run gel                       # without a picture: the steps, what is where at the end, and what would collide

No real robot is reached from here, whatever the choices are: see robot.py.
"""

import argparse
import difflib
import json
import os
import signal
import sys

from src.cell.__main__ import AGAIN, STOPPED, new_folder, only_once
from src.cell.referee.supervisor import INTERRUPTED, ROOT, Supervisor

from .clock import AUTO, FASTEST, SLOWEST, checked_speed
from .protocols import PROTOCOLS

RUNS = ROOT / "runs" / "ot2"                # not in git


def main(arguments: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    if not (sys.argv[1:] if arguments is None else arguments):
        from .desk import program
        return program.main()
    first = (sys.argv[1:] if arguments is None else arguments)[0]
    if first not in ("list", "run", "-h", "--help"):        # most likely typed behind gel.cmd
        from .desk.desk import START_AGAIN
        print(f"{first!r} does not fit here. The page has all choices, and opens with this line alone:\n    {START_AGAIN}\n"
              "The old protocol: the same line with the word original behind it, and then its choices, for example\n"
              f"    {START_AGAIN} original --strips 3", file=sys.stderr)
        return 2
    protocols = {name: kind() for name, kind in PROTOCOLS.items()}
    wanted = read_arguments(arguments, protocols)
    if wanted.command == "list":
        for name, protocol in protocols.items():
            print(f"{name}   {protocol.title}: {protocol.about}\n      choices: python -m src.ot2 run {name} --help")
        return 0
    protocol = protocols[wanted.protocol]
    try:
        choices = protocol.choose(wanted)
    except (ValueError, TypeError) as error:
        print(error, file=sys.stderr)
        return 2
    for note in protocol.notes(choices):
        print(f"Note: {note}")
    before = signal.signal(signal.SIGINT, only_once)
    try:
        while (code := run(wanted, choices)) == AGAIN:
            print("\nOnce more, with the protocol as it is now.\n", flush=True)
        return code
    except KeyboardInterrupt:
        print(STOPPED)
        return INTERRUPTED
    finally:
        if signal.getsignal(signal.SIGINT) is only_once:
            signal.signal(signal.SIGINT, before)


def run(wanted: argparse.Namespace, choices) -> int:
    """In a process of its own, so that "Run again" reads the files as they are then."""
    again = "OT2_LAB_ONCE_MORE" in os.environ                                   # then the page is open already
    print("The protocol is tried out once, without waiting ..." + " Then your browser opens." * (wanted.viewer and not again), flush=True)
    folder = new_folder(RUNS, wanted.protocol)
    told = {"protocol": wanted.protocol, "choices": vars(choices), "viewer": wanted.viewer, "speed": wanted.speed, "folder": str(folder),
            "details": wanted.details}
    with Supervisor(folder) as processes:
        code = processes.run_child("ot2", "src.ot2.run", secret=told)
        if processes.ended_silently:
            print(STOPPED, flush=True)
    if code == AGAIN:
        again = json.loads((folder / "again.json").read_text(encoding="utf-8"))
        wanted.speed = again["speed"]
        os.environ.update({"OT2_LAB_ONCE_MORE": "1", "PLR_FRONT_PORT": str(again["port"])})     # the page stays open, and finds the next run
    return code


class Parser(argparse.ArgumentParser):
    """`known`: all options of all protocols. For a typing mistake it says what one may have meant."""

    def __init__(self, *arguments, **more):
        super().__init__(*arguments, **more)
        self.known: list[str] = []

    def error(self, message: str):
        typed = [word for word in message.split() if word.startswith("--")] if "unrecognized" in message else []
        for word in typed:
            if near := difflib.get_close_matches(word, self.known, 1, 0.5):
                message += f"\nDid you mean {near[0]}?"
        super().error(message)


def read_arguments(arguments: list[str] | None, protocols: dict) -> argparse.Namespace:
    parser = Parser(prog="python -m src.ot2", description="An Opentrons OT-2 as a digital model.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="show the protocols")
    run_it = commands.add_parser("run", help="run a protocol").add_subparsers(dest="protocol", required=True, metavar="PROTOCOL")
    for name, protocol in protocols.items():
        one = run_it.add_parser(name, help=protocol.about)
        one.add_argument("--viewer", action="store_true", help="show it in PyLabRobot's 3D viewer, with Play and a list of the steps")
        one.add_argument("--speed", type=speed, default=AUTO,
                         help=f"{SLOWEST} to {FASTEST} times real time, or {AUTO} (normal): moves a little quicker than in reality, "
                              "waiting much quicker")
        one.add_argument("--details", action="store_true", help="print the light touches, too, with their numbers")
        protocol.options(one.add_argument_group("choices of the protocol"))
        parser.known += list(one._option_string_actions)
    return parser.parse_args(arguments)


def speed(text: str) -> float | str:
    try:
        return checked_speed(AUTO if text == AUTO else float(text))
    except ValueError:
        raise argparse.ArgumentTypeError(f"it must be a number from {SLOWEST} to {FASTEST}, or {AUTO}, not {text!r}") from None


if __name__ == "__main__":
    sys.exit(main())
