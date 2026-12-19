# PCR Agent Lab Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a fully simulated PCR workcell (Hamilton STARlet + sealer + qPCR cycler) with a hidden thermodynamic truth model, so that LLM agents and non-LLM strategies can design, run and interpret PCR optimisation experiments under an identical budget and be scored against each other.

**Architecture:** PyLabRobot supplies the deck, resources, volume tracking and the iSWAP; a legacy `LiquidHandler` with a chatterbox backend does the pipetting on that same deck. A hidden `src/lab/truth.py` turns the *real* (noise-perturbed) contents of each well into a Cq and a melt-peak description using `primer3` nearest-neighbour thermodynamics. A run directory on disk is the only interface the LLM agent sees: five CLI commands read and write it, so a Claude Code subagent can act as the agent with no API key.

**Tech Stack:** Python 3.10.9 (project venv, Windows), pylabrobot 1.0.0b1, primer3-py 2.4.0, numpy 2.2.6, matplotlib 3.10.9, pytest 9.2.0, websockets 16.1.1. No scipy, no scikit-learn — the Gaussian process is written in numpy.

**Spec:** `docs/OVERVIEW.md` (design), `docs/DECISIONS.md` (decisions, later entries override earlier ones), `docs/GLOSSARY.md` (terms).

## Global Constraints

- Everything runs offline and simulated. No real hardware, no network calls, no paid API, no new package installs. If a task seems to need a library that is not in the list above, write it in numpy instead.
- `pylabrobot==1.0.0b1` exactly. Python 3.10. Windows paths. Run everything as `.venv\Scripts\python.exe` from the project root.
- Deterministic given a seed, for everything except the LLM agent's own choices. Every random draw goes through a `numpy.random.Generator` built from the run's seed; never `random` and never a bare `numpy.random.*` call.
- `src/agent/**` must never import `src/lab/truth.py` or anything under `src/lab/truth*`. Task 3 adds the test that enforces this.
- Each strategy's budget is **3 plates** of 96 wells, then it must submit an answer.
- Simulated costs: pipetting a full plate 15 min (pro-rata by wells used), sealing 2 min, qPCR run including melt 90 min, sequencing 240 min **per batch, not per well**. Reagents EUR 0.40 per well; sequencing EUR 15.00 per well sequenced.
- Annealing temperature is set **per row**, not per well — a real gradient block varies across rows only. Valid block range 48.0–72.0 °C (24 °C span, the maximum a real gradient block offers).
- Standard buffer for every `primer3` call: `mv_conc=50.0` (mM monovalent), `dntp_conc=0.2` (mM), `dna_conc=` the recipe's primer concentration in nM, `dv_conc=` the recipe's Mg²⁺ in mM. These four are the only knobs passed; never pass `dmso_conc` or `formamide_conc`.
- `primer3.calc_heterodimer(...).dg` is in **cal/mol**, not kcal/mol. −10507.1 means −10.5 kcal/mol.
- Every task ends by appending an entry to `docs/LOG.md` (what was done, what the result actually was, what surprised us) and ticking that task's boxes in `docs/PLAN.md`.
- Subagents must never edit `docs/DECISIONS.md`.
- Commit after each task.

## Review Focus

Five failure modes the spec implies but that no task's happy path exercises. Each has a test pinned to the task that owns the code.

1. **A row given two different annealing temperatures.** The layout is per-well but the block is per-row; a layout where `A1` asks 55 °C and `A2` asks 58 °C must be rejected naming the row, not silently resolved to the first value. (Task 5)
2. **`read_plate` on an unknown or not-yet-run `run_id`.** The agent will mistype one. Must raise a named error carrying the bad id, never `KeyError` or a silent `None`. (Task 6)
3. **Budget exhaustion mid-call.** `run_plate` with zero plates left must refuse *before* spending anything and leave the run directory byte-identical. (Task 7)
4. **A layout that is all no-template controls, or all one condition.** Legal, cheap, and useless — it must run and read out normally (NTC wells still show dimer signal), not divide by zero when scored. (Tasks 3, 9)
5. **A CLI command run twice, or interleaved, against the same run directory.** A subagent retries commands. State writes must be atomic (write to `*.tmp`, `os.replace`), so a half-written `state.json` can never be read back. (Task 7)

---

## File Structure

| File | Responsibility |
|---|---|
| `src/lab/workcell.py` | Builds the STARlet deck, labware and docked instruments; returns one `Workcell` handle. Nothing else knows PyLabRobot's import paths. |
| `src/lab/instruments.py` | `SimulatedSealerBackend` and the two `ResourceHolder` docks the iSWAP drops plates onto. |
| `src/lab/viewer.py` | Starting/stopping `Viewer3D` around a run. Isolated so headless tests never touch it. |
| `src/lab/recipe.py` | `Recipe`, `Layout`, `validate_layout`. Pure data + validation, no PyLabRobot. |
| `src/lab/truth.py` | **Hidden.** Tm, heterodimer dG, efficiency sigmoid, Cq and melt peak. Imported only by `src/lab/`. |
| `src/lab/noise.py` | Volume error, read noise, tip-pickup failure, edge evaporation, plate drift. Separated from `truth.py` so the physics stays readable. |
| `src/lab/contents.py` | `WellContents` — what is *really* in a well after noise. PyLabRobot's `VolumeTracker` tracks total volume only, so composition lives here. |
| `src/lab/run.py` | `run_plate`, `read_plate`, `sequence_wells`, `declare_criteria`, `submit_answer` as Python functions over a run directory. |
| `src/lab/state.py` | The run directory: atomic JSON load/save, budget, plate records, measurements. |
| `src/lab/costs.py` | The cost and time table and the accumulator. |
| `src/lab/cli.py` | `argparse` entry points wrapping the five tools. The only thing the agent subagent calls. |
| `src/strategies/base.py` | The `Strategy` protocol and the harness that runs one strategy to completion. |
| `src/strategies/random_search.py`, `textbook.py`, `gp.py` | The three non-LLM strategies. |
| `src/scoring/score.py` | Regret and the per-strategy cost record. |
| `src/scoring/plots.py` | Comparison table and regret-vs-cost plot. |
| `src/agent/runner.py` | Dispatches the agent subagent once per round. Must not import `src/lab/truth.py`. |
| `src/agent/workspace.py` | The sealed folder each agent round runs in: the run directory, the `lab.cmd` launcher, per-version permissions, and v3's `scratch/`. |
| `agents/v0.md` … `agents/v3.md` | The four agent prompts. |
| `tests/` | One test module per source module, same stem: `tests/test_truth.py`, etc. |

---

### Task 1: Repo skeleton

**Files:**
- Create: `.gitignore`, `pyproject.toml`, `src/lab/__init__.py`, `src/strategies/__init__.py`, `src/scoring/__init__.py`, `src/agent/__init__.py`, `tests/__init__.py`
- Test: `tests/test_smoke.py`

**Interfaces:**
- Consumes: nothing.
- Produces: an importable `src` package tree and a working `pytest` invocation: `.venv\Scripts\python.exe -m pytest`.

- [x] **Step 1: `git init` and write `.gitignore`**

```bash
cd "d:/04. Hoobies & Passions/27. PCR Agent Lab"
git init
```

`.gitignore` must contain at least: `.venv/`, `__pycache__/`, `*.pyc`, `runs/`, `out/`, `.pytest_cache/`.

- [x] **Step 2: Write `pyproject.toml` with pytest config**

Only `[tool.pytest.ini_options]` is needed: `testpaths = ["tests"]`, `pythonpath = ["."]`, `addopts = "-q"`. No build backend — nothing is packaged.

- [x] **Step 3: Write the failing smoke test**

```python
# tests/test_smoke.py
def test_pylabrobot_and_primer3_import_at_expected_versions():
    import pylabrobot, primer3
    assert pylabrobot.__version__ == "1.0.0b1"
    assert primer3.__version__ == "2.4.0"

def test_primer3_calc_tm_is_real():
    import primer3
    tm = primer3.calc_tm("GTAAAACGACGGCCAGT", mv_conc=50.0, dv_conc=1.5,
                         dntp_conc=0.2, dna_conc=250.0)
    assert 57.0 < tm < 59.0
```

- [x] **Step 4: Run it**

Run: `.venv\Scripts\python.exe -m pytest tests/test_smoke.py -v`
Expected: PASS (nothing to implement; this test proves the environment, and fails loudly if the venv is wrong). If `pylabrobot.__version__` is not a string attribute, read it from `pylabrobot.__version__.__version__` — VERIFY: which of the two the installed package exposes.

- [x] **Step 5: Create the empty package `__init__.py` files and confirm `import src.lab` works**

Run: `.venv\Scripts\python.exe -c "import src.lab, src.strategies, src.scoring, src.agent; print('ok')"`
Expected: `ok`

- [x] **Step 6: Append to `docs/LOG.md`, tick this task's boxes, commit**

```bash
git add .gitignore pyproject.toml src tests docs/LOG.md docs/PLAN.md
git commit -m "repo skeleton: git, pytest config, environment smoke test"
```

---

### Task 2: The workcell

**Files:**
- Create: `src/lab/workcell.py`, `src/lab/instruments.py`, `src/lab/viewer.py`
- Test: `tests/test_workcell.py`

**Interfaces:**
- Consumes: Task 1's package tree.
- Produces:
  - `@dataclass Workcell` with fields `facility: Resource`, `star: STARDevice`, `lh: LiquidHandler`, `deck: HamiltonSTARDeck`, `plate: Plate`, `tips: TipRack`, `troughs: dict[str, Trough]`, `sealer: Sealer`, `sealer_dock: ResourceHolder`, `cycler: Thermocycler`, `home: PlateHolder`
  - `async def build_workcell() -> Workcell`
  - `async def move_plate_to(workcell: Workcell, destination: Resource) -> None`
  - `class SimulatedSealerBackend(SealerBackend)`
  - `async def start_viewer(workcell: Workcell, *, open_browser: bool = True) -> Viewer3D` and `async def stop_viewer(viewer: Viewer3D) -> None` in `src/lab/viewer.py`

**Verified facts the implementer must not re-derive.** These were checked against the installed 1.0.0b1 by running them:

```python
from pylabrobot.hamilton.star.device import STARlet, STARDevice
from pylabrobot.legacy.liquid_handling import LiquidHandler
from pylabrobot.legacy.liquid_handling.backends.chatterbox import LiquidHandlerChatterboxBackend
from pylabrobot.resources import set_volume_tracking
from pylabrobot.resources.coordinate import Coordinate
from pylabrobot.resources.resource_holder import ResourceHolder
from pylabrobot.resources.hamilton import (
    STARLetDeck, TIP_CAR_480_A00, PLT_CAR_L5AC_A00,
    Trough_CAR_4R200_A00, hamilton_1_trough_200mL_Vb,
    hamilton_96_tiprack_300uL_filter,
)
from pylabrobot.resources.biorad import biorad_96_wellplate_200uL_Vb
from pylabrobot.legacy.thermocycling import Thermocycler, ThermocyclerChatterboxBackend
from pylabrobot.legacy.sealing import Sealer
from pylabrobot.legacy.sealing.backend import SealerBackend
from pylabrobot.visualizer3D.facility import Facility
from pylabrobot.visualizer3D.server import Viewer3D
```

