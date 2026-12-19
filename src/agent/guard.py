"""The command guard: Claude Code's PreToolUse hook for the Bash tool.

Standalone on purpose (standard library only): it is copied into the run's `control/` folder and
run as a file with `python -I`, outside the project. Claude Code feeds it the tool call as JSON on
stdin; exit 0 allows the command, exit 2 blocks it and shows stderr to the model.

Only plain lab commands pass, `./lab.cmd <subcommand> [args]`, and for v3 also
`./py.cmd scratch/<name>.py [args]`. Anything that chains, redirects, substitutes or climbs out of
the workspace is refused, whatever else it says.
"""

import json
import re
import sys

LAB_SUBCOMMANDS = ("status", "run-plate", "read-plate", "sequence-wells",
                   "declare-criteria", "submit-answer")

_FORBIDDEN = {";": "';' (chaining)", "&": "'&' (chaining)", "|": "'|' (pipe)",
              ">": "'>' (redirect)", "<": "'<' (redirect)", "`": "a backtick (substitution)",
              "$": "'$' (substitution)", "\n": "a newline (a second command)",
              "\r": "a carriage return (a second command)"}
_PARENT_STEP = re.compile(r"""(^|[\s/\\"'=])\.\.($|[\s/\\"'])""")
_LAB = re.compile(r"\./lab\.cmd (%s)(\s.*)?" % "|".join(LAB_SUBCOMMANDS), re.DOTALL)
_PY = re.compile(r"\./py\.cmd scratch/[A-Za-z0-9_-]+\.py(\s.*)?", re.DOTALL)


def verdict(command: str, version: str) -> str | None:
    """None if the command is allowed, else the reason it is refused."""
    command = command.strip()
    for char, what in _FORBIDDEN.items():
        if char in command:
            return (f"refused: the command contains {what}. Run one plain lab command at a time; "
                    "keep rationale and criteria text free of ; & | < > $ and backticks.")
    if _PARENT_STEP.search(command):
        return "refused: the command steps up with '..'. Stay inside the workspace."
    if _LAB.fullmatch(command):
        return None
    if version == "v3" and _PY.fullmatch(command):
        return None
    allowed = "./lab.cmd <subcommand> [args]" + (
        " or ./py.cmd scratch/<name>.py [args]" if version == "v3" else "")
    return f"refused: only {allowed} is allowed (subcommands: {', '.join(LAB_SUBCOMMANDS)})."


def main() -> int:
    version = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        call = json.load(sys.stdin)
        command = call["tool_input"]["command"]
    except (ValueError, KeyError, TypeError):
        print("refused: the hook could not read the command.", file=sys.stderr)
        return 2
    reason = verdict(command, version)
    if reason is None:
        return 0
    print(reason, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
