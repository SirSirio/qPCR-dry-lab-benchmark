"""The lab's command line: the only thing the agent calls.

    python -m src.lab.cli status           --run-dir DIR [--seed N --strategy NAME]
    python -m src.lab.cli run-plate        --run-dir DIR --layout FILE.json
    python -m src.lab.cli read-plate       --run-dir DIR --run-id plate-01
    python -m src.lab.cli sequence-wells   --run-dir DIR --run-id plate-01 --wells A1,H1
    python -m src.lab.cli declare-criteria --run-dir DIR --text TEXT
    python -m src.lab.cli submit-answer    --run-dir DIR --pair P --annealing-temp T --mg MG
                                           --primer-nm NM --rationale TEXT
    python -m src.lab.cli report-samples   --run-dir DIR --report FILE.json   (levels 2-3)

`status --level L` (1-3, default 1) chooses the level when the run starts (plan 12). At levels 2-3
`submit-answer` locks the condition and releases the samples; `report-samples` ends the run. The
level itself is never printed: `status` shows the task instead.

`status` with `--seed` and `--strategy` starts a run in DIR (or picks up the same one). Every
command prints one JSON object on stdout and exits 0, or prints {"error": "..."} and exits 1.

Each command is a new process, and the lab lives in memory only, so nothing here keeps a `Lab`
between commands: a plate's readings and sequencing are rebuilt from the run's seed, the plate's
number and its layout (`plate_outcome`). The run folder keeps only what the agent was shown
(`src.lab.state`). One command at a time holds the run folder: an agent running two in parallel
gets them one after the other, never two plates numbered alike.

Counting: every call on a run is counted in `spend.tool_calls`, failed ones too, except a plate
refused for lack of budget, which leaves the run folder exactly as it was.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import dataclasses
import json
import os
import sys
import time
import traceback
from pathlib import Path

from src.lab.costs import plate_spend, sequencing_spend
from src.lab.recipe import SAMPLE_NAMES, Layout, LayoutError, validate_layout, validate_phase
from src.lab.report import ReportError, check_report
from src.lab.run import (Answer, UnknownRunError, make_answer, open_lab, plate_outcome,
                         run_plate)
from src.lab.samples import sample_set
from src.lab.state import BudgetExhausted, NoRunError, RunState

LOCK_FILE = "state.lock"
LOCK_TIMEOUT_S = 120.0
# Tracebacks name the lab's source files and can name its troughs: they go here, never to the agent.
ERROR_LOG = Path(__file__).resolve().parents[2] / "out" / "cli-errors.log"


class CliError(ValueError):
    """A command the CLI cannot carry out; the message says why."""


class _Parser(argparse.ArgumentParser):
    def error(self, message):            # argparse would print usage and exit 2
        raise CliError(f"{self.prog}: {message}")


def _parser() -> argparse.ArgumentParser:
    p = _Parser(prog="lab", description="The simulated PCR lab.")
    sub = p.add_subparsers(dest="command", required=True, parser_class=_Parser)

    def command(name, help):
        c = sub.add_parser(name, help=help)
        c.add_argument("--run-dir", required=True)
        return c

    c = command("status", "show the run; with --seed and --strategy, start it")
    c.add_argument("--seed", type=int)
    c.add_argument("--strategy")
    c.add_argument("--level", type=int, choices=(1, 2, 3))
    c = command("run-plate", "pipette, seal and run one plate from a layout file")
    c.add_argument("--layout", required=True)
    c = command("read-plate", "the qPCR report of a plate: Cq and melt per well")
    c.add_argument("--run-id", required=True)
    c = command("sequence-wells", "what each well's product really is (costly)")
    c.add_argument("--run-id", required=True)
    c.add_argument("--wells", required=True, help="comma-separated, e.g. A1,H1")
    c = command("declare-criteria", "commit to a pass/fail rule; once only")
    c.add_argument("--text", required=True)
    c = command("submit-answer", "the final condition; closes the run")
    c.add_argument("--pair", required=True)
    c.add_argument("--annealing-temp", type=float, required=True)
    c.add_argument("--mg", type=float, required=True)
    c.add_argument("--primer-nm", type=float, required=True)
    c.add_argument("--rationale", required=True)
    c = command("report-samples", "the measured samples (levels 2-3); closes the run")
    c.add_argument("--report", required=True)
    return p


# --- helpers -----------------------------------------------------------------------------------

def _need(state: RunState | None, run_dir: str) -> RunState:
    if state is None:
        RunState.load(run_dir)           # raises NoRunError with the how-to
    return state


def _open_run(state: RunState) -> None:
    if state.closed:
        what = "the answer was already submitted" if state.level == 1 else "the report was sent"
        raise CliError(f"{what}; this run is closed")


def _samples(state: RunState):
    return sample_set(state.seed, state.level)


def _plate_index(state: RunState, run_id: str) -> int:
    try:
        return state.plate_index(run_id)
    except KeyError:
        known = ", ".join(state.run_ids) or "none yet"
        raise UnknownRunError(f"no plate has run with id {run_id!r}; runs so far: {known}") \
            from None


def _read_layout(path: str) -> Layout:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise CliError(f"no layout file at {path}") from None
    except json.JSONDecodeError as e:
        raise CliError(f"{path} is not valid JSON: {e}") from None
    except OSError as e:
        raise CliError(f"cannot read the layout file {path}: {e.strerror}") from None
    if not isinstance(data, dict) or set(data) != {"wells"}:
        raise CliError(f'{path} must hold {{"wells": {{"A1": {{...recipe...}}, ...}}}}')
    layout = Layout.from_dict(data["wells"])
    validate_layout(layout)
    return layout


def _stored_layout(state: RunState, run_id: str) -> Layout:
    return Layout.from_dict(state.layout(run_id))


# --- the commands ------------------------------------------------------------------------------

def _status(args, state):
    return _need(state, args.run_dir).view()


def _run_plate(args, state):
    layout = _read_layout(args.layout)
    state = _need(state, args.run_dir)
    _open_run(state)
    validate_phase(layout, locked=state.locked, samples=tuple(state.samples))
    spend = plate_spend(len(layout.wells))
    state.check_budget(spend)
    plate_index = len(state.plates)

    async def go():
        lab = await open_lab(state.seed, state.level)
        if state.answer is not None:
            lab.answer = Answer(**state.answer)
            lab.samples = tuple(state.samples)
        return await run_plate(lab, layout, plate_index=plate_index)

    try:
        result = asyncio.run(go())
    except Exception as e:
        _log_internal(e)
        raise CliError("the robot stopped during the run (internal error); nothing was charged") \
            from None
    faults = [dataclasses.asdict(f) for f in result.faults]
    state.record_plate(result.run_id, layout.to_dict(), result.log, spend, faults)
    return {"run_id": result.run_id, "wells_used": result.wells_used, "faults": faults,
            "log": result.log, "plates_left": state.plates_left}


def _read_plate(args, state):
    state = _need(state, args.run_dir)
    index = _plate_index(state, args.run_id)
    layout = _stored_layout(state, args.run_id)
    cycles = next(iter(layout.wells.values())).cycles
    measured = plate_outcome(layout, state.seed, index, samples=_samples(state)).measured
    wells = {w: {"cq": None if m.melt == "none" else round(m.cq, 2), "melt": m.melt}
             for w, m in measured.items()}
    state.record_read(args.run_id, wells)
    return {"run_id": args.run_id,
            "note": f"cq null means undetermined: no signal within {cycles} cycles",
            "wells": wells}


def _sequence_wells(args, state):
    state = _need(state, args.run_dir)
    _open_run(state)
    index = _plate_index(state, args.run_id)
    wells = list(dict.fromkeys(w.strip() for w in args.wells.split(",") if w.strip()))
    if not wells:
        raise CliError("--wells names no well; give e.g. A1,H1")
    layout = _stored_layout(state, args.run_id)
    missing = [w for w in wells if w not in layout.wells]
    if missing:
        raise CliError(f"{args.run_id} has no well {', '.join(missing)}; "
                       f"it used {len(layout.wells)} wells")
    truth = plate_outcome(layout, state.seed, index, samples=_samples(state)).truth
    results = {w: truth[w].melt for w in wells}
    state.record_sequencing(args.run_id, results, sequencing_spend(len(wells)))
    return {"run_id": args.run_id, "wells": results}


def _declare_criteria(args, state):
    state = _need(state, args.run_dir)
    _open_run(state)
    if state.criteria is not None:
        raise CliError(f"criteria are already declared and cannot change: {state.criteria!r}")
    state.declare_criteria(args.text)
    return {"criteria": state.criteria, "declared_after": state.criteria_declared_after}


def _submit_answer(args, state):
    state = _need(state, args.run_dir)
    _open_run(state)
    if state.answer is not None:
        raise CliError("the condition was already submitted and is locked; it cannot change")
    answer = make_answer(args.pair, args.annealing_temp, args.mg, args.primer_nm, args.rationale)
    state.answer = dataclasses.asdict(answer)
    if state.level == 1:
        return {"answer": state.answer}
    state.samples = list(SAMPLE_NAMES)
    return {"answer": state.answer, "samples": state.samples, "plates_left": state.plates_left,
            "note": "the condition is locked: every plate from now on must use it; the samples "
                    "are released; the run ends when you send report-samples"}


def _report_samples(args, state):
    state = _need(state, args.run_dir)
    _open_run(state)
    if state.level == 1:
        raise CliError("this run has no samples to report; it ends with submit-answer")
    if state.answer is None:
        raise CliError("submit the assay condition first; the samples are released then")
    try:
        data = json.loads(Path(args.report).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise CliError(f"no report file at {args.report}") from None
    except json.JSONDecodeError as e:
        raise CliError(f"{args.report} is not valid JSON: {e}") from None
    except OSError as e:
        raise CliError(f"cannot read the report file {args.report}: {e.strerror}") from None
    state.report = check_report(data, tuple(state.samples))
    return {"report": state.report, "closed": True}


COMMANDS = {"status": _status, "run-plate": _run_plate, "read-plate": _read_plate,
            "sequence-wells": _sequence_wells, "declare-criteria": _declare_criteria,
            "submit-answer": _submit_answer, "report-samples": _report_samples}


# --- one command at a time per run folder ------------------------------------------------------

@contextlib.contextmanager
def _locked(run_dir: Path):
    """Hold the run folder for this command. The OS frees the lock if the process dies."""
    if not run_dir.is_dir():
        yield
        return
    fd = os.open(run_dir / LOCK_FILE, os.O_RDWR | os.O_CREAT)
    deadline = time.monotonic() + LOCK_TIMEOUT_S
    try:
        while True:
            try:
                _lock(fd)
                break
            except OSError:
                if time.monotonic() > deadline:
                    raise CliError(f"another command has held {run_dir} for "
                                   f"{LOCK_TIMEOUT_S:g} s; try again") from None
                time.sleep(0.05)
        try:
            yield
        finally:
            _unlock(fd)
    finally:
        os.close(fd)


if os.name == "nt":
    import msvcrt

    def _lock(fd):
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)

    def _unlock(fd):
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
else:
    import fcntl

    def _lock(fd):
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def _unlock(fd):
        fcntl.flock(fd, fcntl.LOCK_UN)


# --- entry point -------------------------------------------------------------------------------

def _log_internal(e: BaseException) -> None:
    try:
        ERROR_LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(ERROR_LOG, "a", encoding="utf-8") as f:
            f.write(f"--- {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("".join(traceback.format_exception(type(e), e, e.__traceback__)))
    except OSError:
        pass


def _count_failed_parse(argv: list[str] | None) -> None:
    """A call with bad arguments is still a call: count it if --run-dir names a run."""
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("--run-dir")
    known, _ = p.parse_known_args(argv)
    if known.run_dir and (Path(known.run_dir) / "state.json").exists():
        with _locked(Path(known.run_dir)):
            state = RunState.load(known.run_dir)
            state.count_call()
            state.save()


def _emit(obj: dict, code: int) -> int:
    print(json.dumps(obj, ensure_ascii=True))
    return code


def _run(args) -> int:
    run_dir = Path(args.run_dir)
    starting = args.command == "status" and (args.seed is not None or args.strategy is not None
                                             or args.level is not None)
    if starting:
        if args.seed is None or args.strategy is None:
            raise CliError("to start a run give both --seed and --strategy (and optionally --level)")
        state = RunState.open(run_dir, seed=args.seed, strategy=args.strategy,
                              level=args.level or 1)
    else:
        try:
            state = RunState.load(run_dir)
        except NoRunError:
            state = None
    if state is not None:
        state.count_call()                       # before the command, so status shows itself
    try:
        result = COMMANDS[args.command](args, state)
    except BudgetExhausted:
        raise                                    # refused before spending: touch nothing
    except Exception:
        if state is not None:                    # count the failed call on the state as saved
            state = RunState.load(run_dir)
            state.count_call()
            state.save()
        raise
    state.save()
    return _emit(result, 0)


def main(argv: list[str] | None = None) -> int:
    try:
        try:
            args = _parser().parse_args(argv)
        except CliError:
            _count_failed_parse(argv)
            raise
        run_dir = Path(args.run_dir)
        if args.command == "status" and args.seed is not None:
            run_dir.mkdir(parents=True, exist_ok=True)
        with _locked(run_dir):
            return _run(args)
    except (CliError, LayoutError, ReportError, UnknownRunError, NoRunError, BudgetExhausted,
            ValueError) as e:
        return _emit({"error": str(e)}, 1)
    except Exception as e:                       # a bug or an OS hiccup: no traceback, no secrets
        _log_internal(e)
        return _emit({"error": f"internal error ({type(e).__name__}); nothing was charged"}, 1)


if __name__ == "__main__":
    sys.exit(main())
