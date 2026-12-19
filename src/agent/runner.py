"""The round prompt, and (later tasks) the loop that runs an agent through a sealed folder.

Nothing here imports the lab: the run's `state.json` is read as plain JSON.
"""

import json
from pathlib import Path

from src.agent.workspace import PROJECT, RunPaths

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
