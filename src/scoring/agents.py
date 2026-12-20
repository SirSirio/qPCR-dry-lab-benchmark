"""`python -m src.scoring.agents [RUNS_ROOT]`: score every agent run under a runs root.

A run root is a folder with `control/record.json` (the runner's record: version, seed, model,
outcome, voided, level) and `lab/state.json` (the lab's state: answer, spend, report). The answer
is scored like any strategy's (`score.score_answer`); at levels 2-3 the report is scored too
(`quant.score_report`). A voided run (a hard audit problem) is listed apart and never scored.
The default root is the runner's (`src.agent.workspace.RUNS_ROOT`, env `PCR_AGENT_RUNS`). The
markdown goes to `out/scoring/agents.md` and to stdout.

The referee reads the hidden truth through `score.py` and `quant.py`; nothing here is a player.
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass, fields
from pathlib import Path

from src.lab.costs import Spend
from src.scoring.quant import QuantRow, quant_table, score_report
from src.scoring.score import ScoreRow, comparison_table, score_answer

OUT_PATH = Path(__file__).resolve().parents[2] / "out" / "scoring" / "agents.md"
ANSWER_KEYS = ("primer_pair", "annealing_temp_c", "mg_mM", "primer_nM")


@dataclass(frozen=True)
class AgentRun:
    folder: str
    version: str
    model: str
    seed: int
    level: int
    outcome: str
    voided: bool
    answer: tuple | None       # (pair, Ta, Mg, primer nM), as score_answer takes it
    spend: Spend
    report: dict | None        # normalised, as check_report stored it


def _answer_tuple(answer: dict | None) -> tuple | None:
    if not answer:
        return None
    return (answer["primer_pair"], float(answer["annealing_temp_c"]), float(answer["mg_mM"]),
            float(answer["primer_nM"]))


def _spend(d: dict | None) -> Spend:
    names = {f.name for f in fields(Spend)}
    return Spend.from_dict({k: v for k, v in (d or {}).items() if k in names})


def load_runs(root: Path) -> list[AgentRun]:
    """Every run root directly under `root` (both files present), in folder-name order."""
    runs = []
    for folder in sorted(p for p in Path(root).iterdir() if p.is_dir()):
        record_path, state_path = folder / "control" / "record.json", folder / "lab" / "state.json"
        if not (record_path.is_file() and state_path.is_file()):
            continue
        record = json.loads(record_path.read_text(encoding="utf-8"))
        state = json.loads(state_path.read_text(encoding="utf-8"))
        runs.append(AgentRun(
            folder=folder.name, version=str(record.get("version", "?")),
            model=str(record.get("model", "?")), seed=int(record.get("seed", state.get("seed", -1))),
            level=int(record.get("level", state.get("level", 1)) or 1),
            outcome=str(record.get("outcome", "?")), voided=bool(record.get("voided")),
            answer=_answer_tuple(state.get("answer")), spend=_spend(state.get("spend")),
            report=state.get("report")))
    return runs


def score_run(run: AgentRun) -> tuple[ScoreRow, QuantRow | None]:
    """The development row, and the measurement row at levels 2-3 (None at level 1)."""
    dev = score_answer(run.version, run.seed, run.answer, run.spend)
    quant = (score_report(run.version, run.seed, run.level, run.answer, run.report, run.spend)
             if run.level >= 2 else None)
    return dev, quant


def _yes(flag: bool) -> str:
    return "yes" if flag else "no"


def _runs_table(scored: list[tuple[AgentRun, ScoreRow, QuantRow | None]]) -> str:
    header = ["run", "version", "model", "seed", "level", "outcome", "regret", "success",
              "samples right", "all samples right"]
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    for run, dev, quant in scored:
        cells = [run.folder, run.version, run.model, str(run.seed), str(run.level), run.outcome,
                 f"{dev.regret:.2f}", _yes(dev.success),
                 f"{quant.samples_right}/{quant.samples}" if quant else "—",
                 _yes(quant.success) if quant else "—"]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def render(root: Path) -> str:
    """The whole markdown page for the runs under `root`."""
    runs = load_runs(root)
    out = ["# Agent runs", "", f"Runs root: `{root}`", ""]
    if not runs:
        return "\n".join(out + ["No agent runs (no folder with control/record.json and "
                                "lab/state.json).", ""])
    scored = [(r, *score_run(r)) for r in runs if not r.voided]
    for level in sorted({r.level for r, _, _ in scored}):
        mine = [s for s in scored if s[0].level == level]
        out += [f"## Level {level}", "", "### Development", "",
                comparison_table([dev for _, dev, _ in mine])]
        if level >= 2:
            out += ["### Measurement", "", quant_table([q for _, _, q in mine])]
        out += ["### Runs", "", _runs_table(mine)]
    out += ["## Voided (not scored)", ""]
    voided = [r for r in runs if r.voided]
    if voided:
        out += ["| run | version | model | seed | level | outcome |", "|---|---|---|---|---|---|"]
        out += [f"| {r.folder} | {r.version} | {r.model} | {r.seed} | {r.level} | {r.outcome} |"
                for r in voided]
    else:
        out.append("None.")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None, out: Path = OUT_PATH) -> None:
    args = sys.argv[1:] if argv is None else argv
    if args:
        root = Path(args[0])
    else:
        from src.agent.workspace import RUNS_ROOT   # only for the default; the agent side stays apart
        root = RUNS_ROOT
    text = render(root)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
