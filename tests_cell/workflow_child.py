"""The real workflow process, only without opening a browser. Used by run_bench.py for runs with the page."""

import runpy

from src.cell.screen import server


def only_print(url: str, text: str = "The lab is shown at") -> None:
    print(f"{text} {url}", flush=True)


if __name__ == "__main__":
    server.open_in_browser = only_print
    runpy.run_module("src.cell.workflow.run", run_name="__main__")
