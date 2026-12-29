"""Shared helpers for the tests of the cell: start one of our processes, and stop it for certain."""

import json
import pathlib
import subprocess
import sys
import threading

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
START_LIMIT = 90    # real seconds a process may take until its ready line; only for one that stands still


@pytest.fixture(autouse=True)
def tracking_as_before():
    """PyLabRobot counts tips and liquid with one switch for the whole program. A test that turns it on must not hand it to the next one."""
    from pylabrobot.resources import does_tip_tracking, does_volume_tracking, set_tip_tracking, set_volume_tracking

    tips, volumes = does_tip_tracking(), does_volume_tracking()
    yield
    set_tip_tracking(tips)
    set_volume_tracking(volumes)


@pytest.fixture
def start_module(tmp_path):
    """start_module("src.cell.clock.server", "20", secret={...}) -> (process, port).

    Starts `python -m MODULE ARGS` like the supervisor does: the secret is one line on standard
    input, which then stays open. Every process is stopped when the test ends.
    """
    started = []

    def start(module: str, *args: str, secret: dict | None = None):
        log = tmp_path / f"{len(started)}-{module}.log"
        with open(log, "wb") as errors:
            process = subprocess.Popen([sys.executable, "-m", module, *args], cwd=ROOT, stdin=subprocess.PIPE,
                                       stdout=subprocess.PIPE, stderr=errors)
        started.append(process)
        process.stdin.write(json.dumps(secret or {}).encode() + b"\n")
        process.stdin.flush()
        too_late = threading.Timer(START_LIMIT, process.kill)    # readline alone would wait for ever
        too_late.start()
        line = process.stdout.readline()
        too_late.cancel()
        if not line:
            process.wait()
            raise RuntimeError(f"{module} did not start:\n{log.read_text(errors='replace')}")
        return process, json.loads(line)["port"]

    yield start
    for process in started:
        process.kill()
    for process in started:
        process.wait()
        process.stdin.close()
        process.stdout.close()
