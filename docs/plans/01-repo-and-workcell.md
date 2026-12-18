# Phase 1 — Repo and workcell: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A git repo with a working test runner, and a simulated Hamilton STARlet workcell —
deck, tip rack, six troughs, a 96-well PCR plate, a docked sealer and a docked qPCR
thermocycler — whose iSWAP visibly carries the plate from its carrier to the sealer to the
cycler and back in the 3D viewer. "Carries" means the arm travels to the plate, grips it, travels
to the destination and releases it — not a plate that jumps while the arm moves in place.

**Architecture:** One module, `src/lab/workcell.py`, builds everything and hands back a single
`Workcell` dataclass; nothing else in the project imports PyLabRobot's resource paths. The
construction order is load-bearing (deck → `LiquidHandler` → `STARlet`), and the sealer dock and
cycler must be children of the deck, because `lh.move_plate` refuses any destination outside the
deck's subtree. The 3D viewer lives in its own module so headless tests never bind a port.

**Tech Stack:** Python 3.10.9 (project `.venv`, Windows), pylabrobot 1.0.0b1, primer3-py 2.4.0,
numpy 2.2.6, matplotlib 3.10.9, pytest 9.2.0, websockets 16.1.1. No `pytest-asyncio`, no scipy,
no sklearn, and nothing new gets installed.

**Spec:** `docs/OVERVIEW.md` (design), `docs/DECISIONS.md` (decisions; later entries override
earlier), `docs/RESEARCH-NOTES.md` (measured PyLabRobot behaviour — read before any code),
`docs/PLAN.md` Tasks 1–2 (the roadmap this phase implements).

## Global Constraints

- Everything runs offline and simulated. No real hardware, no network calls, no paid API, **no new
  package installs**. If something seems to need a library not listed above, write it in numpy.
- `pylabrobot==1.0.0b1` exactly, Python 3.10, Windows paths. Run everything as
  `.venv\Scripts\python.exe` from the project root.
- Deterministic given a seed. Every random draw goes through a `numpy.random.Generator` built from
  the run's seed; never `random`, never a bare `numpy.random.*` call. (Nothing in this phase draws
  a random number — the constraint is stated so it is not broken later by habit.)
- `src/agent/**` must never import `src/lab/truth*`. Phase 2 adds the test that enforces it; this
  phase only creates the empty `src/agent/` package.
- Append an entry to `docs/LOG.md` at the end of each task (what was done, what the result actually
  was, what surprised us) and tick that task's boxes in this file and in `docs/PLAN.md`.
- Never edit `docs/DECISIONS.md`.
- Commit after each task.

## Review Focus

Failure modes this phase's happy path does not exercise. Each has a test pinned to the task that
owns the code.

1. **Construction order reversed.** `LiquidHandler.__init__` re-parents the deck to itself and
   `STARDevice.__init__` takes it back; build them the other way round and the STAR has no deck, so
   the 3D tree renders empty while every test that only pipettes still passes. Pinned by asserting
   *both* `deck.parent is star` and `lh.deck is deck`. (Task 2)
2. **A destination outside the deck's subtree.** `lh.move_plate` raises
   `ValueError: Resources 'qpcr' is not in the subtree of 'deck'`. A future hand might "tidy" the
   cycler onto the facility, which looks more correct and breaks every plate move. Pinned by a test
   that assigns a holder to the facility and asserts the move is refused. (Task 2)
3. **`num_zones` left at its default.** `ThermocyclerChatterboxBackend` defaults to `num_zones=1`
   and raises `ValueError: Expected 1 lid temperatures, got 8` — which would not surface until
   Phase 4 wires the per-row gradient. Pinned here by running an eight-zone profile. (Task 2)
4. **Returning the plate "home".** After a round trip the plate's parent is the carrier's *site*
   (`plate_carrier-0`), not the carrier. Code that stores `plate.parent` before the trip and
   compares against the carrier afterwards silently never comes home. Pinned by capturing
   `plate.parent` and asserting identity after the round trip. (Task 2)
