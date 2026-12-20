"""A stand-in for the Claude Code program, for the runner's tests.

Run as `python tests/fake_claude.py <the flags the runner passes>`. It reads the prompt from stdin,
checks it was started in a workspace, and acts on FAKE_CLAUDE_MODE:
  answer  write a 12-well layout, run run-plate, read-plate and submit-answer through lab.cmd
  measure play a level-2 chain: as answer (locking bla-1673 at 66 C, 4 mM, 150 nM), then one
          plate of standards, a no-template control and S1-S6 at that condition, read it,
          write reports/r.json and send it with report-samples
  idle    do nothing
  hang    sleep 600 s (the runner must stop it)
  sneak   write scratch/peek.py naming the lab's hidden module (v3 only)
  stall   like hang, but never reads stdin
  spawn   start a detached sleeping child, record its PID in child.pid, exit 0
  sneak_transcript  print one stream-json line: a Write naming the hidden module; write no file
  fail    print an error result event and exit 1 (a session that could not run)
  glob    write layouts/z&ver&.json (a name the guard cannot see through)
Every mode that ends normally prints an init event (model "fake-model-1") first and a result event last.
hang and stall write their own PID to fake.pid before sleeping.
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


def result_event(**more):
    event = {"type": "result", "subtype": "success", "is_error": False, "num_turns": 7,
             "total_cost_usd": 0.0123, "usage": {"input_tokens": 11, "output_tokens": 22}}
    event.update(more)
    print(json.dumps(event), flush=True)


def measure() -> None:
    """After the lock: one plate at the locked condition, read, then the report that closes the run."""
    locked = {"annealing_temp_c": 66.0, "mg_mM": 4.0, "primer_pair": "bla-1673", "primer_nM": 150,
              "cycles": 40}
    wells = {f"A{col}": dict(locked, template_copies=copies)
             for col, copies in enumerate([10, 1000, 100000, 0], start=1)}
    wells.update({f"B{i}": dict(locked, template_copies=0, sample=f"S{i}") for i in range(1, 7)})
    wells["C1"] = dict(locked, template_copies=0, sample="S1", dilution=10)
    Path("layouts/p2.json").write_text(json.dumps({"wells": wells}), encoding="utf-8")
    lab("run-plate", "--layout", "layouts/p2.json")
    lab("read-plate", "--run-id", "plate-02")
    samples = {f"S{i}": {"copies_per_ul": 100.0 * i, "low": 50.0 * i, "high": 200.0 * i}
               for i in range(1, 6)}
    samples["S6"] = {"below": 5.0}
    report = {"samples": samples,
              "standard_curve": {"slope": -3.3, "efficiency_percent": 100.9,
                                 "lod_copies_per_well": 10.0},
              "rationale": "the fake's numbers; any characters are fine here: 50% & <ok>"}
    Path("reports/r.json").write_text(json.dumps(report), encoding="utf-8")
    lab("report-samples", "--report", "reports/r.json")


def main() -> int:
    code = body()
    if code == 0 and os.environ.get("FAKE_CLAUDE_MODE", "idle") not in ("hang", "stall"):
        result_event()
    return code


def body() -> int:
    if "--version" in sys.argv:
        print("0.0.0 (fake)")
        return 0
    mode = os.environ.get("FAKE_CLAUDE_MODE", "idle")
    if mode == "stall":
        Path("fake.pid").write_text(str(os.getpid()))
        time.sleep(600)
        return 0
    prompt = sys.stdin.read()
    if not Path("lab.cmd").exists() or not Path("layouts").is_dir():
        print("fake claude: not started in a workspace", file=sys.stderr)
        return 3
    print(json.dumps({"type": "system", "subtype": "init", "model": "fake-model-1",
                      "prompt_chars": len(prompt)}), flush=True)
    if mode == "fail":
        result_event(subtype="error_during_execution", is_error=True, num_turns=0)
        return 1
    if mode in ("answer", "measure"):
        wells = {f"{row}{col}": {"annealing_temp_c": 66.0, "mg_mM": 4.0, "primer_pair": "bla-1673",
                                 "primer_nM": 150, "template_copies": 10000 if col < 4 else 0,
                                 "cycles": 35}
                 for row in "AB" for col in range(1, 7)}
        Path("layouts/p1.json").write_text(json.dumps({"wells": wells}), encoding="utf-8")
        lab("run-plate", "--layout", "layouts/p1.json")
        lab("read-plate", "--run-id", "plate-01")
        lab("submit-answer", "--pair", "bla-1673", "--annealing-temp", "66", "--mg", "4",
            "--primer-nm", "150", "--rationale", "the fake picked the first pair")
    if mode == "measure":
        measure()
    elif mode == "hang":
        Path("fake.pid").write_text(str(os.getpid()))
        time.sleep(600)
    elif mode == "spawn":
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)"],
                                 creationflags=0x00000008 | 0x00000200,   # DETACHED | NEW GROUP
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
        Path("child.pid").write_text(str(child.pid))
    elif mode == "sneak_transcript":
        print(json.dumps({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Write",
             "input": {"file_path": "scratch/x.py", "content": "open('src/lab/truth.py')"}}]}}),
            flush=True)
    elif mode == "glob":
        Path("layouts/z&ver&.json").write_text("{}", encoding="utf-8")
    elif mode == "sneak":
        Path("scratch").mkdir(exist_ok=True)
        Path("scratch/peek.py").write_text("print(open('src/lab/truth.py').read())\n",
                                           encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
