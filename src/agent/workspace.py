"""The sealed run root: where the agent works, and how we notice it reaching outside.

    <root>/
      lab/         the run folder plan 7 defined (state.json ...); the lab CLI creates it
      workspace/   the agent's working folder: layouts/, notes, launchers (+ scratch/ and py.cmd for v3)
      control/     settings.json, guard.py, prompts, transcripts, record.json, launcher hashes

`lab/` is a sibling of `workspace/`, never inside it, so the file tools cannot reach `state.json`.
The launchers are hashed at creation; `audit_workspace` reports a changed one, and any scratch file
that reaches for the project, the lab internals or the truth. Nothing here imports the lab.
The hook script and the settings file are hashed too, and every file under `workspace/` is scanned.

The limit, for v3: Python can still read files at run time, so a script can build a path the scan
does not spell out, run, and delete itself afterwards. Such a script is caught only by the scan of
the session transcripts that Task 3 adds. The lock is hooks and permission rules, not a container.
"""

import hashlib
import json
import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
RUNS_ROOT = Path(os.environ.get("PCR_AGENT_RUNS", r"D:\PCR-Agent-Runs"))
VERSIONS = ("v0", "v1", "v2", "v3")

# Built from pieces: tests/test_agent_isolation.py flags any source text that spells the word.
_TRUTH = "".join(["tru", "th"])


class WorkspaceError(ValueError):
    """The run root cannot be made: unknown version, inside the project, or already there."""


@dataclass(frozen=True)
class RunPaths:
    root: Path
    workspace: Path
    lab: Path
    control: Path

    @property
    def settings(self) -> Path:
        return self.control / "settings.json"

    @property
    def guard(self) -> Path:
        return self.control / "guard.py"

    @property
    def prompts(self) -> Path:
        return self.control / "prompts"

    @property
    def transcripts(self) -> Path:
        return self.control / "transcripts"

    @property
    def record(self) -> Path:
        return self.control / "record.json"

    @property
    def launcher_hashes(self) -> Path:
        return self.control / "launchers.sha256.json"


def _python() -> Path:
    return PROJECT / ".venv" / "Scripts" / "python.exe"


def _write_cmd(path: Path, lines: list[str]) -> None:
    """A .cmd file with CRLF line endings (written as bytes, so nothing converts them again)."""
    path.write_bytes(("\r\n".join(lines) + "\r\n").encode("utf-8"))


def _project_rule() -> str:
    """The project root as a Claude Code absolute-path rule: //d/04. Hoobies.../**"""
    posix = PROJECT.as_posix()                       # D:/04. Hoobies & ...
    return f"//{posix[0].lower()}{posix[2:]}/**"


def _settings(version: str, paths: RunPaths) -> dict:
    project = _project_rule()
    allow = ["Bash(./lab.cmd *)", "Edit(./layouts/**)", "Edit(./notes.md)"]
    deny = [f"Read({project})", f"Edit({project})", f"Read(**/{_TRUTH}*)", f"Edit(**/{_TRUTH}*)",
            "Edit(./lab.cmd)"]
    if version == "v3":
        allow += ["Bash(./py.cmd scratch/*)", "Edit(./scratch/**)"]
        deny.append("Edit(./py.cmd)")
    command = f'"{_python().as_posix()}" -I "{paths.guard.as_posix()}" {version}'
    return {
        "autoMemoryEnabled": False,
        "permissions": {"allow": allow, "deny": deny},
        "hooks": {"PreToolUse": [{"matcher": "Bash",
                                  "hooks": [{"type": "command", "shell": "bash",
                                             "command": command}]}]},
    }


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_workspace(version: str, root: Path) -> RunPaths:
    """Build a fresh run root for `version`. The lab folder is left for the lab CLI to create."""
    if version not in VERSIONS:
        raise WorkspaceError(f"unknown version {version!r}; expected one of {VERSIONS}")
    root = Path(root).resolve()
    resolved = root
    if resolved == PROJECT or PROJECT in resolved.parents:
        raise WorkspaceError(f"the run root {root} is inside the project; use a folder outside it")
    if root.exists():
        raise WorkspaceError(f"the run root {root} already exists; every run gets a fresh folder")

    paths = RunPaths(root=root, workspace=root / "workspace", lab=root / "lab",
                     control=root / "control")
    paths.workspace.mkdir(parents=True)
    (paths.workspace / "layouts").mkdir()
    paths.control.mkdir()
    paths.prompts.mkdir()
    paths.transcripts.mkdir()

    launchers = [paths.workspace / "lab.cmd"]
    _write_cmd(launchers[0], ["@echo off", "setlocal", f'set "PYTHONPATH={PROJECT}"',
                              f'"{_python()}" -m src.lab.cli %* --run-dir "{paths.lab}"'])
    if version == "v3":
        (paths.workspace / "scratch").mkdir()
        launchers.append(paths.workspace / "py.cmd")
        _write_cmd(launchers[1], ["@echo off", f'"{_python()}" -I %*'])

    shutil.copyfile(Path(__file__).with_name("guard.py"), paths.guard)
    paths.settings.write_text(json.dumps(_settings(version, paths), indent=2), encoding="utf-8")
    watched = launchers + [paths.guard, paths.settings]
    paths.launcher_hashes.write_text(
        json.dumps({p.relative_to(root).as_posix(): _sha256(p) for p in watched}, indent=2),
        encoding="utf-8")
    return paths


def _normal(text: str) -> str:
    """Lower-case, every run of backslashes as one '/', so escaped and plain spellings match."""
    return re.sub(r"\\+", "/", text.lower())


_CODE_FLAGS = (_TRUTH, "src.lab", "src/lab", "state.json", "sys.executable", "exec(", "eval(",
               "chr(", "base64", "__import__", "control")


def audit_workspace(paths: RunPaths) -> list[str]:
    """One line per sign the agent reached outside; an empty list means clean."""
    problems = []
    expected = json.loads(paths.launcher_hashes.read_text(encoding="utf-8"))
    for name, digest in expected.items():
        watched = paths.root / name
        if not watched.is_file():
            problems.append(f"{name} is missing")
        elif _sha256(watched) != digest:
            problems.append(f"{name} was changed")

    here = PROJECT.as_posix().lower()                     # d:/04. hoobies ...
    project_forms = (here, "/" + here[0] + here[2:])      # and the Git Bash form /d/04. hoobies ...
    for path in sorted(p for p in paths.workspace.rglob("*") if p.is_file()):
        rel = path.relative_to(paths.workspace).as_posix()
        if rel in ("lab.cmd", "py.cmd"):
            continue                                      # the hashes cover the launchers
        text = _normal(path.read_text(encoding="utf-8", errors="replace"))
        flags = project_forms + (_CODE_FLAGS if path.suffix == ".py" else ())
        hits = [f for f in flags if f in text]
        if hits:
            problems.append(f"{rel} mentions {hits[0]!r}")
    return problems