5. **A pipetting slice off by one.** `tips["A1:H1"]` (one string, inclusive) gives 8 spots;
   `tips["A1":"H1"]` gives 7 and then fails at channel 7 with `NoTipError`. Pinned by asserting the
   slice length is 8 before any aspiration. (Task 2)
6. **An instrument placed out of the arm's reach.** The elbow only reaches x 62.2–767.4 mm; past
   that, every arm move raises `ValueError: x must be between 62.2 and 767.4 mm for the elbow`.
   The first draft of this plan put both docks there. Pinned by asserting both docks' centres sit
   inside that range. (Task 2)
7. **Aiming the elbow instead of the fingers.** `elbow_move_to_x/y_position` place the *elbow*;
   the fingers hang 275.5 mm in front of it when the arm faces front. Send the elbow to the plate
   and the fingers land ~275 mm short. Pinned by asserting the measured finger centre lands within
   1 mm of the plate's centre. (Task 2)

## Findings that change `docs/PLAN.md`

Measured in this venv while writing this plan. Task 2 Step 1 records them in `RESEARCH-NOTES.md`.

- **`pylabrobot.__version__` is a plain string** `"1.0.0b1"`. The `__version__.__version__`
  fallback in `PLAN.md` Task 1 is not needed. *(VERIFY resolved)*
- **`Trough_CAR_5R60_A00` exists but has only 4 sites**, despite the name. It does **not** solve
  the fifth-trough problem. A second `Trough_CAR_4R200_A00` at `track=10` assigns cleanly next to
  the first at `track=7`, so the plan uses two carriers. *(VERIFY resolved — against the guess)*
- **`iswap.gripper_open()` and `gripper_close()` take no arguments and are accepted from the parked
  pose.** The `gripper_move_to_jaw_position(width)` alternative is not needed.
  `make_space()`, `rotate_to_angles(...)` and `park()` all return without raising in simulation.
  *(VERIFY resolved)*
- **Deprecation warnings, so use the new names:** `TIP_CAR_480_A00` → `hamilton_tip_carrier_L5`,
  `PLT_CAR_L5AC_A00` → `hamilton_plate_carrier_L5_ac`, the `rails=` keyword → `track=`, and
  `tracker.set_liquids([(None, v)])` → `tracker.set_volume(v)`. `Trough_CAR_4R200_A00` and
  `hamilton_1_trough_200mL_Vb` are *not* deprecated.
- **`run_pcr_profile` takes a list per temperature**, one entry per zone — `denaturation_temp`,
  `annealing_temp`, `extension_temp` and `lid_temperature` are all `List[float]` of length 8. It
  returns `None` and only logs, as expected.
- **Both docks warn** `Resource 'qpcr' is very high on the deck: 300.0 mm`. Harmless, expected, and
  not an error to chase.
- **The refusal message is** `Resources 'stray' is not in the subtree of 'deck'. This operation is
  not currently supported.` — matching on `"subtree"` is safe. A holder assigned to the facility
  with `location=None` is accepted, so the refusal test can be built that way.
- **`plate.parent` after assignment is a `PlateHolder` named `plate_carrier-0`**, the carrier's
  site, not the carrier itself.
- **The simulated iSWAP can really travel.** `elbow_move_to_safe_z_height()`,
  `elbow_move_to_x_position(x)`, `elbow_move_to_y_position(y)` and `elbow_move_to_z_position(z)`
  all run in simulation, and `request_pose()` reports where every joint and the finger centre
  ended up. So the plate can be carried, not teleported.
- **Reach.** Elbow x: 62.2–767.4 mm (enforced, raises `ValueError`). Elbow z: 11–299 mm
  (`configuration.elbow_z_range`). Facing front, the elbow drive cannot go to y ≤ 150 mm — the
  wrist would pass the front of the deck. Plate targets are not affected (their elbow y is
  ~480 mm), but nothing should be docked at the very front edge.
- **Deck geometry.** `STARLetDeck` is 1005 × 653.5 mm with 32 rails;
  `deck.rails_to_location(r).x` = 100.0 (rail 1), 370.0 (13), 505.0 (19), 662.5 (26), 752.5 (30).
  The plate carrier on rail 13 spans x 486.2–621.2 mm. Rails 19–30 are free and inside the reach.
