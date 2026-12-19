"""The agent must never see the hidden truth: nothing under src/agent/ may reach src/lab/truth*."""

import ast
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _docstrings(tree: ast.AST) -> set[int]:
    """ids of the string nodes that are docstrings: they describe, they do not import."""
    ids = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                ids.add(id(body[0].value))
    return ids


def find_truth_imports(paths) -> dict[pathlib.Path, list[str]]:
    """Every file among `paths` that reaches truth.py, with how it does.

    Static imports are read from the syntax tree. A dynamic import is any string literal in
    the code (not a docstring or comment) that mentions truth, in a file that can import by
    name (importlib or __import__).
    """
    offenders = {}
    for path in paths:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        docstrings = _docstrings(tree)
        found, strings, can_import_by_name = [], [], False
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                found += [a.name for a in node.names if "truth" in a.name]
                can_import_by_name |= any(a.name == "importlib" for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                found += [n for n in [node.module or ""] + [a.name for a in node.names] if "truth" in n]
                can_import_by_name |= (node.module or "").startswith("importlib")
            elif isinstance(node, ast.Name) and node.id == "__import__":
                can_import_by_name = True
            elif (isinstance(node, ast.Constant) and isinstance(node.value, str)
                  and id(node) not in docstrings):
                strings.append(node.value)
        if any("truth" in s for s in strings) and (can_import_by_name or any("lab.truth" in s for s in strings)):
            found.append("dynamic reference to truth")
        if found:
            offenders[path] = found
    return offenders


def test_no_module_under_src_agent_reaches_the_truth():
    assert find_truth_imports((ROOT / "src" / "agent").rglob("*.py")) == {}


def test_the_checker_catches_every_way_of_reaching_the_truth(tmp_path):
    for i, line in enumerate(["import src.lab.truth",
                              "from src.lab.truth import well_truth",
                              "from src.lab import truth",
                              "import importlib; importlib.import_module('src.lab.' + 'truth')"]):
        (tmp_path / f"m{i}.py").write_text(line + "\n", encoding="utf-8")
    (tmp_path / "innocent.py").write_text("import math\n", encoding="utf-8")
    assert len(find_truth_imports(tmp_path.rglob("*.py"))) == 4


def test_the_public_lab_modules_do_not_reach_the_truth():
    public = [ROOT / "src" / "lab" / name for name in ("primers.py", "contents.py")]
    assert find_truth_imports(public) == {}
