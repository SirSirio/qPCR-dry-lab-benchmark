"""The run folder on disk: the whole of what the agent sees of its run.

    <run folder>/
      state.json               seed, strategy, plates left, spend so far, criteria, answer
      layouts/plate-01.json    the layout as asked for
      logs/plate-01.txt        the run log, including reported faults
      reads/plate-01.json      the qPCR readings, once read-plate is called
      sequencing/plate-01.json what sequencing said, per well sequenced

Every file is written atomically (to `<name>.tmp` beside it, then `os.replace`), so a reader never
sees half a file. Nothing here comes from the truth model: a plate's readings are rebuilt from the
seed and the layout (`src.lab.run.plate_outcome`), and only what the agent was shown is kept.
No PyLabRobot and no `truth.py` here.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from src.lab.costs import CostTable, Spend

STATE_FILE = "state.json"


class BudgetExhausted(RuntimeError):
    """The strategy has used all its plates."""


class NoRunError(FileNotFoundError):
    """No run has been started in this folder."""

    def __str__(self) -> str:
        return str(self.args[0]) if self.args else ""


def _write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _write_json(path: Path, data) -> None:
    _write_atomic(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


class RunState:
    def __init__(self, path: Path, *, seed: int, strategy: str) -> None:
        self.path = Path(path)
        self.seed = seed
        self.strategy = strategy
        self.spend = Spend()
        self.plates: list[dict] = []
        self.measurements: dict[str, dict] = {}
        self.criteria: str | None = None
        self.answer: dict | None = None

    # --- opening -------------------------------------------------------------------------------

    @classmethod
    def open(cls, path, *, seed: int, strategy: str) -> "RunState":
        """Start a run in `path`, or pick up the one already there if it has this seed and
        strategy."""
        path = Path(path)
        if (path / STATE_FILE).exists():
            state = cls.load(path)
            if (state.seed, state.strategy) != (seed, strategy):
                raise ValueError(f"{path} already holds a run with seed {state.seed} and "
                                 f"strategy {state.strategy!r}, not seed {seed} and {strategy!r}")
            return state
        state = cls(path, seed=seed, strategy=strategy)
        state.save()
        return state

    @classmethod
    def load(cls, path) -> "RunState":
        path = Path(path)
        try:
            data = json.loads((path / STATE_FILE).read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise NoRunError(f"no run in {path}; start one with "
                             f"`status --run-dir {path} --seed N --strategy NAME`") from None
        state = cls(path, seed=data["seed"], strategy=data["strategy"])
        state.spend = Spend.from_dict(data["spend"])
        state.plates = data["plates"]
        state.measurements = data["measurements"]
        state.criteria = data["criteria"]
        state.answer = data["answer"]
        return state

    def to_dict(self) -> dict:
        return {
            "seed": self.seed,
            "strategy": self.strategy,
            "plates_left": self.plates_left,
            "spend": self.spend.to_dict(),
            "plates": self.plates,
            "criteria": self.criteria,
            "answer": self.answer,
            "measurements": self.measurements,
        }

    def save(self) -> None:
        _write_json(self.path / STATE_FILE, self.to_dict())

    # --- budget --------------------------------------------------------------------------------

    @property
    def plates_left(self) -> int:
        return CostTable.PLATES_PER_STRATEGY - self.spend.plates

    def check_budget(self, spend: Spend) -> None:
        """Raise `BudgetExhausted` if `spend` would go past the plate budget. Changes nothing."""
        if self.spend.plates + spend.plates > CostTable.PLATES_PER_STRATEGY:
            raise BudgetExhausted(f"the budget is {CostTable.PLATES_PER_STRATEGY} plates and all "
                                  f"{self.spend.plates} are used; submit an answer")

    def charge(self, spend: Spend) -> None:
        self.check_budget(spend)
        self.spend = self.spend + spend

    def count_call(self) -> None:
        self.spend = self.spend + Spend(tool_calls=1)

    # --- records -------------------------------------------------------------------------------

    @property
    def run_ids(self) -> list[str]:
        return [p["run_id"] for p in self.plates]

    def plate_index(self, run_id: str) -> int:
        """0-based number of the plate, in the order run. KeyError if unknown."""
        try:
            return self.run_ids.index(run_id)
        except ValueError:
            raise KeyError(run_id) from None

    def layout(self, run_id: str) -> dict:
        self.plate_index(run_id)
        data = json.loads((self.path / "layouts" / f"{run_id}.json").read_text(encoding="utf-8"))
        return data["wells"]

    def record_plate(self, run_id: str, layout: dict, log: list[str], spend: Spend,
                     faults: list[dict] | None = None) -> None:
        """Charge a plate and write its layout and log. The caller then calls `save()`."""
        self.charge(spend)
        _write_json(self.path / "layouts" / f"{run_id}.json", {"wells": layout})
        _write_atomic(self.path / "logs" / f"{run_id}.txt", "".join(f"{line}\n" for line in log))
        self.plates.append({"run_id": run_id, "wells_used": spend.wells,
                            "faults": faults or [],
                            "layout": f"layouts/{run_id}.json", "log": f"logs/{run_id}.txt"})

    def record_read(self, run_id: str, wells: dict) -> None:
        self.plate_index(run_id)
        _write_json(self.path / "reads" / f"{run_id}.json", {"run_id": run_id, "wells": wells})
        self.measurements[run_id] = wells

    def record_sequencing(self, run_id: str, results: dict, spend: Spend) -> None:
        self.plate_index(run_id)
        self.charge(spend)
        path = self.path / "sequencing" / f"{run_id}.json"
        kept = json.loads(path.read_text(encoding="utf-8"))["wells"] if path.exists() else {}
        _write_json(path, {"run_id": run_id, "wells": {**kept, **results}})