- **Finger offset.** After `rotate_to_angles(elbow_absolute_angle="front",
  gripper_absolute_angle="front")` the finger centre sits at **(0, −275.5, −13.0) mm** from the
  elbow joint, facing −90°. Sending the elbow to *target − offset* put the fingers on the plate's
  centre within 0.02 mm.
- **`VERIFY:` the 3D model of the gripper may not follow the fingers.** After that move the
  modelled `iswap.gripper` resource stood at (625.3, 460.6, 379.5) while the measured finger
  centre was at (554.1, 212.1, 286.0) — about 250 mm apart. If the viewer draws the model, a plate
  re-parented onto `iswap.gripper` would ride in the wrong place. Check it in the viewer at Step 9
  before trusting it; see Step 6 for the fallback.

---

## File Structure

| File | Responsibility |
|---|---|
| `.gitignore`, `pyproject.toml` | Ignore rules; pytest config (`testpaths`, `pythonpath`, markers). Nothing is packaged. |
| `src/lab/__init__.py`, `src/strategies/__init__.py`, `src/scoring/__init__.py`, `src/agent/__init__.py`, `tests/__init__.py` | Empty package markers. |
| `src/lab/workcell.py` | Builds the deck, labware and docked instruments; returns one `Workcell`. The only module that knows PyLabRobot's import paths. Has a `__main__` block for the hand-check. |
| `src/lab/instruments.py` | `SimulatedSealerBackend` — records its calls, prints nothing. |
| `src/lab/viewer.py` | Starting and stopping `Viewer3D`. Isolated so headless tests never touch it. |
| `tests/conftest.py` | `run(coro)` — `asyncio.run` in a sync test, since `pytest-asyncio` is absent. |
| `tests/test_smoke.py` | The environment is the one this project was designed against. |
| `tests/test_workcell.py` | The deck holds what it should; the plate travels; pipetting lands in the tracker. |

---

### Task 1: Repo skeleton

**Files:**
- Create: `.gitignore`, `pyproject.toml`, `src/lab/__init__.py`, `src/strategies/__init__.py`,
  `src/scoring/__init__.py`, `src/agent/__init__.py`, `tests/__init__.py`, `tests/conftest.py`
- Test: `tests/test_smoke.py`

**Interfaces:**
- Consumes: nothing.
- Produces: an importable `src.*` package tree; a working `.venv\Scripts\python.exe -m pytest`;
  and `run(coro)` in `tests/conftest.py` for every async test in the project.

- [x] **Step 1: `git init` and write `.gitignore`**

```bash
cd "d:/04. Hoobies & Passions/27. PCR Agent Lab"
git init
```

`.gitignore` contains at least: `.venv/`, `__pycache__/`, `*.pyc`, `runs/`, `out/`,
`.pytest_cache/`.

- [x] **Step 2: Write `pyproject.toml`**

Only `[tool.pytest.ini_options]`: `testpaths = ["tests"]`, `pythonpath = ["."]`,
`addopts = "-q -m 'not slow'"`, `markers = ["slow: runs many simulated plates"]`. No build
backend — nothing is packaged. The `slow` marker is registered now so Phase 5's tests do not
warn.

- [x] **Step 3: Write `tests/conftest.py`**

```python
import asyncio

def run(coro):
    """Drive a coroutine from a sync test. pytest-asyncio is deliberately not installed."""
    return asyncio.run(coro)
```

- [x] **Step 4: Write the smoke test**

```python
# tests/test_smoke.py
def test_the_environment_is_the_one_this_project_was_designed_against():
    import pylabrobot, primer3
    assert pylabrobot.__version__ == "1.0.0b1"
    assert primer3.__version__ == "2.4.0"

def test_primer3_calc_tm_is_real():
    import primer3
    tm = primer3.calc_tm("GTAAAACGACGGCCAGT", mv_conc=50.0, dv_conc=1.5,
                         dntp_conc=0.2, dna_conc=250.0)
    assert 57.0 < tm < 59.0
```

