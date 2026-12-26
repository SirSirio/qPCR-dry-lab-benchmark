"""The workflow must not learn where the truth is: not the world's port, not the token, not the private folder."""

import json
import os
import re
import subprocess

from src.cell import __main__ as command_line
from src.cell.referee import supervisor
from tests_cell.run_bench import write  # noqa: F401

NOTHING = 'PLATES = {"P1": "incubator"}\n\nasync def main(lab):\n    pass\n'


def test_what_the_workflow_process_gets(write, tmp_path, monkeypatch, capfd):
    started = {}        # module -> (command line, environment, secret line)

    class Watched(subprocess.Popen):
        def __init__(self, command, **how):
            super().__init__(command, **how)
            self.module = command[command.index("-m") + 1]
            started[self.module] = [command, dict(how.get("env") or os.environ), None]

    send = supervisor._send_secret

    def watched_send(process, secret):
        started[process.module][2] = secret
        send(process, secret)
    monkeypatch.setattr(supervisor.subprocess, "Popen", Watched)
    monkeypatch.setattr(supervisor, "_send_secret", watched_send)

    runs, private = tmp_path / "runs", tmp_path / "hidden place"
    code = command_line.main(["run", str(write(NOTHING)), "--speed", "200", "--no-page"], runs, private)
    assert code == 0, capfd.readouterr()
    [folder], [private_folder] = runs.iterdir(), private.iterdir()
    assert (private_folder / "world.jsonl").exists() and (private_folder / "private" / "arm.log").exists()

    truth = started["src.cell.mocks.pf400"][2]          # a machine knows the way to the world
    command, environment, secret = started["src.cell.workflow.run"]
    assert set(secret) == {"addresses", "clock_port"}
    told = json.dumps([command, environment, secret]).replace("\\\\", "\\")
    assert str(folder) in told and str(truth["clock_port"]) in told, "the test looks at the wrong thing"
    assert "hidden place" not in told and truth["token"] not in told
    assert not re.search(rf"\b{truth['world_port']}\b", told)
    for path in folder.rglob("*"):                      # and its own folder does not say it either
        text = path.read_text(encoding="utf-8")
        assert "hidden place" not in text and truth["token"] not in text