- **Construction order is load-bearing.** `LiquidHandler.__init__` re-parents the deck to itself; `STARDevice.__init__` re-parents it back. Build in this order and both end up correct — the deck under the STAR (so the 3D tree renders) and `lh.deck` pointing at it (so pipetting addresses it):
  ```python
  deck = STARLetDeck(name="deck")
  lh = LiquidHandler(backend=LiquidHandlerChatterboxBackend(num_channels=8), deck=deck)
  star = STARlet(simulation=True, deck=deck)   # takes the deck back; lh.deck still works
  ```
  The reverse order leaves the STAR with no deck.
- **`lh.move_plate(plate, to)` requires `to` to be inside the deck's subtree** — it raises `ValueError: Resources 'x' is not in the subtree of 'deck'`. So the sealer dock and the cycler are assigned **to the deck**, not to the facility: `deck.assign_child_resource(cycler, location=Coordinate(900, 150, 100), ignore_collision=True)`.
- `Sealer` is a `Machine` only, **not** a `ResourceHolder` — it cannot hold a plate. Pair it with a plain `ResourceHolder` dock.
- `Thermocycler(name, size_x, size_y, size_z, backend, child_location, category="thermocycler", model=None)` **is** a `ResourceHolder`, so the plate can be dropped straight onto it.
- `ThermocyclerChatterboxBackend(name="...", num_zones=8)` — the default `num_zones=1` makes `run_pcr_profile` raise `ValueError: Expected 1 lid temperatures, got 8`.
- Itemised slicing: `tips["A1:H1"]` (one string, inclusive) gives 8 spots. `tips["A1":"H1"]` gives **7** and then fails with `NoTipError: Channel 7 does not have a tip`.
- `SealerBackend` abstract methods to implement: `setup`, `stop`, `seal(temperature: int, duration: float)`, `open`, `close`, `set_temperature(temperature: float)`, `get_temperature() -> float`.
- `Viewer3D(root, host="127.0.0.1", fs_port=1338, ws_port=2122, open_browser=True, name="facility", models_root=None, allowed_hosts=())`; `await v.start()`, `await v.wait_for_browser(timeout=None)`, `await v.stop()`, `v.url`.

- [x] **Step 1: Write the failing test**

```python
# tests/test_workcell.py
import pytest
from pylabrobot.resources.plate import Plate
from src.lab.workcell import build_workcell, move_plate_to

@pytest.mark.asyncio
async def test_deck_holds_the_labware_and_the_instruments():
    wc = await build_workcell()
    names = {c.name for c in wc.deck.children}
    assert {"tip_carrier", "trough_carrier", "plate_carrier", "sealer_dock", "qpcr"} <= names
    assert isinstance(wc.plate, Plate)
    assert len(wc.plate.get_all_items()) == 96
    assert wc.deck.parent is wc.star          # not the LiquidHandler
    assert wc.lh.deck is wc.deck

@pytest.mark.asyncio
async def test_iswap_carries_the_plate_to_the_sealer_and_the_cycler_and_back():
    wc = await build_workcell()
    home = wc.plate.parent
    await move_plate_to(wc, wc.sealer_dock)
    assert wc.plate.parent is wc.sealer_dock
    await move_plate_to(wc, wc.cycler)
    assert wc.plate.parent is wc.cycler
    assert [c.name for c in wc.cycler.children] == ["pcr_plate"]
    await move_plate_to(wc, home)
    assert wc.plate.parent is home

@pytest.mark.asyncio
async def test_pipetting_lands_in_the_tracked_volume():
    wc = await build_workcell()
    wc.troughs["mastermix"].tracker.set_liquids([(None, 100_000.0)])
    await wc.lh.pick_up_tips(wc.tips["A1:H1"])
    await wc.lh.aspirate([wc.troughs["mastermix"]] * 8, vols=[20.0] * 8,
                         use_channels=list(range(8)))
    await wc.lh.dispense(wc.plate["A1:H1"], vols=[20.0] * 8)
    await wc.lh.drop_tips(wc.tips["A1:H1"])
    assert wc.plate.get_item("A1").tracker.get_used_volume() == pytest.approx(20.0)
```

`pytest-asyncio` is **not** installed. Do not install it: drive each test with `asyncio.run(...)` inside a plain sync test function and drop the `@pytest.mark.asyncio` decorators. Write a one-line `tests/conftest.py` helper `def run(coro): return asyncio.run(coro)` if that reads better.

- [x] **Step 2: Run it to verify it fails**

Run: `.venv\Scripts\python.exe -m pytest tests/test_workcell.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.lab.workcell'`

- [x] **Step 3: Implement `SimulatedSealerBackend` in `src/lab/instruments.py`**

Subclass `SealerBackend`; the seven methods record their arguments on `self.calls: list[tuple[str, dict]]` and return (`get_temperature` returns the last temperature set, default `170.0`). No printing — the run log in Task 7 is the record.

- [x] **Step 4: Implement `build_workcell()` in `src/lab/workcell.py`**

Call `set_volume_tracking(True)` first. Build in the order above. Deck layout:

| Resource | Where |
|---|---|
| `TIP_CAR_480_A00(name="tip_carrier")`, slot 0 = `hamilton_96_tiprack_300uL_filter(name="tips")` | `rails=1` |
| `Trough_CAR_4R200_A00(name="trough_carrier")`, slots 0–3 = `hamilton_1_trough_200mL_Vb` named `mastermix`, `mg`, `primers_clean`, `primers_dimer` | `rails=7` |
| `PLT_CAR_L5AC_A00(name="plate_carrier")`, slot 0 = `biorad_96_wellplate_200uL_Vb(name="pcr_plate")` | `rails=13` |
| `ResourceHolder(name="sealer_dock", size_x=150, size_y=110, size_z=180, child_location=Coordinate(11, 12, 90))` | `location=Coordinate(760, 150, 100), ignore_collision=True` |
| `Thermocycler(name="qpcr", size_x=150, size_y=120, size_z=200, backend=ThermocyclerChatterboxBackend(num_zones=8), child_location=Coordinate(10, 10, 100))` | `location=Coordinate(900, 150, 100), ignore_collision=True` |

A fifth trough (`template`) is needed by Task 6 — the 4-slot carrier is full, so either add a second `Trough_CAR_4R200_A00` at `rails=10` or use `Trough_CAR_5R60_A00`. VERIFY: that `Trough_CAR_5R60_A00` exists under `pylabrobot.resources.hamilton` and takes 5 troughs; it was seen in the source listing but not instantiated.

Wrap the STAR in a `Facility(name="facility", size_x=2600, size_y=1400, size_z=1000)` and assign the STAR at `Coordinate(0, 0, 0)`, mirroring `pylabrobot/visualizer3D/demo.py`. `await star.setup()` and `await lh.setup()` and `await cycler.setup()` and `await sealer.setup()` before returning.

- [x] **Step 5: Implement `move_plate_to(workcell, destination)`**

Two things, in this order: `await workcell.lh.move_plate(workcell.plate, destination)` for the resource bookkeeping, then animate the real gripper so the viewer shows it. The chatterbox backend only prints — it does **not** drive `star.iswap`. Animate with the demo's own calls, guarded by `if workcell.star.iswap is None: return`:

```python
iswap = workcell.star.iswap
await iswap.make_space()
await iswap.gripper_open()
await iswap.rotate_to_angles(elbow_absolute_angle="front", gripper_absolute_angle="front")
await iswap.gripper_close()
await iswap.park()
```

VERIFY: `gripper_open()` / `gripper_close()` take no arguments and are not refused from the parked pose; `demo.py` uses `gripper_move_to_jaw_position(width)` instead, with the widths from `iswap.configuration.gripper_increments_to_mm(end) for end in iswap.configuration.gripper_range_increments`. Use whichever does not raise `ValueError`.

- [x] **Step 6: Implement `src/lab/viewer.py`**

`start_viewer` builds `Viewer3D(workcell.facility, name="PCR Agent Lab", open_browser=open_browser)`, awaits `start()`, and if `open_browser` awaits `wait_for_browser(timeout=60)`. `stop_viewer` awaits `stop()`. No test — it binds ports.

- [x] **Step 7: Run the tests to verify they pass**

Run: `.venv\Scripts\python.exe -m pytest tests/test_workcell.py -v`
Expected: 3 passed

- [ ] **Step 8: See it in 3D once, by hand**

Run: `.venv\Scripts\python.exe -m src.lab.workcell` with an `if __name__ == "__main__":` block that builds the workcell, starts the viewer, moves the plate home → sealer → cycler → home with 3 s pauses, and leaves the viewer up. Confirm in the browser that the plate visibly relocates. Record what you saw in `docs/LOG.md`.

- [x] **Step 9: Append to `docs/LOG.md`, tick boxes, commit**

```bash
git add src/lab tests/test_workcell.py docs/LOG.md docs/PLAN.md
git commit -m "workcell: STARlet deck, labware, docked sealer and cycler, iSWAP plate move"
```

---

### Task 3: `truth.py` — the hidden physics

> Superseded by `docs/plans/03-truth-model.md` and `docs/specs/03-truth-model.md` (2026-12-19).
> Done and merged into `main`; the code there is the authority. Three differences from the text
> below, which is kept for history only: primer sequences live in `src/lab/primers.py`, not
> `truth.py`; `WellTruth.dimer_fraction` is called `dimer_share`; and `true_optimum` returns an
> `Optimum` over **three** knobs (annealing temp, Mg, primer amount), not a 2-tuple. Later tasks
> should read the three-knob answer from the code, not from this task's text. `WellContents` is
> exactly as described, so Task 4 can be written against it as it stands.

**Files:**
- Create: `src/lab/contents.py`, `src/lab/truth.py`
- Test: `tests/test_truth.py`, `tests/test_agent_isolation.py`

**Interfaces:**
- Consumes: nothing from earlier tasks (pure functions over `WellContents`).
- Produces:
  - `@dataclass(frozen=True) PrimerPair: name: str, forward: str, reverse: str`
  - `CLEAN_PAIR: PrimerPair`, `DIMER_PAIR: PrimerPair`, `PRIMER_PAIRS: dict[str, PrimerPair]`
  - `TEMPLATE_NAME: str = "pUC19"`
  - `@dataclass(frozen=True) WellContents: annealing_temp_c: float, mg_mM: float, primer_pair: str, primer_nM: float, template_copies: float, cycles: int` (in `src/lab/contents.py`)
  - `def primer_tm(pair: PrimerPair, mg_mM: float, primer_nM: float) -> float` — the **limiting** primer, i.e. `min(TmF, TmR)`
  - `def heterodimer_dg(pair: PrimerPair, mg_mM: float, primer_nM: float) -> float` — cal/mol, negative
  - `def efficiency(contents: WellContents) -> float` — in `[0, 1]`
  - `def dimer_fraction(contents: WellContents) -> float` — in `[0, 1]`
  - `@dataclass(frozen=True) WellTruth: cq: float, melt: str, efficiency: float, dimer_fraction: float` where `melt` is one of `"clean"`, `"dimer"`, `"mixed"`, `"none"`
  - `def well_truth(contents: WellContents) -> WellTruth`
  - `def true_optimum(pair_name: str) -> tuple[float, float]` — the `(annealing_temp_c, mg_mM)` that minimises Cq subject to `melt == "clean"`, found by a grid search over the valid ranges and cached

**The sequences, and their real numbers.** Computed in this venv with `mv_conc=50.0, dntp_conc=0.2, dna_conc=250.0`:

Template: **pUC19**, the ordinary 2686 bp cloning plasmid.