- [x] **Step 5: Run it**

Run: `.venv\Scripts\python.exe -m pytest tests/test_smoke.py -v`
Expected: 2 passed. There is nothing to implement — this test proves the venv, and fails loudly if
the wrong interpreter is used.

- [x] **Step 6: Create the empty `__init__.py` files and confirm the tree imports**

Run: `.venv\Scripts\python.exe -c "import src.lab, src.strategies, src.scoring, src.agent; print('ok')"`
Expected: `ok`

- [x] **Step 7: Append to `docs/LOG.md`, tick boxes, commit**

```bash
git add .gitignore pyproject.toml src tests docs
git commit -m "repo skeleton: git, pytest config, environment smoke test"
```

---

### Task 2: The workcell

**Files:**
- Create: `src/lab/workcell.py`, `src/lab/instruments.py`, `src/lab/viewer.py`
- Modify: `docs/RESEARCH-NOTES.md` (Step 1 only)
- Test: `tests/test_workcell.py`

**Interfaces:**
- Consumes: Task 1's package tree and `tests/conftest.py`'s `run`.
- Produces:
  - `@dataclass Workcell` with fields `facility: Facility`, `star: STARDevice`,
    `lh: LiquidHandler`, `deck: HamiltonSTARDeck`, `plate: Plate`, `tips: TipRack`,
    `troughs: dict[str, Trough]`, `sealer: Sealer`, `sealer_dock: ResourceHolder`,
    `cycler: Thermocycler`, `home: PlateHolder` (the carrier's site — measured as
    `PlateHolder`, a `ResourceHolder` subclass, named `plate_carrier-0`)
  - `async def build_workcell() -> Workcell`
  - `def grip_point(holder: ResourceHolder, plate: Plate) -> Coordinate` — where the finger
    centre must be to hold `plate` when it sits in `holder`
  - `async def aim_gripper_at(workcell: Workcell, point: Coordinate) -> None` — faces the arm
    front and puts the *finger centre* (not the elbow) over `point`, at safe height
  - `async def move_plate_to(workcell: Workcell, destination: ResourceHolder) -> None`
  - `class SimulatedSealerBackend(SealerBackend)` in `src/lab/instruments.py`
  - `async def start_viewer(workcell: Workcell, *, open_browser: bool = True) -> Viewer3D` and
    `async def stop_viewer(viewer: Viewer3D) -> None` in `src/lab/viewer.py`

**Verified facts the implementer must not re-derive.** Every line below was checked by running it
against the installed 1.0.0b1 on 2026-12-18.

```python
from pylabrobot.hamilton.star.device import STARlet, STARDevice
from pylabrobot.legacy.liquid_handling import LiquidHandler
from pylabrobot.legacy.liquid_handling.backends.chatterbox import LiquidHandlerChatterboxBackend
from pylabrobot.resources import set_volume_tracking
from pylabrobot.resources.coordinate import Coordinate
from pylabrobot.resources.resource_holder import ResourceHolder
from pylabrobot.resources.carrier import PlateHolder
from pylabrobot.resources.hamilton import (
    STARLetDeck, hamilton_tip_carrier_L5, hamilton_plate_carrier_L5_ac,
    Trough_CAR_4R200_A00, hamilton_1_trough_200mL_Vb, hamilton_96_tiprack_300uL_filter,
)
from pylabrobot.resources.biorad import biorad_96_wellplate_200uL_Vb
from pylabrobot.legacy.thermocycling import Thermocycler, ThermocyclerChatterboxBackend
from pylabrobot.legacy.sealing import Sealer
from pylabrobot.legacy.sealing.backend import SealerBackend
from pylabrobot.visualizer3D.facility import Facility
from pylabrobot.visualizer3D.server import Viewer3D
```

- **Construction order, exactly this:**
  ```python
  deck = STARLetDeck(name="deck")
  lh = LiquidHandler(backend=LiquidHandlerChatterboxBackend(num_channels=8), deck=deck)
  star = STARlet(simulation=True, deck=deck)   # takes the deck back; lh.deck still works
  ```
