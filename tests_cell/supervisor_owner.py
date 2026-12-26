"""A program that owns a supervisor, for test_supervisor.py: it gets killed, or gets a real Ctrl-C.

    python -m tests_cell.supervisor_owner RUN_DIR wait | starting | gap | forget | run [HOW]
"""

import ctypes
import json
import os
import pathlib
import sys
import time

from src.cell.referee import supervisor

CHILD = "tests_cell.supervisor_child"


def main(run_dir: str, what: str, *args: str) -> None:
    # A program started in the background may have Ctrl-C switched off, and hands that on to its children.
    ctypes.windll.kernel32.SetConsoleCtrlHandler(None, False)
    supervisor.POLITE_LIMIT = 0.5
    lab = supervisor.Supervisor(pathlib.Path(run_dir))
    if what == "forget":
        start(lab)
        sys.exit(5)
    try:
        with lab:
            start(lab)
            if what == "wait":
                time.sleep(60)
            elif what == "starting":
                lab.start("slow", CHILD, "hang")
            elif what == "gap":
                supervisor._kernel32.AssignProcessToJobObject = lambda *_: time.sleep(60)
                lab.start("slow", CHILD, "hang")
            elif what == "run":
                print("exit code", lab.run_child("workflow", CHILD, "work", *args), flush=True)
    except KeyboardInterrupt:
        print("interrupted")
    print("alive:", [name for name, alive in lab.alive().items() if alive])


def start(lab) -> None:
    ports = lab.start_many({"one": (CHILD, ("serve",), None), "two": (CHILD, ("family",), None)})
    print(json.dumps({"pid": os.getpid(), "ports": list(ports.values())}), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
