"""Opens a script of my_experiments in the 3D page, with everything that is new in this folder, and changes nothing in my_experiments.

    star.cmd                        04_trough.py
    star.cmd 03_loop.py             another one; also a whole path

If the folder pylabrobot-source is there, PyLabRobot is taken from it, with our repairs. The line at the start says which one runs.
The script is read where it stands, so a change in it is there after Restart. player.py is copied into out/exercise, and player.patch beside this
file is put into the copy: that is all that has to change in the player itself.
"""

import importlib.util
import os
import re
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
COPY = ROOT / "out" / "exercise"            # not in git
SCRIPT = "04_trough.py"
REPAIRED = "pylabrobot-source"             # our copy of PyLabRobot, in the main folder; .venv-cell stays as it is


class DoesNotFit(Exception):
    """The player has changed since the patch was written."""


def experiments() -> Path:
    """The folder my_experiments: here, or in the main folder when this is a worktree in .claude/worktrees."""
    places = [folder / "my_experiments" for folder in (ROOT, *ROOT.parents)]
    found = next((place for place in places if (place / "player.py").is_file()), None)
    if found is None:
        raise SystemExit("The folder my_experiments with player.py was not found.")
    return found


def take_the_repaired_pylabrobot() -> None:
    """Puts the folder pylabrobot-source first, as PYTHONPATH does, if it is there. It is done here and not in star.cmd: there it would stay in the
    terminal after the page is closed, and every other program started in it would get this PyLabRobot, too."""
    found = next((folder / REPAIRED for folder in (ROOT, *ROOT.parents) if (folder / REPAIRED / "pylabrobot" / "__init__.py").is_file()), None)
    if found is not None:
        sys.path.insert(0, str(found))
        os.environ["PYTHONPATH"] = os.pathsep.join(filter(None, [str(found), os.environ.get("PYTHONPATH")]))     # for programs that a script starts


def which_pylabrobot() -> str:
    """One line for the terminal: the repaired PyLabRobot, or the installed one."""
    folder = Path(importlib.util.find_spec("pylabrobot").origin).parent
    if (folder / "lib" / "liquid_handling" / "liquid_sharing.py").is_file():
        return f"PyLabRobot: our repaired copy ({folder.parent.name}). Tips that draw together share what is in the trough."
    return "PyLabRobot: the installed one, without our repairs. When a trough runs short, the first channels get all of it and the last ones nothing."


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
    take_the_repaired_pylabrobot()
    print(which_pylabrobot(), flush=True)
    COPY.mkdir(parents=True, exist_ok=True)
    (COPY / "player.py").write_text(player, encoding="utf-8")
    sys.path.insert(0, str(COPY))                               # `from player import play` finds the copy
    sys.argv = [str(script)]
    runpy.run_path(str(script), run_name="__main__")


if __name__ == "__main__":
    main()
