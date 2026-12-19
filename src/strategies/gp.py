"""Bayesian optimisation with a Gaussian process, written in numpy (no scipy, no scikit-learn).

What it optimises: the same thing the random search does. Each condition (pair, Ta, Mg2+, primer
amount) is run as a template well beside its no-template control and scored y = mean Cq if the
melt is clean and the control dark, else 40 (the cycle count: no usable result). Lower is better.

The model: one GP per primer pair (the pairs are different molecules, so they share nothing but
the method) over three inputs scaled to [0, 1]: Ta and Mg2+ linearly, primer amount on a log
scale. RBF kernel with one length scale per input, a noise term on the diagonal, solved through
`numpy.linalg.cholesky`. Length scales, signal variance and noise are picked by a coarse grid
search on the log marginal likelihood, refitted before each plate.

The plates:
1. A space-filling design: eight row temperatures, one from each eighth of the block; per pair 24
   conditions with Mg2+ and primer amount spread Latin-hypercube style, three per row.
2-3. 48 conditions chosen one at a time by expected improvement (normal CDF through `math.erf`)
   over a candidate grid of both pairs. After each pick the chosen point is added as a fantasy
   observation at its predicted mean ("Kriging believer"): the means stay, the uncertainty
   around it shrinks, and the incumbent becomes the better of the two. Each candidate is picked
   at most once per plate; without that, EI on this noisy, cliff-edged objective spent up to 42
   of a plate's 48 conditions replicating one point (docs/LOG.md, plan 8). The block sets one Ta
   per row: once eight temperatures are in use, only conditions at those temperatures (in rows
   with room) compete.

The answer: of the conditions that passed, the one whose fitted mean Cq is lowest, so one lucky
reading does not win on noise alone.
"""
from __future__ import annotations

import itertools
import math

import numpy as np

from src.lab.recipe import MG_RANGE, PRIMER_PAIR_NAMES, PRIMER_RANGE_NM, ROWS, TA_RANGE, Layout
from src.strategies.base import (CYCLES, Condition, PlateRecord, observed_conditions,
                                 paired_layout)

FAIL_CQ = float(CYCLES)
CONDITIONS_PER_ROW = 6
CONDITIONS_PER_PLATE = CONDITIONS_PER_ROW * len(ROWS)

TA_GRID = tuple(float(t) for t in np.arange(TA_RANGE[0], TA_RANGE[1] + 0.5, 1.0))
MG_GRID = tuple(round(float(m), 2) for m in np.arange(MG_RANGE[0], MG_RANGE[1] + 0.125, 0.25))
PRIMER_GRID = (50.0, 75.0, 100.0, 150.0, 250.0, 400.0, 600.0, 1000.0)

LENGTH_SCALES = (0.08, 0.15, 0.3, 0.6)
SIGNAL_VARIANCES = (0.5, 1.0, 2.0)
NOISE_VARIANCES = (0.01, 0.05, 0.2)
XI_CQ = 0.01          # exploration margin in EI, cycles


def _unit(ta: float, mg: float, primer_nM: float) -> tuple[float, float, float]:
    """A condition's (Ta, Mg2+, primer) scaled to [0, 1]; primer on a log scale."""
    lo, hi = PRIMER_RANGE_NM
    return ((ta - TA_RANGE[0]) / (TA_RANGE[1] - TA_RANGE[0]),
            (mg - MG_RANGE[0]) / (MG_RANGE[1] - MG_RANGE[0]),
            math.log(primer_nM / lo) / math.log(hi / lo))


def _rbf(a: np.ndarray, b: np.ndarray, ls: np.ndarray, sf2: float) -> np.ndarray:
    d = (a[:, None, :] - b[None, :, :]) / ls
    return sf2 * np.exp(-0.5 * np.sum(d * d, axis=-1))


_erf = np.vectorize(math.erf)


def expected_improvement(best: float, mu: np.ndarray, sd: np.ndarray) -> np.ndarray:
    """EI for minimisation: E[max(best - xi - f, 0)] under f ~ N(mu, sd^2)."""
    imp = best - XI_CQ - mu
    z = imp / sd
    cdf = 0.5 * (1.0 + _erf(z / math.sqrt(2.0)))
    pdf = np.exp(-0.5 * z * z) / math.sqrt(2.0 * math.pi)
    return imp * cdf + sd * pdf


