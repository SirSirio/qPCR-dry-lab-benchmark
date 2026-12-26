"""The shared start of all mocks, with the real clock and the real world."""

import json
import pathlib
import re

from src.cell import times
from src.cell.mocks import common


async def test_a_mock_finds_clock_and_world(start_module, monkeypatch):
    _, clock_port = start_module("src.cell.clock.server")
    _, world_port = start_module("src.cell.world.server", secret={"token": "secret", "room": "g"})
    line = {"clock_port": clock_port, "world_port": world_port, "token": "secret"}
    monkeypatch.setattr(common, "read_secret", lambda: line)
    clock, world, secret = await common.connect("a mock")
    await world.put("P1", "incubator.slot1")
    assert await world.at("incubator.slot1") == "P1" and await clock.now() == 0 and secret == line
    await clock.close()
    await world.close()


def test_the_log_is_one_json_line_per_event(capsys):
    common.log(12.34567, "door", state="open")
    assert json.loads(capsys.readouterr().err) == {"t": 12.346, "event": "door", "state": "open"}


def test_every_time_without_a_source_is_marked():
    """Plan 14: every duration without a maker's source has the label "estimate"."""
    labels = re.compile("published|manual|code|recorded|inferred|estimate")
    files = list(pathlib.Path(times.__file__).parent.glob("*.json"))
    assert files
    for path in files:
        for name, entry in json.loads(path.read_text(encoding="utf-8")).items():
            assert name == "note" or labels.match(entry["label"]), (path.name, name)
