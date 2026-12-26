"""The supervisor with real processes: start, trouble at the start, stop, sudden death, Ctrl-C."""

import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time

import pytest

from src.cell.net import JsonClient
from src.cell.referee import supervisor
from src.cell.referee.supervisor import ROOT, Supervisor

CHILD = "tests_cell.supervisor_child"
# These limits are there for something that stands still, not for something slow: a busy computer can make a second into ten. What they
# wait for happens at once or never: Windows ends all processes of a job together, and nobody else would.
TEST_LIMIT = 150    # real seconds until a test program that hangs is ended
SOON = 30           # real seconds in which a process that was ended must be gone

# Sends Ctrl-C to everything in the console of process PID. It runs as a process of its own, because it
# has to leave its own console first; so the test runner and the user's terminal never get the signal.
PRESS_CTRL_C = """
import ctypes, sys
k = ctypes.WinDLL("kernel32", use_last_error=True)
k.FreeConsole()
for ok in (k.AttachConsole(int(sys.argv[1])), k.SetConsoleCtrlHandler(None, True), k.GenerateConsoleCtrlEvent(0, 0)):
    if not ok: raise ctypes.WinError(ctypes.get_last_error())
"""


def wait_until(condition, limit: float) -> bool:
    end = time.monotonic() + limit
    while not condition():
        if time.monotonic() > end:
            return False
        time.sleep(0.01)
    return True


def is_free(port: int) -> bool:
    """Whether nobody listens there. Trying to connect would take Windows seconds to refuse."""
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            probe.bind(("127.0.0.1", port))
        except OSError:
            return False
        return True


def all_free(ports) -> bool:
    return all([is_free(port) for port in ports])


@pytest.fixture
def lab(tmp_path):
    with Supervisor(tmp_path) as lab:
        yield lab


def log_of(tmp_path, name: str) -> str:
    return (tmp_path / "private" / f"{name}.log").read_text(encoding="utf-8")


# --- start ---

async def test_start_gives_the_port_and_hands_over_the_secret(lab):
    port = lab.start("clock", "tests_cell.net_server", secret={"token": "abc"})
    client = await JsonClient.connect(port)
    assert (await client.call("secret"))["token"] == "abc"
    await client.close()
    assert lab.alive() == {"clock": True}


async def test_without_a_secret_the_process_gets_an_empty_one(lab):
    client = await JsonClient.connect(lab.start("clock", "tests_cell.net_server"))
    assert await client.call("secret") == {}
    await client.close()


def test_the_secret_is_not_on_the_command_line(lab, tmp_path):
    lab.start("mock", CHILD, "show", secret={"token": "abc"})
    assert wait_until(lambda: not lab.alive()["mock"], 2 * SOON)
    lab.stop()
    shown = json.loads(log_of(tmp_path, "mock").splitlines()[-1])
    assert shown["secret"] == {"token": "abc"}
    assert "show" in shown["public"] and "abc" not in str(shown["public"])


def test_start_many_starts_all_before_it_waits(lab, tmp_path):
    ports = lab.start_many({
        "a": (CHILD, ("meet", str(tmp_path), "a", "b"), None),
        "b": (CHILD, ("meet", str(tmp_path), "b", "a"), None)})
    assert list(ports) == ["a", "b"] and not any(map(is_free, ports.values()))


def test_a_crash_at_the_start_names_the_log(lab, tmp_path):
    with pytest.raises(RuntimeError, match=r"broken_one.*broken_one\.log"):
        lab.start("broken_one", CHILD, "crash")
    assert "this machine is broken" in log_of(tmp_path, "broken_one")
    assert lab.alive() == {"broken_one": False}


def test_a_process_that_never_gets_ready_is_ended(lab, monkeypatch):
    monkeypatch.setattr(supervisor, "START_LIMIT", 0.5)
    with pytest.raises(RuntimeError, match=r"slow.*0\.5 s.*slow\.log"):
        lab.start("slow", CHILD, "hang")
    assert lab.alive() == {"slow": False}


def test_a_secret_that_nobody_reads_does_not_block_the_start(lab, monkeypatch):
    monkeypatch.setattr(supervisor, "START_LIMIT", 0.5)
    with pytest.raises(RuntimeError, match="slow"):
        lab.start("slow", CHILD, "hang", secret={"long": "x" * 1_000_000})


def test_a_name_can_be_used_again_only_after_its_process_ended(lab, tmp_path):
    with pytest.raises(RuntimeError):
        lab.start("mock", CHILD, "crash")
    lab.start("mock", CHILD, "serve")
    with pytest.raises(ValueError, match="mock"):
        lab.start("mock", CHILD, "serve")
    assert "this machine is broken" in log_of(tmp_path, "mock")     # the first log is kept


def test_a_talkative_process_does_not_block(lab, tmp_path):
    lab.start("chat", CHILD, "chat")
    assert wait_until(lambda: not lab.alive()["chat"], 2 * SOON)
    lab.stop()
    log = log_of(tmp_path, "chat")
    assert "good morning ✓" in log and "the last line" in log
    # Output and errors share one file and nothing is lost. (A remark may land in the middle of a line.)
    assert log.count("a line that nobody reads") == 20_000
    assert log.count("a remark") == 2_000


# --- stop ---

