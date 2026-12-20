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


def _text(node: ast.AST):
    """The text a string expression spells, gluing pieces together ('tru' + 'th'), else None."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = _text(node.left), _text(node.right)
        return None if left is None or right is None else left + right
    if isinstance(node, ast.JoinedStr):
        parts = [_text(v) for v in node.values if isinstance(v, ast.Constant)]
        return "".join(p for p in parts if p is not None)
    return None


def _dotted(node: ast.AST) -> str:
    names = []
    while isinstance(node, ast.Attribute):
        names.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        names.append(node.id)
    return ".".join(reversed(names))


def find_truth_imports(paths) -> dict[pathlib.Path, list[str]]:
    """Every file among `paths` that reaches truth.py, with how it does.

    Strict on purpose: an import, an attribute chain (src.lab.truth...) or any text in the code
    (a string, or strings glued together) that names truth counts. Docstrings and comments do
    not: they describe, they cannot reach anything.
    """
    offenders = {}
    for path in paths:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        docstrings = _docstrings(tree)
        found = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                found += [a.name for a in node.names if "truth" in a.name]
            elif isinstance(node, ast.ImportFrom):
                found += [n for n in [node.module or ""] + [a.name for a in node.names] if "truth" in n]
            elif isinstance(node, ast.Attribute) and node.attr == "truth":
                found.append(_dotted(node))
            elif id(node) not in docstrings:
                text = _text(node)
                if text is not None and "truth" in text:
                    found.append(f"text {text!r}")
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


def test_the_checker_also_catches_the_back_doors(tmp_path):
    back_doors = [
        "import importlib.util\nspec = importlib.util.spec_from_file_location('t', 'src/lab/truth.py')",
        "import src.lab\nbest = src.lab.truth.true_optimum('bla-1673')",
        "import src.lab\nm = getattr(src.lab, 'tru' + 'th')",
        "import sys\nm = sys.modules['src.lab.' + 'truth']",
        "import runpy\nrunpy.run_path('src/lab/truth.py')",
        "text = open('src/lab/truth.py').read()",
    ]
    for i, code in enumerate(back_doors):
        (tmp_path / f"b{i}.py").write_text(code + "\n", encoding="utf-8")
    caught = {p.name for p in find_truth_imports(tmp_path.rglob("*.py"))}
    assert caught == {f"b{i}.py" for i in range(len(back_doors))}


LAB_INTERNALS = ("src.lab.noise", "src.lab.run", "src.lab.state")


def _absolute(module: str, level: int, package: str) -> str:
    """`from ..lab import x` inside `package` (e.g. src.agent) names src.lab: resolve it."""
    if level == 0:
        return module
    base = package.split(".")
    base = base[:len(base) - (level - 1)] if level > 1 else base
    return ".".join(base + ([module] if module else []))


def find_internal_imports(paths, banned=LAB_INTERNALS, package="src.agent") -> dict[str, list[str]]:
    """Every file among `paths` importing a banned module, relative imports resolved."""
    offenders = {}
    for path in paths:
        found = []
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                mod = _absolute(node.module or "", node.level, package)
                names = [mod] + [f"{mod}.{a.name}" for a in node.names]
            else:
                continue
            found += [n for n in names for b in banned if n == b or n.startswith(b + ".")]
        if found:
            offenders[path.name] = found
    return offenders


def test_src_agent_does_not_import_the_lab_internals():
    """The agent side talks to the lab through the CLI and reads state.json as plain JSON."""
    assert find_internal_imports((ROOT / "src" / "agent").rglob("*.py")) == {}


def test_the_internals_check_resolves_relative_imports(tmp_path):
    lines = ["from ..lab import noise", "from ..lab.run import plate_outcome", "from ..lab import state",
             "import src.lab.run", "from src.lab import noise"]
    for i, line in enumerate(lines):
        (tmp_path / f"r{i}.py").write_text(line + "\n", encoding="utf-8")
    (tmp_path / "ok.py").write_text("from .guard import verdict\nfrom ..lab import recipe\n",
                                    encoding="utf-8")
    assert sorted(find_internal_imports(tmp_path.rglob("*.py"))) == [f"r{i}.py" for i in range(5)]


def test_the_hidden_samples_stay_hidden_from_agents_and_strategies():
    """Plan 12: the sample values and the inhibitor are the referee's, never a player's."""
    hidden = ("src.lab.samples", "src.lab.truth", "src.lab.noise")
    players = list((ROOT / "src" / "agent").rglob("*.py"))
    strategies = list((ROOT / "src" / "strategies").rglob("*.py"))
    assert find_internal_imports(players, hidden) == {}
    # Strategies may import noise.Fault (the record the run log reports), never the values.
    assert find_internal_imports(strategies, hidden[:2], package="src.strategies") == {}