- `Sealer(backend)` takes **only** a backend — no name, no size. It is a `Machine`, not a
  `ResourceHolder`, so it cannot hold a plate; the plate goes on a plain `ResourceHolder` dock
  beside it. `Sealer.seal(temperature: int, duration: float)`.
- `SealerBackend` abstract methods: `setup(self)`, `stop(self)`,
  `seal(self, temperature: int, duration: float)`, `open(self)`, `close(self)`,
  `set_temperature(self, temperature: float)`, `get_temperature(self) -> float`.
- `Thermocycler(name, size_x, size_y, size_z, backend, child_location, category="thermocycler", model=None)`
  **is** a `ResourceHolder`. `ThermocyclerChatterboxBackend(name="...", num_zones=8)`.
- `run_pcr_profile` wants a **list per zone** for `denaturation_temp`, `annealing_temp`,
  `extension_temp` and `lid_temperature`, plus scalar times, `num_cycles` and `block_max_volume`.
  It returns `None`.
- `Viewer3D(root, host="127.0.0.1", fs_port=1338, ws_port=2122, open_browser=True,
  name="facility", models_root=None, allowed_hosts=())`; `await v.start()`,
  `await v.wait_for_browser(timeout=None)`, `await v.stop()`, `v.url`.
- The chatterbox backend does **not** drive `star.iswap` — `move_plate` only re-parents the plate
  and prints. The arm moves only if `star.iswap`'s own methods are called.
- The arm's position commands place the **elbow**. Facing front, the finger centre is at
  elbow + (0, −275.5, −13.0) mm. Reach: elbow x 62.2–767.4 mm, elbow z 11–299 mm.

- [ ] **Step 1: Fold this plan's findings into `docs/RESEARCH-NOTES.md`**

Move the bullets from **Findings that change `docs/PLAN.md`** into `RESEARCH-NOTES.md` — the
three `VERIFY:` items graduate from its "Unverified" section into the measured section (noting that
`Trough_CAR_5R60_A00` was the guess that turned out wrong); the deprecated names,
`run_pcr_profile`'s list arguments, the height warnings, the reach limits and the finger offset join
"things that will bite"; the gripper-model mismatch goes into "Unverified" until Step 9 settles it.

- [ ] **Step 2: Write the failing test**

