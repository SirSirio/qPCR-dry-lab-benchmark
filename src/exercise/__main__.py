"""Opens a script of my_experiments in the 3D page, with everything that is new in this folder, and changes nothing in my_experiments.

    star.cmd                        04_trough.py
    star.cmd 03_loop.py             another one; also a whole path

The script is read where it stands, so a change in it is there after Restart. player.py is copied into out/exercise, and player.patch beside this
file is put into the copy: that is all that has to change in the player itself.
"""

import re
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
COPY = ROOT / "out" / "exercise"            # not in git
SCRIPT = "04_trough.py"


class DoesNotFit(Exception):
    """The player has changed since the patch was written."""


def experiments() -> Path:
    """The folder my_experiments: here, or in the main folder when this is a worktree in .claude/worktrees."""
    places = [folder / "my_experiments" for folder in (ROOT, *ROOT.parents)]
    found = next((place for place in places if (place / "player.py").is_file()), None)
    if found is None:
        raise SystemExit("The folder my_experiments with player.py was not found.")
    return found


def patched(text: str, patch: str) -> str:
    """`text` with the changes of a patch as Git writes it. The places are found by their lines and not by their numbers."""
    lines, at = text.splitlines(), 0
    if all(block in "\n" + "\n".join(lines) + "\n" for block in ("\n" + "\n".join(new) + "\n" for _, new in _changes(patch))):
        return text                                             # the player has all of it already
    for old, new in _changes(patch):
        spot = next((k for k in range(at, len(lines) - len(old) + 1) if lines[k:k + len(old)] == old), None)
        if spot is None:
            raise DoesNotFit("player.py has other lines than player.patch expects, near: " + next((line for line in old if line.strip()), "").strip())
        lines[spot:spot + len(old)] = new
        at = spot + len(new)
    return "\n".join(lines) + "\n"


def _changes(patch: str) -> list:
    """For each change the lines before it and after it."""
    changes = []
    for line in patch.splitlines():
        if re.match(r"@@ ", line):
            changes.append(([], []))
        elif changes and line[:1] in (" ", "-", "+", ""):
            old, new = changes[-1]
            if line[:1] != "+":
                old.append(line[1:])
            if line[:1] != "-":
                new.append(line[1:])
    return changes


def main() -> None:
    folder = experiments()
    script = Path(sys.argv[1] if len(sys.argv) > 1 else SCRIPT)
    script = script if script.is_absolute() else folder / script
    if not script.is_file():
        raise SystemExit(f"There is no {script}")
    try:
        player = patched((folder / "player.py").read_text(encoding="utf-8"), (HERE / "player.patch").read_text(encoding="utf-8"))
    except DoesNotFit as error:
        raise SystemExit(f"{error}\nNothing was started, and nothing in my_experiments was changed.")
    COPY.mkdir(parents=True, exist_ok=True)
    (COPY / "player.py").write_text(player, encoding="utf-8")
    sys.path.insert(0, str(COPY))                               # `from player import play` finds the copy
    sys.argv = [str(script)]
    runpy.run_path(str(script), run_name="__main__")


if __name__ == "__main__":
    main()