class _GP:
    """A GP fitted to (x, y); predictions in the original units of y (cycles)."""

    def __init__(self, x: np.ndarray, y: np.ndarray):
        self.x = x
        self.y_mean = float(y.mean())
        spread = float(y.std())
        self.y_sd = spread if spread > 1e-9 else 1.0
        z = (y - self.y_mean) / self.y_sd
        d2 = (x[:, None, :] - x[None, :, :]) ** 2
        n = len(x)
        best = None
        for ls in itertools.product(LENGTH_SCALES, repeat=3):
            ls = np.array(ls)
            shape = np.exp(-0.5 * (d2 @ (1.0 / ls ** 2)))
            for sf2 in SIGNAL_VARIANCES:
                for sn2 in NOISE_VARIANCES:
                    chol = np.linalg.cholesky(sf2 * shape + sn2 * np.eye(n))
                    alpha = np.linalg.solve(chol.T, np.linalg.solve(chol, z))
                    lml = (-0.5 * float(z @ alpha) - float(np.sum(np.log(np.diag(chol))))
                           - 0.5 * n * math.log(2.0 * math.pi))
                    if best is None or lml > best[0]:
                        best = (lml, ls, sf2, sn2, chol, alpha)
        _, self.ls, self.sf2, self.sn2, self.chol, self.alpha = best

    def predict(self, c: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Standardised posterior mean and the whitened cross-covariance V = L^-1 K(x, c)."""
        kxc = _rbf(self.x, c, self.ls, self.sf2)
        return kxc.T @ self.alpha, np.linalg.solve(self.chol, kxc)

    def to_cycles(self, mu_std: np.ndarray) -> np.ndarray:
        return self.y_mean + self.y_sd * mu_std


class _Candidates:
    """One pair's candidate grid, its posterior, and the fantasies added so far this plate."""

    def __init__(self, pair: str, gp: _GP):
        self.pair, self.gp = pair, gp
        self.conditions = [(pair, ta, mg, p)
                           for ta in TA_GRID for mg in MG_GRID for p in PRIMER_GRID]
        self.x = np.array([_unit(ta, mg, p) for _, ta, mg, p in self.conditions])
        self.ta = np.array([c[1] for c in self.conditions])
        mu_std, self.v = gp.predict(self.x)
        self.mu = gp.to_cycles(mu_std)
        self.var = np.maximum(gp.sf2 - np.sum(self.v * self.v, axis=0), 1e-12)
        self.fantasies: list[np.ndarray] = []
        self.chosen: list[int] = []        # each candidate at most once per plate

    def ei(self, best: float) -> np.ndarray:
        return expected_improvement(best, self.mu, self.gp.y_sd * np.sqrt(self.var))

    def add_fantasy(self, i: int) -> None:
        """Observe candidate i at its own mean: means stay, variances near it shrink."""
        cov = (_rbf(self.x, self.x[i:i + 1], self.gp.ls, self.gp.sf2)[:, 0]
               - self.v.T @ self.v[:, i])
        for u in self.fantasies:
            cov = cov - u * u[i]
        u = cov / math.sqrt(self.var[i] + self.gp.sn2)
        self.fantasies.append(u)
        self.chosen.append(i)
        self.var = np.maximum(self.var - u * u, 1e-12)


def _data(history: list[PlateRecord]) -> dict[str, tuple[list[Condition], np.ndarray]]:
    """Per pair: the conditions with both a template reading and a control, and their y."""
    out = {pair: ([], []) for pair in PRIMER_PAIR_NAMES}
    for cond, obs in observed_conditions(history).items():
        if obs.template and obs.ntc:
            out[cond[0]][0].append(cond)
            out[cond[0]][1].append(obs.mean_cq if obs.passes else FAIL_CQ)
    return {pair: (conds, np.array(ys)) for pair, (conds, ys) in out.items()}


def _fit(conds: list[Condition], ys: np.ndarray) -> _GP | None:
    if not conds:
        return None
    return _GP(np.array([_unit(ta, mg, p) for _, ta, mg, p in conds]), ys)


class GaussianProcessBO:
    name = "gp"

    def __init__(self, seed: int):
        # Its own generator, apart from the lab's default_rng([seed, plate_index]).
        self.rng = np.random.default_rng([seed, 8_000])

    def next_layout(self, history: list[PlateRecord]) -> Layout:
        return self._space_filling() if not history else self._batch(history)

    def _space_filling(self) -> Layout:
        n_rows = len(ROWS)
        strata = self.rng.permutation(n_rows) + self.rng.uniform(size=n_rows)
        temps = [round((TA_RANGE[0] + (TA_RANGE[1] - TA_RANGE[0]) * float(s) / n_rows) * 2) / 2
                 for s in strata]          # to the nearest 0.5 degC
        per_pair = CONDITIONS_PER_PLATE // len(PRIMER_PAIR_NAMES)
        per_row = per_pair // n_rows
        rows: list[list[Condition]] = [[] for _ in range(n_rows)]
        lo, hi = PRIMER_RANGE_NM
        for pair in PRIMER_PAIR_NAMES:
            mg_u = (self.rng.permutation(per_pair) + self.rng.uniform(size=per_pair)) / per_pair
            p_u = (self.rng.permutation(per_pair) + self.rng.uniform(size=per_pair)) / per_pair
            for i in range(per_pair):
                mg = round(MG_RANGE[0] + (MG_RANGE[1] - MG_RANGE[0]) * float(mg_u[i]), 2)
                primer_nM = float(min(max(round(lo * (hi / lo) ** float(p_u[i])), lo), hi))
                r = i // per_row
                rows[r].append((pair, min(max(temps[r], TA_RANGE[0]), TA_RANGE[1]), mg,
                                primer_nM))
        return paired_layout(rows)

    def _batch(self, history: list[PlateRecord]) -> Layout:
        data = _data(history)
        observed_y = np.concatenate([ys for _, ys in data.values()])
        best = float(observed_y.min()) if len(observed_y) else FAIL_CQ
        pools = [_Candidates(pair, gp) for pair, (conds, ys) in data.items()
                 if (gp := _fit(conds, ys)) is not None]
        rows: list[tuple[float, list[Condition]]] = []
        for _ in range(CONDITIONS_PER_PLATE):
            open_temps = {ta for ta, conds in rows if len(conds) < CONDITIONS_PER_ROW}
            pick = None
            for pool in pools:
                ei = pool.ei(best)
                ei[pool.chosen] = -np.inf
                if len(rows) == len(ROWS):
                    ei = np.where(np.isin(pool.ta, list(open_temps)), ei, -np.inf)
                i = int(np.argmax(ei))
                if pick is None or ei[i] > pick[0]:
                    pick = (float(ei[i]), pool, i)
            _, pool, i = pick
            cond = pool.conditions[i]
            pool.add_fantasy(i)
            # The fantasy is an observation at the predicted mean, so it can become the incumbent.
            # Without this a point predicted below `best` keeps EI ~ best - mu however often it is
            # picked, and the whole plate goes to one condition.
            best = min(best, float(pool.mu[i]))
            row = next((r for r in rows if r[0] == cond[1] and len(r[1]) < CONDITIONS_PER_ROW),
                       None)
            if row is None:
                row = (cond[1], [])
                rows.append(row)
            row[1].append(cond)
        return paired_layout([conds for _, conds in sorted(rows, key=lambda r: r[0])])

    def answer(self, history: list[PlateRecord]) -> tuple[str, float, float, float, str]:
        observed = observed_conditions(history)
        scored = []
        for pair, (conds, ys) in _data(history).items():
            gp = _fit(conds, ys)
            if gp is None:
                continue
            mu = gp.to_cycles(gp.predict(gp.x)[0])
            scored += [(float(m), c, observed[c].passes) for m, c in zip(mu, conds)]
        passing = [s for s in scored if s[2]]
        if passing:
            mu, cond, _ = min(passing, key=lambda s: s[0])
            why = (f"lowest fitted Cq ({mu:.2f}) of the {len(passing)} conditions that passed "
                   f"(clean melt, dark control), out of {len(scored)} run")
        elif scored:
            mu, cond, _ = min(scored, key=lambda s: s[0])
            why = f"none of the {len(scored)} conditions passed; the lowest fitted Cq ({mu:.2f})"
        else:
            cond = next(iter(observed))
            why = "no condition was read; the first one run"
        pair, ta, mg, primer_nM = cond
        return pair, ta, mg, primer_nM, why