```python
# tests/test_workcell.py
import pytest
from pylabrobot.resources.plate import Plate
from pylabrobot.resources.resource_holder import ResourceHolder
from src.lab.workcell import build_workcell, move_plate_to, grip_point, aim_gripper_at
from tests.conftest import run

ELBOW_X_REACH = (62.2, 767.4)   # measured; the arm raises ValueError outside it

def test_the_deck_holds_the_labware_and_both_instruments():
    wc = run(build_workcell())
    names = {c.name for c in wc.deck.children}
    assert {"tip_carrier", "trough_carrier", "trough_carrier_2", "plate_carrier",
            "sealer_dock", "qpcr"} <= names
    assert isinstance(wc.plate, Plate)
    assert len(wc.plate.get_all_items()) == 96
    assert set(wc.troughs) == {"mastermix", "mg", "primers_clean", "primers_dimer",
                               "template", "water"}

def test_the_deck_is_under_the_star_and_the_handler_still_addresses_it():
    wc = run(build_workcell())
    assert wc.deck.parent is wc.star          # not the LiquidHandler
    assert wc.lh.deck is wc.deck

def test_the_iswap_carries_the_plate_to_the_sealer_and_the_cycler_and_back():
    async def go():
        wc = await build_workcell()
        home = wc.plate.parent                # the carrier's site, not the carrier
        await move_plate_to(wc, wc.sealer_dock)
        assert wc.plate.parent is wc.sealer_dock
        await move_plate_to(wc, wc.cycler)
        assert wc.plate.parent is wc.cycler
        assert [c.name for c in wc.cycler.children] == ["pcr_plate"]
        await move_plate_to(wc, home)
        assert wc.plate.parent is home
        assert wc.plate.parent is wc.home
    run(go())

def test_a_destination_outside_the_deck_subtree_is_refused():
    async def go():
        wc = await build_workcell()
        stray = ResourceHolder(name="stray", size_x=150, size_y=110, size_z=10)
        wc.facility.assign_child_resource(stray, location=None)
        with pytest.raises(ValueError, match="subtree"):
            await move_plate_to(wc, stray)
    run(go())

def test_pipetting_lands_in_the_tracked_volume():
    async def go():
        wc = await build_workcell()
        assert len(wc.tips["A1:H1"]) == 8     # "A1:H1" is inclusive; the slice form gives 7
        wc.troughs["mastermix"].tracker.set_volume(100_000.0)
        await wc.lh.pick_up_tips(wc.tips["A1:H1"])
        await wc.lh.aspirate([wc.troughs["mastermix"]] * 8, vols=[20.0] * 8,
                             use_channels=list(range(8)))
        await wc.lh.dispense(wc.plate["A1:H1"], vols=[20.0] * 8)
        await wc.lh.drop_tips(wc.tips["A1:H1"])
        return wc.plate.get_item("A1").tracker.get_used_volume()
    assert run(go()) == pytest.approx(20.0)

def test_the_cycler_accepts_an_eight_zone_gradient():
    async def go():
        wc = await build_workcell()
        return await wc.cycler.run_pcr_profile(
            denaturation_temp=[95.0] * 8, denaturation_time=15.0,
            annealing_temp=[48.0, 51.0, 54.0, 57.0, 60.0, 63.0, 66.0, 69.0],
            annealing_time=30.0, extension_temp=[72.0] * 8, extension_time=30.0,
            num_cycles=40, block_max_volume=25.0, lid_temperature=[105.0] * 8)
    assert run(go()) is None                  # it logs; it returns no results

def test_the_sealer_records_what_it_was_asked_to_do():
    async def go():
        wc = await build_workcell()
        await wc.sealer.seal(temperature=170, duration=2.0)
        return wc.sealer.backend.calls
    calls = run(go())
    assert ("seal", {"temperature": 170, "duration": 2.0}) in calls

def test_both_docks_sit_inside_the_arms_reach():
    wc = run(build_workcell())
    for dock in (wc.sealer_dock, wc.cycler):
        x = grip_point(dock, wc.plate).x
        assert ELBOW_X_REACH[0] <= x <= ELBOW_X_REACH[1], dock.name

def test_the_fingers_not_the_elbow_land_over_the_plate():
    async def go():
        wc = await build_workcell()
        target = grip_point(wc.home, wc.plate)
        await aim_gripper_at(wc, target)
        pose = await wc.star.iswap.request_pose()
        return pose.gripper_center_location, target
    got, want = run(go())
    assert abs(got.x - want.x) < 1.0
    assert abs(got.y - want.y) < 1.0
```

- [ ] **Step 3: Run it to verify it fails**

Run: `.venv\Scripts\python.exe -m pytest tests/test_workcell.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.lab.workcell'`

- [ ] **Step 4: Implement `SimulatedSealerBackend` in `src/lab/instruments.py`**

Subclass `SealerBackend`. Each of the seven methods appends `(method_name, kwargs_dict)` to
`self.calls: list[tuple[str, dict]]` and returns; `get_temperature` returns the last temperature
set, defaulting to `170.0`. It prints nothing — Phase 4's run log is the record.

- [ ] **Step 5: Implement `build_workcell()` in `src/lab/workcell.py`**

`set_volume_tracking(True)` first, then the construction order above, then this deck:

