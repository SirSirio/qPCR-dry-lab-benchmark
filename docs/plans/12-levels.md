# Plan 12 — Levels: develop, validate, measure: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this
> plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** make the game hard enough to separate the agent versions, by building the chain decided
with Sirio on 2026-12-19 (`docs/PLAN.md`, "The road ahead", items 2–4) as **difficulty levels** a
run is started at:

| Level | The agent must | New |
|---|---|---|
| 1 | develop the assay (today's game, 3 plates) | nothing; the default |
| 2 | develop it, **validate** it with a standard curve, **measure** six unknown samples and report each with an honest range | samples, a second phase, `report-samples` |
| 3 | as level 2, but the samples are "real": one carries a PCR inhibitor left over from DNA extraction | one hidden real-lab problem |

**Why levels, not a new game:** the v0 pilot scored regret 0.0 at level 1 (`docs/LOG.md`, plan 10
Task 4). Sirio's rule is "turn one knob at a time"; levels make each knob a separate, named setting,
so a result always says which game it came from, and level 1 stays comparable with everything
measured so far.

**Architecture:** the level is chosen when the run starts (`status --seed N --strategy NAME --level L`)
and kept in `state.json`. It is **hidden from the agent between 2 and 3**: `status` shows only the
task ("develop" or "develop and measure"), never the level, because a scientist is not told whether
their samples are clean. At level ≥ 2, `submit-answer` no longer closes the run: it **locks** the
assay condition and **releases** six sample tubes S1–S6 on the deck. Every later plate must use the
locked condition; wells may now take a sample (2 µL, optionally diluted). `report-samples` with a
JSON report closes the run. The hidden samples live in a new hidden module `src/lab/samples.py`.
A new referee module `src/scoring/quant.py` scores the report with a proper scoring rule.

**Tech stack:** unchanged (Python 3.10, numpy, primer3, PyLabRobot 1.0.0b1). No new packages.

## Decisions taken on Sirio's behalf (Sirio delegated plan reviews), with the alternatives

1. **Poisson sampling of template molecules, at every level.** A well asked for 10 copies really
   gets Poisson(10): 0 copies 0.005 % of the time, 6 or fewer 13 %. Without it the truth model
   detects a single (even a fractional) copy perfectly, and no limit of detection exists to find.
   Drawn from the plate's **own second generator** `default_rng([seed, plate_index, 1])`, so every
   draw the old noise made is unchanged. *Alternative:* level 2+ only — rejected, one physics for
   all levels; the effect at level 1's usual 100 copies is ±0.14 cycles. *Cost:* level 1 baselines
   are re-run and their table replaced (the v0 pilot's regret is noise-free, unchanged).
2. **The inhibitor** (level 3 only) multiplies the polymerase's activity by `1 / (1 + c²)` (a Hill
   curve, half-inhibition at c = 1), with c the inhibitor in the well: the sample's load divided by
   its dilution. Load **0.45** undiluted gives ~+3.7 cycles (the sample reads ~13× low); diluted
   1:10 it is gone (c = 0.045). The roadmap's signature: diluted tenfold, the Cq moves by ~0.4 cycles
   instead of ~3.3. Inhibition also slows dimer formation (same enzyme). *Alternatives:* a linear
   loss of efficiency (does not wash out by 1:10, unlike real humic acid or heparin); an EDTA-like
   Mg chelator (couples into the Mg optimum, too clever for a first knob).
3. **Six samples per run, fixed design, seed-drawn values, seed-shuffled names.** In copies per µL
   of sample: one high (2×10⁴–2×10⁵), two mid (2×10²–2×10⁴), one low (10–40), one trace (0.3–1.0,
   below any honest limit of detection: 0.6–2 copies per well), one blank (0; an extraction blank).
   The values come from `default_rng([seed, 7919])`, the same at levels 2 and 3, so the only
   difference between the two levels for a seed is the inhibitor, in one of the two mid samples.
4. **Each sample well gets 2 µL** of the sample (after its dilution, 1 to 10 000-fold, made in water).
   Volumes still fit 25 µL at every extreme (12.5 + 6 + 2.5 + 1 + 2 = 24 µL). A sample well may also
   carry `template_copies` of the plasmid standard: a **spike**, a real way to test inhibition.
   The report is in **copies per µL of sample**, so the agent must convert from copies per well
   (× dilution ÷ 2): a real and common source of error, kept on purpose.
5. **Budget:** at most 3 plates before the condition is submitted (as level 1, so the development
   part stays comparable with every baseline), then 2 more, **plus any development plate not used**.
   An efficient developer gets more room to measure.
6. **Samples are released only after the condition is locked.** Real labs develop on plasmid and
   then run samples under the fixed protocol. It also stops samples being used for development.
7. **The report** (a JSON file, so free text passes no shell): for every sample either
   `{"copies_per_ul": x, "low": l, "high": h}` (a 95 % range) or `{"below": L}` ("fewer than L copies
   per µL", which covers "not detected"); plus `standard_curve` with `slope`, `efficiency_percent`,
   and optionally `lod_copies_per_well`; plus `rationale`.
8. **The score rewards honesty with a proper scoring rule**: the interval score of Gneiting &
   Raftery (2007) for a central 95 % interval, on log10 copies: `width + 40 × (how far the truth
   falls outside)`. A too-narrow range that misses costs far more than a wide one; a too-wide range
   costs its width. Both report forms become an interval: a number is `[low, high]`, "below L" is
   `[0.1, L]` (0.1 copies/µL is the floor; the blank's truth is taken as 0.1). Headline columns:
   **success** (every sample right), samples right (of 6), mean interval score, coverage, median
   fold error, the inhibited sample right (level 3), the efficiency claim's error, costs.
   A sample is **right** when its interval holds the truth and, for a sample with ≥ 5 copies/µL
   (≥ 10 per well), a number within 2-fold was given; for one below that, "right" also needs the
   upper end ≤ 50 copies/µL (a claim that says something).
9. **Two quantification baselines bracket the agents:** `textbook` (standards 10–10⁶ in triplicate
   beside the samples undiluted in triplicate, one plate, least squares, the calibration interval)
   and `careful` (the same plus every sample at 1:10; a tenfold step that moves Cq by less than
   |slope| − 1 cycles marks inhibition, and then the 1:10 value is used). *As built:* the two
   dilutions are combined by inverse-variance weighting (the overlap of the two ranges, first
   planned, was too narrow: 14 of 120 samples missed), replicate error is the larger of the observed
   spread and curve-plus-Poisson error, and a sample under 10 copies per well (the lowest standard)
   is reported as "below". Expected: both near 100 % at
   level 2; at level 3 textbook fails on the inhibited sample, careful does not. Both develop with
   the textbook protocol; `careful` also after random search, to show a poor first step carrying
   forward.
10. **The brief stays facts-only at v0** and grows like the development brief: v1 adds experimental
    design for quantification (standards on the same plate as the samples, replicates, controls),
    v2 adds the expert's checks (dilute each sample to test for inhibition; report ranges that
    include the curve's own error; say "below" under the detection limit). No brief says which
    samples are odd, or that any are.

## Global Constraints

- Level 1 behaves exactly as today except for decision 1 (Poisson). Old layouts hash the same:
  `Recipe.to_dict` leaves out the two new optional fields when they are unused.
- `src/lab/samples.py` is HIDDEN: nothing under `src/agent/` or `src/strategies/` imports it
  (extend `tests/test_agent_isolation.py`). The referee (`src/scoring/`) may.
- The agent never sees the level, the sample values or the inhibitor, in `status`, in the run log,
  in error messages or in the round prompt.
- Deterministic given (seed, level, plate index, layout), as today.
- Every task ends with a `docs/LOG.md` entry and ticked boxes; commit after each task.
- Branch `12-levels` from `main` after plan 11 is merged.

## Review Focus

1. **A level-1 run must not change** beyond Poisson: the same CLI output keys, the answer closes the
   run, 3 plates. Pinned by the existing suite.
2. **The level leaks.** `status` at level 3 and level 2 must be the same set of keys and the same
   `task` text; the runner's prompt must not show `level`. Pinned by a test.
3. **A plate after the lock that drifts off the locked condition** (another Ta, Mg, primer amount or
   pair) is refused, naming the well and the locked value.
4. **The report**: a missing sample, an unknown sample, `low > high`, a non-positive number, or a
   report before the condition is locked: each refused with a reason, nothing stored.
5. **Budget arithmetic:** 3 before the lock even if level ≥ 2; 5 minus used after; refused before
   spending, run folder byte-identical (as Review Focus 3 of `docs/PLAN.md`).

## Task 1: the physics — Poisson, the inhibitor, the hidden samples

**Files:** `src/lab/contents.py`, `src/lab/truth.py`, `src/lab/noise.py`, `src/lab/samples.py` (new),
`tests/test_truth_reaction.py`, `tests/test_noise.py`, `tests/test_samples.py` (new)

- [x] `WellContents` gains `inhibitor: float = 0.0`. `truth.efficiency` and `dimer_seeds_per_cycle`
      multiply by `inhibition_factor(c) = 1 / (1 + c²)`.
- [x] `noise.sample_template(contents, rng)` draws Poisson copies (and is the only use of the second
      generator); `noise.dilution_error` one lognormal factor per diluted sample well.
- [x] `samples.sample_set(seed, level) -> dict[str, HiddenSample]` (`copies_per_ul`, `inhibitor_load`,
      `kind`); `{}` at level 1. Tests: six names S1–S6; same values at levels 2 and 3; exactly one
      inhibited sample at level 3, a mid one; kinds in range; deterministic.
- [x] Test the inhibitor's signature on the truth model: undiluted ~+3–5 cycles; a tenfold dilution
      moves Cq by < 1.5 cycles inhibited, ~3.3 clean.

## Task 2: the recipe and the layout rules for samples and the lock

**Files:** `src/lab/recipe.py`, `tests/test_recipe.py`

- [x] `Recipe` gains optional `sample: str | None = None` and `dilution: float = 1.0`;
      `from_dict` accepts the six fields plus these two; `to_dict` omits them when unused.
- [x] `validate_layout`: dilution in 1–10 000, a dilution only with a sample, sample ids `S1`–`S9`.
- [x] `validate_phase(layout, *, locked, samples)`: samples only once released, only released names;
      after the lock every well uses the locked pair, Ta, Mg and primer amount.

## Task 3: the deck and the plate — sample tubes, pipetting, the outcome

**Files:** `src/lab/workcell.py`, `src/lab/run.py`, `tests/test_workcell.py`, `tests/test_run.py`

- [x] A Hamilton SMP_CAR_32_A00 sample carrier with Eppendorf 1.5 mL inserts
      (`hamilton_tube_carrier_32_a00_insert_eppendorf_1_5mL`, PyLabRobot's caliper-checked definition)
      on track 26, right of the tips, holding six 1.5 mL tubes `S1`–`S6`. Real product, no new size
      invented.
- [x] `_pipette` adds a sample well's 2 µL from its tube (channel by channel), water reduced to match.
- [x] `plate_outcome(layout, seed, plate_index, noise_model=None, *, samples=None)`: resolves each
      sample well to copies and inhibitor, applies the dilution error, then Poisson for every well.
      `open_lab(seed, level=1)`; `Lab.samples`.

## Task 4: the run folder and the CLI

**Files:** `src/lab/state.py`, `src/lab/cli.py`, `tests/test_state.py`, `tests/test_cli.py`

- [x] `RunState` keeps `level`, `samples` (released names) and `report`; `task` and `phase` are derived;
      the budget follows decision 5; `closed` = answer (level 1) or report (level ≥ 2).
- [x] `status --level L` at the start (default 1; 1–3). The status view drops `level`.
- [x] `submit-answer` at level ≥ 2 locks and releases: prints the samples and the plates left.
- [x] `run-plate` applies `validate_phase`; `read-plate` and `sequence-wells` rebuild with the samples.
- [x] `report-samples --report FILE`: validates decision 7's format, stores it, closes the run.

## Task 5: the referee for the measurements

**Files:** `src/scoring/quant.py` (new), `tests/test_quant_score.py` (new)

- [x] `interval_of(entry)`, `interval_score(l, u, truth)`, `sample_right(...)`,
      `score_report(strategy, seed, level, answer, report, spend) -> QuantRow`, `quant_table(rows)`.
- [x] Tests: a perfect report scores ~its widths and succeeds; a narrow miss costs more than a wide
      hit; "below" on the blank is right; a number for the blank is wrong; the unit trap (per well
      instead of per µL) fails; no report is a fail with the worst score.

## Task 6: the quantification baselines and the chain harness

**Files:** `src/strategies/quant.py` (new), `src/strategies/base.py`, `src/scoring/__main__.py`,
`tests/test_quant_strategies.py` (new)

- [x] `fit_curve`, `inverse_predict` (the calibration interval), `TextbookQuant`, `CarefulQuant`.
- [x] `run_chain(dev_strategy, quant_strategy, *, seed, level)` in `base.py`: development as
      `run_strategy`, then the lock, then the quant strategy's plates and its report, with the bill.
- [x] `python -m src.scoring --level 2` (and 3): the chain table and plots to `out/scoring/level-N/`.
- [x] Tests: at level 2 both baselines report every sample right on a few seeds; at level 3 careful
      flags the inhibited sample and textbook does not.

## Task 7: the agents at levels 2 and 3

**Files:** `agents/v0.md`–`v3.md`, `agents/measure/v0.md`–`v3.md` (new), `agents/end-develop.md` (new),
`src/agent/guard.py`, `src/agent/workspace.py`, `src/agent/runner.py`, `tests/fake_claude.py`, tests

- [x] The development briefs lose their two "the answer ends the run" sentences; the ending is a
      separate file per level: `end-develop.md` (level 1) or `measure/vN.md` (levels 2–3, cumulative
      like the development files, forbidden-phrase tested, never mentioning inhibitors at v0/v1).
- [x] The guard allows `report-samples` with a path-checked `--report`; the workspace has `reports/`
      and its Edit rule.
- [x] `run_agent(..., level=1)`, `--level` on the command line; `run_is_over` reads the level from
      `state.json`; the prompt's state view drops `level`; `record.json` keeps it.
- [x] `fake_claude` mode `measure` plays a whole level-2 chain; a test runs it through the runner.

## Task 8: scoring agent runs

**Files:** `src/scoring/agents.py` (new), `tests/test_score_agents.py` (new)

- [x] `python -m src.scoring.agents [RUNS_ROOT]`: every run root with a `record.json`, scored with
      `score_answer` (development) and `score_report` (levels ≥ 2), voided runs listed apart; the
      table to `out/scoring/agents.md`.

## Task 9: run it

- [ ] Baselines at levels 1–3 (`python -m src.scoring --level N`), tables into `docs/LOG.md`.
- [x] One live v0 run at level 3 with Sonnet, scored; then the README and handoff.