def test_stop_ends_everything_and_can_be_called_twice(tmp_path):
    lab = Supervisor(tmp_path)
    threads = threading.active_count()
    ports = lab.start_many({"one": (CHILD, ("serve",), None), "two": (CHILD, ("family",), None)})
    assert not any(map(is_free, ports.values()))
    lab.stop()
    assert wait_until(lambda: all_free(ports.values()), SOON)
    assert lab.alive() == {"one": False, "two": False}
    assert threading.active_count() == threads
    for name in ports:
        (tmp_path / "private" / f"{name}.log").unlink()     # Windows refuses this while a file is open
    lab.stop()
    with pytest.raises(RuntimeError, match="stopped"):
        lab.start("three", CHILD, "serve")


def test_leaving_the_with_block_after_an_error_stops_everything(tmp_path):
    with pytest.raises(ZeroDivisionError):
        with Supervisor(tmp_path) as lab:
            port = lab.start("one", CHILD, "serve")
            1 / 0
    assert wait_until(lambda: is_free(port), SOON)


# --- the owner of the supervisor dies, or gets Ctrl-C ---

class Owner:
    """tests_cell/supervisor_owner.py in a hidden console of its own."""

    def __init__(self, run_dir, *what: str):
        self.process = subprocess.Popen(
            [sys.executable, "-m", "tests_cell.supervisor_owner", str(run_dir), *what], cwd=ROOT, text=True,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW)
        self.too_late = threading.Timer(TEST_LIMIT, self.process.kill)      # so that no read waits for ever
        self.too_late.start()
        first = self.process.stdout.readline()
        assert first.startswith("{"), first + self.process.stdout.read()
        self.pid, self.ports = json.loads(first).values()

    def press_ctrl_c(self) -> None:
        subprocess.run([sys.executable, "-c", PRESS_CTRL_C, str(self.process.pid)], check=True, timeout=2 * SOON,
                       creationflags=subprocess.CREATE_NO_WINDOW)

    def rest(self) -> str:
        """All it still prints; comes back when the last process that could print has ended."""
        output = self.process.stdout.read()
        self.process.wait()
        return output


@pytest.fixture
def owner(tmp_path):
    owners = []

    def start(*what: str) -> Owner:
        owners.append(Owner(tmp_path, *what))
        assert not any(map(is_free, owners[-1].ports))
        return owners[-1]

    yield start
    for one in owners:
        one.too_late.cancel()
        one.process.kill()
        one.process.wait()
        one.process.stdout.close()


def test_a_hard_kill_of_the_owner_ends_every_process(owner):
    program = owner("wait")
    os.kill(program.pid, signal.SIGTERM)    # on Windows: ended at once, no Python code runs any more
    assert wait_until(lambda: all_free(program.ports), SOON)


def test_a_hard_kill_ends_the_workflow_too(owner):
    program = owner("run")
    port = int(program.process.stdout.readline().split()[1])
    os.kill(program.pid, signal.SIGTERM)
    assert wait_until(lambda: all_free([port, *program.ports]), SOON)


def slow_port(tmp_path) -> int:
    """The port of the process "slow", which only its log tells."""
    log = tmp_path / "private" / "slow.log"
    assert wait_until(lambda: log.exists() and log.read_text().endswith("\n"), 2 * SOON)
    return int(log.read_text().split()[1])


def test_a_child_cannot_escape_in_the_moment_after_its_birth(owner, tmp_path):
    program = owner("gap")      # stands still between making a child and putting it in the second job
    port = slow_port(tmp_path)
    assert not is_free(port)
    os.kill(program.pid, signal.SIGTERM)
    assert wait_until(lambda: all_free([port, *program.ports]), SOON)


def test_an_owner_that_forgets_to_stop_leaves_nothing_and_keeps_its_exit_code(owner):
    program = owner("forget")
    assert program.rest() == ""
    assert program.process.returncode == 5
    assert wait_until(lambda: all_free(program.ports), SOON)


def test_ctrl_c_stops_everything_in_order(owner):
    program = owner("wait")
    program.press_ctrl_c()
    assert program.rest() == "interrupted\nalive: []\n"
    assert program.process.returncode == 0
    assert wait_until(lambda: all_free(program.ports), SOON)


def test_ctrl_c_works_while_a_process_is_starting(owner, tmp_path):
    program = owner("starting")
    port = slow_port(tmp_path)
    program.press_ctrl_c()
    assert program.rest() == "interrupted\nalive: []\n"
    assert wait_until(lambda: all_free([port, *program.ports]), SOON)


# --- the workflow as a child ---

def test_run_child_gives_the_exit_code_and_shows_the_output(lab, capfd):
    assert lab.run_child("workflow", CHILD, "finish", "7", secret={"word": "42 wells"}) == 7
    assert capfd.readouterr() == ("result: 42 wells\n".replace("\n", os.linesep), "a remark" + os.linesep)
    assert lab.alive() == {"workflow": False}


@pytest.mark.parametrize("how, last_words", [("", ""), ("tidy", "tidied up\n"), ("stubborn", "")])
def test_ctrl_c_ends_the_workflow_and_run_child_returns_130(owner, tmp_path, how, last_words):
    program = owner("run", how)
    word, port = program.process.stdout.readline().split()
    assert word == "working"
    program.press_ctrl_c()
    assert program.rest() == last_words + "exit code 130\nalive: []\n"
    assert wait_until(lambda: all_free([int(port), *program.ports]), SOON)
    # The machines were stopped by us, in our order: Ctrl-C itself did not reach them.
    assert "KeyboardInterrupt" not in log_of(tmp_path, "one")