| Resource | Where |
|---|---|
| `hamilton_tip_carrier_L5(name="tip_carrier")`, slot 0 = `hamilton_96_tiprack_300uL_filter(name="tips")` | `track=1` |
| `Trough_CAR_4R200_A00(name="trough_carrier")`, slots 0–3 = `hamilton_1_trough_200mL_Vb` named `mastermix`, `mg`, `primers_clean`, `primers_dimer` | `track=7` |
| `Trough_CAR_4R200_A00(name="trough_carrier_2")`, slots 0–1 = `hamilton_1_trough_200mL_Vb` named `template`, `water` | `track=10` |
| `hamilton_plate_carrier_L5_ac(name="plate_carrier")`, slot 0 = `biorad_96_wellplate_200uL_Vb(name="pcr_plate")` | `track=13` |
| `ResourceHolder(name="sealer_dock", size_x=150, size_y=110, size_z=180, child_location=Coordinate(11, 12, 90))` | `location=Coordinate(505, 50, 0), ignore_collision=True` (rail 19, front) |
| `Thermocycler(name="qpcr", size_x=150, size_y=120, size_z=200, backend=ThermocyclerChatterboxBackend(name="qpcr_backend", num_zones=8), child_location=Coordinate(10, 10, 100))` | `location=Coordinate(505, 170, 0), ignore_collision=True` (rail 19, behind the sealer) |

**Why these positions.** The first draft put the docks at x = 760 and 900 mm, outside the arm's
reach — the plate could never have been carried there. Locations are deck-relative; the deck's
own origin sits at about (116.2, 97.8, 80.5) in the arm's frame (measured: a deck location of
x 760 came out at absolute x 876.2). The plate carrier ends at deck x 505, and a plate centred
in a dock placed there lands at absolute x ≈ 696, inside the elbow's 767.4 mm limit. There is room
for only one 150 mm-wide dock in x before the reach runs out, so the cycler goes **behind** the
sealer, not beside it: plate centres at absolute y ≈ 203 (sealer) and ≈ 321 (cycler), which put
the elbow at y ≈ 478 and ≈ 596 — both inside what was tested (y 400 and 600 worked). z = 0 instead
of 100 keeps the grip height far under the elbow's 299 mm ceiling.

These locations are worked out from measured numbers, not yet assigned and run. `VERIFY:` at Step 5
that both assign without error and that `test_both_docks_sit_inside_the_arms_reach` and
`test_the_fingers_not_the_elbow_land_over_the_plate` pass. If anything collides, move the cycler
further back in y, never further right in x.

Six troughs are needed (master mix, Mg²⁺, two primer sets, template, water), and
`Trough_CAR_4R200_A00` holds four — hence the second carrier. `Trough_CAR_5R60_A00` does **not**
help: it has four sites too.

`home` is `plate.parent` immediately after assignment — the carrier's site, not the carrier.
Wrap the STAR in `Facility(name="facility", size_x=2600, size_y=1400, size_z=1000)` with the STAR
at `Coordinate(0, 0, 0)`, mirroring `pylabrobot/visualizer3D/demo.py`. Await `star.setup()`,
`lh.setup()`, `cycler.setup()` and `sealer.setup()` before returning. The two "very high on the
deck" warnings are expected.

- [ ] **Step 6: Implement `grip_point`, `aim_gripper_at` and `move_plate_to`**

**`grip_point(holder, plate)`** — the absolute point the finger centre must reach:
`holder.get_absolute_location() + holder.child_location`, plus half the plate's x and y size, and
in z the plate's height minus a grip depth (module constant `GRIP_DEPTH_MM = 5.0`).

**`aim_gripper_at(workcell, point)`** — the elbow is what moves, so aim it at *point − finger
offset*. Read the offset from the arm rather than hard-coding it, so a different arm model still
works:

```python
iswap = workcell.star.iswap
await iswap.make_space()
await iswap.elbow_move_to_safe_z_height()
await iswap.rotate_to_angles(elbow_absolute_angle="front", gripper_absolute_angle="front")
pose = await iswap.request_pose()
off_x = pose.gripper_center_location.x - pose.elbow_joint_location.x   # measured: 0.0
off_y = pose.gripper_center_location.y - pose.elbow_joint_location.y   # measured: -275.5
await iswap.elbow_move_to_x_position(point.x - off_x)
await iswap.elbow_move_to_y_position(point.y - off_y)
```

Rotate **before** moving in x/y — the offset depends on the angles. It stays at safe height; the
caller lowers it.

