# Phase 2 — The hidden truth model: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A deterministic `src/lab/truth.py` that says what a real qPCR well would give (Cq and
melt curve) for any recipe, for two real candidate primer pairs on pUC19's ampicillin-resistance
gene, plus the plots that show its optimum lands where the literature says.

**Architecture:** Three layers, hidden ones last. `src/lab/primers.py` (public): the pUC19
sequence from `data/pUC19.fasta` and the two candidate pairs under neutral names.
`src/lab/contents.py` (public): what is in one well. `src/lab/truth.py` (hidden): primer3
thermodynamics → priming efficiency and a primer-dimer rate → Cq and melt → the true optimum.
`src/lab/truth_plot.py` draws it. Nothing in this phase draws a random number.

**Tech Stack:** Python 3.10.9 (project `.venv`, Windows), primer3-py 2.4.0, numpy 2.2.6,
matplotlib 3.10.9 (Agg backend), pytest 9.2.0. Nothing new gets installed.

**Spec:** `docs/specs/03-truth-model.md` (this phase's design: story, pairs, equations,
constants, calibration targets, decisions D1–D10). Background: `docs/OVERVIEW.md`,
`docs/DECISIONS.md` (later entries override earlier), `docs/GLOSSARY.md`. `docs/PLAN.md`
Task 3 is superseded by this plan wherever they differ (spec §8).

## Global Constraints

- Everything offline and simulated. **No network calls**: the template is `data/pUC19.fasta`,
  already committed. No new package installs.
- Python 3.10, Windows paths. Run everything as `.venv\Scripts\python.exe` from the project root.
- `truth.py` is exactly deterministic: same input, same output; no random numbers anywhere in
  this phase.
- Every primer3 call passes exactly `mv_conc=50.0, dv_conc=<mg_mM>, dntp_conc=0.8,
  dna_conc=<primer_nM>` and nothing else (spec §3.1). `dntp_conc` is the **sum** of all four
  dNTPs.
- primer3 energies (`dg`, `dh`) are **cal/mol**, `ds` cal/(mol·K). −8268.9 means −8.27 kcal/mol.
- `src/agent/**` must never import `src/lab/truth*` (Task 2 adds the test). `primers.py` and
  `contents.py` are public and must not import `truth`.
- The words "clean" and "dimer" never appear in a pair's public name (spec D9).
- Append an entry to `docs/LOG.md` at the end of each task (what was done, what the result
  actually was, what surprised us), tick that task's boxes here, commit after each task.
- Never edit `docs/DECISIONS.md`.
- A parallel branch (`02-digital-twin`) also appends to `docs/LOG.md` and edits
  `docs/HANDOFF.md`: expect a merge conflict there at merge time; resolve by keeping both.
  Touch nothing under `src/twin/`, `src/lab/workcell.py`, `src/lab/slowmo.py`.

## Review Focus

