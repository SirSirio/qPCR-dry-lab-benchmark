"""All tests of the cell lab, many side by side:  .venv-cell\\Scripts\\python tests_cell\\run_all.py [--slow]

A little over one minute instead of eight, because most tests only wait. Every test file runs in a process of its own. A
file that took long the last time is cut into slices: slice 2 of 3 runs every third test, beginning with the second.
--slow runs the long experiments instead, each in its own process: about four minutes.
"""

import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
TIMES = pathlib.Path(tempfile.gettempdir()) / "cell-lab-test-times.json"     # seconds of work for each file, last time
SIDE_BY_SIDE, SLICE = 16, 8                 # processes; seconds of work in one slice


def pytest_collection_modifyitems(config, items):
    """This file is also a small plugin of pytest: it leaves only the tests of one slice."""
    mine, slices = map(int, os.environ["SLICE"].split("/"))
    config.hook.pytest_deselected(items=[test for k, test in enumerate(items) if k % slices != mine])
    items[:] = [test for k, test in enumerate(items) if k % slices == mine]


def run(name: str, mine: int, slices: int, slow: bool) -> tuple[str, int, str, float]:
    begin = time.monotonic()
    command = [sys.executable, "-m", "pytest", str(HERE / name), "-p", "run_all", "-p", "no:cacheprovider"] + ["-m", "slow"] * slow
    done = subprocess.run(command, cwd=HERE.parent, capture_output=True, encoding="utf-8", errors="replace",
                          env={**os.environ, "SLICE": f"{mine}/{slices}", "PYTHONPATH": str(HERE)})
    return name, done.returncode, done.stdout + done.stderr, time.monotonic() - begin


def main(slow: bool) -> int:
    begin, times = time.monotonic(), json.loads(TIMES.read_text()) if TIMES.exists() else {}
    names = sorted(path.name for path in HERE.glob("test_*.py"))
    if slow:
        names = [name for name in names if "mark.slow" in (HERE / name).read_text(encoding="utf-8")]
    slices = {name: 4 if slow else min(4, max(1, round(times.get(name, 0) / SLICE))) for name in names}
    jobs = [(name, k, slices[name], slow) for name in sorted(names, key=lambda name: -times.get(name, 99)) for k in range(slices[name])]
    passed, failed, used = 0, 0, dict.fromkeys(names, 0.0)
    with ThreadPoolExecutor(SIDE_BY_SIDE) as pool:
        for name, code, text, seconds in pool.map(lambda job: run(*job), jobs):
            passed += sum(map(int, re.findall(r"(\d+) passed", text)[-1:]))
            used[name] += seconds
            if code != 0 and not (code == 5 and slices[name] > 1):      # 5: a slice without a test
                failed += 1
                print(f"---- {name}\n{text}")
    if not slow:
        TIMES.write_text(json.dumps(used))
    print(f"{'FAILED' if failed else 'All passed'}: {passed} tests in {len(names)} files, {time.monotonic() - begin:.0f} s")
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main("--slow" in sys.argv[1:]))