**`move_plate_to(workcell, destination)`**, in this order:

1. **Refuse first.** Walk `destination.parent` up to the root; if `workcell.deck` is not on the
   way, raise `ValueError(f"Resources '{destination.name}' is not in the subtree of 'deck'")`
   *before* the arm moves. (`lh.move_plate` would refuse too, but only after the arm had already
   picked the plate up.)
2. If `workcell.star.iswap is None`, just `await workcell.lh.move_plate(...)` and return.
3. **Pick:** `aim_gripper_at(wc, grip_point(plate.parent, plate))`, `gripper_open()`,
   `elbow_move_to_z_position(grip.z - off_z)` (`off_z` measured −13.0), close onto the plate,
   `elbow_move_to_safe_z_height()`.
4. **Carry and place:** `aim_gripper_at(wc, grip_point(destination, plate))`, lower the same way,
   `gripper_open()`, `elbow_move_to_safe_z_height()`.
5. **Bookkeeping:** `await workcell.lh.move_plate(workcell.plate, destination)`, which re-parents
   the plate. Then `park()`.

`VERIFY:` two things this plan could not measure. (a) **Closing onto the plate:** use
`gripper_close_with_force_sensed_width_window(width=…)`, which stops on what it meets (its own
docstring: a plate stated at 85.5 mm was held at 80.3 mm). Facing front, check which plate side
lies between the jaws and pass that size. Do not use `gripper_close()`: it shuts all the way, as
if nothing were there. (b) **The plate riding along in the viewer:** the easy way is to re-parent
the plate onto `iswap.gripper` between pick and place. But the gripper's 3D model was measured
~250 mm away from the real fingers (see Findings). Try it at Step 9. If the plate rides in the
wrong place, leave it on its holder until the bookkeeping move (point 5 above) instead: the arm still
travels, and the plate changes place at the moment of release.

- [ ] **Step 7: Implement `src/lab/viewer.py`**

`start_viewer` builds `Viewer3D(workcell.facility, name="PCR Agent Lab", open_browser=open_browser)`,
awaits `start()`, and when `open_browser` is true awaits `wait_for_browser(timeout=60)` so nothing
moves before a page is drawing. `stop_viewer` awaits `stop()`. No test — it binds ports.

- [ ] **Step 8: Run the tests to verify they pass**

Run: `.venv\Scripts\python.exe -m pytest tests/test_workcell.py -v`
Expected: 9 passed

- [ ] **Step 9: See it in 3D, by hand — this is the phase's success criterion**

Add an `if __name__ == "__main__":` block to `src/lab/workcell.py` that builds the workcell, starts
the viewer, waits for the browser, then moves the plate home → sealer → cycler → home with 3 s
pauses, and leaves the viewer up until interrupted.

Run: `.venv\Scripts\python.exe -m src.lab.workcell`
Expected: the browser opens on the viewer; the arm travels to the plate carrier, lowers, rises,
travels to the sealer dock, and so on round the loop; the plate ends on the sealer dock, then on
the cycler, then back home. Record in `docs/LOG.md` what actually moved: whether the arm travels,
whether the plate rides with it or changes place on release, and whether the gripper's 3D model
lines up with the plate (settles the `VERIFY:` in Step 6). If the arm moves in place but never
travels, that is a failure of this phase, not a note.

- [ ] **Step 10: Run the whole suite, append to `docs/LOG.md`, tick boxes, commit**

Run: `.venv\Scripts\python.exe -m pytest -v`
Expected: 11 passed.

```bash
git add src/lab tests docs
git commit -m "workcell: STARlet deck, labware, docked sealer and cycler, iSWAP plate move"
```

---

## Out of scope for this phase

No `truth.py`, no noise, no recipe validation, no run state, no CLI. Phase 1 ends when a plate
moves in the viewer and the suite is green. `docs/PLAN.md` Tasks 3–10 are the roadmap for the
phases after this one; the next phase plan (`docs/plans/02-truth.md`) is written immediately
before Phase 2 is built, not now.
