"""Our end of a process with a robot in it, see robot.py."""

import json
import pathlib
import secrets
import socket
import threading
import time

from src.cell.referee.supervisor import ROOT, Supervisor

PATIENCE = 60           # real seconds for an answer. The process is busy while it sets the table in 3D
CODE = ("src/ot2", "src/plr_look", "src/plr_collisions", "src/plr_models", "src/cell")


class Gone(Exception):
    """The process has ended, though nobody told it to."""


class RobotProcess:
    """It starts at once and gets ready by itself: whoever presses Start then waits less. `end` always ends all of it."""

    def __init__(self, folder: pathlib.Path, name: str, tips: pathlib.Path, home: str):
        self.born, self.log = time.time(), folder / "private" / f"{name}.log"
        self._token, self._lock = secrets.token_hex(16), threading.Lock()
        self._processes, self._socket = Supervisor(folder), None
        try:
            port = self._processes.start(name, "src.ot2.desk.robot", secret={"token": self._token, "tips": str(tips), "home": home})
            self._socket = socket.create_connection(("127.0.0.1", port), PATIENCE)
            self._answers = self._socket.makefile("rb")
        except BaseException:
            self.end()
            raise

    def ask(self, op: str, **more) -> dict:
        """How the run goes, see `Robot.as_data` there. `op`: try, go, how, stop."""
        with self._lock:
            try:
                self._socket.sendall(json.dumps({"op": op, "token": self._token, **more}).encode() + b"\n")
                answer = json.loads(self._answers.readline() or b"null")
            except (OSError, ValueError) as error:
                raise Gone(str(error)) from error
        if answer is None:
            raise Gone("it does not answer any more")
        if "error" in answer:
            raise RuntimeError(answer["error"])
        return answer

    @property
    def is_old(self) -> bool:
        """A file of the lab was changed since it started."""
        return any(file.stat().st_mtime > self.born for folder in CODE for file in (ROOT / folder).rglob("*.py"))

    def end(self) -> None:
        """A second call does nothing."""
        self._processes.stop()
        if self._socket:
            self._socket.close()