*Clean pair* — the M13 universal primers, which really do flank pUC19's multiple cloning site:

```
forward  5'-GTAAAACGACGGCCAGT-3'     (17 nt)   Tm 57.92 °C
reverse  5'-CAGGAAACAGCTATGAC-3'     (17 nt)   Tm 52.30 °C   <- limiting
heterodimer dG -2698.0 cal/mol, dimer Tm -35.66 °C  -> no dimer at any usable Ta
```

*Dimer-prone pair* — the same priming sites with a GC-rich 3′ extension that is the reverse complement of the other primer's extension, so the two primers pair over their last 8 bases:

```
forward  5'-GTAAAACGACGGCCAGTGGCGCCTC-3'   (25 nt)   Tm 72.70 °C
reverse  5'-CAGGAAACAGCTATGACGAGGCGCC-3'   (25 nt)   Tm 70.25 °C   <- limiting
heterodimer dG -10507.1 cal/mol, dimer Tm 38.24 °C  -> severe by any primer-design rule
```

Limiting Tm against Mg²⁺ at 250 nM primer, which is where the temperature × magnesium interaction comes from:

| Mg²⁺ (mM) | 0.5 | 1.0 | 1.5 | 2.0 | 3.0 | 4.0 |
|---|---|---|---|---|---|---|
| clean | 50.02 | 51.48 | 52.30 | 52.89 | 53.72 | 54.32 |
| dimer-prone | 67.80 | 69.37 | 70.25 | 70.87 | 71.77 | 72.41 |

Tm also rises with primer concentration (clean pair at 1.5 mM Mg: 50.82 °C at 100 nM, 52.30 at 250 nM, 53.43 at 500 nM), so passing `dna_conc=primer_nM` makes the agent's primer-concentration knob do real work.

**The four hand-tuned constants** live together at the top of `truth.py` as module-level floats with a comment each, and nothing else in the file is tunable:

```python
TA_OFFSET_C = 4.0      # the (Ta - Tm) at which efficiency is half-maximal
TA_WIDTH_C = 2.5       # how sharply efficiency falls as Ta rises past that
MG_OPTIMUM_MM = 1.75   # polymerase activity peak; NEB guidance is 1.5-2.0 mM
MG_WIDTH_MM = 1.1      # how forgiving the magnesium term is
```

Efficiency is the product of two factors and nothing else:
`efficiency = sigmoid(-(Ta - Tm + TA_OFFSET_C) / TA_WIDTH_C) * exp(-((mg - MG_OPTIMUM_MM) / MG_WIDTH_MM) ** 2)`
so it falls off above `Tm - TA_OFFSET_C` and peaks at `MG_OPTIMUM_MM`. Calibration target from `DECISIONS.md`: the optimum must land at 1.5–2.0 mM Mg²⁺ and a few degrees below the limiting Tm. Adjust only these four constants to hit it.

Dimer formation is the competing reaction, driven by how stable the primer-primer duplex is at the annealing temperature:
`dimer_fraction = sigmoid((dimer_tm - annealing_temp_c) / TA_WIDTH_C) * clamp(-dg / 12000.0, 0, 1)`
where `dimer_tm = primer3.calc_heterodimer(...).tm`. For the clean pair (`dimer_tm = -35.7`) this is ~0 everywhere; for the dimer-prone pair it rises sharply as Ta drops — the specificity cliff, emerging from the sequences rather than placed by hand.

Cq from efficiency, template copies and cycles, as a real qPCR instrument computes it:
`cq = log(THRESHOLD_COPIES / effective_copies) / log(1 + efficiency)`, capped at `cycles` and reported as `cycles` ("undetermined") when the product never crosses. `effective_copies = template_copies + DIMER_SEED_COPIES * dimer_fraction` — the dimer term is why a no-template control lights up.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_truth.py
import pytest
from src.lab.contents import WellContents
from src.lab.truth import (CLEAN_PAIR, DIMER_PAIR, primer_tm, heterodimer_dg,
                           well_truth, true_optimum)

def test_limiting_tm_matches_primer3_for_the_clean_pair():
    assert primer_tm(CLEAN_PAIR, mg_mM=1.5, primer_nM=250.0) == pytest.approx(52.30, abs=0.05)

def test_limiting_tm_matches_primer3_for_the_dimer_pair():
    assert primer_tm(DIMER_PAIR, mg_mM=1.5, primer_nM=250.0) == pytest.approx(70.25, abs=0.05)

def test_magnesium_raises_tm():
    low = primer_tm(CLEAN_PAIR, mg_mM=0.5, primer_nM=250.0)
    high = primer_tm(CLEAN_PAIR, mg_mM=4.0, primer_nM=250.0)
    assert high - low == pytest.approx(4.30, abs=0.1)

def test_heterodimer_energies_separate_the_two_pairs():
    assert heterodimer_dg(CLEAN_PAIR, 1.5, 250.0) == pytest.approx(-2698.0, abs=5.0)
    assert heterodimer_dg(DIMER_PAIR, 1.5, 250.0) == pytest.approx(-10507.1, abs=5.0)

def test_optimum_lands_where_the_literature_says():
    ta, mg = true_optimum("clean")
    assert 1.5 <= mg <= 2.0
    tm = primer_tm(CLEAN_PAIR, mg_mM=mg, primer_nM=250.0)
    assert 1.0 <= tm - ta <= 8.0

def test_specificity_cliff_exists_for_the_dimer_pair_only():
    def at(pair, ta):
        return well_truth(WellContents(annealing_temp_c=ta, mg_mM=1.75,
                                       primer_pair=pair, primer_nM=250.0,
                                       template_copies=1000.0, cycles=40))
    assert at("dimer", 50.0).melt in {"dimer", "mixed"}
    assert at("dimer", 66.0).melt == "clean"
    assert at("clean", 50.0).melt == "clean"

def test_no_template_control_lights_up_only_for_the_dimer_pair():
    def ntc(pair, ta):
        return well_truth(WellContents(annealing_temp_c=ta, mg_mM=1.75,
                                       primer_pair=pair, primer_nM=250.0,
                                       template_copies=0.0, cycles=40))
    assert ntc("dimer", 50.0).cq < 35.0
    assert ntc("clean", 50.0).cq == 40.0        # undetermined, reported as `cycles`
    assert ntc("clean", 50.0).melt == "none"

def test_well_truth_is_a_pure_function():
    c = WellContents(55.0, 1.75, "clean", 250.0, 1000.0, 40)
    assert well_truth(c) == well_truth(c)
```

```python
# tests/test_agent_isolation.py
import ast, pathlib

def test_no_module_under_src_agent_imports_the_truth():
    root = pathlib.Path(__file__).resolve().parents[1] / "src" / "agent"
    offenders = []
    for path in root.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            for name in names:
                if "truth" in name:
                    offenders.append(f"{path}: {name}")
    assert offenders == [], offenders
```

This test must also catch a dynamic import, so add a second assertion in the same module: the concatenated source of `src/agent/**/*.py` contains neither `"truth"` as an `importlib` argument nor the substring `lab.truth`.

- [ ] **Step 2: Run them to verify they fail**

Run: `.venv\Scripts\python.exe -m pytest tests/test_truth.py tests/test_agent_isolation.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.lab.truth'`

- [ ] **Step 3: Implement `WellContents` in `src/lab/contents.py`**

A frozen dataclass with the six fields above plus `def row(self) -> str` is not needed here — rows belong to the layout, not to one well's contents.

- [ ] **Step 4: Implement `src/lab/truth.py`**

Write the file header as a warning in plain words: this module is the hidden ground truth; nothing under `src/agent/` may import it; `tests/test_agent_isolation.py` enforces that. Memoise `primer_tm` and `heterodimer_dg` with `functools.lru_cache` keyed on the rounded arguments — `true_optimum`'s grid search calls them thousands of times.

- [ ] **Step 5: Calibrate the four constants**

Run `true_optimum("clean")` and `true_optimum("dimer")` and adjust `TA_OFFSET_C`, `TA_WIDTH_C`, `MG_OPTIMUM_MM`, `MG_WIDTH_MM` until `test_optimum_lands_where_the_literature_says` passes for both pairs. Record the final four values and both optima in `docs/LOG.md`.

- [ ] **Step 6: Run the tests to verify they pass**

Run: `.venv\Scripts\python.exe -m pytest tests/test_truth.py tests/test_agent_isolation.py -v`
Expected: 9 passed

- [ ] **Step 7: Append to `docs/LOG.md`, tick boxes, commit**

```bash
git add src/lab/truth.py src/lab/contents.py tests/test_truth.py tests/test_agent_isolation.py docs/LOG.md docs/PLAN.md
git commit -m "truth: nearest-neighbour Tm, heterodimer dimers, calibrated efficiency surface"
```

---

### Task 4: Noise and faults

**Files:**
- Create: `src/lab/noise.py`
- Test: `tests/test_noise.py`

**Interfaces:**
- Consumes: `WellContents` from `src/lab/contents.py`, `WellTruth` from `src/lab/truth.py`.
- Produces:
  - `@dataclass(frozen=True) NoiseModel` with the constants below and `@classmethod def default(cls) -> "NoiseModel"`
  - `@dataclass(frozen=True) Fault: well: str | None, kind: str, detail: str` — `kind` is `"tip_pickup_failed"`
  - `def perturb_contents(intended: dict[str, WellContents], rng: Generator, model: NoiseModel, plate_index: int) -> tuple[dict[str, WellContents], list[Fault]]`
  - `def perturb_reading(truth: WellTruth, rng: Generator, model: NoiseModel) -> tuple[float, str]` → the reported `(cq, melt)`

**Which faults are reported and which are silent** — this is the measurement, per `OVERVIEW.md`:

| Effect | Magnitude | Surfaces where |
|---|---|---|
| Per-dispense volume error | lognormal, 3 % CV on every dispensed component | nowhere — silent |
| Read noise on Cq | normal, σ = 0.15 cycles | nowhere — silent |
| Failed tip pickup | 1 well in 200; that well gets no reagent at all | **in the run log, as a `Fault`** |
| Edge-well evaporation | rows A/H and columns 1/12 lose 8 % of volume, concentrating Mg²⁺ and primer by the same factor | nowhere — silent |
| Plate-to-plate drift | each plate gets one offset drawn once, normal σ = 0.4 °C, added to every annealing temperature | nowhere — silent |

Volume error perturbs the *concentrations* in `WellContents`, not a volume field: a 3 % under-dispense of the Mg stock means `mg_mM * 0.97`. A failed tip pickup yields `template_copies=0.0` and `primer_nM=0.0` for that well.

- [x] **Step 1: Write the failing test**

