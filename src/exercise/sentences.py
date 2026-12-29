"""A line of the script in the words of a person: "Give 8 x 100 uL into plate A3 to H3", and in which round of its loop it is.

The line is not run for this. `value` only looks at names, lists, numbers and wells, which changes nothing; what it cannot see that way is left out.
"""

import ast
from typing import Optional

from pylabrobot.resources import ItemizedResource, Resource

CANNOT = object()                       # there is no value to be had without running something

WORDS = {                               # command -> before the script runs, and while it does
    "setup": ("Start the robot",) * 2,
    "stop": ("Switch the robot off",) * 2,
    "pick_up_tips": ("Take tips from {where}", "Take {count} from {where}"),
    "drop_tips": ("Put the tips into {where}",) * 2,
    "return_tips": ("Put the tips back",) * 2,
    "discard_tips": ("Throw the tips away",) * 2,
    "aspirate": ("Draw liquid from {where}", "Draw {volume} from {where}"),
    "dispense": ("Give liquid into {where}", "Give {volume} into {where}"),
}


def sentence(line: ast.AST, names: Optional[dict] = None) -> str:
    """`names`: the variables of the script at this moment; without them the sentence is more general. Empty if we have no words for this command."""
    call = next((part.value for part in ast.walk(line) if isinstance(part, ast.Await) and isinstance(part.value, ast.Call) and isinstance(part.value.func, ast.Attribute)), None)
    if call is None or call.func.attr not in WORDS:
        return ""
    given = {word.arg: word.value for word in call.keywords}
    first = call.args[0] if call.args else next((given[key] for key in ("resources", "tip_spots") if key in given), None)
    general, exact = WORDS[call.func.attr]
    if "{where}" not in general:
        return general
    things = value(first, names) if first is not None and names is not None else CANNOT
    things = things if isinstance(things, (list, tuple)) else [things]
    if not things or not all(isinstance(one, Resource) for one in things):
        where = _in_the_script(first)
        return general.format(where=where) if where else general.split(" {where}")[0].rsplit(" ", 1)[0]
    volumes = value(given["volumes"], names) if "volumes" in given else CANNOT
    volume = _volume(volumes, len(things))
    if "{volume}" in exact and not volume:
        exact = general
    return exact.format(where=_named(things), count=f"{len(things)} tips" if len(things) > 1 else "a tip", volume=volume)


def round_of(loop: Optional[ast.AST], names: dict) -> str:
    """"column 7 of 12". Empty outside of a loop, and if the loop goes over something that cannot be looked at."""
    if loop is None or not isinstance(loop.target, ast.Name) or loop.target.id not in names:
        return ""
    now, over, called = names[loop.target.id], value(loop.iter, names), loop.target.id.replace("_", " ")
    shown = now.name if isinstance(now, Resource) else str(now)
    if len(shown) > 30:
        return ""
    if not isinstance(over, (range, list, tuple)) or list(over).count(now) != 1:
        return f"{called} {shown}"
    at = list(over).index(now) + 1
    return f"{called} {at} of {len(over)}" if at == now else f"{called} {shown}, round {at} of {len(over)}"


def value(node: ast.AST, names: dict):
    """What this piece of the script stands for, or CANNOT."""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        return names.get(node.id, CANNOT)
    if isinstance(node, (ast.List, ast.Tuple)):
        parts = [value(one, names) for one in node.elts]
        return CANNOT if any(one is CANNOT for one in parts) else parts
    if isinstance(node, ast.JoinedStr):
        parts = [value(one.value, names) if isinstance(one, ast.FormattedValue) and one.format_spec is None else value(one, names) for one in node.values]
        return CANNOT if any(not isinstance(one, (str, int, float)) for one in parts) else "".join(map(str, parts))
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Mult, ast.Add, ast.Sub)):
        left, right = value(node.left, names), value(node.right, names)
        plain = (list, int, float, str)
        if not isinstance(left, plain) or not isinstance(right, plain):
            return CANNOT
        try:
            return left * right if isinstance(node.op, ast.Mult) else left + right if isinstance(node.op, ast.Add) else left - right
        except TypeError:
            return CANNOT
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "range" and not node.keywords:
        parts = [value(one, names) for one in node.args]
        return range(*parts) if parts and all(isinstance(one, int) for one in parts) else CANNOT
    if isinstance(node, ast.Subscript):
        of, at = value(node.value, names), value(node.slice, names)
        if at is CANNOT or not isinstance(of, (ItemizedResource, list, tuple, dict)):
            return CANNOT
        try:
            return of[at]
        except Exception:                               # the script will say it itself when it comes there
            return CANNOT
    return CANNOT


def _named(things) -> str:
    """plate A1 to H1"""
    if all(isinstance(one.parent, ItemizedResource) for one in things) and len({id(one.parent) for one in things}) == 1:
        spots = [one.name.split("_")[-1].split("#")[0] for one in things]
        return f"{things[0].parent.name} {spots[0]}" + (f" to {spots[-1]}" if len(spots) > 1 else "")
    names = list(dict.fromkeys(one.name for one in things))
    return " and ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)


def _volume(volumes, count: int) -> str:
    volumes = volumes if isinstance(volumes, (list, tuple)) else [volumes]
    if not volumes or not all(isinstance(one, (int, float)) for one in volumes):
        return ""
    low, high = min(volumes), max(volumes)
    each = f"{low:g} uL" if low == high else f"{low:g} to {high:g} uL"
    return f"{count} x {each}" if count > 1 else each


def _in_the_script(node: Optional[ast.AST]) -> str:
    """The name of the thing as the script writes it: the only one that is known before it runs."""
    return next((part.id for part in ast.walk(node) if isinstance(part, ast.Name)), "") if node is not None else ""
