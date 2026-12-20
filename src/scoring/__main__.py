"""`python -m src.scoring [--level N] [--seeds K]`: run the baselines over seeds 0..K-1.

Level 1 (the default): the three development strategies, the table and plots to `out/scoring/`.
Levels 2-3: three chains per seed (develop, lock, measure): textbook+textbook, textbook+careful
and random_search+careful, scored on their measurement report and on their development answer;
tables to `out/scoring/level-N/`.
"""
from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

from src.scoring.plots import regret_vs_cost
from src.scoring.score import comparison_table, score, score_answer
from src.strategies.base import run_chain, run_strategy
from src.strategies.gp import GaussianProcessBO
from src.strategies.quant import CarefulQuant, TextbookQuant
from src.strategies.random_search import RandomSearch
from src.strategies.textbook import TextbookProtocol

SEEDS = 20
OUT_DIR = Path(__file__).resolve().parents[2] / "out" / "scoring"

CHAINS = ((TextbookProtocol, TextbookQuant), (TextbookProtocol, CarefulQuant),
          (RandomSearch, CarefulQuant))


async def _run_all(seeds: int):
    results = []
    for make in (RandomSearch, TextbookProtocol, GaussianProcessBO):
        for seed in range(seeds):
            results.append(await run_strategy(make(seed=seed), seed=seed))
            print(f"  {results[-1].strategy} seed {seed} done", flush=True)
    return results


async def _run_chains(level: int, seeds: int):
    results = []
    for make_dev, make_quant in CHAINS:
        for seed in range(seeds):
            results.append(await run_chain(make_dev(seed=seed), make_quant(seed=seed),
                                           seed=seed, level=level))
            print(f"  {results[-1].strategy} level {level} seed {seed} done", flush=True)
    return results


def _level_1(seeds: int) -> None:
    rows = score(asyncio.run(_run_all(seeds)))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    table = comparison_table(rows)
    (OUT_DIR / "comparison.md").write_text(table, encoding="utf-8")
    regret_vs_cost(rows, OUT_DIR)
    print(table)


def _levels_2_3(level: int, seeds: int) -> None:
    from src.scoring.quant import quant_table, score_report

    results = asyncio.run(_run_chains(level, seeds))
    quant_rows = [score_report(r.strategy, r.seed, r.level, r.answer, r.report, r.spend)
                  for r in results]
    dev_rows = [score_answer(r.strategy, r.seed, r.answer, r.dev_spend) for r in results]
    out = OUT_DIR / f"level-{level}"
    out.mkdir(parents=True, exist_ok=True)
    quant = quant_table(quant_rows)
    dev = comparison_table(dev_rows)
    (out / "quant.md").write_text(quant, encoding="utf-8")
    (out / "development.md").write_text(dev, encoding="utf-8")
    print(f"Level {level}, {seeds} seeds: measurement\n\n{quant}\nDevelopment part\n\n{dev}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m src.scoring", description=__doc__)
    parser.add_argument("--level", type=int, choices=(1, 2, 3), default=1)
    parser.add_argument("--seeds", type=int, default=SEEDS, help="seeds 0..K-1 (default 20)")
    args = parser.parse_args(argv)
    if args.seeds < 1:
        parser.error("--seeds must be at least 1")
    if args.level == 1:
        _level_1(args.seeds)
    else:
        _levels_2_3(args.level, args.seeds)


if __name__ == "__main__":
    main()