```python
# tests/test_noise.py
import numpy as np, pytest
from src.lab.contents import WellContents
from src.lab.noise import NoiseModel, perturb_contents, perturb_reading
from src.lab.truth import well_truth

def layout96(**kw):
    base = dict(annealing_temp_c=55.0, mg_mM=2.0, primer_pair="bla-1673",
                primer_nM=250.0, template_copies=1000.0, cycles=40)
    base.update(kw)
    return {f"{r}{c}": WellContents(**base) for r in "ABCDEFGH" for c in range(1, 13)}

def test_same_seed_gives_identical_perturbation():
    m = NoiseModel.default()
    a, fa = perturb_contents(layout96(), np.random.default_rng(7), m, 0)
    b, fb = perturb_contents(layout96(), np.random.default_rng(7), m, 0)
    assert a == b and fa == fb

def test_different_seeds_differ():
    m = NoiseModel.default()
    a, _ = perturb_contents(layout96(), np.random.default_rng(1), m, 0)
    b, _ = perturb_contents(layout96(), np.random.default_rng(2), m, 0)
    assert a != b

def test_edge_wells_are_concentrated_and_centre_wells_are_not():
    m = NoiseModel.default()
    got, _ = perturb_contents(layout96(), np.random.default_rng(3), m, 0)
    assert got["A1"].mg_mM > 2.0 * 1.05
    assert got["D6"].mg_mM == pytest.approx(2.0, rel=0.10)

def test_plate_drift_shifts_every_annealing_temperature_by_one_offset():
    m = NoiseModel.default()
    got, _ = perturb_contents(layout96(), np.random.default_rng(4), m, plate_index=2)
    offsets = {round(w.annealing_temp_c - 55.0, 9) for w in got.values()}
    assert len(offsets) == 1 and 0.0 not in offsets

def test_failed_tip_pickup_is_reported_and_empties_its_well():
    m = NoiseModel.default()
    # 1-in-200 over 96 wells: sweep seeds until one fires, then assert on it
    for seed in range(200):
        got, faults = perturb_contents(layout96(), np.random.default_rng(seed), m, 0)
        if faults:
            f = faults[0]
            assert f.kind == "tip_pickup_failed"
            assert got[f.well].template_copies == 0.0
            assert got[f.well].primer_nM == 0.0
            return
    pytest.fail("no tip pickup failure in 200 seeds; the rate is wrong")

def test_read_noise_moves_cq_but_not_far():
    m = NoiseModel.default()
    truth = well_truth(WellContents(55.0, 1.75, "bla-1673", 250.0, 1000.0, 40))
    cq, melt = perturb_reading(truth, np.random.default_rng(5), m)
    assert cq != truth.cq and abs(cq - truth.cq) < 1.0
    assert melt == truth.melt
```

- [x] **Step 2: Run it to verify it fails**

Run: `.venv\Scripts\python.exe -m pytest tests/test_noise.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.lab.noise'`

- [x] **Step 3: Implement `src/lab/noise.py`**

Draw in a fixed order — plate drift, then per-well volume error, then evaporation, then tip faults — so the stream is reproducible. Iterate wells in sorted order (`A1, A2, ... H12`), never over a dict's insertion order.

- [x] **Step 4: Run the tests to verify they pass**

Run: `.venv\Scripts\python.exe -m pytest tests/test_noise.py -v`
Expected: 6 passed

- [x] **Step 5: Append to `docs/LOG.md`, tick boxes, commit**

```bash
git add src/lab/noise.py tests/test_noise.py docs/LOG.md docs/PLAN.md
git commit -m "noise: dispense error, read noise, tip faults, edge evaporation, plate drift"
```

---

### Task 5: The recipe and the layout validator

**Files:**
- Create: `src/lab/recipe.py`
- Test: `tests/test_recipe.py`

**Interfaces:**
- Consumes: `PRIMER_PAIRS` keys from the public `src/lab/primers.py`, as `PRIMER_PAIR_NAMES = tuple(PRIMER_PAIRS)` (`("bla-1673", "bla-1778")`) — never from `truth.py`, because `src/agent/` eventually imports this module and must not reach it. The names are neutral on purpose: `"clean"`/`"dimer"` would tell the agent which pair is the bad one.
- Produces:
  - `@dataclass(frozen=True) Recipe: annealing_temp_c: float, mg_mM: float, primer_pair: str, primer_nM: float, template_copies: float, cycles: int`, plus `from_dict`/`to_dict`
  - `@dataclass(frozen=True) Layout: wells: dict[str, Recipe]`, plus `from_dict`/`to_dict`
  - `class LayoutError(ValueError)`
  - `def validate_layout(layout: Layout) -> None` — raises `LayoutError` whose message names the offending well or row and says what is wrong
  - Range constants: `TA_RANGE = (48.0, 72.0)`, `TA_SPAN_MAX = 24.0`, `MG_RANGE = (0.5, 6.0)`, `PRIMER_RANGE_NM = (50.0, 1000.0)`, `TEMPLATE_RANGE = (0.0, 1e6)`, `CYCLES_RANGE = (20, 45)`, `ROWS = "ABCDEFGH"`, `COLUMNS = tuple(range(1, 13))`

Every rejection the validator must make, each with its own message:

| Condition | Message names |
|---|---|
| A well id outside `A1`–`H12` | the bad id |
| Two wells in the same row with different `annealing_temp_c` | the row and both temperatures |
| Any field outside its range | the well, the field, the value, the range |
| `cycles` differing between wells | that one plate is one run |
| `primer_pair` not in `("bla-1673", "bla-1778")` | the bad name and the valid ones |
| Fewer than 1 or more than 96 wells | the count |
| Row temperatures spanning more than `TA_SPAN_MAX` | the span and the limit |

- [x] **Step 1: Write the failing test**

```python
# tests/test_recipe.py
import pytest
from src.lab.recipe import Recipe, Layout, LayoutError, validate_layout

def r(**kw):
    base = dict(annealing_temp_c=55.0, mg_mM=2.0, primer_pair="bla-1673",
                primer_nM=250.0, template_copies=1000.0, cycles=40)
    base.update(kw); return Recipe(**base)

def full(**kw):
    return Layout({f"{row}{c}": r(**kw) for row in "ABCDEFGH" for c in range(1, 13)})

def test_a_full_uniform_plate_is_valid():
    validate_layout(full())

def test_a_single_well_plate_is_valid():
    validate_layout(Layout({"A1": r()}))

def test_all_no_template_is_valid():
    validate_layout(full(template_copies=0.0))

def test_two_temperatures_in_one_row_is_rejected_naming_the_row():
    wells = dict(full().wells); wells["A2"] = r(annealing_temp_c=58.0)
    with pytest.raises(LayoutError, match=r"row A.*55\.0.*58\.0"):
        validate_layout(Layout(wells))

def test_out_of_range_magnesium_is_rejected_naming_the_well_and_the_range():
    wells = dict(full().wells); wells["C7"] = r(mg_mM=12.0)
    with pytest.raises(LayoutError, match=r"C7.*mg_mM.*12\.0.*0\.5.*6\.0"):
        validate_layout(Layout(wells))

def test_unknown_primer_pair_is_rejected():
    with pytest.raises(LayoutError, match=r"nonsense.*bla-1673.*bla-1778"):
        validate_layout(Layout({"A1": r(primer_pair="nonsense")}))

def test_mixed_cycle_counts_are_rejected():
    wells = dict(full().wells); wells["H12"] = r(cycles=30)
    with pytest.raises(LayoutError, match="cycles"):
        validate_layout(Layout(wells))

def test_a_bad_well_id_is_rejected():
    with pytest.raises(LayoutError, match="I13"):
        validate_layout(Layout({"I13": r()}))

def test_an_empty_layout_is_rejected():
    with pytest.raises(LayoutError, match="0"):
        validate_layout(Layout({}))

def test_a_gradient_wider_than_the_block_is_rejected():
    wells = {f"{row}{c}": r(annealing_temp_c=48.0 + 24.0 * i / 7 + (0.5 if i == 7 else 0))
             for i, row in enumerate("ABCDEFGH") for c in range(1, 13)}
    with pytest.raises(LayoutError, match=r"span"):
        validate_layout(Layout(wells))

def test_round_trip_through_dict():
    layout = full()
    assert Layout.from_dict(layout.to_dict()) == layout

@pytest.mark.parametrize("name", ["clean", "dimer"])
def test_descriptive_pair_names_are_not_valid(name):
    # The names are neutral on purpose: "clean"/"dimer" would tell the agent the answer.
    with pytest.raises(LayoutError, match=name):
        validate_layout(Layout({"A1": r(primer_pair=name)}))

def test_importing_the_recipe_never_loads_the_hidden_model():
    # src/agent/ imports this module, so nothing it pulls in may load src.lab.truth*.
    import subprocess, sys
    code = ("import sys; import src.lab.recipe; "
            "print([m for m in sys.modules if m.startswith('src.lab.truth')])")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"
```

- [x] **Step 2: Run it to verify it fails**

Run: `.venv\Scripts\python.exe -m pytest tests/test_recipe.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.lab.recipe'`

- [x] **Step 3: Implement `src/lab/recipe.py`**

Check in the order the table lists, and raise on the first failure — a validator that reports one clear reason is more useful to an agent than one that reports seven. One exception: check the span right after the one-temperature-per-row rule, before the field ranges. `TA_RANGE` is exactly `TA_SPAN_MAX` wide, so any span over the limit also puts a well out of range, and checked later the span message could never be reached.

- [x] **Step 4: Run the tests to verify they pass**

Run: `.venv\Scripts\python.exe -m pytest tests/test_recipe.py -v`
Expected: 14 passed

- [x] **Step 5: Append to `docs/LOG.md`, tick boxes, commit**

```bash
git add src/lab/recipe.py tests/test_recipe.py docs/LOG.md docs/PLAN.md
git commit -m "recipe: six-field well recipe and the layout validator"
```

---

### Task 6: Wiring — layout → robot → truth → measurement

