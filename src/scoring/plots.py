"""Regret against each cost axis, one PNG per axis. Nothing here opens a window."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from src.scoring.score import ScoreRow  # noqa: E402

AXES = {   # attribute -> (file stem, axis label)
    "plates": ("plates", "plates used"),
    "wells": ("wells", "wells used"),
    "eur": ("eur", "reagent cost (EUR)"),
    "minutes": ("minutes", "simulated minutes"),
    "tool_calls": ("tool_calls", "tool calls: lower bound (CLI also counts status and failed calls)"),
}


def regret_vs_cost(rows: list[ScoreRow], out_dir: Path) -> list[Path]:
    """One figure per cost axis: regret (cycles) on y. Circles are successes, triangles fragile
    successes, crosses failures. Points are coloured by strategy."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    names = list(dict.fromkeys(r.strategy for r in rows))
    colours = {n: f"C{i}" for i, n in enumerate(names)}
    paths = []
    for attr, (stem, label) in AXES.items():
        fig, ax = plt.subplots(figsize=(7, 4.5))
        for kind, marker, text in (("ok", "o", "success"), ("fragile", "^", "fragile success"),
                                   ("fail", "x", "failure")):
            for name in names:
                pts = [r for r in rows if r.strategy == name and _kind(r) == kind]
                if pts:
                    ax.scatter([getattr(r, attr) for r in pts], [r.regret for r in pts],
                               marker=marker, color=colours[name], alpha=0.7, s=45,
                               label=f"{name}: {text}")
        ax.set_xlabel(label)
        ax.set_ylabel("regret (cycles)")
        ax.set_title(f"Regret against {stem.replace('_', ' ')}")
        ax.legend(fontsize=7)
        fig.tight_layout()
        path = out_dir / f"regret_vs_{stem}.png"
        fig.savefig(path, dpi=120)
        plt.close(fig)
        paths.append(path)
    return paths


def _kind(r: ScoreRow) -> str:
    return "fail" if not r.success else ("fragile" if r.fragile else "ok")
