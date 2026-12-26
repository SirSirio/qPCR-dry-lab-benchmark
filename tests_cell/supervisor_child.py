"""Small processes for test_supervisor.py. The first argument says how the process behaves."""

import json
import pathlib
import signal
import socket
import subprocess
import sys
import time

from src.cell.net import announce, read_secret


def open_port() -> int:
    """Listen for as long as this process lives, so that a test sees whether it still does."""
    global listener
    listener = socket.create_server(("127.0.0.1", 0))
    return listener.getsockname()[1]


def for_ever() -> None:
    while True:
        time.sleep(0.05)    # unlike most waits on Windows, a sleep notices Ctrl-C


def serve():
    read_secret()
    announce("serve", open_port())
    for_ever()


def crash():
    raise ValueError("this machine is broken")


def hang():
    """Never gets ready. Its port is only in its log."""
    print("hanging", open_port(), file=sys.stderr)
    for_ever()


def meet(folder: str, me: str, other: str):
    """Gets ready only when the other one runs too."""
    pathlib.Path(folder, me).touch()
    while not pathlib.Path(folder, other).exists():
        time.sleep(0.01)
    announce(me, open_port())
    for_ever()


def chat():
    """Writes far more than a pipe holds, some of it before the ready line, then ends."""
    print("good morning ✓")
    announce("chat", open_port())
    for number in range(20_000):
        print("a line that nobody reads")
        if number % 10 == 0:
            print("a remark", file=sys.stderr)
    print("the last line")


def show():
    """Tells what everybody on this computer can see of the process, and what was secret."""
    secret = read_secret()
    announce("show", open_port())
    print(json.dumps({"public": sys.orig_argv, "secret": secret}))


def family():
    """Starts a process of its own, which prints the ready line in its place."""
    child = subprocess.Popen([sys.executable, "-m", __spec__.name, "serve"], stdin=subprocess.PIPE)
    child.stdin.write(b"{}\n")
    child.stdin.flush()
    for_ever()


def finish(code: str):
    print("result:", read_secret()["word"])
    print("a remark", file=sys.stderr)
    sys.exit(int(code))


def work(how: str = ""):
    """Works until it is stopped. "tidy" ends in order when asked, "stubborn" does not listen."""
    if how == "tidy":
        signal.signal(signal.SIGBREAK, lambda *_: sys.exit(print("tidied up", flush=True)))
    if how == "stubborn":
        signal.signal(signal.SIGBREAK, signal.SIG_IGN)
    print("working", open_port(), flush=True)
    for_ever()


if __name__ == "__main__":
    globals()[sys.argv[1]](*sys.argv[2:])
