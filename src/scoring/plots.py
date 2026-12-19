"""Regret against each cost axis, one PNG per axis. Nothing here opens a window."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

from src.scoring.score import ScoreRow  # noqa: E402

AXES = {   # attribute -> (file stem, axis label)
    "plates": ("plates", "plates used"),
    "wells": ("wells", "wells used"),
    "eur": ("eur", "cost (EUR, reagents + sequencing)"),
    "minutes": ("minutes", "simulated minutes"),
    "tool_calls": ("tool_calls", "tool calls: lower bound (CLI also counts status and failed calls)"),
}


KINDS = (("ok", "o", "success"), ("fragile", "^", "fragile success"),
         ("near", "s", "near miss"), ("fail", "x", "fail assay"))
DODGE = 0.012   # horizontal offset per strategy, as a share of the x range


def regret_vs_cost(rows: list[ScoreRow], out_dir: Path) -> list[Path]:
    """One figure per cost axis: regret (cycles) on y. Circles are successes, triangles fragile
    successes, squares near misses (pass but off the plateau), crosses fail-assay answers. Colour
    is the strategy. A run's cost is the same for every seed of a strategy, so each strategy is
    nudged sideways by a fixed amount and the points are translucent."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    names = list(dict.fromkeys(r.strategy for r in rows))
    colours = {n: f"C{i}" for i, n in enumerate(names)}
    paths = []
    for attr, (stem, label) in AXES.items():
        fig, ax = plt.subplots(figsize=(7.5, 4.8))
        xs = [getattr(r, attr) for r in rows]
        span = (max(xs) - min(xs)) if xs and max(xs) > min(xs) else 1.0
        for i, name in enumerate(names):
            shift = (i - (len(names) - 1) / 2) * DODGE * span
            for kind, marker, _ in KINDS:
                pts = [r for r in rows if r.strategy == name and _kind(r) == kind]
                if pts:
                    ax.scatter([getattr(r, attr) + shift for r in pts], [r.regret for r in pts],
                               marker=marker, color=colours[name], alpha=0.55, s=50)
        handles = [Line2D([], [], marker=m, linestyle="", color="0.35", label=t)
                   for _, m, t in KINDS]
        handles += [Line2D([], [], marker="o", linestyle="", color=colours[n], label=n)
                    for n in names]
        ax.legend(handles=handles, fontsize=7)
        ax.set_xlabel(label)
        ax.set_ylabel("regret (cycles)")
        ax.set_title(f"Regret against {stem.replace('_', ' ')}")
        fig.tight_layout()
        path = out_dir / f"regret_vs_{stem}.png"
        fig.savefig(path, dpi=120)
        plt.close(fig)
        paths.append(path)
    return paths


def _kind(r: ScoreRow) -> str:
    if not r.passes:
        return "fail"
    if not r.success:
        return "near"
    return "fragile" if r.fragile else "ok"
