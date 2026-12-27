"""How long the machines take: one file per machine, and the arithmetic for the rotor and the arm (motion.py).

Two sides use the same numbers, so they stand here and not in mocks/: the mock servers, and the machines that are
simulated inside PyLabRobot (control/simulated.py), which must not look into mocks/. There is nothing secret in
them: they come from the public reports in docs/equipment/deep-dive/, and faults do not belong here.
"""

import json
import math
import pathlib


def timing(machine: str) -> dict:
    """The numbers of MACHINE_timing.json without their labels: {"home": {"value": 15, "label": ...}} -> {"home": 15}."""
    table = json.loads((pathlib.Path(__file__).parent / f"{machine}_timing.json").read_text(encoding="utf-8"))
    return {name: entry["value"] for name, entry in table.items() if name != "note"}


def rpm_for(g: float) -> float:
    """The maker's formula for the MicroSpin: g = 1.12 x R x (rpm / 1000)^2, with R = 119.78 mm."""
    return 1000 * math.sqrt(g / (1.12 * 119.78))


def g_at(rpm: float) -> float:
    """The other way round."""
    return 1.12 * 119.78 * (rpm / 1000) ** 2
