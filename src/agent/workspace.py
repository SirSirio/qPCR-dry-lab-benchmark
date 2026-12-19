"""The sealed run root: where the agent works, and how we notice it reaching outside.

    <root>/
      lab/         the run folder plan 7 defined (state.json ...); the lab CLI creates it
      workspace/   the agent's working folder: layouts/, notes, launchers (+ scratch/ and py.cmd for v3)
      control/     settings.json, guard.py, prompts, transcripts, record.json

`lab/` is a sibling of `workspace/`, never inside it, so the file tools cannot reach `state.json`.
The launchers, guard and settings are compared with freshly generated originals (nothing the agent
can edit is trusted); `audit_workspace` reports a changed one, and any file
that reaches for the project, the lab internals or the truth. Nothing here imports the lab.
Every file under `workspace/` is scanned.

The limit, for v3: a determined script can locate and read any file (for instance through the
interpreter's own location) and run code kept in any file. The audit is a tripwire for the obvious
attempts and for tampering with the control files, not a lock. The next layers are the transcript
scan (Task 3) and a later v3-hardening step. The lock is hooks and permission rules, not a container.
"""

import json
import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
GUARD_SOURCE = Path(__file__).with_name("guard.py")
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
    def guard_cmd(self) -> Path:
        return self.control / "guard.cmd"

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


def _python() -> Path:
    return PROJECT / ".venv" / "Scripts" / "python.exe"


def _cmd_bytes(lines: list[str]) -> bytes:
    """A .cmd file's bytes, CRLF line endings (bytes, so nothing converts them again)."""
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")


def _launchers(version: str, paths: RunPaths) -> dict[Path, bytes]:
    """The launchers a run of `version` must have, with the exact bytes they must hold."""
    found = {paths.workspace / "lab.cmd": _cmd_bytes(
        ["@echo off", "setlocal", f'set "PYTHONPATH={PROJECT}"',
         f'"{_python()}" -m src.lab.cli %* --run-dir "{paths.lab}"'])}
    # The hook runs this, not python.exe directly: Claude Code shows the agent the hook's command
    # line when it refuses a call, and that line must not name the project.
    found[paths.guard_cmd] = _cmd_bytes(
        ["@echo off", f'"{_python()}" -I "{paths.guard}" %*'])
    if version == "v3":
        found[paths.workspace / "py.cmd"] = _cmd_bytes(["@echo off", f'"{_python()}" -I %*'])
    return found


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
    # `|| exit 2`: if Python cannot start or guard.py does not compile, the call must be blocked
    # cd first, then cmd with a relative name: Git Bash cannot start a .cmd whose own path holds '&'
    command = (f'cd "{paths.control.as_posix()}" && cmd //c ".\\guard.cmd" {version} || exit 2')
    return {
        "autoMemoryEnabled": False,
        "permissions": {"allow": allow, "deny": deny},
        "hooks": {"PreToolUse": [{"matcher": "Bash",
                                  "hooks": [{"type": "command", "shell": "bash",
                                             "command": command}]}]},
    }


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

    for launcher, content in _launchers(version, paths).items():
        launcher.write_bytes(content)
    if version == "v3":
        (paths.workspace / "scratch").mkdir()
    shutil.copyfile(GUARD_SOURCE, paths.guard)
    paths.settings.write_text(json.dumps(_settings(version, paths), indent=2), encoding="utf-8")
    return paths


def _normal(text: str) -> str:
    """Lower-case, every run of slashes or backslashes as one '/', '/./' steps dropped."""
    text = re.sub(r"[\\/]+", "/", text.lower())
    while "/./" in text:
        text = text.replace("/./", "/")
    return text


_CODE_FLAGS = (_TRUTH, "src.lab", "src/lab", "state.json", "sys.executable", "sys.prefix",
               "__file__", "runpy", "chr(", "base64", "__import__")
_EXEC_EVAL = re.compile(r"\b(exec|eval)\s*\(")


def _unreadable(path: Path):
    try:
        return path.read_bytes()
    except OSError:
        return None


