"""The public side of the cell must never see the hidden truth.

Nothing under experiments/, workflow/, control/, rooms/ or screen/ may reach mocks/, world/ or
referee/. The programs there know only what the machines tell them, like in a real lab.
"""

import ast
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CELL = pathlib.Path("src", "cell")
PUBLIC = ("experiments", "workflow", "control", "rooms", "screen")
PRIVATE = ("mocks", "world", "referee")
NOT_TO_IMPORT = PRIVATE + ("__main__",)     # src/cell/__main__.py belongs to the referee's side

_NAMES = "|".join(PRIVATE)
# A text counts when it can name a module or a file ("src.cell.world", "../mocks/x.py", "world"),
# or an import statement. A sentence such as "plates in the world" does not.
_REACHING_TEXT = re.compile(rf"(^|[./\\])({_NAMES})([./\\:]|$)|\bimport\b.*\b({_NAMES})\b")


def _docstrings(tree: ast.AST) -> set[int]:
    """ids of the string nodes that are docstrings: they describe, they do not import."""
    ids = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                ids.add(id(body[0].value))
    return ids


def _text(node: ast.AST) -> str | None:
    """The text a string expression spells, with glued pieces put together ("wor" + "ld"), else None."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = _text(node.left), _text(node.right)
        return None if left is None or right is None else left + right
    if isinstance(node, ast.JoinedStr):
        parts = [_text(v.value if isinstance(v, ast.FormattedValue) else v) for v in node.values]
        return "".join("?" if part is None else part for part in parts)
    return None


def _imported(node: ast.AST, package: str) -> list[str]:
    """Full names an import statement inside `package` asks for; relative imports are resolved."""
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names]
    module = node.module or ""
    if node.level:
        parts = package.split(".")
        module = ".".join(parts[:max(0, len(parts) - (node.level - 1))] + ([module] if module else []))
    return [module] + [f"{module}.{alias.name}" for alias in node.names]


def _is_private(module: str) -> bool:
    return re.sub(r"^\.?(src\.)?(cell\.)?", "", module).split(".")[0] in NOT_TO_IMPORT


def find_private_reach(root: pathlib.Path, paths) -> dict[str, list[str]]:
    """Every file among `paths` (below `root`) that reaches a private package, with how it does.

    Strict on purpose: imports, attributes (cell.world) and texts all count. Docstrings and
    comments do not: they cannot reach anything. If a harmless text is caught, choose another word.
    """
    offenders = {}
    for path in paths:
        relative = path.relative_to(root)
        package = ".".join(relative.parent.parts)
        tree = ast.parse(path.read_text(encoding="utf-8"))
        docstrings = _docstrings(tree)
        found = []
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                found += [f"import {name}" for name in _imported(node, package) if _is_private(name)]
            elif isinstance(node, ast.Attribute) and node.attr in PRIVATE:
                found.append(f"attribute .{node.attr}")
            elif id(node) not in docstrings:
                text = _text(node)
                if text is not None and _REACHING_TEXT.search(text):
                    found.append(f"text {text!r}")
        if found:
            offenders[relative.as_posix()] = found
    return offenders


@pytest.mark.parametrize("package", PUBLIC)
def test_public_packages_do_not_reach_the_private_ones(package):
    paths = list((ROOT / CELL / package).rglob("*.py"))
    assert paths, f"nothing to check in {package}/: was it renamed?"
    assert find_private_reach(ROOT, paths) == {}


def test_the_parts_both_sides_share_do_not_open_a_way_either():
    """A public module may import these, so they must not lead to the private side."""
    shared = [ROOT / CELL / "__init__.py", ROOT / CELL / "net.py", *(ROOT / CELL / "clock").rglob("*.py"),
              *(ROOT / CELL / "times").rglob("*.py")]
    assert find_private_reach(ROOT, shared) == {}


def test_every_package_is_on_one_side():
    """A new package has to be sorted into public, private or shared (clock, times)."""
    packages = {path.parent.name for path in (ROOT / CELL).glob("*/__init__.py")}
    assert packages == {*PUBLIC, *PRIVATE, "clock", "times"}


CAUGHT = {
    "plain import": "import src.cell.world.client",
    "plain import, other name": "import src.cell.mocks as m",
    "from import": "from src.cell.world.client import WorldClient",
    "package from its parent": "from src.cell import referee",
    "relative module": "from ..world.model import World",
    "relative name": "from .. import mocks",
    "relative, from the top": "from ...cell import world",
    "cell on the path": "from cell.world import model",
    "started inside the folder": "import world",
    "inside a function": "def f():\n    from ..world import model",
    "the referee's start file": "from .. import __main__",
    "attribute": "import src.cell\nsrc.cell.world.model.World()",
    "attribute of a short name": "import src.cell as c\nc.referee.supervisor",
    "importlib": "import importlib\nimportlib.import_module('src.cell.world')",
    "importlib, relative": "import importlib\nimportlib.import_module('..world.model', 'src.cell.control')",
    "importlib, glued": "import importlib\nimportlib.import_module('src.cell.' + 'wor' + 'ld')",
    "importlib, f-string": "import importlib\nn = 'model'\nimportlib.import_module(f'src.cell.world.{n}')",
    "importlib, f-string glued": "import importlib\nimportlib.import_module(f\"src.cell.{'wor' + 'ld'}\")",
    "__import__": "__import__('src.cell.mocks.pf400')",
    "getattr": "import src.cell\ngetattr(src.cell, 'world')",
    "sys.modules": "import sys\nsys.modules['src.cell.world.server']",
    "file": "open('src/cell/world/model.py').read()",
    "file, Windows form": "open('src\\\\cell\\\\world\\\\model.py').read()",
    "file, in parts": "import pathlib\npathlib.Path('src') / 'cell' / 'mocks'",
    "runpy": "import runpy\nrunpy.run_module('src.cell.referee.supervisor')",
    "command line": "import subprocess\nsubprocess.run('python -m src.cell.mocks.standin')",
    "exec": "exec('from src.cell import world')",
}

INNOCENT = {
    "public imports": "from ..net import JsonClient\nfrom ..clock.client import Clock\nfrom .plr import PLR_COMMIT",
    "words in a text": "raise ValueError('no plate anywhere in the world. Ask the referee')",
    "words in a docstring": '"""Never import src.cell.world here."""',
    "words in a comment": "x = 1    # not src.cell.world",
    "similar names": "import src.cell.rooms.worldwide\nfrom .mocks_list import x",
}


def _one_module(tmp_path: pathlib.Path, code: str) -> dict:
    path = tmp_path / CELL / "control" / "example.py"
    path.parent.mkdir(parents=True)
    path.write_text(code + "\n", encoding="utf-8")
    return find_private_reach(tmp_path, [path])


@pytest.mark.parametrize("code", CAUGHT.values(), ids=CAUGHT.keys())
def test_the_checker_catches(code, tmp_path):
    assert list(_one_module(tmp_path, code)) == ["src/cell/control/example.py"]


@pytest.mark.parametrize("code", INNOCENT.values(), ids=INNOCENT.keys())
def test_the_checker_lets_pass(code, tmp_path):
    assert _one_module(tmp_path, code) == {}


def test_relative_imports_count_from_the_package_of_an_init_file(tmp_path):
    path = tmp_path / CELL / "control" / "__init__.py"
    path.parent.mkdir(parents=True)
    path.write_text("from ..world import model\n", encoding="utf-8")
    assert len(find_private_reach(tmp_path, [path])) == 1
