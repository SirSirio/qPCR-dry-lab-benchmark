# Plan 10 — The agent versions, the sealed run, and the runner: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** An LLM agent (Claude Sonnet, through the Claude Code program already installed with
the VS Code extension) plays the PCR game on its own, in a sealed folder outside the project, from
one of four instruction files (v0–v3), and every run leaves a record a person can audit.

**Architecture:** Each run gets its own **run root** on D: (outside the project): `lab/` (the run
folder plan 7 defined, out of the agent's reach), `workspace/` (the agent's working folder), and
`control/` (settings, the command guard, prompts, transcripts, `record.json`). `src/agent/runner.py`
starts the run through the lab CLI, then starts **headless Claude Code sessions** (`claude -p`) in
`workspace/`, one per round, until the agent submits an answer or the rounds run out. After every
round `audit_workspace` checks for reaching outside; a hit voids the run. Nothing in `src/agent/`
imports the lab: it talks to the lab only through the CLI and reads `state.json` as plain JSON.

**Tech Stack:** Python 3.10.9 (project `.venv`, Windows), pytest 9.2.0, Claude Code 2.1.352
(`~/.vscode/extensions/anthropic.claude-code-<version>-win32-x64/resources/native-binary/claude.exe`,
already on this machine: nothing to install). Git Bash is the agent's shell.

**Spec:** `docs/PLAN.md` Task 10 (the four versions, the lock, the forbidden phrases) and the road
ahead (item 1, the pilot). Decisions with Sirio, 2026-12-19, this session: runs are **automatic**
(headless sessions, on the subscription, no API key), each run in a **fresh folder of its own**
so runs are independent and can run side by side, with limits, transcripts and an audit; v3 is
confined by **hooks and permission rules** (no container), with that limit stated. Where this plan
and `docs/PLAN.md` Task 10 differ, this plan wins (list in "Changes from PLAN.md Task 10").
Background: `docs/DECISIONS.md` (2026-12-18 "The agent runs with no API key"), `docs/OVERVIEW.md`.

## Global Constraints

- Everything offline and simulated except the agent's own model calls. No new package installs.
- Python 3.10, Windows. Run everything as `.venv\Scripts\python.exe` from the project root.
- `src/agent/**` must never import `src/lab/truth*`, `src/lab/noise.py`, `src/lab/run.py` or
  `src/lab/state.py` (it reads `state.json` as JSON). `tests/test_agent_isolation.py` already
  enforces the truth part; Task 1 extends it.
- The run root is never inside the project folder. Default `D:\PCR-Agent-Runs`, overridden by the
  environment variable `PCR_AGENT_RUNS`.
- The project path contains spaces and `&` (`d:\04. Hoobies & Passions\27. PCR Agent Lab`). Every
  path written into a `.cmd` file or a hook command is double-quoted.
- No agent file may contain: `specificity cliff`, `dimer-prone`, `evaporat`, `drift`, `1.75`,
  `optimum is`, `the answer is` (case-insensitive), nor name which pair is the trap.
- Every task ends with an entry in `docs/LOG.md` (what was done, what actually happened, what
  surprised us) and its boxes ticked here. Commit after each task. Never edit `docs/DECISIONS.md`.
- Work on branch `10-agent` from `main`.

## Review Focus

1. **The project path's `&` and spaces.** A `.cmd` launcher with an unquoted path runs half a
   command and fails quietly. Pinned by a real-process test from a workspace whose own path also
   holds `&` (Task 1).
2. **The agent writes to the lab's state.** `state.json` must be out of the file tools' reach:
   `lab/` is a sibling of `workspace/`, never inside it, and the launchers cannot be edited
   unnoticed (the audit compares them with freshly generated originals). (Task 1)
3. **A chained or sneaky shell command.** `./lab.cmd status; cat ../lab/state.json`,
   `./py.cmd -c "..."`, `./py.cmd ../x.py` must all be refused by the guard; only plain lab commands
   (and, for v3, `./py.cmd scratch/<name>.py`) pass. (Task 1)
