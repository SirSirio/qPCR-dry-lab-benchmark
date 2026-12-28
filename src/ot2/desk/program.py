"""`python -m src.ot2` without more words: opens the page, and stays until Ctrl-C."""

import json
import os
import pathlib
import signal
import sys
import time
import urllib.error
import urllib.request

from src.cell.__main__ import new_folder, only_once
from src.cell.referee.supervisor import INTERRUPTED, ROOT
from src.cell.screen.server import open_in_browser

from .desk import Desk, one_robot
from .web import Web

FOLDER = "OT2_DESK_FOLDER"          # environment variable: where tips.json and the rest are kept, for tests. Normally runs/ot2, not in git
AT = "The page to prepare a gel run is at"


def main() -> int:
    folder = pathlib.Path(os.environ.get(FOLDER) or ROOT / "runs" / "ot2")
    if there := already_open(folder / "desk.json"):
        print("The program runs already, in another window. Its page opens once more.")
        open_in_browser(there, AT)
        return 0
    web = Web()
    desk = Desk(folder, one_robot(new_folder(folder / "desk", "log"), folder / "tips.json", web.url), say=lambda text: print(text, flush=True))
    before = signal.signal(signal.SIGINT, only_once)
    try:
        web.serve(desk)
        (folder / "desk.json").write_text(json.dumps({"url": web.url}), encoding="utf-8")
        open_in_browser(web.url, AT)
        print("No real robot is connected. Ctrl-C ends the program, and a run with it.", flush=True)
        while True:
            time.sleep(0.1)                 # in short pieces: Python on Windows does not notice Ctrl-C during a long wait
    except KeyboardInterrupt:
        print("Stopped by Ctrl-C. The tips that were used are written down.", flush=True)
        return INTERRUPTED
    finally:
        (folder / "desk.json").unlink(missing_ok=True)
        web.close()
        desk.close()
        if signal.getsignal(signal.SIGINT) is only_once:
            signal.signal(signal.SIGINT, before)
        sys.stdout.flush()


def already_open(file: pathlib.Path) -> str | None:
    """The address of the page, if the program runs in another window. Two at once would count the same tips."""
    try:
        url = json.loads(file.read_text(encoding="utf-8"))["url"]
        with urllib.request.urlopen(url.replace("/?key=", "/run.json?key="), timeout=2) as answer:
            json.loads(answer.read())
        return url
    except (OSError, ValueError, KeyError, TypeError):      # no file, or a program that was killed left it behind
        return None