1. **A no-primer well** (`primer_nM == 0`, which Phase 3's failed tip pickup produces): must
   report `cq == cycles`, `melt == "none"`, never divide by zero. (Task 3)
2. **A no-template control for each pair** at every block temperature: the clean pair stays
   undetermined everywhere, never a tiny Cq from rounding. (Task 3)
3. **The agent-isolation test passing vacuously**: `src/agent/` holds only `__init__.py`, so
   the checker must be shown to catch a planted offender. (Task 2)
4. **An unknown pair name** reaching `well_truth` or `true_optimum`: a `ValueError` naming the
   bad name and the valid ones, not a bare `KeyError`. (Tasks 3, 4)
5. **A well too warm or too low in Mg²⁺ to amplify** (efficiency ≈ 0): undetermined, not an
   overflow or a negative Cq. (Task 3)

---

### Task 1: The template and the two candidate pairs (public)

**Files:**
- Create: `src/lab/primers.py`, `tests/test_primers.py`
- Already committed with this plan: `data/pUC19.fasta`, `data/README.md`

**Interfaces:**
- Consumes: nothing.
- Produces (all in `src/lab/primers.py`):
  - `TEMPLATE_NAME: str = "pUC19"`, `TEMPLATE_PATH: Path` (`<repo>/data/pUC19.fasta`)
  - `BLA_GENE: tuple[int, int] = (1626, 2486)` — 1-based, inclusive, NEB annotation
  - `def template_sequence() -> str` — uppercase, line breaks removed, cached
  - `def reverse_complement(seq: str) -> str`
  - `@dataclass(frozen=True) PrimerPair: name: str, forward: str, reverse: str`
  - `PRIMER_PAIRS: dict[str, PrimerPair]` with keys `"bla-1673"` and `"bla-1778"` (spec §2 table)
  - `def binding_sites(primer: str) -> list[tuple[int, str]]` — every perfect match of the
    primer on pUC19 as `(0-based start on the top strand, "+" or "-")`; a `"-"` site is where
    `reverse_complement(primer)` occurs on the top strand. Linear scan (no wrap-around).
  - `def product(pair: PrimerPair) -> tuple[int, int]` — the 1-based inclusive span from the
    forward primer's first base to the reverse primer's last base on the top strand

- [x] **Step 1: Write the failing tests**

```python
# tests/test_primers.py
import hashlib
from src.lab.primers import (BLA_GENE, PRIMER_PAIRS, binding_sites, product,
                             reverse_complement, template_sequence)

def test_the_template_is_neb_puc19_unchanged():
    seq = template_sequence()
    assert len(seq) == 2686
    assert hashlib.sha256(seq.encode()).hexdigest() == \
        "8a205af08518dae1b0045c7b098986dca18824ef654e75233603602ab89cad04"

def test_reverse_complement():
    assert reverse_complement("GAATTCA") == "TGAATTC"

def test_the_two_candidates_have_neutral_names():
    assert set(PRIMER_PAIRS) == {"bla-1673", "bla-1778"}
    for name, pair in PRIMER_PAIRS.items():
        assert pair.name == name
        assert "clean" not in name and "dimer" not in name

def test_each_primer_binds_pUC19_exactly_once_on_the_expected_strand():
    a, b = PRIMER_PAIRS["bla-1673"], PRIMER_PAIRS["bla-1778"]
    assert binding_sites(a.forward) == [(1672, "+")]
    assert binding_sites(a.reverse) == [(1781, "-")]
    assert binding_sites(b.forward) == [(1777, "+")]
    assert binding_sites(b.reverse) == [(1847, "-")]

def test_both_products_lie_inside_the_ampicillin_resistance_gene():
    assert product(PRIMER_PAIRS["bla-1673"]) == (1673, 1801)    # 129 bp
    assert product(PRIMER_PAIRS["bla-1778"]) == (1778, 1865)    # 88 bp
    for pair in PRIMER_PAIRS.values():
        start, end = product(pair)
        assert BLA_GENE[0] <= start and end <= BLA_GENE[1]

def test_the_primers_follow_ordinary_qpcr_design_rules():
    for pair in PRIMER_PAIRS.values():
        for p in (pair.forward, pair.reverse):
            assert 18 <= len(p) <= 24
            gc = (p.count("G") + p.count("C")) / len(p)
            assert 0.40 <= gc <= 0.60
            assert p[-1] in "GC" or p[-2] in "GC"   # GC clamp within the last two bases
```

- [x] **Step 2: Run them to verify they fail**

Run: `.venv\Scripts\python.exe -m pytest tests/test_primers.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.lab.primers'`

- [x] **Step 3: Implement `src/lab/primers.py`**

Module docstring: what the two pairs are, where they came from (spec §2), and that this module
is **public** (the agent may read sequences; a real scientist has them) and must never import
`truth`. Read the FASTA by skipping lines starting with `>`; cache with `functools.lru_cache`.

- [x] **Step 4: Run the tests to verify they pass**

Run: `.venv\Scripts\python.exe -m pytest tests/test_primers.py -v`
Expected: 6 passed

- [x] **Step 5: LOG, tick, commit**

```bash
git add src/lab/primers.py tests/test_primers.py docs/LOG.md docs/plans/03-truth-model.md
git commit -m "truth: pUC19 template and two candidate bla primer pairs"
```

---

### Task 2: Well contents, primer thermodynamics, and the isolation guard

**Files:**
- Create: `src/lab/contents.py`, `src/lab/truth.py`, `tests/test_truth_physics.py`,
  `tests/test_agent_isolation.py`

**Interfaces:**
- Consumes: `PRIMER_PAIRS`, `PrimerPair` (Task 1).
- Produces:
  - `src/lab/contents.py`: `@dataclass(frozen=True) WellContents: annealing_temp_c: float,
    mg_mM: float, primer_pair: str, primer_nM: float, template_copies: float, cycles: int`
  - `src/lab/truth.py`, this task's part:
    - the constants block, spec §4, exact names and values: `TA_OFFSET_C = 4.5`,
      `TA_WIDTH_C = 1.5`, `MG_HALF_FREE_MM = 0.1`, `MG_INHIBIT_MM = 9.0`, `DIMER_RATE = 1e-8`
      (tuned), then `MV_MM = 50.0`, `DNTP_TOTAL_MM = 0.8`, `REACTION_UL = 25.0`,
      `THRESHOLD_COPIES = 1e11`, `CLEAN_MAX_DIMER_SHARE = 0.10`, `DIMER_MIN_SHARE = 0.90`
      (fixed), `GAS_CONSTANT = 1.98720425864083`, `AVOGADRO = 6.02214076e23`
    - `CLEAN_PAIR = PRIMER_PAIRS["bla-1673"]`, `DIMER_PAIR = PRIMER_PAIRS["bla-1778"]` — the
      labels live only here
    - `def pair_named(name: str) -> PrimerPair` — `ValueError` naming the bad name and the
      valid ones
    - `def primer_tm(pair: PrimerPair, mg_mM: float, primer_nM: float) -> float` — limiting
    - `def dimer_end_dg(pair: PrimerPair, mg_mM: float, primer_nM: float) -> float` — cal/mol,
      the more stable (more negative) of `calc_end_stability(F, R)` and `(R, F)`
    - `def dimer_occupancy(pair: PrimerPair, annealing_temp_c: float, mg_mM: float,
      primer_nM: float) -> float` — spec §3.5, the larger of the two orientations, in [0, 1];
      0.0 when `primer_nM == 0`
  - `tests/test_agent_isolation.py`: `def find_truth_imports(paths: Iterable[Path]) ->
    dict[Path, list[str]]` (a test helper, kept in the test module) and the tests below

- [x] **Step 1: Write the failing tests**

```python
# tests/test_truth_physics.py
import pytest
from src.lab.truth import (CLEAN_PAIR, DIMER_PAIR, dimer_end_dg, dimer_occupancy,
                           pair_named, primer_tm)

def test_limiting_tm_matches_primer3_for_both_pairs():
    assert primer_tm(CLEAN_PAIR, 1.5, 250.0) == pytest.approx(57.35, abs=0.05)
    assert primer_tm(DIMER_PAIR, 1.5, 250.0) == pytest.approx(57.31, abs=0.05)

def test_magnesium_raises_tm():
    assert primer_tm(CLEAN_PAIR, 0.5, 250.0) == pytest.approx(51.91, abs=0.05)
    assert primer_tm(CLEAN_PAIR, 4.0, 250.0) == pytest.approx(60.22, abs=0.05)

def test_primer_concentration_raises_tm():
    tms = [primer_tm(CLEAN_PAIR, 1.5, nM) for nM in (100.0, 250.0, 500.0)]
    assert tms == pytest.approx([56.05, 57.35, 58.34], abs=0.05)

def test_three_prime_dimer_energies_separate_the_two_pairs():
    assert dimer_end_dg(CLEAN_PAIR, 1.5, 250.0) == pytest.approx(-1912.2, abs=5.0)
    assert dimer_end_dg(DIMER_PAIR, 1.5, 250.0) == pytest.approx(-8268.9, abs=5.0)

def test_dimer_occupancy_falls_with_temperature_and_separates_the_pairs():
    d = [dimer_occupancy(DIMER_PAIR, ta, 1.75, 250.0) for ta in (48.0, 55.0, 62.0)]
    c = [dimer_occupancy(CLEAN_PAIR, ta, 1.75, 250.0) for ta in (48.0, 55.0, 62.0)]
    assert d[0] > d[1] > d[2] and c[0] > c[1] > c[2]
    assert d[1] > 100 * c[1]                     # ~180x at 55 °C in the prototype
    assert 0.0 <= c[2] and d[0] <= 1.0

def test_more_primer_means_more_dimer_occupancy():
    assert dimer_occupancy(DIMER_PAIR, 55.0, 1.75, 500.0) > dimer_occupancy(DIMER_PAIR, 55.0, 1.75, 250.0)
    assert dimer_occupancy(DIMER_PAIR, 55.0, 1.75, 0.0) == 0.0

def test_an_unknown_pair_name_is_refused_naming_the_valid_ones():
    with pytest.raises(ValueError, match=r"nonsense.*bla-1673.*bla-1778"):
        pair_named("nonsense")
```

```python
# tests/test_agent_isolation.py
import ast, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]

def find_truth_imports(paths) -> dict[pathlib.Path, list[str]]:
    """Every file among `paths` that reaches truth.py, with how it does."""
    offenders = {}
    for path in paths:
        source = path.read_text(encoding="utf-8")
        found = []
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Import):
                found += [a.name for a in node.names if "truth" in a.name]
            elif isinstance(node, ast.ImportFrom):
                found += [n for n in [node.module or ""] + [a.name for a in node.names] if "truth" in n]
        if "lab.truth" in source or ("importlib" in source and "truth" in source):
            found.append("dynamic reference to truth")
        if found:
            offenders[path] = found
    return offenders

def test_no_module_under_src_agent_reaches_the_truth():
    assert find_truth_imports((ROOT / "src" / "agent").rglob("*.py")) == {}

def test_the_checker_catches_every_way_of_reaching_the_truth(tmp_path):
    for i, line in enumerate(["import src.lab.truth",
                              "from src.lab.truth import well_truth",
                              "from src.lab import truth",
                              "import importlib; importlib.import_module('src.lab.' + 'truth')"]):
        (tmp_path / f"m{i}.py").write_text(line + "\n", encoding="utf-8")
    (tmp_path / "innocent.py").write_text("import math\n", encoding="utf-8")
    assert len(find_truth_imports(tmp_path.rglob("*.py"))) == 4

def test_the_public_lab_modules_do_not_reach_the_truth():
    public = [ROOT / "src" / "lab" / name for name in ("primers.py", "contents.py")]
    assert find_truth_imports(public) == {}
```

- [x] **Step 2: Run them to verify they fail**

Run: `.venv\Scripts\python.exe -m pytest tests/test_truth_physics.py tests/test_agent_isolation.py -v`
Expected: `test_truth_physics.py` FAILS with `ModuleNotFoundError: No module named 'src.lab.truth'`;
`test_the_public_lab_modules_do_not_reach_the_truth` FAILS with `FileNotFoundError` for
`contents.py`; the other two isolation tests pass (they guard; they need no new code)

- [x] **Step 3: Implement `src/lab/contents.py`**

The frozen dataclass and its docstring ("what is really in one well; rows and plates belong to
the layout"). No methods.

- [x] **Step 4: Implement this task's part of `src/lab/truth.py`**

File header, in plain words: this module is the hidden ground truth; nothing under
`src/agent/` may import it; `tests/test_agent_isolation.py` enforces that; the design is
`docs/specs/03-truth-model.md`. One private `_buffer(mg_mM, primer_nM) -> dict` builds the four
primer3 keyword arguments. Memoise `primer_tm` and the two end-stability results with
`functools.lru_cache` on `(pair.name, round(mg_mM, 4), round(primer_nM, 3))` — Task 4's grid
search calls them thousands of times. `dimer_occupancy` computes `ΔG(T) = dH − T·dS` at
`T = annealing_temp_c + 273.15`; clamp the exponent at 700 to avoid overflow.

- [x] **Step 5: Run the tests to verify they pass**

Run: `.venv\Scripts\python.exe -m pytest tests/test_truth_physics.py tests/test_agent_isolation.py -v`
Expected: 10 passed

- [x] **Step 6: LOG, tick, commit**

```bash
git add src/lab/contents.py src/lab/truth.py tests/test_truth_physics.py tests/test_agent_isolation.py docs/LOG.md docs/plans/03-truth-model.md
git commit -m "truth: primer Tm and 3'-end dimer occupancy from primer3; isolation guard"
```

---

### Task 3: The reaction — efficiency, dimers, Cq and melt

**Files:**
- Modify: `src/lab/truth.py`
- Create: `tests/test_truth_reaction.py`

**Interfaces:**
- Consumes: Task 2's `truth.py` functions and constants; `WellContents`.
- Produces (in `src/lab/truth.py`):
  - `def polymerase_activity(mg_mM: float) -> float` — spec §3.3, peak 1.0, 0.0 at or below
    `DNTP_TOTAL_MM`
  - `def efficiency(contents: WellContents) -> float` — spec §3.4, in [0, 1]
  - `def dimer_seeds_per_cycle(contents: WellContents) -> float` — spec §3.5, ≥ 0
  - `@dataclass(frozen=True) WellTruth: cq: float, melt: str, efficiency: float,
    dimer_share: float` — `melt` ∈ `{"clean", "mixed", "dimer", "none"}`; `dimer_share` is 0.0
    when `melt == "none"`
  - `def well_truth(contents: WellContents) -> WellTruth` — spec §3.6

- [x] **Step 1: Write the failing tests**

```python
# tests/test_truth_reaction.py
import pytest
from src.lab.contents import WellContents
from src.lab.truth import efficiency, polymerase_activity, well_truth

def well(pair, ta, mg=1.75, nM=250.0, copies=100.0, cycles=40):
    name = {"clean": "bla-1673", "dimer": "bla-1778"}[pair]
    return well_truth(WellContents(ta, mg, name, nM, copies, cycles))

def test_the_clean_pairs_no_template_control_stays_dark_across_the_block():
    for ta in range(48, 73, 2):
        for mg in (1.0, 1.75, 3.0, 6.0):
            t = well("clean", float(ta), mg, copies=0.0)
            assert (t.cq, t.melt) == (40.0, "none"), (ta, mg, t)

def test_the_dimer_pairs_no_template_control_lights_up():
    t = well("dimer", 52.0, copies=0.0)
    assert t.cq < 35.0 and t.melt == "dimer"            # ~33.3 in the prototype

def test_the_dimer_trap_shows_at_low_template_and_hides_at_high_template():
    assert well("dimer", 50.0).melt in {"mixed", "dimer"}
    assert well("dimer", 58.0).melt == "clean"
    assert well("dimer", 50.0, copies=1e4).melt == "clean"

def test_a_tenfold_dilution_costs_about_three_point_three_cycles():
    step = well("clean", 55.5, 1.70, copies=100.0).cq - well("clean", 55.5, 1.70, copies=1000.0).cq
    assert 3.2 <= step <= 3.5                           # 3.35 in the prototype: ~99 % efficient

def test_magnesium_too_low_fails_and_a_little_too_high_is_tolerated():
    best = well("clean", 55.5, 1.70).cq                 # ~30.1
    assert well("clean", 55.5, 0.5).melt == "none"
    assert well("clean", 55.5, 1.0).cq >= best + 3.0    # ~36.6
    assert well("clean", 55.5, 3.0).cq <= best + 3.0    # ~31.9
    assert polymerase_activity(0.8) == 0.0
    assert max(polymerase_activity(m / 100) for m in range(50, 601)) == pytest.approx(1.0, abs=1e-3)

def test_too_warm_never_crosses():
    assert well("clean", 66.0).melt == "none"

def test_less_primer_means_later_dimers():
    cqs = [well("dimer", 54.0, nM=nM, copies=0.0).cq for nM in (500.0, 250.0, 100.0)]
    assert cqs[0] < cqs[1] < cqs[2]                     # ~31.3, 33.4, 36.2

def test_a_well_with_no_primer_is_undetermined_not_an_error():
    t = well("clean", 55.0, nM=0.0)
    assert (t.cq, t.melt, t.efficiency, t.dimer_share) == (40.0, "none", 0.0, 0.0)

def test_efficiency_stays_in_bounds_at_the_extremes():
    for ta in (48.0, 72.0):
        for mg in (0.5, 6.0):
            e = efficiency(WellContents(ta, mg, "bla-1673", 1000.0, 1e6, 45))
            assert 0.0 <= e <= 1.0

def test_well_truth_is_a_pure_function():
    c = WellContents(55.0, 1.75, "bla-1778", 250.0, 100.0, 40)
    assert well_truth(c) == well_truth(c)

def test_an_unknown_pair_is_refused():
    with pytest.raises(ValueError, match="bla-1673"):
        well_truth(WellContents(55.0, 1.75, "nonsense", 250.0, 100.0, 40))
```

- [x] **Step 2: Run them to verify they fail**

Run: `.venv\Scripts\python.exe -m pytest tests/test_truth_reaction.py -v`
Expected: FAIL with `ImportError: cannot import name 'efficiency'`

- [x] **Step 3: Implement the reaction in `src/lab/truth.py`**

Follow spec §3.3–3.6 exactly. Undetermined (`cq = float(cycles)`, `melt = "none"`,
`dimer_share = 0.0`) when `efficiency == 0`, when `template_copies + seeds/efficiency == 0`, or
when the computed Cq exceeds `cycles`. Write the sigmoid so it cannot overflow for large
arguments (e.g. via `math.exp(-abs(x))`).

- [x] **Step 4: Run the tests to verify they pass**

Run: `.venv\Scripts\python.exe -m pytest tests/test_truth_reaction.py tests/test_truth_physics.py -v`
Expected: 18 passed

- [x] **Step 5: LOG, tick, commit**

```bash
git add src/lab/truth.py tests/test_truth_reaction.py docs/LOG.md docs/plans/03-truth-model.md
git commit -m "truth: priming efficiency, primer-dimer rate, Cq and melt per well"
```

---

### Task 4: The true optimum and the calibration check

**Files:**
- Modify: `src/lab/truth.py`
- Create: `tests/test_truth_optimum.py`

**Interfaces:**
- Consumes: `well_truth`, `primer_tm`, `pair_named`, `WellContents`.
- Produces (in `src/lab/truth.py`):
  - constants `REFERENCE_PRIMER_NM = 250.0`, `REFERENCE_TEMPLATE_COPIES = 100.0`,
    `REFERENCE_CYCLES = 40`, `ROBUST_CQ_TOL = 0.25`, `TA_GRID = (48.0, 72.0, 0.5)`,
    `MG_GRID = (0.5, 6.0, 0.05)` (start, stop inclusive, step)
  - `@dataclass(frozen=True) Optimum: annealing_temp_c: float, mg_mM: float, cq: float`
  - `def assay_passes(pair_name: str, annealing_temp_c: float, mg_mM: float) -> bool` — at
    the reference conditions: the 100-copy well's melt is `"clean"` and the NTC's is `"none"`
  - `def true_optimum(pair_name: str) -> Optimum` — spec §5, cached per pair

- [x] **Step 1: Write the failing tests**

```python
# tests/test_truth_optimum.py
import pytest
from src.lab.truth import CLEAN_PAIR, assay_passes, primer_tm, true_optimum

def test_the_clean_pair_optimum_lands_where_the_literature_says():
    o = true_optimum("bla-1673")                       # prototype: 55.5 °C, 1.70 mM, Cq 30.13
    assert 1.5 <= o.mg_mM <= 2.0
    assert 1.0 <= primer_tm(CLEAN_PAIR, o.mg_mM, 250.0) - o.annealing_temp_c <= 5.0
    assert o.cq <= 31.0

def test_the_dimer_pair_must_run_hotter_and_pays_for_it():
    clean, dimer = true_optimum("bla-1673"), true_optimum("bla-1778")   # dimer: 60.0 °C, 2.00 mM, 33.47
    assert dimer.annealing_temp_c >= clean.annealing_temp_c + 2.0
    assert dimer.cq >= clean.cq + 2.0

def test_each_optimum_passes_the_assay_checks():
    for name in ("bla-1673", "bla-1778"):
        o = true_optimum(name)
        assert assay_passes(name, o.annealing_temp_c, o.mg_mM)

def test_the_dimer_pair_fails_the_assay_checks_where_the_clean_pair_is_best():
    o = true_optimum("bla-1673")
    assert not assay_passes("bla-1778", o.annealing_temp_c, o.mg_mM)   # its NTC glows there

def test_the_optimum_is_cached_and_stable():
    assert true_optimum("bla-1673") is true_optimum("bla-1673")

def test_an_unknown_pair_is_refused():
    with pytest.raises(ValueError, match="bla-1673"):
        true_optimum("nonsense")
```

- [x] **Step 2: Run them to verify they fail**

Run: `.venv\Scripts\python.exe -m pytest tests/test_truth_optimum.py -v`
Expected: FAIL with `ImportError: cannot import name 'assay_passes'`

- [x] **Step 3: Implement `assay_passes` and `true_optimum`**

Build the grid with integer steps (`48.0 + 0.5 * i`, `round(0.5 + 0.05 * j, 2)`), never by
accumulating floats. Apply spec §5's three steps in order. Cache with `functools.lru_cache`.

- [x] **Step 4: Calibration check against the spec**

Run the whole truth suite. If a calibration test fails, adjust **only** the five tuned constants
(spec §4) and only within the spec's calibration targets (§6); record each change and the
reason in `docs/LOG.md` and in spec §4's table. The prototype values pass all targets, so a
failure here most likely means an equation differs from the spec: check that first.

Run: `.venv\Scripts\python.exe -m pytest tests/test_primers.py tests/test_truth_physics.py tests/test_truth_reaction.py tests/test_truth_optimum.py tests/test_agent_isolation.py -v`
Expected: 33 passed

- [x] **Step 5: LOG (both optima with their Cq), tick, commit**

```bash
git add src/lab/truth.py tests/test_truth_optimum.py docs/LOG.md docs/plans/03-truth-model.md
git commit -m "truth: true optimum by the warmest-clean-Ta rule; calibration pinned in tests"
```

---

### Task 5: The picture, and the look with Sirio

**Files:**
- Create: `src/lab/truth_plot.py`, `tests/test_truth_plot.py`
- Modify: `docs/LOG.md`, `docs/HANDOFF.md`, `docs/PLAN.md` (Task 3 heading only)

**Interfaces:**
- Consumes: `well_truth`, `true_optimum`, `assay_passes`, `PRIMER_PAIRS`, the grid and
  reference constants.
- Produces:
  - `def plot_all(out_dir: Path) -> list[Path]` — writes the three PNGs of spec §7, returns
    their paths
  - `python -m src.lab.truth_plot` → `plot_all(Path("out/truth"))`, prints the paths

- [x] **Step 1: Write the failing test**

```python
# tests/test_truth_plot.py
import matplotlib
matplotlib.use("Agg")
from src.lab.truth_plot import plot_all

def test_the_three_pictures_are_written(tmp_path):
    paths = plot_all(tmp_path)
    assert sorted(p.name for p in paths) == ["cq_map_bla-1673.png", "cq_map_bla-1778.png", "ta_curves.png"]
    for p in paths:
        assert p.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" and p.stat().st_size > 10_000
```

- [x] **Step 2: Run it to verify it fails**

Run: `.venv\Scripts\python.exe -m pytest tests/test_truth_plot.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.lab.truth_plot'`

- [x] **Step 3: Implement `src/lab/truth_plot.py`**

Force the `Agg` backend at import. Maps: x = Ta, y = Mg²⁺, colour = Cq (lower = better, one
sequential colour scale shared by both maps, colour bar labelled "Cq (cycles)"); points where
`assay_passes` is false hatched or greyed; the optimum starred and labelled with its values.
Curves: Cq vs Ta at 1.75 mM for each pair (100 copies, 10 000 copies, NTC); undetermined
drawn at 40 with a dashed line labelled "undetermined". Titles say the pair name and, in
small print, "hidden truth — never shown to the agent". Use the `dataviz` skill's guidance for
colours and labels.

- [x] **Step 4: Run the whole suite**

Run: `.venv\Scripts\python.exe -m pytest -p no:cacheprovider -q`
Expected: every test passes (the 62 existing ones plus 34 new). If the twin's server tests
collide with a running twin on another branch (ports), re-run them once the other run stops;
do not change them.

- [x] **Step 5: By eye, with Sirio** (seen 2026-12-19: both maps and the curves; Sirio noted the 1-cycle gap is small and the clean pair's wider working area is its real advantage)

Run `.venv\Scripts\python.exe -m src.lab.truth_plot` and show the three pictures. Check with
Sirio, in plain words: the clean pair has a broad good region with its star a few degrees
below Tm; the dimer pair's good region starts higher and its NTC glows on the cold side; too
little Mg²⁺ fails. Record what Sirio saw and said in `docs/LOG.md`.

- [x] **Step 6: Docs, tick, commit**

- `docs/HANDOFF.md`: a "Phase 2 — truth model" section (what exists, the two optima, spec §10's
  consequences for later phases, open questions).
- `docs/PLAN.md`: under "### Task 3", one line: "Superseded by `docs/plans/03-truth-model.md`
  and `docs/specs/03-truth-model.md` (2026-12-19)." Change nothing else there.

```bash
git add src/lab/truth_plot.py tests/test_truth_plot.py docs/LOG.md docs/HANDOFF.md docs/PLAN.md docs/plans/03-truth-model.md
git commit -m "truth: Cq maps and temperature curves; Phase 2 seen with Sirio"
```

---

### Task 6: Primer amount is part of the answer (added 2026-12-19, Sirio's decision after the review)

**Files:**
- Modify: `src/lab/truth.py`, `src/lab/truth_plot.py`, `tests/test_truth_optimum.py`,
  `docs/specs/03-truth-model.md` (§4, §5, §7, §8 D11, §10)

**Interfaces:**
- Produces (changes Task 4's):
  - `PRIMER_GRID = (50.0, 100.0, 150.0, 200.0, 250.0, 300.0, 400.0, 500.0, 600.0, 800.0, 1000.0)`
    — nM, the agent's primer range 50–1000
  - `@dataclass(frozen=True) Optimum: annealing_temp_c: float, mg_mM: float, primer_nM: float, cq: float`
  - `def assay_passes(pair_name: str, annealing_temp_c: float, mg_mM: float, primer_nM: float = REFERENCE_PRIMER_NM) -> bool`
  - `true_optimum` searches Ta × Mg²⁺ × `PRIMER_GRID`; tie-break: warmest Ta, then the lowest
    primer amount, then the lowest Mg²⁺.
  - Maps are drawn at each pair's optimum primer amount.

- [x] **Step 1:** failing tests in `tests/test_truth_optimum.py`: the answer carries a primer amount from
  the grid; the clean optimum still meets the literature targets; the dimer pair is rescued by
  the least primer (50 nM) and still trails the clean pair by ≥ 0.5 cycles; at its optimum but
  250 nM it fails.
- [x] **Step 2:** implement; truth suite green; plots redrawn.
- [x] **Step 3:** spec, LOG, HANDOFF; whole suite; commit `truth: primer amount is part of the answer`.
