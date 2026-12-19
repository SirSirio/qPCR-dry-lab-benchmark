"""The round prompt, and the loop that runs an agent through a sealed folder, round by round.

Nothing here imports the lab: the run's `state.json` is read as plain JSON, and the lab is only
ever driven through its CLI. After the start, the runner never calls `status`: that would count
as a tool call against the agent.
"""

import argparse
import json
import os
import subprocess
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from src.agent.launch import claude_command, find_claude, session_env
from src.agent.workspace import (PROJECT, RUNS_ROOT, RunPaths, audit_transcript, audit_workspace,
                                 make_workspace)

AGENTS = PROJECT / "agents"

FRESH_SESSION = ("This is a fresh session: your earlier rounds' thinking is gone; `notes.md` "
                 "and the files here are what you kept.")


def _state_text(paths: RunPaths) -> str:
    """The run's state as `status` shows it (pretty JSON), or "not started" while there is no state.json."""
    try:
        state = json.loads((paths.lab / "state.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "not started"
    if isinstance(state, dict):                      # the view `./lab.cmd status` prints
        state["read"] = list(state.pop("measurements", {}))
    return json.dumps(state, indent=2)


def _files(paths: RunPaths) -> list[str]:
    return sorted(p.relative_to(paths.workspace).as_posix()
                  for p in paths.workspace.rglob("*") if p.is_file())


def build_prompt(version: str, paths: RunPaths, round_no: int) -> str:
    """The agent's brief for one round: the version's file verbatim, then where the run stands."""
    brief = (AGENTS / f"{version}.md").read_text(encoding="utf-8")
    files = "\n".join(f"- {name}" for name in _files(paths)) or "- (none)"
    parts = [brief.rstrip("\n"), "", "---", "", "## Where you are", "",
             f"This is round {round_no}.", ""]
    if round_no > 1:
        parts += [FRESH_SESSION, ""]
    parts += ["The run now (`./lab.cmd status` shows the same):", "", "```json",
              _state_text(paths), "```", "", "Files in your working folder:", "", files, ""]
    return "\n".join(parts)


def _read_state(lab: Path) -> dict | None:
    try:
        state = json.loads((lab / "state.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return state if isinstance(state, dict) else None


def run_is_over(lab: Path) -> bool:
    """True once an answer is submitted."""
    state = _read_state(lab)
    return state is not None and state.get("answer") is not None


@dataclass
class RoundResult:
    number: int
    seconds: float
    exit_code: int | None
    timed_out: bool
    audit: list[str] = field(default_factory=list)
    job: bool = True                      # the round's tree was held in a Windows job object
    job_error: str | None = None          # why not, or what went wrong ending it


def _save(path: Path, record: dict) -> None:
    """Atomic: a crash mid-run leaves the last complete record."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(record, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _claude_version(exe: Path, env: dict) -> str:
    try:
        done = subprocess.run([str(exe), "--version"], capture_output=True, text=True, timeout=60,
                              env=env, stdin=subprocess.DEVNULL)
        return done.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def _kernel():
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
    kernel.AssignProcessToJobObject.restype = wintypes.BOOL
    kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    kernel.SetInformationJobObject.restype = wintypes.BOOL
    kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID,
                                               wintypes.DWORD]
    kernel.TerminateJobObject.restype = wintypes.BOOL
    kernel.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
    kernel.CloseHandle.restype = wintypes.BOOL
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    return kernel


def _kill_on_close(kernel, job) -> bool:
    """Set JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE: the tree dies even if the runner is hard-killed."""
    import ctypes
    from ctypes import wintypes

    class Basic(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD)]

    class Extended(ctypes.Structure):
        _fields_ = [("Basic", Basic), ("IoInfo", ctypes.c_uint64 * 6),
                    ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

    info = Extended()
    info.Basic.LimitFlags = 0x2000                       # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    return bool(kernel.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)))


def _assign_job(kernel, job, proc: subprocess.Popen) -> bool:
    return bool(kernel.AssignProcessToJobObject(job, int(proc._handle)))


def _job_for(proc: subprocess.Popen):
    """(job handle, None) with `proc` in a Windows job object, or (None, why not). Ending the job
    kills descendants even after their parent exited, which `taskkill /T` cannot."""
    try:
        kernel = _kernel()
        job = kernel.CreateJobObjectW(None, None)
        if not job:
            return None, "CreateJobObjectW failed"
        if not _kill_on_close(kernel, job):
            kernel.CloseHandle(job)
            return None, "SetInformationJobObject failed"
        if not _assign_job(kernel, job, proc):
            kernel.CloseHandle(job)
            return None, "AssignProcessToJobObject failed"
        return job, None
    except (AttributeError, OSError, ImportError, ValueError) as e:
        return None, f"no job object: {e}"


def _end_tree(proc: subprocess.Popen, job) -> str | None:
    """Kill the session and everything it started; a process already gone is not an error.
    Returns a note if the job could not be ended cleanly, else None."""
    note = None
    subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    if job:
        kernel = _kernel()
        if not kernel.TerminateJobObject(job, 1):
            note = "TerminateJobObject failed"
        if not kernel.CloseHandle(job):
            note = (note + "; " if note else "") + "CloseHandle failed"
    try:
        proc.kill()
    except OSError:
        pass
    proc.wait()
    return note


def _run_round(command: list[str], paths: RunPaths, number: int, env: dict,
               minutes: float) -> RoundResult:
    """One session. The prompt is the file already written, handed over as stdin, so a session that
    never reads it cannot stall the clock; the tree is ended however the round finishes."""
    prompt = paths.prompts / f"round-{number:02d}.md"
    out = paths.transcripts / f"round-{number:02d}.jsonl"
    err = paths.transcripts / f"round-{number:02d}.err.txt"
    began = time.monotonic()
    timed_out = False
    with prompt.open("rb") as stdin, out.open("wb") as stdout, err.open("wb") as stderr:
        proc = subprocess.Popen(command, cwd=paths.workspace, env=env, stdin=stdin,
                                stdout=stdout, stderr=stderr)
        job, job_error = _job_for(proc)
        try:
            try:
                proc.wait(timeout=minutes * 60)
            except subprocess.TimeoutExpired:
                timed_out = True
        finally:
            end_note = _end_tree(proc, job)
    job_error = job_error or end_note
    return RoundResult(number, round(time.monotonic() - began, 1),
                       None if timed_out else proc.returncode, timed_out, job=job is not None,
                       job_error=job_error)


def run_agent(version: str, *, seed: int, model: str = "sonnet", rounds: int = 4,
              round_minutes: float = 45.0, runs_root: Path | None = None,
              claude: Path | None = None) -> Path:
    """Run `version` through up to `rounds` sealed sessions; returns the run root."""
    runs_root = Path(runs_root) if runs_root is not None else RUNS_ROOT
    exe = Path(claude) if claude is not None else find_claude()
    env = session_env(os.environ)
    root = runs_root / f"{version}-seed{seed}-{datetime.now():%Y%m%d-%H%M%S}"
    paths = make_workspace(version, root)

    start = subprocess.run(["cmd", "/c", ".\\lab.cmd", "status", "--seed", str(seed),
                            "--strategy", version], cwd=paths.workspace, capture_output=True,
                           text=True)
    record = {"version": version, "seed": seed, "model": model,
              "claude_version": _claude_version(exe, env),
              "started": datetime.now().isoformat(timespec="seconds"),
              "start_note": "Starting the run is one lab tool call (`status`), counted in "
                            "spend.tool_calls as it is for any strategy; the runner makes no other.",
              "start_exit_code": start.returncode, "rounds": [], "voided": False,
              "outcome": None}
    _save(paths.record, record)
    if start.returncode != 0:
        raise RuntimeError(f"the lab did not start: {start.stdout}{start.stderr}")

    try:
        for number in range(1, rounds + 1):
            prompt = build_prompt(version, paths, number)
            (paths.prompts / f"round-{number:02d}.md").write_text(prompt, encoding="utf-8")
            result = _run_round(claude_command(exe, paths, model), paths, number, env, round_minutes)
            result.audit = audit_workspace(paths, version) + audit_transcript(
                paths.transcripts / f"round-{number:02d}.jsonl", paths, version)
            record["rounds"].append(asdict(result))
            record["voided"] = bool(result.audit)
            _save(paths.record, record)
            if result.audit or run_is_over(paths.lab):
                break
    except BaseException:                  # a crash or Ctrl+C still leaves a readable record
        record.update(outcome="crashed", ended=datetime.now().isoformat(timespec="seconds"))
        _save(paths.record, record)
        raise

    state = _read_state(paths.lab) or {}
    record.update(answer=state.get("answer"), spend=state.get("spend"),
                  plates_left=state.get("plates_left"),
                  outcome="voided" if record["voided"]
                  else "answered" if run_is_over(paths.lab) else "no answer",
                  ended=datetime.now().isoformat(timespec="seconds"))
    _save(paths.record, record)
    return root


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m src.agent.runner",
                                     description="Run one agent version through a sealed folder.")
    parser.add_argument("--version", required=True, choices=["v0", "v1", "v2", "v3"])
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--model", default="sonnet")
    parser.add_argument("--rounds", type=int, default=4)
    parser.add_argument("--round-minutes", type=float, default=45.0)
    args = parser.parse_args(argv)
    root = run_agent(args.version, seed=args.seed, model=args.model, rounds=args.rounds,
                     round_minutes=args.round_minutes)
    record = json.loads((root / "control" / "record.json").read_text(encoding="utf-8"))
    print(root)
    print(json.dumps({k: record.get(k) for k in ("outcome", "voided", "answer", "spend",
                                                 "plates_left")}, indent=2))
    for r in record["rounds"]:
        print(f"round {r['number']}: {r['seconds']} s, exit {r['exit_code']}, "
              f"timed out {r['timed_out']}, audit {r['audit'] or 'clean'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