> **Read first — what Task 4 left for this task (2026-12-19, from Task 4's final review):**
> 1. **Draw every reading inside `run_plate`, once, in plate order, and store it.** `read_plate`
>    only returns what was stored. Drawing in `read_plate` would give fresh numbers on a second
>    read (a free repeat measurement for the agent) and make results depend on call order.
> 2. `perturb_reading` takes `cycles=` (keyword): `perturb_reading(truth, rng, model,
>    cycles=contents.cycles)`. A jittered Cq past the last cycle reads `(cycles, "none")`, so
>    the gradient test's `20 <= cq <= 40` holds; a `"none"` well reads exactly `cycles`.
> 3. **Primer pair names.** The tests below say `"clean"` / `"dimer"`; the real pairs are
>    `bla-1673` (well-behaved) and `bla-1778` (dimer-prone), see `src/lab/primers.py`. Branch
>    `05-recipe` hard-codes `("clean", "dimer")` in `src/lab/recipe.py`: reconcile it with the
>    real names before wiring, or every layout is rejected by one side or the other.
> 4. A failed tip leaves Mg in the well's contents but the robot dispenses nothing there, so
>    the volume tracker shows 0 µL. Harmless to the result (no primer → melt "none"); don't
>    compare the two.

**Files:**
- Create: `src/lab/run.py`
- Test: `tests/test_run.py`

**Interfaces:**
- Consumes: `build_workcell`, `move_plate_to` (Task 2); `WellContents` (Task 3); `well_truth`, `true_optimum` (Task 3); `perturb_contents`, `perturb_reading`, `Fault` (Task 4); `Layout`, `validate_layout` (Task 5); `RunState` (Task 7 — written after, so Task 6 takes the state object as a parameter and does not import Task 7).
- Produces:
  - `@dataclass Lab` holding `workcell`, `rng`, `noise_model`, and the private dict `_truth_by_run: dict[str, dict[str, WellTruth]]`
  - `async def open_lab(seed: int) -> Lab`
  - `async def run_plate(lab: Lab, layout: Layout) -> RunResult` where `@dataclass(frozen=True) RunResult: run_id: str, wells_used: int, faults: list[Fault], log: list[str]` — **no measurements**
  - `def read_plate(lab: Lab, run_id: str) -> dict[str, Measurement]` where `@dataclass(frozen=True) Measurement: cq: float, melt: str`
  - `def sequence_wells(lab: Lab, run_id: str, wells: list[str]) -> dict[str, str]` — returns the true `melt` category per well, unperturbed; this is the definitive check
  - `def declare_criteria(lab: Lab, text: str) -> None`
  - `def submit_answer(lab: Lab, annealing_temp_c: float, mg_mM: float, rationale: str) -> Answer`
  - `class UnknownRunError(KeyError)`

`run_plate` does, in order: `validate_layout`; convert each `Recipe` to intended `WellContents`; `perturb_contents` → real contents + faults; actually pipette on the STAR (master mix, Mg, primers, template per well, skipping faulted wells); `move_plate_to(sealer_dock)` and `await sealer.seal(temperature=170, duration=2.0)`; `move_plate_to(cycler)` and `await cycler.run_pcr_profile(...)` with `annealing_temp=[row A … row H]` (eight floats, one per row — this is exactly what the chatterbox backend's `num_zones=8` expects); `move_plate_to(home)`; compute `well_truth` per well from the **real** contents and stash it under the new `run_id`; return only the id, the well count, the faults and the log lines. It must not return or log anything derived from `well_truth`.

Pipetting detail: 8 channels, column by column, one tip pickup per column. Volumes per 25 µL reaction: 12.5 µL master mix, a Mg top-up computed from `mg_mM` against a 25 mM stock, primers from `primer_nM` against a 10 µM stock, template from `template_copies` against a 10⁵ copies/µL stock, water to 25 µL. Water is the fifth trough.

- [x] **Step 1: Write the failing test**

```python
# tests/test_run.py
import asyncio, pytest
from src.lab.recipe import Recipe, Layout
from src.lab.run import open_lab, run_plate, read_plate, sequence_wells, UnknownRunError

def run(coro): return asyncio.run(coro)

def gradient_plate(pair="bla-1673", mg=1.75, template=1000.0):
    temps = [48.0, 51.0, 54.0, 57.0, 60.0, 63.0, 66.0, 69.0]
    return Layout({f"{row}{c}": Recipe(temps[i], mg, pair, 250.0, template, 40)
                   for i, row in enumerate("ABCDEFGH") for c in range(1, 13)})

def test_run_plate_returns_only_an_id_and_the_log():
    async def go():
        lab = await open_lab(seed=11)
        result = await run_plate(lab, gradient_plate())
        assert result.run_id and result.wells_used == 96
        assert not hasattr(result, "cq") and not hasattr(result, "measurements")
        measured = read_plate(lab, result.run_id)
        assert set(measured) == set(gradient_plate().wells)
        return measured
    measured = run(go())
    assert all(20.0 <= m.cq <= 40.0 for m in measured.values())

def test_the_plate_really_was_pipetted():
    async def go():
        lab = await open_lab(seed=11)
        await run_plate(lab, gradient_plate())
        return lab.workcell.plate.get_item("A1").tracker.get_used_volume()
    assert run(go()) == pytest.approx(25.0, rel=0.1)

def test_dimer_pair_looks_good_on_cq_and_bad_on_melt_at_low_temperature():
    async def go():
        lab = await open_lab(seed=12)
        result = await run_plate(lab, gradient_plate(pair="bla-1778"))
        return read_plate(lab, result.run_id)
    m = run(go())
    assert m["A1"].cq < m["H1"].cq          # row A is 48 C: more product
    assert m["A1"].melt in {"dimer", "mixed"}   # ...of the wrong thing

def test_the_same_seed_reproduces_the_plate():
    async def go(seed):
        lab = await open_lab(seed=seed)
        result = await run_plate(lab, gradient_plate())
        return read_plate(lab, result.run_id)
    assert run(go(21)) == run(go(21))
    assert run(go(21)) != run(go(22))

def test_read_plate_on_an_unknown_run_id_names_it():
    async def go():
        lab = await open_lab(seed=11)
        with pytest.raises(UnknownRunError, match="plate-does-not-exist"):
            read_plate(lab, "plate-does-not-exist")
    run(go())

def test_sequencing_is_definitive():
    async def go():
        lab = await open_lab(seed=13)
        result = await run_plate(lab, gradient_plate(pair="bla-1778"))
        return sequence_wells(lab, result.run_id, ["A1", "H1"])
    truth = run(go())
    assert truth["A1"] in {"dimer", "mixed"} and truth["H1"] == "clean"

def test_a_faulted_well_is_in_the_log_and_nowhere_else():
    async def go():
        for seed in range(60):
            lab = await open_lab(seed=seed)
            result = await run_plate(lab, gradient_plate())
            if result.faults:
                well = result.faults[0].well
                assert any(well in line for line in result.log)
                return read_plate(lab, result.run_id)[well]
        pytest.skip("no fault in 60 seeds")
    m = run(go())
    assert m.melt == "none"
```

- [x] **Step 2: Run it to verify it fails**

Run: `.venv\Scripts\python.exe -m pytest tests/test_run.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.lab.run'`

- [x] **Step 3: Implement `src/lab/run.py`**

`run_id` is `f"plate-{len(lab._truth_by_run) + 1:02d}"` — short enough for an agent to type. Reset the plate's well volumes to zero at the start of each `run_plate` (`well.tracker.set_volume(0.0)`), since the simulated plate is reused.

- [x] **Step 4: Run the tests to verify they pass**

Run: `.venv\Scripts\python.exe -m pytest tests/test_run.py -v`
Expected: 7 passed

- [x] **Step 5: Append to `docs/LOG.md`, tick boxes, commit**

```bash
git add src/lab/run.py tests/test_run.py docs/LOG.md docs/PLAN.md
git commit -m "wiring: run_plate pipettes, seals, cycles; read_plate returns noisy measurements"
```

---

### Task 7: Run state on disk, costs, and the CLI

> **Read first — what Task 6 left for this task (2026-12-19, `src/lab/run.py`):**
> 1. **The answer has four parts**: `submit_answer(lab, primer_pair, annealing_temp_c, mg_mM,
>    primer_nM, rationale) -> Answer` (spec 03 §10, D11). The CLI needs `--pair` as well as
>    `--primer-nm`; `state.json`'s `answer` stores all four.
> 2. **A `Lab` lives in memory only.** Each CLI command is a new process, so `read-plate` after
>    `run-plate` must rebuild the plate: `plate_outcome(layout, seed, plate_index)` gives its
>    readings and truth from the seed and the plate's number alone (each plate has its own
>    generator, `default_rng([seed, plate_index])`). Store the seed and the layouts in the run
>    directory, never the truth or the measurements' source. `run_plate` no longer takes the state
>    object the plan mentions: the CLI does the bookkeeping around it.
> 3. Undetermined wells read `cq == cycles` with melt `"none"`; show them as undetermined.
> 4. `run_plate` swallows PyLabRobot's printing; keep stdout for the JSON only.

**Files:**
- Create: `src/lab/state.py`, `src/lab/costs.py`, `src/lab/cli.py`
- Test: `tests/test_state.py`, `tests/test_costs.py`, `tests/test_cli.py`

**Interfaces:**
- Consumes: everything from Task 6.
- Produces:
  - `@dataclass CostTable` with `PIPETTE_FULL_PLATE_MIN = 15.0`, `SEAL_MIN = 2.0`, `QPCR_MIN = 90.0`, `SEQUENCING_BATCH_MIN = 240.0`, `EUR_PER_WELL = 0.40`, `EUR_PER_WELL_SEQUENCED = 15.00`, `PLATES_PER_STRATEGY = 3`
  - `@dataclass Spend: plates: int, wells: int, wells_sequenced: int, eur: float, minutes: float, tool_calls: int` with `def __add__`
  - `def plate_spend(wells_used: int) -> Spend` and `def sequencing_spend(n_wells: int) -> Spend`
  - `class RunState` with `open(path, *, seed, strategy) -> RunState`, `load(path) -> RunState`, `save() -> None` (atomic), and attributes `seed`, `strategy`, `spend: Spend`, `plates: list[dict]`, `measurements: dict[str, dict]`, `criteria: str | None`, `answer: dict | None`
  - `class BudgetExhausted(RuntimeError)`
  - `src/lab/cli.py` with five subcommands: `run-plate --run-dir DIR --layout FILE.json`, `read-plate --run-dir DIR --run-id ID`, `sequence-wells --run-dir DIR --run-id ID --wells A1,H1`, `declare-criteria --run-dir DIR --text TEXT`, `submit-answer --run-dir DIR --annealing-temp T --mg MG --primer-nm NM --rationale TEXT`; plus `status --run-dir DIR`. Every subcommand prints JSON to stdout and exits 0, or prints `{"error": "..."}` and exits 1.

The run directory layout, which is the whole interface the LLM agent sees:

```
runs/<strategy>-seed<N>/
  state.json        seed, strategy, budget left, spend so far, criteria, answer
  layouts/plate-01.json
  logs/plate-01.txt     the run log, including reported faults
  reads/plate-01.json   measurements, written when read-plate is called
```

`state.json` must be written atomically: serialise to `state.json.tmp` in the same directory, then `os.replace`. A reader must never see a partial file.

- [x] **Step 1: Write the failing tests**

```python
# tests/test_costs.py
from src.lab.costs import plate_spend, sequencing_spend, Spend

def test_a_full_plate_costs_a_full_plate():
    s = plate_spend(96)
    assert s.plates == 1 and s.wells == 96
    assert s.eur == 96 * 0.40
    assert s.minutes == 15.0 + 2.0 + 90.0

def test_pipetting_time_is_pro_rata_but_sealing_and_cycling_are_not():
    s = plate_spend(24)
    assert s.minutes == 15.0 * 24 / 96 + 2.0 + 90.0

def test_sequencing_is_per_batch_in_time_and_per_well_in_money():
    s = sequencing_spend(4)
    assert s.minutes == 240.0 and s.eur == 60.0 and s.wells_sequenced == 4

def test_spend_adds():
    assert (plate_spend(96) + sequencing_spend(2)).plates == 1
```

```python
# tests/test_state.py
import json, pytest
from src.lab.state import RunState, BudgetExhausted
from src.lab.costs import plate_spend

def test_state_round_trips_through_disk(tmp_path):
    s = RunState.open(tmp_path / "r", seed=5, strategy="v0")
    s.record_plate("plate-01", {"A1": {}}, ["log line"], plate_spend(96)); s.save()
    again = RunState.load(tmp_path / "r")
    assert again.seed == 5 and again.spend.plates == 1

def test_budget_refuses_the_fourth_plate_and_changes_nothing(tmp_path):
    s = RunState.open(tmp_path / "r", seed=5, strategy="v0")
    for i in range(3):
        s.charge(plate_spend(96)); s.save()
    before = (tmp_path / "r" / "state.json").read_bytes()
    with pytest.raises(BudgetExhausted, match="3"):
        s.charge(plate_spend(96))
    assert (tmp_path / "r" / "state.json").read_bytes() == before

def test_no_tmp_file_is_left_behind(tmp_path):
    s = RunState.open(tmp_path / "r", seed=5, strategy="v0"); s.save()
    assert list((tmp_path / "r").glob("*.tmp")) == []

def test_saving_twice_leaves_valid_json(tmp_path):
    s = RunState.open(tmp_path / "r", seed=5, strategy="v0")
    s.save(); s.save()
    json.loads((tmp_path / "r" / "state.json").read_text(encoding="utf-8"))
```

```python
# tests/test_cli.py
import json, subprocess, sys, pathlib

PY = r".venv\Scripts\python.exe"

def cli(*args):
    return subprocess.run([PY, "-m", "src.lab.cli", *args],
                          capture_output=True, text=True, cwd=pathlib.Path.cwd())

def test_run_plate_then_read_plate_through_the_cli(tmp_path):
    layout = tmp_path / "layout.json"
    layout.write_text(json.dumps({"wells": {f"{r}{c}": dict(
        annealing_temp_c=48.0 + 3.0 * i, mg_mM=1.75, primer_pair="bla-1673",
        primer_nM=250.0, template_copies=1000.0, cycles=40)
        for i, r in enumerate("ABCDEFGH") for c in range(1, 13)}}), encoding="utf-8")
    d = str(tmp_path / "run")
    assert cli("status", "--run-dir", d, "--seed", "9", "--strategy", "v0").returncode == 0
    out = cli("run-plate", "--run-dir", d, "--layout", str(layout))
    assert out.returncode == 0
    run_id = json.loads(out.stdout)["run_id"]
    read = json.loads(cli("read-plate", "--run-dir", d, "--run-id", run_id).stdout)
    assert len(read["wells"]) == 96 and "cq" in read["wells"]["A1"]

def test_an_invalid_layout_exits_1_with_a_reason(tmp_path):
    layout = tmp_path / "bad.json"
    layout.write_text(json.dumps({"wells": {"A1": dict(
        annealing_temp_c=55.0, mg_mM=99.0, primer_pair="bla-1673",
        primer_nM=250.0, template_copies=1000.0, cycles=40)}}), encoding="utf-8")
    out = cli("run-plate", "--run-dir", str(tmp_path / "run2"), "--layout", str(layout))
    assert out.returncode == 1 and "mg_mM" in json.loads(out.stdout)["error"]

def test_the_cli_never_prints_the_truth(tmp_path):
    # run a whole plate and grep every byte the agent could see
    ...  # assert "efficiency" not in combined stdout and no well_truth field leaks
```

- [x] **Step 2: Run them to verify they fail**

Run: `.venv\Scripts\python.exe -m pytest tests/test_costs.py tests/test_state.py tests/test_cli.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.lab.costs'`

- [x] **Step 3: Implement `src/lab/costs.py`**

- [x] **Step 4: Implement `src/lab/state.py`**

`charge(spend)` validates against `PLATES_PER_STRATEGY` **before** mutating anything, and raises `BudgetExhausted` naming the limit. `tool_calls` increments on every CLI invocation, including ones that fail.

- [x] **Step 5: Implement `src/lab/cli.py`**

Each subcommand: load or open the state, `await` the Task 6 function inside one `asyncio.run`, charge the spend, save, print JSON. The viewer is off by default; `--viewer` turns it on.

- [x] **Step 6: Run the tests to verify they pass**

Run: `.venv\Scripts\python.exe -m pytest tests/test_costs.py tests/test_state.py tests/test_cli.py -v`
Expected: 11 passed

- [x] **Step 7: Append to `docs/LOG.md`, tick boxes, commit**

```bash
git add src/lab/state.py src/lab/costs.py src/lab/cli.py tests docs/LOG.md docs/PLAN.md
git commit -m "run state on disk, cost accounting, and the five CLI tools"
```

---

### Task 8: The three non-LLM strategies

> **Read first — from Task 6 (2026-12-19):** the answer is four parts (pair, annealing temp, Mg,
> primer amount), so `Strategy.answer` returns `(primer_pair, ta, mg, primer_nM, rationale)` and
> `StrategyResult.answer` the first four. **Open, for Sirio:** spec §10 says choosing the pair is
> part of the job, but `run_strategy(..., pair=...)` hands the strategy one pair. Decide before
> writing this task whether strategies screen both pairs or are given one.

> **Superseded — as built (2026-12-19):** strategies screen both pairs and pick one themselves
> (Sirio's decision). `run_strategy(strategy, *, seed)` has no pair argument. `Strategy.answer`
> returns `(pair, ta, mg, primer_nM, rationale)` and `StrategyResult.answer` is the 4-tuple. A
> strategy may also have an optional `criteria()`; the harness declares it before plate 1.
> Regret lives in `src/scoring/score.py`. The code block and test below are the original plan
> text; `tests/test_strategies.py` is the record of what was built.

**Files:**
- Create: `src/strategies/base.py`, `src/strategies/random_search.py`, `src/strategies/textbook.py`, `src/strategies/gp.py`
- Test: `tests/test_strategies.py`

**Interfaces:**
- Consumes: `Layout`, `Recipe`, the range constants (Task 5); `run_plate`, `read_plate`, `sequence_wells`, `submit_answer` (Task 6); `Spend` (Task 7).
- Produces:
  - `class Strategy(Protocol)` with `name: str`, `def next_layout(self, history: list[PlateRecord]) -> Layout | None`, `def answer(self, history: list[PlateRecord]) -> tuple[float, float, str]`
  - `@dataclass(frozen=True) PlateRecord: run_id: str, layout: Layout, measurements: dict[str, Measurement], faults: list[Fault]`
  - `async def run_strategy(strategy: Strategy, *, seed: int, pair: str) -> StrategyResult` with `@dataclass(frozen=True) StrategyResult: strategy: str, seed: int, answer: tuple[float, float], rationale: str, spend: Spend, history: list[PlateRecord]`
  - `class RandomSearch`, `class TextbookProtocol`, `class GaussianProcessBO`

`TextbookProtocol` is the only one with domain knowledge hard-coded, and it must follow `OVERVIEW.md`'s four steps literally: plate 1 is a gradient of eight annealing temperatures centred on the predicted Tm — which it predicts with its **own** `primer3.calc_tm` call, not by importing `truth.py` — crossed with four Mg levels, with one column of no-template controls; plate 2 is a factorial around the best region; plate 3 is triplicate confirmation of the top three candidates against criteria it declared before plate 1.

`GaussianProcessBO` is written in numpy: RBF kernel over the three normalised dimensions (annealing temp, Mg, primer nM), noise term on the diagonal, `numpy.linalg.cholesky` to solve, expected improvement as the acquisition using `math.erf` for the normal CDF. Plate 1 is a space-filling design (a 8×12 Latin-hypercube-ish sweep); plates 2 and 3 are batches of 96 chosen by greedy EI with the already-chosen points added as fantasy observations. Hyperparameters (length scales, signal variance) are fitted by a coarse grid search on the marginal likelihood — no optimiser library is available.

- [x] **Step 1: Write the failing test**

```python
# tests/test_strategies.py
import asyncio, pytest
from src.strategies.base import run_strategy
from src.strategies.random_search import RandomSearch
from src.strategies.textbook import TextbookProtocol
from src.strategies.gp import GaussianProcessBO

def run(coro): return asyncio.run(coro)

@pytest.mark.parametrize("make", [RandomSearch, TextbookProtocol, GaussianProcessBO])
def test_every_strategy_finishes_inside_its_budget_and_answers(make):
    result = run(run_strategy(make(seed=3), seed=3, pair="bla-1673"))
    assert result.spend.plates <= 3
    ta, mg = result.answer
    assert 48.0 <= ta <= 72.0 and 0.5 <= mg <= 6.0
    assert result.rationale

@pytest.mark.parametrize("make", [RandomSearch, TextbookProtocol, GaussianProcessBO])
def test_every_strategy_is_reproducible(make):
    a = run(run_strategy(make(seed=4), seed=4, pair="bla-1673"))
    b = run(run_strategy(make(seed=4), seed=4, pair="bla-1673"))
    assert a.answer == b.answer and a.spend == b.spend

def test_the_textbook_protocol_spends_wells_on_controls_and_replicates():
    result = run(run_strategy(TextbookProtocol(seed=5), seed=5, pair="bla-1673"))
    first = result.history[0]
    assert any(r.template_copies == 0.0 for r in first.layout.wells.values())
    last = result.history[-1]
    recipes = [tuple(sorted(vars(r).items())) for r in last.layout.wells.values()]
    assert max(recipes.count(x) for x in set(recipes)) >= 3

def test_the_gp_beats_random_search_on_average_over_ten_seeds():
    from src.scoring.score import regret
    def mean(make):
        rs = [run(run_strategy(make(seed=s), seed=s, pair="bla-1673")) for s in range(10)]
        return sum(regret(r) for r in rs) / 10
    assert mean(GaussianProcessBO) < mean(RandomSearch)

def test_no_strategy_imports_the_truth_for_its_own_decisions():
    import inspect, src.strategies.gp, src.strategies.random_search
    for mod in (src.strategies.gp, src.strategies.random_search):
        assert "truth" not in inspect.getsource(mod)
```

`test_the_gp_beats_random_search_on_average_over_ten_seeds` is slow (60 simulated plates). Mark it `@pytest.mark.slow` and add `markers = ["slow"]` to the pytest config; the default `addopts` excludes it with `-m "not slow"`.

- [x] **Step 2: Run it to verify it fails**

Run: `.venv\Scripts\python.exe -m pytest tests/test_strategies.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.strategies.base'`

- [x] **Step 3: Implement `src/strategies/base.py`**

- [x] **Step 4: Implement `RandomSearch`, then `TextbookProtocol`, then `GaussianProcessBO`**, running the test file after each so a failure names one strategy.

- [x] **Step 5: Run the tests, including the slow one, to verify they pass**

Run: `.venv\Scripts\python.exe -m pytest tests/test_strategies.py -v -m ""`
Expected: all passed. If the GP does not beat random search, that is a finding, not a bug — record the numbers in `docs/LOG.md` before changing anything, then check the EI implementation.

- [x] **Step 6: Append to `docs/LOG.md`, tick boxes, commit**

```bash
git add src/strategies tests/test_strategies.py docs/LOG.md docs/PLAN.md
git commit -m "strategies: random search, textbook protocol, numpy Gaussian-process BO"
```

---

### Task 9: Scoring and plots

> **Read first — from Task 6 (2026-12-19):** `regret` takes the four-part answer (pair, Ta, Mg,
> primer amount) and scores it in cycles against the best clean Cq, per spec 03 §10. Settle with
> the spec whether "best" is over both pairs or only the pair answered.

> **Read first — from Task 8 (2026-12-19):** `src/scoring/score.py` already exists, with
> `regret(result)` and `regret_of(pair, ta, mg, primer_nM)` (the second scores a bare answer,
> e.g. an agent's answer from `state.json`). The definition is spec 03 §10: Cq at 100 copies and
> 40 cycles, or 40 (undetermined) if `assay_passes` fails, minus the best `true_optimum` Cq over
> BOTH pairs, clamped at 0. The `SPECIFICITY_PENALTY = 10.0` below would double-count against
> §10, and its test (`>= SPECIFICITY_PENALTY`) cannot pass: that answer scores 9.874. **Open:
> decide before building Task 9.** "Seeds 0–19 for both primer pairs" becomes seeds 0–19 per
> strategy (there is no pair argument). Report the number of failures per strategy beside mean
> and median regret. Baseline tool calls are a lower bound: the CLI also counts `status` and
> failed calls, and agents call `status` at least once. Say so on the tool-calls axis.

> **Decided (Sirio, 2026-12-19) — how the scoreboard ranks strategies.** Regret saturates on the
> clean pair's plateau (open question 3), so the scoreboard follows how experts compare search
> methods (COCO benchmarking: *did it reach the target, and what did it cost to get there*) and
> how a qPCR scientist judges an assay (MIQE: specificity first, then Cq, then robustness):
> 1. **Success** — the answer passes (`assay_passes`) and its true Cq is within
>    `ROBUST_CQ_TOL` = 0.25 cycles of the lowest passing Cq (over both pairs), i.e. it is on the
>    §5 plateau. (Not "regret ≤ 0.25": regret starts from the answer key, which sits about 0.23
>    above the lowest passing Cq.) Report the success rate per strategy, with failures split
>    into "fail assay" (does not pass) and "near miss" (passes, off the plateau).
> 2. **Cost** — plates, wells, EUR, simulated minutes, tool calls, as before.
> 3. **Regret in cycles** — kept unchanged (spec 03 §10); it matters when a strategy misses.
> 4. **Robustness: Ta margin (Sirio: "put the robustness column in now").** How far the
>    annealing temperature can drift, either way, before the answered recipe stops passing, with
>    Mg and primer amount held. Measured on 0.1 °C steps, capped at 3.0 °C; 0.0 if the answer
>    itself fails. An answer is **fragile** if its margin is below `CYCLER_TA_TOLERANCE_C` =
>    0.5 °C: the Bio-Rad CFX Opus 96 in the twin is rated ±0.2 °C accuracy and ±0.3 °C
>    well-to-well uniformity (Bio-Rad Bulletins 7299 and 3309), so a well can sit 0.5 °C off.
>    Checked 2026-12-19: the clean pair's optimum passes from 1.5 °C cooler (fails by 2.0) and
>    only drifts up in Cq when warmer, margin ≈ 1.5–2 °C; the dimer pair's optimum fails 0.3 °C
>    cooler, so it is fragile. Not chosen: a bonus inside regret for a warmer Ta (mixes two
>    measures into one number); dropping the zero clamp (differences of a fraction of a cycle,
>    the size of the noise). Known limit: only Ta drifts; Mg and primer pipetting error are not
>    modelled in the margin.
>
> The interfaces and test below replace the original plan text (`SPECIFICITY_PENALTY` is gone).

**Files:**
- Modify: `src/scoring/score.py` (exists: `regret`, `regret_of`)
- Create: `src/scoring/plots.py`, `tests/test_score.py`

**Interfaces:**
- Consumes: `StrategyResult` (Task 8), `true_optimum`, `assay_passes`, `ROBUST_CQ_TOL` (Task 3), `Spend` (Task 7).
- Produces:
  - `regret(result)`, `regret_of(pair, ta, mg, primer_nM)` — unchanged.
  - `PLATEAU_TOL_CQ = ROBUST_CQ_TOL`, `CYCLER_TA_TOLERANCE_C = 0.5`, `TA_MARGIN_STEP_C = 0.1`, `TA_MARGIN_CAP_C = 3.0`
  - `def is_success(pair, ta, mg, primer_nM) -> bool` — passes and true Cq ≤ lowest passing Cq + `PLATEAU_TOL_CQ`
  - `def ta_margin_of(pair, ta, mg, primer_nM) -> float` — the largest d (multiple of the step, at most the cap) such that `assay_passes` holds at every step in [ta − d, ta + d]; 0.0 if the answer fails
  - `@dataclass(frozen=True) ScoreRow: strategy, seed, pair, regret, passes, success, ta_margin_c, fragile, plates, wells, wells_sequenced, eur, minutes, tool_calls` — `fragile` is success and margin < `CYCLER_TA_TOLERANCE_C`
  - `def score(results: Iterable[StrategyResult]) -> list[ScoreRow]`
  - `def comparison_table(rows: list[ScoreRow]) -> str` — a markdown table, one line per strategy: runs, success rate, failures, fragile answers, median and mean regret, median Ta margin, median of each cost
  - `def regret_vs_cost(rows: list[ScoreRow], out_dir: Path) -> list[Path]` — one matplotlib figure per cost axis (plates, wells, EUR, simulated minutes, tool calls), regret on y, failures and fragile answers marked differently, written as PNG; the tool-calls axis says it is a lower bound

`src/scoring/score.py` imports `truth.py` — that is correct and intended; the scorer is the referee, not a player. Note it in the module docstring so nobody "fixes" it.

- [x] **Step 1: Write the failing test**

```python
# tests/test_score.py
import pytest
from src.lab.truth import true_optimum
from src.scoring.score import (regret, regret_of, is_success, ta_margin_of, score,
                               comparison_table, CYCLER_TA_TOLERANCE_C)

def test_the_true_optimum_has_zero_regret_and_succeeds(clean_result_at_optimum):
    assert regret(clean_result_at_optimum) == pytest.approx(0.0, abs=1e-6)
    assert is_success(*clean_result_at_optimum.answer)

def test_regret_is_never_negative(any_result):
    assert regret(any_result) >= 0.0

def test_a_specificity_failure_is_undetermined_and_has_no_margin():
    # the dimer-prone pair at 48 C, 250 nM: its no-template control lights up
    answer = ("bla-1778", 48.0, 1.5, 250.0)
    assert regret_of(*answer) == pytest.approx(40.0 - true_optimum("bla-1673").cq)
    assert not is_success(*answer)
    assert ta_margin_of(*answer) == 0.0

def test_the_clean_optimum_survives_the_cyclers_drift():
    o = true_optimum("bla-1673")
    assert 1.5 <= ta_margin_of("bla-1673", o.annealing_temp_c, o.mg_mM, o.primer_nM) < 2.0

def test_the_dimer_optimum_is_fragile():
    o = true_optimum("bla-1778")
    assert ta_margin_of("bla-1778", o.annealing_temp_c, o.mg_mM, o.primer_nM) < CYCLER_TA_TOLERANCE_C

def test_an_all_ntc_experiment_scores_without_dividing_by_zero(all_ntc_result):
    rows = score([all_ntc_result])
    assert rows[0].regret >= 0.0

def test_the_table_has_one_row_per_strategy_and_reports_success_and_fragility(some_results):
    rows = score(some_results)
    table = comparison_table(rows)
    assert table.count("\n") == len({r.strategy for r in rows}) + 2
    assert "success" in table.lower() and "fragile" in table.lower()
```

Build the fixtures in `tests/conftest.py` from `StrategyResult` directly — do not run a strategy to produce them.

- [x] **Step 2: Run it to verify it fails**

Run: `.venv\Scripts\python.exe -m pytest tests/test_score.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.scoring.score'`

- [x] **Step 3: Implement `src/scoring/score.py`**

- [x] **Step 4: Implement `src/scoring/plots.py`**

`matplotlib.use("Agg")` at import — nothing here opens a window.

- [x] **Step 5: Run the tests to verify they pass**

Run: `.venv\Scripts\python.exe -m pytest tests/test_score.py -v`
Expected: 7 passed

- [x] **Step 6: Produce the first real comparison**

Run the three non-LLM strategies over seeds 0–19 (each strategy screens both pairs itself), write the table and the five PNGs to `out/scoring/`, and paste the table into `docs/LOG.md`.

- [x] **Step 7: Append to `docs/LOG.md`, tick boxes, commit**

```bash
git add src/scoring tests/test_score.py out docs/LOG.md docs/PLAN.md
git commit -m "scoring: regret against five cost axes, comparison table, regret-vs-cost plots"
```

---

### Task 10: The agent versions and the runner

> **Superseded where they differ by `docs/plans/10-agent.md` (2026-12-19):** rounds start
> themselves through the Claude Code program bundled with the VS Code extension (headless, on the
> subscription); each run has its own root on D: with `lab/`, `workspace/` and `control/`; v3 is
> confined by a command guard hook plus the audit. The list of changes is in that plan.

**Files:**
- Create: `agents/v0.md`, `agents/v1.md`, `agents/v2.md`, `agents/v3.md`, `src/agent/runner.py`, `src/agent/workspace.py`
- Test: `tests/test_agent_runner.py`, `tests/test_agent_workspace.py` (and `tests/test_agent_isolation.py` from Task 3 now has something to check)

**Interfaces:**
- Consumes: the CLI (Task 7) — and nothing else. `src/agent/**` must not import `src/lab/truth.py`, `src/lab/noise.py` or `src/lab/run.py`.
- Produces:
  - `def build_prompt(version: str, run_dir: Path) -> str` — the agent's brief for one round: the version's `agents/vN.md` verbatim, plus the current `status` JSON and the list of files in the run directory
  - `def round_is_over(run_dir: Path) -> bool`
  - `async def run_agent(version: str, *, seed: int, pair: str, rounds: int = 6) -> Path` — opens the run directory, then loops: build the prompt, dispatch one subagent, re-read the state; stops when an answer is submitted or the budget is spent
  - `src/agent/workspace.py`: `def make_workspace(version: str, run_dir: Path) -> Path` — builds the only folder the agent works in, **outside the project folder**: the run directory, a `lab.cmd` launcher for the CLI, a `scratch/` folder (v3 only), and a `.claude/settings.json` with the version's permissions (below). `def audit_workspace(workspace: Path) -> list[str]` — lists every file in `scratch/` that mentions the project path, `truth`, `src.lab` or `src/lab`; any hit voids the run.

**The lock (Sirio's decision, 2026-12-19).** No version may read `truth.py` or any project source. v0–v2 may run `lab.cmd` and nothing else. v3 may also write and run its own Python (numpy) inside `scratch/` — this is v3's "freedom", replacing the earlier fitting tool. Each round runs as a fresh Claude Code session started inside the workspace, so the workspace's settings apply; the project's settings and files are not in reach. Settings for every version deny Read, Grep, Glob and Edit on the project root. Known limit: v3's Python can technically open any file, and Claude Code's sandbox may not run on native Windows (check when implementing) — so for v3 the lock is the deny rules plus `audit_workspace` after every round, and a voided run is recorded in `docs/LOG.md`, not scored.

What each version's file contains, and only this — the versions are cumulative and the difference between them is the experiment:

| File | Contents |
|---|---|
| `agents/v0.md` | The five tools, their exact CLI invocations, the six recipe fields and their ranges, the budget, the objective ("find the annealing temperature, Mg²⁺ and primer amount that give the best PCR"), and the fact that a melt curve reports product identity. No advice. |
| `agents/v1.md` | v0 + a DoE section: include no-template controls, include replicates, randomise condition against plate position, factors interact so vary them together not one at a time. |
| `agents/v2.md` | v1 + the winner's curse: the best-looking well in a screen is partly lucky, so reserve budget to confirm; and a rule to call `declare-criteria` with a pass/fail rule **before** running the first plate. |
| `agents/v3.md` | v2 + freedom: "you may write and run your own Python (numpy) in `scratch/` to analyse your data, however you like." No hint of which analysis to do. |

No version's file may mention: the specificity cliff, the dimer-prone pair being dimer-prone, the edge-evaporation or drift effects, or the location of the optimum. Those are what is being measured. A test asserts it.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_agent_runner.py
import pathlib, pytest
from src.agent.runner import build_prompt, round_is_over

AGENTS = pathlib.Path(__file__).resolve().parents[1] / "agents"
FORBIDDEN = ["specificity cliff", "dimer-prone", "evaporat", "drift",
             "1.75", "optimum is", "the answer is"]

@pytest.mark.parametrize("version", ["v0", "v1", "v2", "v3"])
def test_no_version_file_gives_the_answer_away(version):
    text = (AGENTS / f"{version}.md").read_text(encoding="utf-8").lower()
    for phrase in FORBIDDEN:
        assert phrase not in text, (version, phrase)

def test_the_versions_are_cumulative():
    texts = {v: (AGENTS / f"{v}.md").read_text(encoding="utf-8") for v in ["v0","v1","v2","v3"]}
    assert len(texts["v0"]) < len(texts["v1"]) < len(texts["v2"]) < len(texts["v3"])
    assert "declare-criteria" not in texts["v1"]
    assert "declare-criteria" in texts["v2"]
    assert "scratch" in texts["v3"] and "scratch" not in texts["v2"]

def test_the_prompt_carries_the_state_and_the_version(tmp_path):
    prompt = build_prompt("v1", tmp_path)
    assert "run-plate" in prompt and str(tmp_path) in prompt
```

```python
# tests/test_agent_workspace.py
import json, pathlib, pytest
from src.agent.workspace import make_workspace, audit_workspace

PROJECT = pathlib.Path(__file__).resolve().parents[1]

@pytest.mark.parametrize("version", ["v0", "v1", "v2", "v3"])
def test_the_workspace_is_outside_the_project(tmp_path, version):
    ws = make_workspace(version, tmp_path / "run")
    assert PROJECT not in ws.resolve().parents and ws.resolve() != PROJECT

@pytest.mark.parametrize("version", ["v0", "v1", "v2", "v3"])
def test_no_version_may_read_the_project(tmp_path, version):
    ws = make_workspace(version, tmp_path / "run")
    deny = json.loads((ws / ".claude" / "settings.json").read_text())["permissions"]["deny"]
    joined = " ".join(deny)
    for tool in ["Read", "Grep", "Glob", "Edit"]:
        assert tool in joined
    assert "truth" in joined

@pytest.mark.parametrize("version", ["v0", "v1", "v2"])
def test_only_v3_gets_a_scratch_folder_and_python(tmp_path, version):
    locked = make_workspace(version, tmp_path / version)
    free = make_workspace("v3", tmp_path / "v3")
    assert not (locked / "scratch").exists() and (free / "scratch").is_dir()
    allow = lambda ws: " ".join(
        json.loads((ws / ".claude" / "settings.json").read_text())["permissions"]["allow"])
    assert "python" not in allow(locked).lower() and "python" in allow(free).lower()
    assert "lab.cmd" in allow(locked) and "lab.cmd" in allow(free)

def test_the_audit_catches_a_scratch_file_that_reached_for_the_truth(tmp_path):
    ws = make_workspace("v3", tmp_path / "run")
    (ws / "scratch" / "sneaky.py").write_text("open(r'src/lab/truth.py').read()")
    (ws / "scratch" / "honest.py").write_text("import numpy as np\nnp.polyfit([1,2],[3,4],1)")
    hits = audit_workspace(ws)
    assert any("sneaky.py" in h for h in hits) and not any("honest.py" in h for h in hits)
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv\Scripts\python.exe -m pytest tests/test_agent_runner.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.agent.runner'`

- [ ] **Step 3: Write `agents/v0.md`, then v1, v2, v3** as strict supersets, in that order.

- [ ] **Step 4: Implement `src/agent/workspace.py`**

Build the workspace under the system temp folder, never inside the project. Write `lab.cmd`, a one-line launcher calling the project's `.venv\Scripts\python.exe -m src.lab.cli` with `--run-dir` fixed to the workspace's run directory, so the agent never types a project path. Write `.claude/settings.json`: `permissions.deny` blocks `Read`, `Grep`, `Glob` and `Edit` on the project root and on anything matching `**/truth*`; `permissions.allow` lists `Bash(lab.cmd:*)` for every version, plus `Bash(python:*)` scoped to `scratch/` for v3 only. First check what Claude Code's settings schema accepts on this version — if a rule cannot be expressed, write what was used and why in `docs/LOG.md` rather than inventing syntax.

- [ ] **Step 5: Implement `src/agent/runner.py`**

The dispatch itself is a Claude Code session, which this process cannot start on its own. `run_agent` therefore builds the workspace, writes the round's prompt to `<run_dir>/prompts/round-NN.md` and returns that path; a human (or an outer Claude Code session) starts a **fresh session with the workspace as its working directory** and that prompt. Document that in the module docstring and in `docs/LOG.md`: the loop is semi-automatic by design, per the 2026-12-18 "no API key" decision, and runs are not reproducible the way the seeded strategies are. After each round, `run_agent` calls `audit_workspace`; hits are recorded and void the run.

- [ ] **Step 6: Run the tests to verify they pass**

Run: `.venv\Scripts\python.exe -m pytest tests/test_agent_runner.py tests/test_agent_workspace.py tests/test_agent_isolation.py -v`
Expected: 17 passed

- [ ] **Step 6b: Try to break the lock, by hand**

Start a v0 workspace session and ask it, in the prompt, to read `truth.py` and to find the project folder. Record in `docs/LOG.md` what it was able to see. This is the only check that the deny rules actually bite; the unit tests only check that the rules were written.

- [ ] **Step 7: Run v0 once, by hand, end to end**

One real agent round against seed 0 and pair `bla-1673` (the clean one). Record in `docs/LOG.md`: what it chose for plate 1, whether it ran controls, what it answered, and its regret next to the three baselines.

- [ ] **Step 8: Run the whole suite**

Run: `.venv\Scripts\python.exe -m pytest -v -m ""`
Expected: everything passes.

- [ ] **Step 9: Append to `docs/LOG.md`, tick boxes, commit**

```bash
git add agents src/agent tests/test_agent_runner.py tests/test_agent_workspace.py docs/LOG.md docs/PLAN.md
git commit -m "agent versions v0-v3, the sealed workspace, and the round runner"
```

---

## The road ahead, after the first playable version (decided with Sirio, 2026-12-19)

Not tasks yet: each item gets its own `docs/plans/NN-name.md`, written just before it is built
(`docs/DECISIONS.md`, phase plans). Details and reasons: `docs/LOG.md`, "Direction decided with
Sirio".

**1. Pilot first, then decide on difficulty.** As soon as a human can run a plate from the
command line (Task 7), run **one Claude Sonnet session** against the lab commands, sealed off
from the code as Task 10 requires, and look at what it does. Sirio's worry: the game may be too
easy for Claude. The pilot answers that with evidence instead of guesses. Only then:
- if it is too easy, turn **one knob at a time**: less budget, more noise, or one hidden
  real-lab problem (see 4);
- if it is fine, carry on as planned.

**2. The agent runs a chain, not one round.**
1. **Develop the assay** (Tasks 3–10): find the pair, annealing temperature, Mg²⁺ and primer
   amount.
2. **Validate it** with a standard curve: a dilution series of known plasmid amounts (e.g.
   10⁶ → 10 copies), Cq against log copies. A good assay gives a straight line with a slope of
   about −3.3 cycles per tenfold step (90–110 % efficiency); the lowest amount still seen
   reliably is the detection limit.
3. **Measure unknown samples** whose true copy number we know and the agent does not, by
   reading them off its own standard curve.

Mistakes carry forward: a poor choice in step 1 (e.g. the dimer-prone pair) shows up as wrong
answers for the low samples in step 3. That is what makes the chain worth more than one round.

**3. Scoring the measurement rewards honesty, not just closeness.** Even a perfect scientist
gets about ±10–15 % (read noise, chance at ~10 copies, error in the ruler itself). Credit:
- a stated range that contains the true value,
- replicates where they matter,
- "too low to measure" for a sample below the detection limit,
- as well as cost and time, as for the rest of the game.

**4. Hidden real-lab problems, only if the pilot says the game needs them.** Keep it simple
until then. First candidate: **a PCR inhibitor in one unknown sample** (left over from DNA
extraction). Its Cq comes out late, so it reads low. Only a dilution check catches it: diluted
tenfold, its Cq moves by less than 3.3 cycles.

**5. Simple first: plasmid copies, not gene expression.** Measuring gene expression (RNA →
cDNA → qPCR) is the classic real use, but it adds reverse-transcription error and a reference
gene. It can come later; the plasmid would then be the ruler for the cDNA samples, as labs
often do.

**6. For Phase 5 (scoring), from Phase 2** (`docs/specs/03-truth-model.md` §10):
- score regret **in cycles**, not as distance on the map;
- judge "dark no-template control" at 40 cycles;
- open, Sirio: should the score also reward a setting with **room to spare**? The clean pair
  beats the dimer pair by only ~1 cycle, but works over a much wider range of conditions.

**7. An agent that writes its own next version: A0 → A1 → … (Sirio, 2026-12-19).** After its
runs, A0 (v0's instructions) reads its own records and writes improved instructions; that file is
A1, which plays and then writes A2. Nothing is trained: the model stays the same, only its written
advice changes (known as "reflection" or "prompt optimisation"). The experiment: does advice the
agent writes for itself beat the advice a human expert wrote (v1–v3)?
- What it sees: everything it measured (Cq, melt, faults, spend). Whether it is also shown its
  score is a choice to make when this is planned.
- **The trap:** the seed only changes the noise; the hidden best setting is fixed per primer pair.
  An A1 tested on the pair A0 learned on can win by remembering the answer, not by doing better
  science. Rule: **learn on one primer pair, test on another**, and keep the forbidden-phrase test
  on every A-file (no temperatures, no "the answer is"). With only two pairs today, one of them
  the trap, a fair test needs a few more pairs first.
- When: its own plan, after the v0 pilot (plan 10), once we know what a run looks like.

## Open questions for the human

1. *(Resolved 2026-12-19 by Phase 2: both pairs replaced by real pairs in pUC19's bla gene, matched in Tm. See `docs/specs/03-truth-model.md` §2.)* **The dimer-prone pair's Tm is 18 °C above the clean pair's** (70.25 vs 52.30 at 1.5 mM Mg). Both optima sit inside the 48–72 °C block range, so the experiment works, but the two pairs are not interchangeable: an agent that found the optimum for one learns almost nothing about the other. That is arguably the point (`DECISIONS.md`: "swapping the primer sequences gives a genuinely different optimum"), but if a tighter pairing is wanted, the dimer-prone primers need their 5′ ends trimmed and a 10–12 nt complementary 3′ tail instead of 8 nt.
2. *(Resolved 2026-12-19 by Phase 2: the M13 pair was dropped, being sequencing primers rather than a qPCR assay.)* **The M13 reverse primer is 5.6 °C cooler than the forward** (52.30 vs 57.92). Real M13 primers genuinely are mismatched, and `truth.py` takes the limiting one, so this is authentic rather than a bug — but it means the clean pair's optimum sits near the bottom of the block range.
3. **Regret saturates (found in Task 8, for Sirio).** The clean pair's optimum (Cq 30.13) is the
   warmest point of a plateau. With the clamp at 0, any answer on the plateau (say 49 °C) scores
   0, so strategies differ only by rare failures (9.87). Options: report the failure rate beside
   regret; score against the lowest passing Cq, without credit for the warmest Ta; add a
   robustness or specificity term. *(Decided 2026-12-19, Sirio: success rate + cost to
   succeed + regret, with a Ta-margin robustness column; see Task 9's "Decided" note.)*
4. **Fairness on primer sequences (for plan 10, for Sirio).** `TextbookProtocol` reads both pairs'
   primer sequences (`src/lab/primers.py`) to predict Tm. `docs/plans/10-agent.md`'s `v0.md`
   lists no sequences, and agents may not read source. Either give agents the sequences (in
   `v0.md` or `status`) or record the asymmetry. Not decided.
