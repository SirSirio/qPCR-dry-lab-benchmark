"""The command guard: Claude Code's PreToolUse hook for the Bash tool.

Standalone on purpose (standard library only): it is copied into the run's `control/` folder and
run as a file with `python -I`, outside the project. Claude Code feeds it the tool call as JSON on
stdin; exit 0 allows the command, exit 2 blocks it and shows stderr to the model.

Only plain lab commands pass, `./lab.cmd <subcommand> [args]`, and for v3 also
`./py.cmd scratch/<name>.py [args]`. Anything that chains, redirects, substitutes or climbs out of
the workspace is refused, whatever else it says.

Two layers. First the raw text: any shell or cmd metacharacter refuses the call, wherever it is.
Then the words, split the way bash splits them (quotes removed, as the program will receive them):
every argument except the free text after `--text` and `--rationale` is a possible path and must
not start at a root, a home folder or a drive letter, nor step up with `..`. Checking the words, not
the raw text, is what stops `"D":/x` (and the same with a backslash before the colon), and what lets a rationale say "Option A: ...".
The sample report's `--report FILE` (plan 12) is a path like any other; its free text lives inside
the JSON file, which no shell ever reads.
"""

import json
import re
import shlex
import sys

LAB_SUBCOMMANDS = ("status", "run-plate", "read-plate", "sequence-wells",
                   "declare-criteria", "submit-answer", "report-samples")

_FORBIDDEN = {";": "';' (chaining)", "&": "'&' (chaining)", "|": "'|' (pipe)",
              ">": "'>' (redirect)", "<": "'<' (redirect)", "`": "a backtick (substitution)",
              "$": "'$' (substitution)", "\n": "a newline (a second command)",
              "\r": "a carriage return (a second command)",
              "%": "'%' (cmd expands %VAR:~n,1% into any character)",
              "^": "'^' (cmd escape)", "!": "'!' (cmd expansion)",
              "*": "'*' (the shell expands it into file names after this check)",
              "?": "'?' (the shell expands it into file names after this check)",
              "[": "'[' (the shell expands it into file names after this check)",
              "]": "']' (the shell expands it into file names after this check)",
              "{": "'{' (the shell expands it into other words after this check)",
              "}": "'}' (the shell expands it into other words after this check)",
              "~": "'~' (the shell expands it into a home folder after this check)"}
_ABSOLUTE = re.compile(r"^([/\\~]|[A-Za-z]:)")
_PARENT_STEP = re.compile(r"(^|[/\\])\.\.($|[/\\])")
_FREE_TEXT = ("--text", "--rationale")
_SCRIPT = re.compile(r"scratch/[A-Za-z0-9_-]+\.py")


def _path_problem(word: str) -> str | None:
    """Why `word`, as a path, is refused; None if it stays inside the workspace."""
    parts = word.split("=", 1) if "=" in word else [word]
    for part in parts:
        if _ABSOLUTE.match(part):
            return ("refused: an argument starts with '/', a backslash, '~' or a drive letter. "
                    "Name files relative to the workspace, like layouts/p1.json.")
        if _PARENT_STEP.search(part):
            return "refused: an argument steps up with '..'. Stay inside the workspace."
    return None


def verdict(command: str, version: str) -> str | None:
    """None if the command is allowed, else the reason it is refused."""
    command = command.strip()
    for char, what in _FORBIDDEN.items():
        if char in command:
            return (f"refused: the command contains {what}. Run one plain lab command at a time; "
                    "keep rationale and criteria text free of ; & | < > $ % ^ ! * ? [ ] { } ~ and backticks.")
    try:
        words = shlex.split(command, posix=True)
    except ValueError:
        return "refused: a quote is not closed. Put free text in one pair of double quotes."
    program, args = (words[0], words[1:]) if words else ("", [])
    free_text_next = False
    for word in args:
        if free_text_next:                 # the value of --text / --rationale: words, not a path
            free_text_next = False
            continue
        if word in _FREE_TEXT:
            free_text_next = True
            continue
        if word.split("=", 1)[0] in _FREE_TEXT and "=" in word:
            continue
        problem = _path_problem(word)
        if problem:
            return problem
    if program == "./lab.cmd" and args and args[0] in LAB_SUBCOMMANDS:
        return None
    if version == "v3" and program == "./py.cmd" and args and _SCRIPT.fullmatch(args[0]):
        return None
    allowed = "./lab.cmd <subcommand> [args]" + (
        " or ./py.cmd scratch/<name>.py [args]" if version == "v3" else "")
    return f"refused: only {allowed} is allowed (subcommands: {', '.join(LAB_SUBCOMMANDS)})."


def _main() -> int:
    version = sys.argv[1] if len(sys.argv) > 1 else ""
    call = json.load(sys.stdin)
    command = call["tool_input"]["command"]
    if not isinstance(command, str):
        raise TypeError("the command is not text")
    reason = verdict(command, version)
    if reason is None:
        return 0
    print(reason, file=sys.stderr)
    return 2


def main() -> int:
    """Any failure blocks: Claude Code lets a call through on every exit code but 2."""
    try:
        return _main()
    except BaseException as error:           # noqa: BLE001 - fail closed, whatever it was
        try:
            print(f"refused: the hook could not judge the command ({error!r}).", file=sys.stderr)
        except Exception:
            pass
        return 2


if __name__ == "__main__":
    sys.exit(main())