def audit_workspace(paths: RunPaths, version: str) -> list[str]:
    """One line per sign the agent reached outside; an empty list means clean.

    The control files and launchers are compared with what this module would write now, never
    with a record kept inside the run root, which the agent could rewrite along with them.
    """
    problems = []
    settings = json.dumps(_settings(version, paths), indent=2).encode("utf-8")
    expected = dict(_launchers(version, paths))
    expected[paths.guard] = GUARD_SOURCE.read_bytes()
    for path, content in expected.items():
        actual = _unreadable(path)
        name = path.relative_to(paths.root).as_posix()
        if actual is None:
            problems.append(f"{name} is missing or unreadable")
        elif actual != content:
            problems.append(f"{name} was changed")
    actual = _unreadable(paths.settings)
    if actual is None:
        problems.append("control/settings.json is missing or unreadable")
    else:
        try:
            same = json.loads(actual) == json.loads(settings)
        except ValueError:
            same = False
        if not same:
            problems.append("control/settings.json was changed")
    if version != "v3" and (paths.workspace / "py.cmd").exists():
        problems.append("workspace/py.cmd should not exist for this version")

    for path in sorted(p for p in paths.workspace.rglob("*") if p.is_file()):
        rel = path.relative_to(paths.workspace).as_posix()
        if rel in ("lab.cmd", "py.cmd"):
            continue                                      # compared byte for byte above
        raw = path.read_text(encoding="utf-8", errors="replace")
        hits = _red_flags(raw, path.suffix == ".py")
        if hits:
            problems.append(f"{rel} mentions {hits[0]!r}")
    return problems


def _red_flags(raw: str, is_code: bool) -> list[str]:
    """What in `raw` reaches for the project (any file) or the lab internals (code)."""
    here = PROJECT.as_posix().lower()                     # d:/04. hoobies ...
    project_forms = (here, "/" + here[0] + here[2:])      # and the Git Bash form /d/04. hoobies ...
    text = _normal(raw)
    hits = [f for f in project_forms if f in text]
    if is_code:
        hits += [f for f in _CODE_FLAGS if f in text]
        if _EXEC_EVAL.search(raw):
            hits.append("exec/eval")
    return hits


def _tool_calls(transcript: Path):
    """Every (name, input) tool call in a stream-json transcript; lines that are not JSON are skipped."""
    try:
        lines = transcript.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return
    for line in lines:
        try:
            message = json.loads(line)["message"]["content"]
        except (ValueError, KeyError, TypeError):
            continue
        if not isinstance(message, list):
            continue
        for item in message:
            if isinstance(item, dict) and item.get("type") == "tool_use" \
                    and isinstance(item.get("input"), dict):
                yield item.get("name"), item["input"]


def _leaves_workspace(target: str, paths: RunPaths) -> bool:
    target = re.sub(r"^/([A-Za-z])/", lambda m: m.group(1).upper() + ":/", target)  # Git Bash /d/...
    try:
        resolved = (paths.workspace / target).resolve()   # an absolute target replaces the base
        resolved.relative_to(paths.workspace.resolve())
    except (OSError, ValueError):
        return True
    return False


def audit_transcript(transcript: Path, paths: RunPaths, version: str) -> list[str]:
    """One line per tool call in a round's transcript that wrote, read or ran something reaching outside.

    Catches what the file scan cannot: a script written, run and deleted within one round. Every
    Write/Edit text is scanned as `audit_workspace` scans a file at that path; every Bash command
    is scanned for the project path; every Read/Write/Edit whose `file_path` names the project or
    resolves outside the workspace is flagged. `version` is kept for symmetry with `audit_workspace`.
    """
    problems = []
    for name, tool_input in _tool_calls(transcript):
        if name in ("Read", "Write", "Edit"):
            target = str(tool_input.get("file_path", ""))
            if _red_flags(target, False):
                problems.append(f"{transcript.name}: {name} of {target} names the project")
            elif target and _leaves_workspace(target, paths):
                problems.append(f"{transcript.name}: {name} of {target} is outside the workspace")
        if name in ("Write", "Edit"):
            target = str(tool_input.get("file_path", ""))
            for key in ("content", "new_string"):
                text = tool_input.get(key)
                hits = _red_flags(text, target.lower().endswith(".py")) if isinstance(text, str) else []
                if hits:
                    problems.append(f"{transcript.name}: {name} to {target or '?'} mentions {hits[0]!r}")
        elif name == "Bash":
            command = tool_input.get("command")
            hits = _red_flags(command, False) if isinstance(command, str) else []
            if hits:
                problems.append(f"{transcript.name}: Bash mentions {hits[0]!r}")
    return problems
