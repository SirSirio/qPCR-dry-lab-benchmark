"""An experiment is a Python file with two things in it:

    PLATES = {"P1": "incubator"}        the plates, and where each one stands at the start
    async def main(lab): ...            what happens

It may also have OBSTACLES: things that stand in the way of the arm, to see what the collision check says (only simulated).

`Experiment.read` looks at the text of the file and does not run it. So the plates can be put in place and
a mistake can be shown before anything starts, and a file that somebody else wrote does nothing yet.
"""

import ast
import importlib.util
import pathlib
import sys
from dataclasses import dataclass, field

EXPERIMENTS = pathlib.Path(__file__).resolve().parents[1] / "experiments"
EXAMPLE = 'PLATES = {"P1": "incubator"}'
OBSTACLE = 'OBSTACLES = {"box": (1560, 1500, 500, 60, 80, 120)}'


class ExperimentError(ValueError):
    """The file cannot be used as an experiment. The text says why, for the person who wrote it."""


@dataclass(frozen=True)
class Experiment:
    path: pathlib.Path
    about: str                  # the first line of the text at the top of the file
    plates: dict[str, str]      # name -> where it stands at the start
    plates_line: int            # where PLATES stands in the file
    obstacles: dict[str, tuple] = field(default_factory=dict)       # name -> x, y, z, width, depth, height in mm

    @classmethod
    def read(cls, name: str) -> "Experiment":
        """`name` is one of ours, like "spin_rounds", or the path of any other .py file."""
        path = _find(name)
        try:
            tree = ast.parse(path.read_bytes())
        except SyntaxError as error:
            raise ExperimentError(f"this is not correct Python: {error.msg}\n{place(path, error.lineno or 1)}") from None
        except ValueError as error:
            raise ExperimentError(f"this is not correct Python: {error}\n{place(path, 1)}") from None
        if not any(isinstance(part, ast.AsyncFunctionDef) and part.name == "main" for part in tree.body):
            raise ExperimentError(f"an experiment needs a function `async def main(lab)`\n{place(path, 1)}")
        plates, line = _plates(tree, path)
        return cls(path, (ast.get_docstring(tree) or "").partition("\n")[0], plates, line, _obstacles(tree, path))

    def load(self):
        """Run the file, and give its function `main`. Whatever goes wrong in the file is raised as it is.

        It may import other files from its own folder.
        """
        sys.path.append(str(self.path.parent))      # at the end: such a file must not hide a module of Python
        spec = importlib.util.spec_from_file_location(self.path.stem, self.path)
        module = importlib.util.module_from_spec(spec)
        sys.modules.setdefault(self.path.stem, module)      # some tools, like dataclasses, look for it there
        spec.loader.exec_module(module)
        return module.main


def names() -> list[str]:
    """The experiments that come with the lab."""
    return sorted(path.stem for path in EXPERIMENTS.glob("[!_]*.py"))


def place(path: pathlib.Path, line: int) -> str:
    """A line of a file, in the form that Python and most editors use."""
    return f'  File "{path}", line {line}'


def _find(name: str) -> pathlib.Path:
    if name in names():
        return EXPERIMENTS / f"{name}.py"
    path = pathlib.Path(name).resolve()
    if path.suffix != ".py":
        raise ExperimentError(f"there is no experiment {name!r}. There are: {', '.join(names())}; or give the path of a .py file")
    if not path.is_file():
        raise ExperimentError(f"there is no file {path}")
    return path


def _written_out(tree: ast.Module, name: str) -> tuple[object, int]:
    """The value of `name` in the file and its line; line 0 if it is not there, None if Python would have to work it out first."""
    for part in tree.body:
        targets = part.targets if isinstance(part, ast.Assign) else [part.target] if isinstance(part, ast.AnnAssign) else []
        if any(isinstance(target, ast.Name) and target.id == name for target in targets):
            try:
                return ast.literal_eval(part.value), part.lineno
            except (ValueError, TypeError):
                return None, part.lineno
    return None, 0


def _obstacles(tree: ast.Module, path: pathlib.Path) -> dict[str, tuple]:
    things, line = _written_out(tree, "OBSTACLES")
    if not line:
        return {}
    if not isinstance(things, dict) or not all(
            isinstance(name, str) and isinstance(box, (tuple, list)) and len(box) == 6
            and all(isinstance(number, (int, float)) for number in box) and min(box[3:]) > 0 for name, box in things.items()):
        raise ExperimentError("OBSTACLES must be a plain dictionary of names and six numbers in mm: x, y, height of the underside, width, "
                              f"depth, height. Example: {OBSTACLE}\n{place(path, line)}")
    return {name: tuple(box) for name, box in things.items()}


def _plates(tree: ast.Module, path: pathlib.Path) -> tuple[dict[str, str], int]:
    plates, line = _written_out(tree, "PLATES")
    if not line:
        raise ExperimentError(f"PLATES is missing. Example: {EXAMPLE}\n{place(path, 1)}")
    if not isinstance(plates, dict) or not all(isinstance(text, str) for pair in plates.items() for text in pair):
        raise ExperimentError("PLATES must be written out as a plain dictionary of names and places, because it is read "
                              f"before the file runs. Example: {EXAMPLE}\n{place(path, line)}")
    return plates, line
