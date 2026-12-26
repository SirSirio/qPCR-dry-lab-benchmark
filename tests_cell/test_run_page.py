"""A run with the live page: it waits for Start, and the page stays after the end until Ctrl-C."""

import json

from websockets.sync.client import connect

from tests_cell.run_bench import assert_nothing_left, command, write  # noqa: F401

NOTHING = 'PLATES = {"P1": "incubator"}\n\nasync def main(lab):\n    print("hello from the experiment")\n'


def news_until(page, run: str) -> dict:
    """Read the news of the page until the run has this status."""
    while True:
        news = json.loads(page.recv(timeout=30))
        if news.get("run") == run:
            return news


def test_start_on_the_page_and_ctrl_c_at_the_end(command, write):
    run = command(write(NOTHING), "--speed", "100")
    line = run.process.stdout.readline()
    assert "http://127.0.0.1:" in line, line + run.end()[1]
    assert run.process.stdout.readline() == "Press Start on the page.\n"
    address = line.split("http://")[1].split("/")[0]
    with connect(f"ws://{address}/ws", proxy=None) as page:
        first = news_until(page, "waiting")
        assert first["paused"] and first["speed"] == 100
        page.send(json.dumps({"type": "start"}))
        news_until(page, "finished")
    said = [run.process.stdout.readline() for _ in range(6)]
    assert said[0] == "hello from the experiment\n" and "Ctrl-C ends the program" in said[-1]
    run.press_ctrl_c()
    code, output = run.end()
    assert "Stopped" not in output and "Traceback" not in output, output
    assert_nothing_left(run)
