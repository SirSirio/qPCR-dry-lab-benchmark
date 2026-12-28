"""The steps of a run as a small text file, one line for one step, and how two runs are compared."""

import json

FIELDS = {"home": "", "pick_up": "x y z", "move": "x y z speed top", "trash": "x y z speed top", "drop": "", "aspirate": "volume rate",
          "dispense": "volume rate"}


def write(path, steps, head):
    lines = [json.dumps(head, ensure_ascii=False)]
    lines += [" ".join([what, *(v if isinstance(v, str) else str(round(v, 5)) for v in values)]) for what, *values in steps]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def read(path):
    first, *lines = path.read_text(encoding="utf-8").splitlines()
    return [[p if i == 0 or p == "direct" else float(p) for i, p in enumerate(line.split())] for line in lines], json.loads(first)


def differences(original, ours, place=0.05, amount=1e-4):
    """What differs between two lists of steps, each as a sentence. Not counted, for it changes nothing: PyLabRobot lifts the empty pipette a
    few mm straight up after each tip it threw away. And not compared: the height of the first way after a pick up. The robot has pulled the pipette
    all the way up then, in both; Opentrons' simulator does not know that and lets it start at the rack."""
    ours = [step for before, step in zip([None, *ours], ours) if not (before and before[0] == "drop" and step[0] == "move" and step[-1] == "direct")]
    found = []
    for number, (one, other) in enumerate(zip(original, ours), 1):
        kinds = FIELDS[one[0]].split()
        if one[0] != other[0]:
            found.append(f"step {number}: the original does {one}, ours {other}")
            break
        for kind, a, b in zip(kinds, one[1:], other[1:]):
            if kind == "top" and original[number - 2][0] == "pick_up":
                continue
            near = place if kind in ("x", "y", "z", "top") else amount
            if a != b and (isinstance(a, str) or isinstance(b, str) or abs(a - b) > near):
                found.append(f"step {number} {one[0]}: {kind} {a} in the original, {b} in ours")
    if len(original) != len(ours):
        found.append(f"{len(original)} steps in the original, {len(ours)} in ours")
    return found
