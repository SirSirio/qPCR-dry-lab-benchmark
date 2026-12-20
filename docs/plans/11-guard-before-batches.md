# Plan 11 — The guard, fixed before batch runs: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this
> plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** close the one item plan 10 parked as "must fix before running batches", and the small
deferred items that cost minutes, so that many agent runs can be started back to back.

**Why now:** plan 12 (levels) ends in batch runs of v0–v3. The parked hole lets an agent probe
whether a file exists outside its folder (`--layout "D":/x`) and run another layout-shaped JSON as
its own plate. The same fix stops honest free text like `"Option A: ..."` in a rationale being
refused, which today wastes the agent's tool calls.

**Spec:** `docs/plans/10-agent.md`, "Parked, must fix before running batches" and "Deferred
minors". Decided on Sirio's behalf (Sirio delegated plan reviews): the fix the parked note itself
proposes — split the command the way bash does and check only path-valued arguments.

## Global Constraints

- Standard library only in `src/agent/guard.py` (it runs as a copied file with `python -I`).
- The first layer stays: every shell metacharacter in `_FORBIDDEN` is still refused anywhere in
  the raw command text, free text included. Only the *path* checks move to the split arguments.
- Branch `11-guard` from `main`. Every task ends with a `docs/LOG.md` entry and ticked boxes here.

## Review Focus

1. **Quote tricks.** `"D":/x`, `D\:/x`, `'D':/x`, `"/"x`, `--layout="D:/x"` must all be refused:
   the check runs on the argument *after* quote removal, as the program will receive it.
2. **Free text is not a path.** `--rationale "Option A: done"` and `--text "C: chosen"` pass;
   the same words as `--layout` fail.
3. **An unbalanced quote** (`--rationale "abc`) is refused, never allowed by a split that gave up.

## Task 1: split like bash, check only paths

**Files:** `src/agent/guard.py`, `tests/test_agent_guard.py`

- [ ] Write failing tests: the quote tricks above are refused; colons in `--rationale`/`--text`
      values pass (both `--x value` and `--x=value` forms); an unbalanced quote is refused; a `..`
      standing alone inside free text passes, as a path it is refused.
- [ ] `verdict`: after the metacharacter check, split with `shlex.split(command, posix=True)`
      (a `ValueError` is a refusal). The first word must be `./lab.cmd` or (v3) `./py.cmd`. Walk the
      arguments: the value after `--text` or `--rationale` (or joined with `=`) is free text and is
      not path-checked; every other argument (and the part after `=`) is checked for an absolute
      start (`/`, `\`, `~`, a drive letter `X:`) and a `..` step.
- [ ] The allow patterns (`_LAB`, `_PY`) are matched on the split words, so quoting a subcommand
      (`./lab.cmd "status"`) behaves as bash would.

## Task 2: small deferred items

**Files:** `src/agent/runner.py`, `tests/test_agent_isolation.py`, tests

- [ ] Run-root names no longer collide within one second: a `-2`, `-3`... suffix when the folder
      exists.
- [ ] `main` takes its version list from `workspace.VERSIONS`.
- [ ] The isolation test also catches a relative import (`from .truth import x`,
      `from ..lab import truth`).

## Not in this plan (still deferred, unchanged)

A cmd-free launcher; `CREATE_SUSPENDED` job assignment; the named exemption for the spelled-in-pieces
word. Each needs a live re-test of the lock, which belongs with the next live session.