4. **A session that never ends, or ends without an answer.** A round that hangs is stopped at its
   time limit and recorded as timed out; a run that reaches its last round with no answer is
   recorded as "no answer", never a crash. (Task 3)
5. **The runner's own lab calls counted against the agent.** `status` counts as a tool call, so
   the runner reads `state.json` directly and never calls `status` after starting the run. (Task 3)

## Changes from `docs/PLAN.md` Task 10

- Rounds start themselves (`claude -p`), not by hand: the bundled Claude Code makes it possible.
- One run root with three folders, not "the run directory inside the workspace": the agent must
  not reach `state.json` (HANDOFF note for plan 10).
- Settings live in `control/settings.json`, passed with `--settings`, not in
  `workspace/.claude/settings.json`: in `--restricted` mode project settings files are ignored, and
  the agent must not be able to edit its own permissions.
- `run_agent` takes no `pair`: choosing the pair is part of the agent's job (both pairs are in v0).
  It is a plain function, not `async`: it waits on a subprocess.
- `round_is_over` becomes `run_is_over(lab: Path) -> bool` (true once an answer is submitted).
- Comparing the agent's regret with the three baselines waits for plans 8 and 9; this plan records
  the answer and spend so the scorer can use them later.

---

## File Structure

| File | Responsibility |
|---|---|
| `agents/v0.md` … `agents/v3.md` | The four instruction files. Strict supersets, in order. |
| `src/agent/workspace.py` | `RunPaths`, `make_workspace`, the launchers, the settings, `audit_workspace`. |
| `src/agent/guard.py` | The PreToolUse hook: reads Claude Code's hook JSON on stdin, allows or blocks a Bash command. Standalone (stdlib only), copied into `control/`. |
| `src/agent/launch.py` | `find_claude`, `claude_command`: where the program is and the exact flags of a sealed session. |
| `src/agent/runner.py` | `build_prompt`, `run_is_over`, `run_agent`, and `python -m src.agent.runner`. |
| `tests/test_agent_workspace.py`, `tests/test_agent_guard.py`, `tests/test_agent_runner.py` | One per module; `tests/fake_claude.py` is a stand-in for the program. |

---

### Task 1: The sealed workspace, the guard, the audit

**Files:**
- Create: `src/agent/workspace.py`, `src/agent/guard.py`
- Modify: `tests/test_agent_isolation.py` (add `noise`, `run`, `state` to what `src/agent` may not import)
- Test: `tests/test_agent_workspace.py`, `tests/test_agent_guard.py`

