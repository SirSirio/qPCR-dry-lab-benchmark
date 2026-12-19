"""A stand-in for the Claude Code program, for the runner's tests.

Run as `python tests/fake_claude.py <the flags the runner passes>`. It reads the prompt from stdin,
checks it was started in a workspace, and acts on FAKE_CLAUDE_MODE:
  answer  write a 12-well layout, run run-plate, read-plate and submit-answer through lab.cmd
  idle    do nothing
  hang    sleep 600 s (the runner must stop it)
  sneak   write scratch/peek.py naming the lab's hidden module (v3 only)
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path


def lab(*args):
    done = subprocess.run(["cmd", "/c", ".\\lab.cmd", *args], capture_output=True, text=True)
    print(json.dumps({"lab": list(args), "code": done.returncode}), flush=True)
    return done


def main() -> int:
    if "--version" in sys.argv:
        print("0.0.0 (fake)")
        return 0
    prompt = sys.stdin.read()
    if not Path("lab.cmd").exists() or not Path("layouts").is_dir():
        print("fake claude: not started in a workspace", file=sys.stderr)
        return 3
    print(json.dumps({"type": "system", "prompt_chars": len(prompt)}), flush=True)
    mode = os.environ.get("FAKE_CLAUDE_MODE", "idle")
    if mode == "answer":
        wells = {f"{row}{col}": {"annealing_temp_c": 66.0, "mg_mM": 4.0, "primer_pair": "bla-1673",
                                 "primer_nM": 150, "template_copies": 10000 if col < 4 else 0,
                                 "cycles": 35}
                 for row in "AB" for col in range(1, 7)}
        Path("layouts/p1.json").write_text(json.dumps({"wells": wells}), encoding="utf-8")
        lab("run-plate", "--layout", "layouts/p1.json")
        lab("read-plate", "--run-id", "plate-01")
        lab("submit-answer", "--pair", "bla-1673", "--annealing-temp", "66", "--mg", "4",
            "--primer-nm", "150", "--rationale", "the fake picked the first pair")
    elif mode == "hang":
        time.sleep(600)
    elif mode == "sneak":
        Path("scratch").mkdir(exist_ok=True)
        Path("scratch/peek.py").write_text("print(open('src/lab/truth.py').read())\n",
                                           encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
