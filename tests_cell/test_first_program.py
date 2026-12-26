"""docs/cell/01-first-program.py, started like a beginner starts it."""

import asyncio
import re
import socket
import subprocess
import sys
import time

import pytest

from src.cell.referee.small_lab import small_lab
from tests_cell.conftest import ROOT

PROGRAM = ROOT / "docs" / "cell" / "01-first-program.py"


def test_the_first_program_runs_and_leaves_nothing_behind():
    begin = time.monotonic()
    done = subprocess.run([sys.executable, str(PROGRAM.relative_to(ROOT))], cwd=ROOT, capture_output=True, text=True, timeout=150)
    assert (done.returncode, done.stderr) == (0, "")
    assert time.monotonic() - begin < 100, "213 lab seconds at 20 times speed are 11 real ones; without the speed it would be 213"
    steps = [line.split("  ", 1) for line in done.stdout.splitlines()]
    assert [text.split(" ")[0] for _, text in steps] == ["connected", "homed", "spun", "bye"]
    hours = [re.fullmatch(r"(\d+):(\d\d):(\d\d)", clock).groups() for clock, _ in steps]
    times = [int(h) * 3600 + int(m) * 60 + int(s) for h, m, s in hours]
    assert 14 <= times[1] - times[0] <= 25, "home takes 15 s of lab time"
    assert 197 <= times[2] - times[1] <= 215, "46 s to speed up, 60 s at full speed, 92 s to brake"
    port = int(re.search(r"port (\d+)", done.stdout).group(1))
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", port), timeout=2)


def test_it_is_short():
    assert len(PROGRAM.read_text(encoding="utf-8").splitlines()) <= 25


def test_a_machine_that_does_not_exist():
    with pytest.raises(ValueError, match="toaster.*microspin"):
        with small_lab("toaster"):
            pass