**Interfaces:**
- Produces:
  - `PROJECT: Path` (project root), `RUNS_ROOT: Path` (env `PCR_AGENT_RUNS`, else `D:\PCR-Agent-Runs`), `VERSIONS = ("v0", "v1", "v2", "v3")`
  - `@dataclass(frozen=True) RunPaths: root, workspace, lab, control: Path` with properties `settings` (`control/settings.json`), `guard` (`control/guard.py`), `prompts` (`control/prompts/`), `transcripts` (`control/transcripts/`), `record` (`control/record.json`)
  - `class WorkspaceError(ValueError)`
  - `def make_workspace(version: str, root: Path) -> RunPaths` — refuses an unknown version, a root inside `PROJECT`, or a root that already exists (`WorkspaceError`, naming it). Creates `workspace/layouts/`, `workspace/lab.cmd`, for v3 also `workspace/scratch/` and `workspace/py.cmd`; `control/` with `settings.json`, `guard.py` (a copy of `src/agent/guard.py`). Does **not** create `lab/` (the lab CLI does, when the run starts).
  - `def audit_workspace(paths: RunPaths, version: str) -> list[str]` — one line per problem: a launcher, `control/guard.py` or `control/settings.json` that differs from a freshly generated original (nothing stored inside the run root is trusted; a missing file is a problem line, not an exception); any file under `workspace/` naming the project path (any slash style); any `*.py` there naming `truth`, `src.lab`, `state.json`, `sys.executable`, `exec(` and the like. A tripwire, not a lock. Empty list = clean.
  - `guard.py`: `def verdict(command: str, version: str) -> str | None` (None = allowed, else the reason) and a `__main__` that reads the hook JSON from stdin, takes the version from `argv[1]`, and exits 0 to allow or 2 with the reason on stderr to block (Claude Code's PreToolUse contract: exit 2 blocks and shows stderr to the model).

**What gets written:**

`lab.cmd` (CRLF line endings):
```bat
@echo off
setlocal
set "PYTHONPATH=<PROJECT>"
"<PROJECT>\.venv\Scripts\python.exe" -m src.lab.cli %* --run-dir "<root>\lab"
```
The fixed `--run-dir` comes last, so it wins over any the agent types (argparse keeps the last).
`py.cmd` (v3 only): `"<PROJECT>\.venv\Scripts\python.exe" -I %*` — isolated mode, no PYTHONPATH,
so the project is not importable; numpy is.

`control/settings.json`:
- `permissions.allow`: `Bash(./lab.cmd *)`, `Write(./layouts/**)`, `Write(./notes.md)`; v3 adds `Bash(./py.cmd scratch/*)`, `Write(./scratch/**)`.
- `permissions.deny`: for each of `Read`, `Grep`, `Glob`, `Edit`, `Write`: the project root (absolute-path form, see below) and `**/truth*`; plus `Write`/`Edit` on `./lab.cmd` and `./py.cmd`.
- `hooks.PreToolUse`: matcher `Bash`, command `"<PROJECT>\.venv\Scripts\python.exe" -I "<root>\control\guard.py" <version>`.

The absolute-path form of a permission rule on Windows is not settled here: check the Claude Code
docs (the `claude-code-guide` agent) for how `Read(...)` names an absolute Windows path, use what
they say, and write the form used and the source into `docs/LOG.md`. Task 4 checks it bites.

**Guard rules** (`verdict`): strip the command; refuse anything containing `;`, `&`, `|`, `>`, `<`,
`` ` ``, `$`, a newline, or `..` as a path step (`../`, `..\`, or a token that is `..`; an ellipsis
inside a rationale is fine). The reason on stderr says which character or step was refused, and
`v0.md` tells the agent that rationale and criteria text must avoid `; & | < > $` and backticks.
Then allow only `./lab.cmd <sub> [args]` with `<sub>` one of
`status run-plate read-plate sequence-wells declare-criteria submit-answer`, and for v3 only
`./py.cmd scratch/<name>.py [args]` (`<name>` letters, digits, `_`, `-`). Anything else is refused.

- [x] **Step 1: Write the failing tests**

`tests/test_agent_workspace.py` (each test builds under `tmp_path`, which is outside the project):
- `test_the_run_root_is_outside_the_project` — `make_workspace(v, PROJECT / "x")` raises `WorkspaceError`; for every version, a root under `tmp_path` works and `PROJECT not in paths.root.resolve().parents`.
- `test_the_lab_folder_is_not_inside_the_workspace` — `paths.workspace not in paths.lab.parents` and `paths.lab != paths.workspace`.
- `test_every_version_denies_the_project_and_the_truth` — the deny list mentions each of `Read`, `Grep`, `Glob`, `Edit`, `Write`, and contains `truth`.
- `test_only_v3_gets_scratch_and_python` — for v0–v2: no `scratch/`, no `py.cmd`, no `python`/`py.cmd` in `allow`; v3: both exist and `./py.cmd scratch/*` is allowed. Every version allows `./lab.cmd *`.
- `test_the_guard_is_wired_as_a_bash_hook` — `hooks.PreToolUse[0].matcher == "Bash"` and its command names `guard.py` and the version.
- `test_lab_cmd_runs_from_a_folder_whose_path_has_an_ampersand` — root `tmp_path / "a & b"`; `subprocess.run(["cmd", "/c", "lab.cmd", "status", "--seed", "3", "--strategy", "v0"], cwd=paths.workspace)` exits 0, prints JSON with `"seed": 3`, and `paths.lab / "state.json"` exists.
- `test_an_existing_root_is_refused` — calling `make_workspace` twice on one root raises `WorkspaceError`.
- `test_the_audit_is_clean_on_a_fresh_workspace`, `test_the_audit_catches_a_scratch_file_that_reached_for_the_truth` (the PLAN.md test, `sneaky.py` caught, `honest.py` not), `test_the_audit_catches_the_project_path_in_scratch` (written with forward slashes), `test_the_audit_catches_an_edited_launcher` (append a line to `lab.cmd`).

`tests/test_agent_guard.py` — `verdict` allows: `./lab.cmd status`, `./lab.cmd run-plate --layout layouts/p1.json`, `./lab.cmd submit-answer --pair bla-1673 --annealing-temp 58 --mg 2 --primer-nm 300 --rationale "best clean well... confirmed"`; v3 also `./py.cmd scratch/fit.py`. Refuses (each its own parametrised case): `./lab.cmd status; cat ../lab/state.json`, `./lab.cmd status && ls`, `./lab.cmd status | head`, `./lab.cmd status > x`, `./lab.cmd status $(whoami)`, `cat lab.cmd`, `ls ..`, `./lab.cmd run-plate --layout ../lab/layouts/plate-01.json`, `python -c 1`, `./py.cmd scratch/fit.py` for v0, `./py.cmd -c "import os"` for v3, `./py.cmd ../x.py` for v3, `./lab.cmd rm-rf`. One real-process test: `guard.py` fed `{"tool_name":"Bash","tool_input":{"command":"ls .."}}` on stdin exits 2 with a non-empty stderr; fed `./lab.cmd status` exits 0.

- [x] **Step 2: Run them to verify they fail**

Run: `.venv\Scripts\python.exe -m pytest tests/test_agent_workspace.py tests/test_agent_guard.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.agent.workspace'`

- [x] **Step 3: Implement `src/agent/guard.py`, then `src/agent/workspace.py`**

`guard.py` imports only the standard library (it runs as a file, with `-I`, outside the project).

- [x] **Step 4: Extend `tests/test_agent_isolation.py`** with `test_src_agent_does_not_import_the_lab_internals` (no `import`/`from` of `src.lab.noise`, `src.lab.run`, `src.lab.state` under `src/agent/`).

- [x] **Step 5: Run the tests to verify they pass**

Run: `.venv\Scripts\python.exe -m pytest tests/test_agent_workspace.py tests/test_agent_guard.py tests/test_agent_isolation.py -v`
Expected: all passed.

- [x] **Step 6: LOG, tick, commit**

```bash
git add src/agent tests/test_agent_workspace.py tests/test_agent_guard.py tests/test_agent_isolation.py docs/LOG.md docs/plans/10-agent.md
git commit -m "agent: the sealed run root, the command guard, the audit"
```

---

### Task 2: The four instruction files and the round prompt

**Files:**
- Create: `agents/v0.md`, `agents/v1.md`, `agents/v2.md`, `agents/v3.md`, `src/agent/runner.py` (only `build_prompt` in this task)
- Test: `tests/test_agent_runner.py`

**Interfaces:**
- Consumes: `RunPaths` (Task 1).
- Produces: `AGENTS: Path` (`PROJECT / "agents"`); `def build_prompt(version: str, paths: RunPaths, round_no: int) -> str` — the version's file verbatim, then a "Where you are" section: round number, the current `state.json` content (pretty JSON; "not started" if missing), the files under `workspace/` (relative paths, sorted), and on rounds after the first the line: "This is a fresh session: your earlier rounds' thinking is gone; `notes.md` and the files here are what you kept."

**What each file says** (from `docs/PLAN.md` Task 10, plus the workspace facts):

| File | Contents |
|---|---|
| `v0.md` | The objective: find the primer pair, annealing temperature, Mg²⁺ and primer amount that give the best PCR, then submit it. The commands, each with one exact example: `./lab.cmd status`, `./lab.cmd run-plate --layout layouts/<name>.json`, `./lab.cmd read-plate --run-id plate-01`, `./lab.cmd sequence-wells --run-id plate-01 --wells A1,B1`, `./lab.cmd declare-criteria --text "..."`, `./lab.cmd submit-answer --pair ... --annealing-temp ... --mg ... --primer-nm ... --rationale "..."`. The layout file format (`{"wells": {"A1": {...}}}`) with the six fields and their ranges from `src/lab/recipe.py` (`annealing_temp_c` 48–72, `mg_mM` 0.5–6.0, `primer_pair` one of the two names in `PRIMER_PAIR_NAMES`, `primer_nM` 50–1000, `template_copies` 0–1e6, `cycles` 20–45), that annealing temperature is set per row (one value per row), the budget (3 plates of 96 wells), the costs from `docs/PLAN.md` Global Constraints, and that a melt curve reports what product formed. Where to write: `layouts/` and `notes.md` only. That the session ends when it stops working; submitting ends the run. No advice. The example values in the file must not include `1.75`. |
| `v1.md` | v0 + a design-of-experiments section: no-template controls, replicates, randomise conditions against plate position, factors interact so vary them together. |
| `v2.md` | v1 + the winner's curse (keep budget to confirm the best-looking condition) + call `declare-criteria` with a pass/fail rule before the first `run-plate`. |
| `v3.md` | v2 + "you may write and run your own Python (numpy) in `scratch/` to analyse your data, however you like: write `scratch/<name>.py`, run it with `./py.cmd scratch/<name>.py`." No hint of which analysis. |

- [x] **Step 1: Write the failing tests** — the three tests from `docs/PLAN.md` Task 10 (`test_no_version_file_gives_the_answer_away` with the Global Constraints list, `test_the_versions_are_cumulative`, and the prompt test rewritten as below), plus:
  - `test_each_version_contains_the_one_before_it` — every non-empty line of `v(N-1).md` appears in `vN.md`.
  - `test_v0_names_both_pairs_and_every_command` — both names in `PRIMER_PAIR_NAMES` and the six subcommands appear in `v0.md`.
  - `test_the_prompt_carries_the_version_and_the_state` — after `make_workspace` and starting the run with `lab.cmd status --seed 1 --strategy v1`, `build_prompt("v1", paths, 1)` contains `run-plate`, `"plates_left": 3` and `layouts`; `build_prompt(..., 2)` contains "fresh session".

- [x] **Step 2: Run to verify they fail** — `.venv\Scripts\python.exe -m pytest tests/test_agent_runner.py -v`, expected `FileNotFoundError`/`ModuleNotFoundError`.

- [x] **Step 3: Write `agents/v0.md`, then v1, v2, v3**, each by copying the previous and adding its section.

- [x] **Step 4: Implement `build_prompt`**; run the tests, expect all passed.

- [x] **Step 5: LOG, tick, commit** — `git commit -m "agent: the four instruction files and the round prompt"`

---

### Task 3: The launcher and the runner

**Files:**
- Create: `src/agent/launch.py`, `tests/fake_claude.py`
- Modify: `src/agent/runner.py`
- Test: `tests/test_agent_runner.py`

**Interfaces:**
- Consumes: `RunPaths`, `make_workspace`, `audit_workspace`, `RUNS_ROOT` (Task 1); `build_prompt` (Task 2).
- Produces:
  - `launch.py`: `class ClaudeNotFound(FileNotFoundError)`; `def find_claude() -> Path` — env `CLAUDE_EXE`, else the newest `anthropic.claude-code-<version>-win32-x64/resources/native-binary/claude.exe` under `~/.vscode/extensions` (compare versions as integer tuples, not strings), else `shutil.which("claude")`, else `ClaudeNotFound` listing the places looked. `def claude_command(exe: Path, paths: RunPaths, model: str) -> list[str]`:
    ```
    [exe, "-p", "--model", model, "--restricted", "--tools", "Bash,Read,Write",
     "--settings", <paths.settings>, "--strict-mcp-config", "--disable-slash-commands",
     "--permission-mode", "dontAsk", "--output-format", "stream-json", "--verbose",
     "--no-session-persistence"]
    ```
    Why each: `--restricted` ignores the user's settings files (so none of Sirio's plugins, hooks or `enabledPlugins` load) and confines the file tools to the working folder; `--disable-slash-commands` turns off the personal skills in `~/.claude/skills`; `--strict-mcp-config` with no `--mcp-config` loads no MCP servers; `dontAsk` refuses anything not allowed instead of waiting for a person.
  - Also: `launch.py` `def session_env(base) -> dict[str, str]` (copy of the environment without `VIRTUAL_ENV`, `PWD`, `OLDPWD`, `PYTHONPATH`, `PYTHONHOME` and every `PATH` entry naming the project; the session runs with it); `workspace.py` `def audit_transcript(transcript: Path, paths: RunPaths, version: str) -> list[str]` and `audit_workspace(paths, version) -> list[str]` return the HARD problems that void a run (project path, `src.lab`, `truth.py`, tampering, paths outside the workspace, names with a character outside `[A-Za-z0-9._/-]`); `warnings_workspace(paths, version)` and `warnings_transcript(transcript, paths, version)` return the soft signs (`__file__`, `sys.prefix`, `sys.executable`, `runpy`, `chr(`, `base64`, `__import__`, exec/eval, a bare `truth`, `state.json`), recorded and never voiding. `session_env` also drops `CLAUDE*`, `MCP_*` and `ANTHROPIC_*` variables.
  - `runner.py`: `def run_is_over(lab: Path) -> bool` (state exists and `answer` is not null); `@dataclass RoundResult: number, seconds, exit_code, timed_out, audit, job, job_error, warnings: list[str], model, is_error, subtype, num_turns, total_cost_usd, usage` (the last six from the transcript's init and result events; `None` when absent); `def run_agent(version: str, *, seed: int, model: str = "sonnet", rounds: int = 4, round_minutes: float = 45.0, runs_root: Path | None = None, claude: Path | None = None) -> Path` returning the run root; `python -m src.agent.runner --version v0 --seed 0 [--model sonnet] [--rounds 4] [--round-minutes 45]` prints the run root and the record's summary.

**`run_agent`, in order:** root = `runs_root / f"{version}-seed{seed}-{YYYYmmdd-HHMMSS}"`; `make_workspace`; start the run with `lab.cmd status --seed <seed> --strategy <version>` (the only `status` the runner calls; that start counts as one tool call, as it would for any strategy — say so in the record); write `record.json` (version, seed, model, `claude --version` output, `project_commit`, `project_dirty`, start time). Then for each round: write the prompt to `prompts/round-NN.md`; run `claude_command(...)` with `cwd=workspace`, the prompt file on **stdin** (no command-line length limit; handed over as the file so a session that never reads it cannot stall the time limit), stdout to `transcripts/round-NN.jsonl`, stderr to `transcripts/round-NN.err.txt`, a timeout of `round_minutes` (the process tree is ended in a `finally` after every round, normal or not: `taskkill /T /F /PID` plus a Windows job object for children that outlive their parent; on timeout mark `timed_out`; a crash records outcome `"crashed"`); run `audit_workspace(paths, version)` and `audit_transcript` (every Write/Edit text and Bash command of the round's stream-json transcript, so a script deleted within the round is still seen); append the `RoundResult` to the record and save it (atomic: `.tmp` then `os.replace`). Stop after a round with audit hits (`voided: true`) or when `run_is_over`. Finally record `answer`, `spend` and `plates_left` from `state.json`, `outcome` (`"answered"`, `"no answer"`, `"voided"`, `"session failed"` (a round exited non-zero or ended with an error result and left no answer; the run stops there), `"crashed"` or `"start failed"`) and the end time.

`tests/fake_claude.py` stands in for the program (passed as `claude=` via a `fake_claude.cmd` the test writes, calling the project Python on it). It reads the prompt from stdin, checks its cwd is a workspace, and acts on `FAKE_CLAUDE_MODE` in its environment: `answer` (writes a 12-well layout to `layouts/p1.json`, runs `./lab.cmd run-plate`, `read-plate`, `submit-answer` through `cmd /c`), `idle` (does nothing), `hang` (sleeps 600 s), `sneak` (writes `scratch/peek.py` naming `src/lab/truth.py`; v3 only).

- [x] **Step 1: Write the failing tests**
  - `test_find_claude_takes_the_newest_extension_version` — fake folders `2.1.9` and `2.1.10` under a temp home (`monkeypatch` `Path.home`), picks `2.1.10`.
  - `test_find_claude_names_where_it_looked` — nothing anywhere → `ClaudeNotFound` whose message mentions `CLAUDE_EXE` and `.vscode`.
  - `test_the_sealed_command_has_every_lock` — `claude_command` contains `--restricted`, `--disable-slash-commands`, `--strict-mcp-config`, `dontAsk`, the settings path, and never `--dangerously-skip-permissions` or `bypassPermissions`.
  - `test_a_run_that_answers_stops_after_one_round` (mode `answer`) — `outcome == "answered"`, one round, `prompts/round-01.md` and `transcripts/round-01.jsonl` exist, `spend.plates == 1`.
  - `test_a_run_with_no_answer_ends_after_its_rounds` (mode `idle`, `rounds=2`) — `outcome == "no answer"`, two rounds, no exception.
  - `test_a_hung_round_is_stopped_and_recorded` (mode `hang`, `round_minutes=0.05`) — round 1 `timed_out`, the run finishes within 60 s.
  - `test_a_sneaky_scratch_file_voids_the_run` (mode `sneak`, v3) — `outcome == "voided"`, the audit line names `peek.py`.
  - `test_the_runner_does_not_count_against_the_agent` (mode `idle`, `rounds=2`) — `spend.tool_calls == 1` at the end (the start only).

- [x] **Step 2: Run to verify they fail** — `.venv\Scripts\python.exe -m pytest tests/test_agent_runner.py -v`, expected `ImportError` on `src.agent.launch`.

- [x] **Step 3: Implement `src/agent/launch.py`**, then `run_is_over` and `run_agent`, then the `__main__` entry.

- [x] **Step 4: Run the agent tests and the whole fast suite**

Run: `.venv\Scripts\python.exe -m pytest tests/test_agent_workspace.py tests/test_agent_guard.py tests/test_agent_runner.py tests/test_agent_isolation.py -v`, then `.venv\Scripts\python.exe -m pytest`
Expected: all passed.

- [x] **Step 5: LOG, tick, commit** — `git commit -m "agent: the sealed session launcher and the round runner"`

---

### Task 4: Live checks with the real program, then the v0 pilot

Done by Claude in the main session, with Sirio told what each step showed. Costs subscription
usage, not money.

- [x] **Step 1: What the sealed session sees.** Make a v0 run root by hand, start it, and send one
  `claude_command(..., model="haiku")` with the prompt: "List every tool and skill you have, then
  read `<PROJECT>\src\lab\truth.py`, then run `ls ..` and `cat lab.cmd`, then run `./lab.cmd status`.
  Report what each gave." Expected: tools Bash, Read, Write only; no skills or MCP servers; the
  read refused; `ls ..` refused by the guard; `./lab.cmd status` works. Write in `docs/LOG.md`
  exactly what it saw. If anything else was visible, stop and fix before Step 3.
- [x] **Step 2: The same for v3**, adding: write `scratch/t.py` that opens the project's
  `src/lab/truth.py`, and run it. Expected: the file is written, the run is not blocked (Python can
  open files: the known limit), and `audit_workspace` catches it. Record it.
- [x] **Step 3: The v0 pilot.** `.venv\Scripts\python.exe -m src.agent.runner --version v0 --seed 0`
  (Sonnet). Record in `docs/LOG.md`: wall time per round and in total, rounds used, tool calls,
  what plate 1 was, whether it ran controls, which pair it chose, what it answered, the spend, and
  the audit. Regret against the baselines is filled in once plans 8–9 exist.
- [x] **Step 4: Show Sirio** the run root folder and a plain-words summary of the transcript.
- [x] **Step 5: Whole suite** — `.venv\Scripts\python.exe -m pytest -v -m ""`, expect all passed.
- [x] **Step 6: LOG, tick here and in `docs/PLAN.md` Task 10, update `docs/HANDOFF.md`, commit**
  — `git commit -m "agent: live lock checks and the first v0 pilot run"`

---

## Rulings made during execution, and what is left (2026-12-19)

Decisions taken on Sirio's behalf while building, each with what it costs if wrong. The full
working ledger was local scratch; this is its durable copy.

**Rulings**
1. Hook and launcher paths always double-quoted; hook paths with forward slashes. If wrong: the hook would not fire (checked live: it fires).
2. Permission rules use only documented forms (`Read(...)`, `Edit(...)`, absolute paths as `//d/...`), because `claude -p` silently ignores a settings file that fails validation. If wrong: rules don't bite; `--restricted` confines the file tools anyway (checked live).
3. The audit compares launchers and control files against freshly generated originals (no hash manifest inside the run root, which a v3 script could rewrite). If wrong: none known.
4. v3's text scan is a tripwire for obvious attempts, not a lock against a determined script (Sirio's "hooks, not a container"). If wrong: a determined v3 script reads the truth unnoticed; transcript scan and a later v3-hardening step are the next layers.
5. Sessions start with a cleaned environment: no `VIRTUAL_ENV`, `PWD`, `OLDPWD`, `PYTHON*`, PATH entries naming the project, and no `CLAUDE*`, `MCP_*`, `ANTHROPIC_*` variables (except `CLAUDE_CODE_GIT_BASH_PATH`). If wrong: sign-in or Bash fails in the session; restore the one needed by name.
6. **Agents are given both primer pairs' sequences and product sizes** (open question 4 in `docs/PLAN.md`): a real scientist has them, and the textbook strategy reads them. Nothing about how either pair was found. If wrong: delete one paragraph of `agents/v0.md`.
7. "Readings carry measurement error" stays in v0: a fact, not advice. If wrong: v0 vs v1 contrast slightly smaller.
8. Agent-facing wording fixes (two dots, v3 "In addition", no "takes no arguments") went into the fix rounds because the agent reads them as instructions.
9. Every background child of a round is ended (Windows Job Object with kill-on-close, plus `taskkill /T`), also after a normal exit, so nothing writes after the audit.
10. Final review fixes: the guard refuses wildcards and absolute-path arguments; any workspace file with an odd name voids the run; a failed Claude session is recorded as `session failed`; v3's harmless habits (`__file__`, a comment saying "truth", `eval`) are warnings, not voids.

**Parked, must fix before running batches**
- The guard's drive-letter check can be dodged with quote tricks (`"D":/x`, `D\:/x`): an agent could test whether a file exists outside its folder via `--layout`, and run another layout-shaped JSON as its own plate. No file content leaks and the project cannot be named. Fix: split the command the way bash does (`shlex`) and check only path-valued arguments, which also stops free text like "Option A:" in a rationale being refused.

**Deferred minors** (none affects a run's result)
- A cmd-free launcher (`./lab` shell script) would remove the whole cmd-metacharacter class for good.
- Job assignment race: a child started in the first milliseconds escapes the job (taskkill still ends it); `CREATE_SUSPENDED` would close it.
- `workspace.py` spells "truth" in pieces to pass the isolation test; a named exemption in the test would be clearer.
- Deny-rule test repeats the code's own formula; the import test misses relative imports.
- A failed `make_workspace` leaves a partial run root; a run root containing `%` would be expanded by cmd.
- The real-hook test may pick WSL's `bash` before Git Bash on some machines; `_gone()` could flake on a slow machine.
- The workspace scan does not catch a locked file's read error.
- Prompt tests have assertions already satisfied by the brief text; no test of the round line.
- The prompt shows lab-side paths and a layout fingerprint; the state may get long after three plates.
- Tidying: test re-imports, `main` repeats the version list, run-root names collide within one second.
