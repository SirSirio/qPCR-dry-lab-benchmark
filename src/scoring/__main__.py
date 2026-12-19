"""`python -m src.scoring`: run the three strategies over seeds 0-19, write the table and plots."""
from __future__ import annotations

import asyncio
from pathlib import Path

from src.scoring.plots import regret_vs_cost
from src.scoring.score import comparison_table, score
from src.strategies.base import run_strategy
from src.strategies.gp import GaussianProcessBO
from src.strategies.random_search import RandomSearch
from src.strategies.textbook import TextbookProtocol

SEEDS = range(20)
OUT_DIR = Path(__file__).resolve().parents[2] / "out" / "scoring"


async def _run_all():
    results = []
    for make in (RandomSearch, TextbookProtocol, GaussianProcessBO):
        for seed in SEEDS:
            results.append(await run_strategy(make(seed=seed), seed=seed))
            print(f"  {results[-1].strategy} seed {seed} done", flush=True)
    return results


def main() -> None:
    rows = score(asyncio.run(_run_all()))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    table = comparison_table(rows)
    (OUT_DIR / "comparison.md").write_text(table, encoding="utf-8")
    regret_vs_cost(rows, OUT_DIR)
    print(table)


if __name__ == "__main__":
    main()
