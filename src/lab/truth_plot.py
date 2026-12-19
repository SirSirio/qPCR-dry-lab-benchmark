"""Pictures of the hidden truth, for people only (spec section 7). Never shown to the agent.

    .venv\\Scripts\\python.exe -m src.lab.truth_plot      -> out/truth/*.png

- cq_map_<pair>.png: Cq over annealing temperature x Mg2+ at the reference conditions
  (250 nM primer, 100 template copies, 40 cycles). Settings where the assay fails (melt not
  clean, or the no-template control lights up) are greyed and hatched; the optimum is starred.
- ta_curves.png: Cq against annealing temperature at 1.75 mM Mg2+, one panel per pair, for
  100 copies, 10 000 copies and the no-template control.
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from src.lab.contents import WellContents  # noqa: E402
from src.lab.primers import PRIMER_PAIRS  # noqa: E402
from src.lab.truth import (MG_GRID, REFERENCE_CYCLES, REFERENCE_PRIMER_NM,  # noqa: E402
                           REFERENCE_TEMPLATE_COPIES, TA_GRID, _grid, assay_passes,
                           true_optimum, well_truth)

# Default validated palette (dataviz skill, references/palette.md), light mode.
SURFACE = "#ffffff"
TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#e6e6e6"
FAIL_GREY = "#d9d9d9"
SERIES = ["#257de0", "#f47230", "#00b894"]           # categorical slots 1-3
BLUE_RAMP = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
CQ_RANGE = (22.0, 40.0)                               # shared colour scale for both maps
CURVE_MG = 1.75

plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": TEXT_2, "axes.labelcolor": TEXT, "xtick.color": TEXT_2,
    "ytick.color": TEXT_2, "text.color": TEXT, "axes.spines.top": False,
    "axes.spines.right": False, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
    "hatch.color": "#a6a6a6", "hatch.linewidth": 0.6,
})


def _reference(pair_name: str, ta: float, mg: float, primer_nM: float, copies: float):
    return well_truth(WellContents(ta, mg, pair_name, primer_nM, copies, REFERENCE_CYCLES))


def _cq_map(pair_name: str, path: Path) -> Path:
    o = true_optimum(pair_name)
    tas, mgs = np.array(_grid(TA_GRID, 1)), np.array(_grid(MG_GRID, 2))
    cq = np.empty((len(mgs), len(tas)))
    fails = np.zeros_like(cq, dtype=bool)
    for j, mg in enumerate(mgs):
        for i, ta in enumerate(tas):
            cq[j, i] = _reference(pair_name, ta, mg, o.primer_nM, REFERENCE_TEMPLATE_COPIES).cq
            fails[j, i] = not assay_passes(pair_name, ta, mg, o.primer_nM)

    # Darker = lower Cq = earlier, stronger signal.
    cmap = LinearSegmentedColormap.from_list("cq", BLUE_RAMP[::-1])
    fig, ax = plt.subplots(figsize=(8.0, 5.2), dpi=130)
    shown = np.ma.masked_where(fails, cq)
    mesh = ax.pcolormesh(tas, mgs, shown, cmap=cmap, vmin=CQ_RANGE[0], vmax=CQ_RANGE[1],
                         shading="nearest")
    ax.contourf(tas, mgs, fails.astype(float), levels=[0.5, 1.5], colors=[FAIL_GREY],
                hatches=["//"])
    bar = fig.colorbar(mesh, ax=ax, pad=0.02)
    bar.set_label("Cq, 100 copies (cycles) — darker = earlier signal")
    bar.outline.set_visible(False)

    ax.plot(o.annealing_temp_c, o.mg_mM, marker="*", markersize=17, color="#ffffff",
            markeredgecolor=TEXT, markeredgewidth=1.2, zorder=5)
    ax.annotate(f"best: {o.annealing_temp_c:.1f} °C, {o.mg_mM:.2f} mM Mg²⁺,\n{o.primer_nM:.0f} nM primers — Cq {o.cq:.1f}",
                (o.annealing_temp_c, o.mg_mM), xytext=(14, 18), textcoords="offset points",
                fontsize=9.5, color=TEXT,
                bbox=dict(boxstyle="round,pad=0.3", fc=SURFACE, ec=TEXT_2, lw=0.6),
                arrowprops=dict(arrowstyle="-", color=TEXT_2, lw=0.8))

    ax.set_xlabel("Annealing temperature (°C)")
    ax.set_ylabel("Mg²⁺ (mM)")
    ax.legend(handles=[Patch(facecolor=FAIL_GREY, hatch="//", edgecolor="#a6a6a6",
                             label="assay fails: melt not clean, or no-template control lights up")],
              loc="upper right", frameon=True, framealpha=0.95, edgecolor=GRID, fontsize=8.5)
    fig.suptitle(f"Primer pair {pair_name}: where the qPCR assay works", x=0.06, ha="left",
                 fontsize=13, fontweight="bold")
    ax.set_title(f"at its best primer amount, {o.primer_nM:.0f} nM; 100 pUC19 copies; 40 cycles   ·   "
                 "hidden truth — never shown to the agent", loc="left", fontsize=8.5, color=TEXT_2)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return path


def _ta_curves(path: Path) -> Path:
    tas = np.arange(48.0, 72.01, 0.25)
    series = [("100 copies", REFERENCE_TEMPLATE_COPIES), ("10 000 copies", 1e4),
              ("no template", 0.0)]
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.6), dpi=130, sharey=True)
    for ax, name in zip(axes, PRIMER_PAIRS):
        for colour, (label, copies) in zip(SERIES, series):
            truths = [well_truth(WellContents(t, CURVE_MG, name, REFERENCE_PRIMER_NM, copies,
                                              REFERENCE_CYCLES)) for t in tas]
            # Undetermined wells are a gap, not a point at 40: they never crossed.
            cq = np.array([np.nan if w.melt == "none" else w.cq for w in truths])
            ax.plot(tas, cq, color=colour, lw=2, label=label, solid_capstyle="round")
            lit = np.nonzero(~np.isnan(cq))[0]
            if len(lit):
                k = lit[len(lit) // 3]
                ax.annotate(label, (tas[k], cq[k]), xytext=(0, -13), textcoords="offset points",
                            fontsize=8.5, color=TEXT, ha="center")
            else:
                ax.plot([48.6, 50.2], [38.3, 38.3], color=colour, lw=2, solid_capstyle="round")
                ax.text(50.6, 38.3, f"{label}: never crosses — dark at every temperature",
                        va="center", fontsize=8.5, color=TEXT)
        ax.axhline(REFERENCE_CYCLES, color=TEXT_2, lw=1, ls="--", zorder=0)
        ax.text(71.8, REFERENCE_CYCLES - 0.5, f"{REFERENCE_CYCLES} cycles: no signal past here",
                ha="right", va="bottom", fontsize=8, color=TEXT_2)
        ax.set_title(f"Primer pair {name}", loc="left", fontsize=11, fontweight="bold")
        ax.set_xlabel("Annealing temperature (°C)")
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_xlim(48, 72)
        ax.set_ylim(REFERENCE_CYCLES + 1.5, 15)          # lower Cq (better) at the top
    axes[0].set_ylabel("Cq (cycles) — lower is earlier")
    axes[1].legend(loc="upper right", frameon=False, fontsize=8.5)
    fig.suptitle(f"Cq against annealing temperature at {CURVE_MG} mM Mg²⁺, 250 nM primers",
                 x=0.06, ha="left", fontsize=13, fontweight="bold")
    fig.text(0.06, 0.885, "hidden truth — never shown to the agent", fontsize=8.5, color=TEXT_2)
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    fig.savefig(path)
    plt.close(fig)
    return path


def plot_all(out_dir: Path) -> list[Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = [_cq_map(name, out_dir / f"cq_map_{name}.png") for name in PRIMER_PAIRS]
    paths.append(_ta_curves(out_dir / "ta_curves.png"))
    return paths


if __name__ == "__main__":
    for written in plot_all(Path("out/truth")):
        print(written)
