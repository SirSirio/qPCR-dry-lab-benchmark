# Plan 14: the lab up and running (stages 0 to 3). Implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** a healthy lab that runs: three mock machines, stand-ins for the rest, experiments as short Python files, and a live 3D page.

**Architecture:** every machine is its own process and speaks its real protocol to the unmodified PyLabRobot driver. A clock process
gives lab time, a private world process knows where every plate really is. One control program moves plates with a journal and
locks, and sends its own view of the lab to the 3D page.

**Tech stack:** Python 3.10, asyncio, PyLabRobot `main` at a fixed commit, pyserial, websockets, numpy, pytest, the three.js page in
`src/cell/screen/page/` (until 2026-12-26 in `prototypes/lab-view/`).

**Spec:** [13-cell-workcell-design.md](13-cell-workcell-design.md), sections 5, 6, 9 (stand-ins) and stages 0 to 3 of section 10.
Faults, player actions, scoring and the AI are **not** in this plan (plans 15 and later).

## Global Constraints

- PyLabRobot from commit `d17623222b13e44484bda24b2a2cac8581fb6c35`, only in `.venv-cell`. Never change `.venv` or its packages.
- Python 3.10: no `tomllib`, no `asyncio.timeout`, no `asyncio.TaskGroup`. `asyncio.TimeoutError` and `TimeoutError` are different.
- No PyLabRobot file is changed. The only seam is the serial line of `mock-servers.md` §3 ("Serial: the one line"), exactly in that form.
- Code in `src/cell/`, tests in `tests_cell/`. Nothing in `src/lab`, `src/agent`, `src/twin`, `src/scoring`, `src/strategies` or `tests/` changes.
- `experiments/`, `workflow/`, `control/`, `rooms/`, `screen/` never import `mocks/`, `world/` or `referee/`.
- Every mock reply carries a label in the source: `recorded`, `manual`, `inferred` or `invented`. Unknown texts start with `SIM-UNVERIFIED`.
- Every duration without a maker's source stands in a settings JSON with the label `estimate`.
- Say "digital model". No personal names, no local paths, no container number in any file.
- All sockets bind to `127.0.0.1` and take port 0; a process prints one line `{"ready": NAME, "port": N}`.
- Tests: `.venv-cell\Scripts\python -m pytest tests_cell`. The whole suite stays under one minute; use speed 200 and small runs.
- One commit per task. Tick the boxes in this file. A `docs/LOG.md` entry after Tasks 5, 9 and 13.

## Numbers used in several tasks

| Name | Value | From |
|---|---|---|
| Rail position (mm, driver) | shoulder x in the room minus 1452 | `layout_e.py`: shoulder 452 to 2452 = rail -1000 to +1000 |
| Z joint (mm) | grip height above the floor minus 152.52 | 126.2 + 77.57 - 51.25, `pf400.md` §5 |
| Wrist joint (degrees) | gripper direction in the room minus shoulder minus elbow, **+ 360** (else the first move after `setup()` is refused; `plr-simulation.md` §3) | `src/cell/screen/page/src/app.js` |
| Fold pose (shoulder, elbow, direction) | `home` in the paths file, (-36, 186, 0) | `paths_g.json` |
| Grip line above the plate seat | 20 mm | `layout_e.py` |
| Lift at the place | 10 mm | design §6 |
| Jaw width: long sides, short sides | 85.5 mm, 127.8 mm; open 6 mm more | plate size |
| World tolerance for a grip | 2 mm in x, y, z; 2 degrees | design §5 |
| Links, tool | 302, 289, 162 mm | `layout_e.py` |

Places in experiments and their names in the room files:

| Name in code | Station in `layout_g.json` |
|---|---|
| `incubator` | `Cytomat warm, above` |
| `cold` | `Cytomat cold, below` |
| `centrifuge.bucket1`, `centrifuge.bucket2` | `MicroSpin` (one hand-over point, two buckets) |
| `robot.in`, `robot.out` | `pipetting robot, spot A`, `pipetting robot, spot B` (room F: both are `STARlet nest`) |
| `camera_reader`, `tecan` | `Cytation 5`, `Tecan reader` |
| `sealer`, `capper`, `freezer`, `stacker`, `waste`, `rescue` | `Sealer a4S`, `IntelliXcap 96`, `Freezer STX44-DF`, `BenchCel nest`, `waste bin`, `rescue place, front` |
| `turn.left`, `turn.middle`, `turn.right` | `turning place, left` / `middle` / `right` |

## File structure

```text
src/cell/
  machines.json            how each machine is reached
  net.py                   JSON lines over TCP: one server helper, one client
  clock/server.py client.py
  world/server.py model.py client.py        private
  referee/supervisor.py                     private: starts and stops everything
  mocks/microspin.py cytomat.py pf400.py standin.py pf400_replies.json      private
  mocks/common.py          start and private log of every mock
  times/                   times and speeds of the machines, MACHINE_timing.json, with labels; used by mocks and by the simulated version
  rooms/room.py g.json f.json export.py     places, arm paths, sizes
  control/plr.py                            the serial line, imports of PyLabRobot
  control/centrifuge.py incubator.py arm.py arm_line.py standins.py standins.json pipetting.py
  control/limits.py messages.py            our own time limits, the last lines on the wire
  control/journal.py locks.py places.py lab.py
  control/simulated.py                     the same lab inside PyLabRobot, no mock servers
  __main__.py              python -m src.cell run EXPERIMENT --room g --speed 20
  workflow/run.py experiment.py    the process that runs the experiment
  experiments/tour.py spin_rounds.py sample_and_read.py
  screen/server.py  screen/page/ (sources moved from prototypes/lab-view)
tests_cell/
```

## How it is built (changed on 2026-12-26)

One master session coordinates; one builder per task works in its own git worktree on its own branch. The master checks each result,
runs the tests again and puts it on `13-cell-workcell` as one commit. Builders do not touch this file; the master ticks the boxes. One
fresh reviewer checks the whole branch at the end, not every task.

| Wave | Tasks at the same time | Waits for |
|---|---|---|
| A | 1 (with `net.py`) | |
| B | 2 clock, 3 supervisor, 4 rooms and world | 1 |
| C | 5 MicroSpin, 6 incubator, 7 arm mock | 2, 3, 4 |
| D | 8 moving the arm; 12a the page moved and its live mode against a scripted server | 7; 4 |
| E | 9 hand-over, journal, locks | 5, 6, 8 |
| F | 10 stand-ins; 12b the live server on `Lab` | 9 |
| G | 11 experiments; 14 the same lab inside PyLabRobot | 10, 12 |
| H | 13 learning page and end check | 11, 14 |

## Shared rules between the parts (added before the build)

These close gaps found while preparing the parallel build.

**Processes.** Every process of ours is started as `python -m MODULE [public settings]`, reads **one JSON line** from standard input
(`{}` if there is nothing secret; mocks get `{"clock_port", "world_port", "token"}`), then prints the ready line. `net.py` (now in Task 1) has the
helpers, so that Tasks 2 to 7 do not each write their own:

```python
def read_secret() -> dict                                           # the one JSON line from standard input
def announce(name: str, port: int) -> None                          # prints {"ready": NAME, "port": N}, flushed
async def serve_json(handle, name: str) -> None                     # 127.0.0.1, port 0, announce, run until killed
    # handle(message: dict, session: dict) -> dict; awaited; requests of ONE connection may overlap; session["closed"] is an asyncio.Event
class JsonClient:                                                   # one connection, many tasks at once; answers matched by "id"
    @classmethod
    async def connect(cls, port: int) -> "JsonClient"
    async def call(self, op: str, **fields) -> dict                 # raises RemoteError(message) if the server answers {"error": ...}
    async def close(self) -> None                                   # calls that still wait get ConnectionError
```

**Clock.** One `Clock` object serves many asyncio tasks. `join`, `leave` and `sleep_until` count for the **asyncio task that calls them**.
`sleep_until` from a task that has not joined joins it for the sleep. A task that waits for a lock, a driver or another task does not sleep, so the
clock runs and does not jump. A parent that waits for its children must therefore leave: `Lab.together(*coroutines)` lets the children
join, lets the parent leave, runs them side by side, and joins the parent again. Experiments use `lab.together`, not `asyncio.gather`.

**Fast only while a machine works (found in Task 7).** The arm's driver waits about 0.2 real seconds around every move. At speed 200 that was 40 lab
seconds each, and a trip of 11 s took 9 lab minutes. So the clock runs at the chosen speed only while at least one machine works. If nobody works and not
everybody sleeps, it runs at real speed (1); if everybody sleeps, it jumps. `Clock.state()` also gives `rate`, the present real rate, for the page.

**Real time of a run (found in Task 7).** One trip from place to place costs about 2.5 real seconds at any speed, because of the driver. `spin_rounds` with 4 plates and 3
rounds has about 48 trips, so about 2 to 3 real minutes. Tests in the normal suite use small runs (one pair, one round). The full run of success check 1 has the marker
`slow` and is run before a merge of Tasks 9, 11, 13 and 14.

**Places inside machines.** The world also knows `incubator.slot1` to `.slot32` (same for `cold`), `incubator.shovel`, and `arm` (the jaws).
`incubator` is the hand-over spot. `centrifuge.bucket1` and `.bucket2` share one hand-over point: the centrifuge mock tells the world which bucket is
open, `World.expose(station: str, place: str | None)`; with nothing exposed a grip there finds nothing and a release is a crash.

**One physical spot, two names.** In room F `robot.in` and `robot.out` are the same nest. `Room.canonical(place) -> str` gives the one name used for
locks, the journal and the world. `Room.places() -> list[str]` lists the names an experiment may use.

**Stand-ins move real plates.** A stand-in that takes a plate in, or hands out a new one, changes the hidden world, and `control/` may not talk to the world.
So one small process, `mocks/standin.py`, plays all stand-ins: it works in lab time and moves plates in the world. `control/standins.py` is only its client.

**Times of the machines** stand in one file per machine, `src/cell/times/MACHINE_timing.json`: `{"home": {"value": 15, "label": "published: microspin.md §8"}}`.

**Who starts what.** `src/cell/__main__.py` belongs to the referee side: it reads `PLATES`, starts the supervisor, puts the plates in the
world and starts the workflow as a **child process of its own**, which gets machine addresses and the clock's port, nothing else. The page
server runs inside the workflow process.

## Review Focus

1. **Two plates want each other's place** (one in the centrifuge, one waiting for it): the run must finish, never stand still. Task 9.
2. **Closing the terminal or Ctrl-C in the middle of a run:** no process stays behind, and the next run starts normally. Task 3.
3. **An experiment with a mistake** (unknown place, plate moved to an occupied place): a clear message that names the plate and the
   place, before the arm moves. Tasks 9 and 11.
4. **Changing the speed while a machine works:** lab time stays continuous and the running spin still lasts its lab time. Task 2.
5. **The page is opened late, reloaded, or opened twice:** it shows the present state at once and the run does not notice. Task 12.

---

### Task 1: environment, package, isolation

**Files:** create `requirements-cell.txt`, `src/cell/__init__.py` and the empty sub-packages, `src/cell/control/plr.py`,
`src/cell/machines.json`, `src/cell/net.py`, `tests_cell/conftest.py`, `tests_cell/test_env.py`, `tests_cell/test_net.py`, `tests_cell/test_isolation.py`; modify `.gitignore`
(`.venv-cell/`).

**Interfaces, produces:** `plr.install_serial_seam() -> None`; `plr.PLR_COMMIT: str`; `net.py` as in "Shared rules between the parts".

- [x] Write `requirements-cell.txt`: `PyLabRobot[serial] @ git+https://github.com/PyLabRobot/pylabrobot@d17623222b13e44484bda24b2a2cac8581fb6c35`, `numpy`, `websockets`, `pytest`, `pytest-asyncio`.
      Create the environment: `py -3.10 -m venv .venv-cell`, then `.venv-cell\Scripts\python -m pip install -r requirements-cell.txt`.
- [x] Failing tests:

```python
def test_drivers_can_be_created():
    plr.install_serial_seam()
    CytomatBackend("C2C_450_LIN", "socket://127.0.0.1:1")
    MicroSpin("spin", host="127.0.0.1", port=1)
    PreciseFlex400(driver=PreciseFlexDriver(host="127.0.0.1", port=1, gripper_length=162, gripper_z_offset=-51.25,
                                            closed_gripper_position=60, has_rail=True))

def test_com_port_still_works_as_before():      # the short form of the seam recurses for ever here
    plr.install_serial_seam()
    with pytest.raises(serial.SerialException): plr_serial.serial.Serial("COM99")

def test_commit_is_the_pinned_one():             # pip's direct_url.json
    assert installed_commit("PyLabRobot") == plr.PLR_COMMIT
```

- [x] `test_net.py`: answers reach the right caller when a later question is answered first; a handler that raises gives `RemoteError` and the
      connection lives on; a client that vanishes sets `session["closed"]`; waiting calls end with `ConnectionError` when the server dies.
- [x] `test_isolation.py`: walk the syntax trees like `tests/test_agent_isolation.py`; the five public packages import nothing from
      `mocks`, `world`, `referee`, also not by `importlib` or a string.
- [x] Implement; run `tests_cell`; run the old suite in `.venv` (`python -m pytest`): 516 passed. Commit.

### Task 2: the lab clock

**Files:** `src/cell/clock/{server,client}.py`, `tests_cell/test_clock.py`. Start from
`prototypes/mock-servers/proto_clock.py`.

**Interfaces, produces:**

```python
class Clock:
    @classmethod
    async def connect(cls, port: int, who: str) -> "Clock"
    async def join(self) -> None            # this task may sleep; the clock waits for it before it jumps
    async def leave(self) -> None
    async def now(self) -> float            # lab seconds since the start
    async def sleep_until(self, t: float) -> float
    async def work(self, seconds: float) -> None      # a machine works: never jumped over
    async def set_speed(self, speed: float) -> None   # 1 to 200
    async def pause(self) -> None ; async def resume(self) -> None
```

Rules: the clock starts paused. It jumps to the next wake-up only when every joined task sleeps and no machine works. Its answers
contain the time and nothing else.

- [x] Failing tests: a day passes in under 2 s when everybody sleeps; `work(300)` at speed 200 takes 1.5 s real within 0.2 s and is
      not jumped; two tasks wake in the right order; nothing moves before `resume`; **speed changed from 20 to 200 in the middle of
      `work(300)`: total lab time is 300 within 2 %, and `now()` never goes back**; a client that disappears no longer blocks the jump.
- [x] Implement, pass, commit.

### Task 3: the supervisor

**Files:** `src/cell/referee/supervisor.py`, `tests_cell/test_supervisor.py`. Start from `prototypes/mock-servers/proto_supervisor.py`.

**Interfaces, produces:** `Supervisor(run_dir: Path)` with `start(name: str, module: str, *args: str, secret: dict | None = None) -> int`
(the port), `alive() -> dict[str, bool]`, `stop() -> None`, usable as a context manager. Secrets go through standard input, never on the
command line. Every process writes its own log to `run_dir/private/`.

- [x] Failing tests: ready line gives a port; a module that crashes at start raises an error with the name of its log; `stop()` ends
      all; **a child script that starts a supervisor and is killed hard leaves no listening port after 1 s**; Ctrl-C gives the same.
- [x] Implement with the Windows job object, pass, commit.

### Task 4: rooms and the hidden world

**Files:** `src/cell/rooms/{room,export}.py`, `rooms/g.json`, `rooms/f.json`, `src/cell/world/{model,server,client}.py`,
`tests_cell/test_rooms.py`, `test_world.py`; modify `prototypes/container-room/layout_f.py` (one station).

**Interfaces, produces:**

```python
@dataclass(frozen=True)
class Way: rail: float; joints: list[tuple[float, float, float]]; inward: tuple[int, int]     # shoulder, elbow, direction in degrees
@dataclass(frozen=True)
class Spot: name: str; x: float; y: float; seat: float; grips: dict[str, list[Way]]            # "long" / "short" -> ways
class Room:
    @classmethod
    def load(cls, version: str) -> "Room"           # "g" or "f"
    fold: tuple[float, float, float]
    def spot(self, place: str) -> Spot              # names of the table above; KeyError lists the known places
    def canonical(self, place: str) -> str ; def places(self) -> list[str]
    def turning_places(self) -> list[Spot]

class World:                                        # model.py, no sockets
    def put(self, plate: str, place: str) -> None
    def grip(self, x, y, z, yaw) -> str | None      # the plate, or None; tolerance 2 mm / 2 degrees
    def release(self, x, y, z, yaw) -> str          # "placed", "crash" or "fell"
    def transfer(self, machine: str, src: str, dst: str) -> str    # "moved", "nothing there", "crash"
    def at(self, place: str) -> str | None
    def expose(self, station: str, place: str | None) -> None
    journal: list[dict]
```

`rooms/room.py` also has the arm's `forward(rail, z, shoulder, elbow, wrist)` and `inverse(...)` calculations (from `layout_e.ik`): the world
tests, the arm mock and the arm control all use them. `world/client.py`: `WorldClient.connect(port, token)` with the same methods, awaited.

- [x] Add to `layout_f.build()`: `T["rescue place, front, plate turned"] = st((700, 620), 300, "y", (F,), ["rackA_shelf300"])`. Run
      `layout_f.py`, `layout_g.py` and `src/cell/screen/page/plan/plan.py` for f and g. `export.py` joins layout and paths into
      `rooms/g.json` and `f.json` and merges every "..., plate turned" station into its main one.
- [x] Failing tests: every place of the table exists in both rooms; `rescue` and `waste` have both grips; every way starts at the
      fold pose, and its end lies 220 mm in front of the spot (check with the arm's forward calculation, 1 mm); 1000 random world moves
      never put a plate in two places or lose one; a grip 3 mm beside a plate takes nothing; the server refuses a wrong token.
- [x] Implement, pass, commit.

### Task 5: MicroSpin, and the first PyLabRobot program

**Files:** `src/cell/mocks/microspin.py`, `src/cell/times/microspin_timing.json`, `src/cell/control/centrifuge.py`, `tests_cell/test_microspin.py`,
`docs/cell/01-first-program.py`.

**Interfaces, produces:**

```python
class CentrifugeControl:                                # wraps pylabrobot.legacy.centrifuge.MicroSpin
    async def start(self) -> None                       # connect, home if needed
    async def present(self, bucket: int) -> None        # 1 or 2
    async def spin(self, g: float, duration: float) -> None      # 50 % speed-up and brake
    async def stop(self) -> None
```

Mock: subclass `MicroSpinMockServer` as in `prototypes/microspin/proto.py`, with a **new `_handlers` dictionary** (overriding a method
alone has no effect). Ramps 65 rpm/s and brake 32.5 rpm/s at 100 % (`estimate`), `home` 15 s, `open` 4 s (`estimate`), two bucket
positions 4096 counts apart, door refuses to open while the rotor turns, `status` waits for the stop. Plates in buckets belong to the world.

- [x] Failing tests with the unmodified driver in another process: not homed gives `MicroSpinError`; hold time of a 300 s spin at
      speed 200 is 300 s within 2 % (read from the mock's log); door stays shut during a spin for a second client; `present(1)` and
      `present(2)` give different spindle positions; the world has the plate in the bucket that was open.
- [x] Implement, pass.
- [x] `docs/cell/01-first-program.py`: at most 25 lines, connect, home, spin 300 g for 60 s, print each step. Plain PyLabRobot, nothing
      of ours except the start of the mock. A test runs it. Log entry, commit.

### Task 6: the incubator

**Files:** `src/cell/mocks/cytomat.py`, `src/cell/control/incubator.py`, `tests_cell/test_cytomat.py`. Start from
`prototypes/cytomat/mock.py`; replies and times from `cytomat.md` §6, §8, §9.

**Interfaces, produces:** `IncubatorControl(name, port)` with `start(plates: dict[int, str])`, `fetch(plate: str) -> None` (to the
hand-over spot), `store(plate: str) -> None` (from it, into its own old slot), `slots() -> dict[str, int]`, `climate() -> dict`, `stop()`.
Two racks `cytomat_c2_tower_shaker_23mm_16`, slots 1 to 32. The same mock runs twice, as `incubator` (37 °C) and `cold` (4 °C).

- [x] Failing tests: `setup()` works over `socket://`; store and fetch move the plate in the world and in PyLabRobot's plate list; a
      fetch with a plate on the spot gives `CytomatTransferStationOccupiedError`; `take_in` from an empty spot gives
      `CytomatTransferStationEmptyError`; ready is withdrawn after one `ch:bs`; an unknown command gets `er 02`; shaking is set in rpm and
      read back; each run of a move lasts 12 s of lab time (tolerance: one driver question, 0.1 s real).
- [x] Implement moves as small steps (gate, turn, shovel, sensor), pass, commit.

### Task 7: the arm's mock

**Files:** `src/cell/mocks/pf400.py`, `pf400_replies.json`, `tests_cell/test_pf400_mock.py`. Start from `prototypes/pf400/stub.py`.

Replies: PyLabRobot keeps them in `pylabrobot/brooks/precise_flex/tests/wire_tests.py` (installed with the package; tables `_PF400_REPLIES` and
`_REPLIES`). Copy only the recorded answers the driver asks for at start into `pf400_replies.json`, each with its label and the file and
commit it comes from (MIT licence, name PyLabRobot). Change for our arm: Z limit 1161.5, sixth axis -1000 to 1000 in `pd 16078` and
`16077`, 750 mm/s (`inferred`). Keep the word `IntelliGuide` in the `version` reply: it
tells the driver that the v23 gripper is fitted (finger height -51.25). Always start with `skip_vision_setup=True`, because there is no camera computer.

Behaviour: joints move in lab time at the speeds of `pf400.md` §4 times the set percentage; `GraspPlate` and `ReleasePlate` compute the gripper
place in the room and ask the world; a held plate follows; homing opens the jaws and drops a held plate; one client on the port.
A move of rail or Z with the arm outside the fold pose (more than 3 degrees off) is written to the private log as `unsafe-move`,
except Z moves of 10 mm or less.

- [x] Failing tests with the unmodified driver: `setup(skip_vision_setup=True, with_light_greeting=False)` finds the rail;
      `move_to_joint_state` with rail arrives where asked; grasp at a plate gives jaw width and `sense_fully_closed()` False; grasp
      at nothing gives True and no exception; `home` with a plate in the hand makes the world say it fell; a second client is refused.
- [x] Implement, pass, commit.

### Task 8: moving the arm

**Files:** `src/cell/control/arm.py`, `tests_cell/test_arm.py`.

**Interfaces, produces:**

```python
class EmptyGrip(Exception): ...                                  # names plate and place
class ArmControl:
    async def start(self) -> None                                # setup(skip_home=True); home only if not homed AND jaws report empty
    async def pick(self, plate: str, spot: Spot, grip: str) -> None
    async def place(self, plate: str, spot: Spot, grip: str) -> None
    def grips(self, spot: Spot) -> set[str]                      # {"long"}, {"short"} or both
    async def joints(self) -> dict                               # for the page
    speed_percent: float = 50
```

One pick: fold pose; rail; Z to seat + 20; joints along the way to the front; straight in, in 10 steps of the inverse calculation (5 steps leave the line by up to 2.6 mm)
(`inverse` in `rooms/room.py`); close; read jaw width **and** `sense_fully_closed()`; Z +10; straight out; fold pose. One
place is the reverse, coming in 10 mm high. Of several ways, take the one with the shortest rail travel. Use
`move_to_joint_state`, `move_through_cartesian_poses` for the straight part, and `gripper.close()` / `open()` (an empty `move_to_jaw_position(85.5)` looks like a held plate); never `pick_up_*` or `drop_*` (refused on a rail).

- [x] Failing tests: for **every** place and grip of both rooms, pick and place a plate; the world agrees and the mock's log has
      no `unsafe-move`; `pick` at an empty place raises `EmptyGrip` and the arm ends in the fold pose with open jaws.
- [x] Implement, pass, commit. If both rooms take longer than 20 s, run room F as a second pytest process in the same command.

### Task 9: hand-over, journal, locks

**Files:** `src/cell/control/{journal,locks,lab}.py`, `tests_cell/test_lab.py`, `test_locks.py`.

**Interfaces, produces:**

```python
class Lab:
    room: Room; clock: Clock
    arm: ArmControl; incubator: IncubatorControl; centrifuge: CentrifugeControl
    async def move(self, plate: str, to: str) -> None
    def where(self, plate: str) -> str                 # a place, "arm", or "uncertain: A or B"
    async def sleep_until(self, t: float) -> None
    async def together(self, *coroutines) -> list      # side by side, see "Shared rules"
    def state(self) -> dict                            # everything the page may show; Task 12 sends exactly this
    def minutes_outside(self, plate: str) -> float
class PlaceError(ValueError): ...                      # unknown or occupied place; raised before anything moves
```

`move` in this order: check place and plate; reserve the target, a turning place if the grips differ (shortest way), then the arm, **always in
this order**; fetch from or present the machine; pick; place (over the turning place if needed); store in the machine; free the locks.
Journal: one JSON line per step, flushed to disk before the next act, kinds `planned`, `in_hand`, `placed`, `uncertain`, with lab time.
An exception from a driver leaves `uncertain` with the two possible places, keeps the locks of these places, and goes up to the caller.

Waiting for the arm goes to the plate with the least time left (30 min outside, from `workflow` settings).

- [x] Failing tests: incubator to centrifuge uses `turn.middle` and ends in the open bucket; after every step the journal's places equal
      the world's; `move` to an unknown place lists the known ones; to an occupied place names both plates; **two plates that swap
      through centrifuge and incubator finish, 50 random starts**; a driver error in the middle gives `uncertain` with two places; the
      journal file is complete after the process is killed between pick and place.
- [x] Implement, pass, log entry, commit.

### Task 10: stand-ins for all other machines

**Files:** `src/cell/control/{standins.py,standins.json}`, `src/cell/mocks/standin.py`, `tests_cell/test_standins.py`.

**Interfaces, produces on `Lab`:** `camera_reader.picture(plate)`, `tecan.measure(plate)`, `sealer.seal(plate)`, `capper.open(rack)`,
`capper.close(rack)`, `freezer.store(plate)`, `freezer.fetch(plate)`, `stacker.next() -> str`, `robot.take_in()`, `robot.put_out()`,
`robot.pipette(steps)`. Each checks that the plate is at the right place, works in lab time and returns.
`robot.pipette` takes a function that gets a PyLabRobot `LiquidHandler` with a `STARLetDeck` and the print-only
`LiquidHandlerChatterboxBackend`, so experiments contain real pipetting calls. In room F the camera reader is loaded by
`robot`, not by the arm: `lab.move(plate, "camera_reader")` does this by itself.

Times in `standins.json`, each with a label: picture of 96 wells 360 s (`published`, `plate-reader.md` §4); 96 wells pipetting 320 s (`published`,
`hamilton-star.md` §8); capper 30 s (`published` 20 to 40); robot's own gripper 12 s, Tecan 60 s, sealer 30 s, freezer 20 s, stacker 10 s (`estimate`).

- [x] Failing tests: each stand-in refuses a plate that is not there; times add up within 2 %; the same script runs in room G and F
      with a picture at the end; every stand-in reports `"stand_in": True`.
- [x] Implement, pass, commit.

### Task 11: experiments and the command to run them

**Files:** `src/cell/experiments/{tour,spin_rounds,sample_and_read}.py`, `src/cell/workflow/run.py`, `src/cell/__main__.py`,
`tests_cell/test_experiments.py`.

**Interfaces, produces:** an experiment is a file with `PLATES: dict[str, str]` (name to start place) and
`async def main(lab: Lab) -> None`. Command: `python -m src.cell run spin_rounds --room g --speed 20 [--no-page]`, and `python -m src.cell list`.
A path to any other `.py` file works too. At the end it prints a table: plate, place, longest time outside, moves.

- `tour`: one plate visits every machine once and returns.
- `spin_rounds`: P1 to P4 start in the incubator; at 0 h, 8 h and 16 h they go to the centrifuge in pairs (300 g, 300 s) and back.
- `sample_and_read`: plate from the incubator to the pipetting robot, a new plate from the stacker is filled, photographed,
  measured in the Tecan, thrown away; the first plate goes back.

- [x] Failing tests: `spin_rounds` in G **and** F: all four plates in their slots, longest time outside under 30 min, journal equals
      world after every step (full run marked `slow`, both rooms side by side; one pair and one round in the normal suite); `tour` visits every place
      of the table; an experiment with a wrong place name ends with the message of `PlaceError` and exit code 2, no traceback, no process left.
- [x] Implement, pass, commit.

### Task 12: the live page

**Files:** `src/cell/screen/page/` (moved there before Task 1 ended; keep `docs/lab-view.html` building from
there); create `src/cell/screen/server.py`, `page/src/live.js`, `tests_cell/test_screen.py`.

**Interfaces:** the server sends JSON over one websocket, first a full `state`, then changes:
`{"time", "speed", "paused", "arm": {"rail", "z", "shoulder", "elbow", "wrist", "jaws"}, "plates": {name: {"place", "certain", "minutes_outside"}},
"machines": {name: {"state", "stand_in", "last_messages"}}, "step"}`. The page sends `speed`, `pause`, `resume`.

- One page, two modes: opened from `docs/` it is the present tour; served by a run it is live. In live mode the arm follows the
  **reported joints**, not its own animation; the From/To and route buttons are hidden; plate list, clock, speed and machine messages
  are shown in the style of the present page. Stand-ins are marked.
- `python -m src.cell run ...` opens the page. The run waits, paused, until the player presses Start.
- [x] Failing tests: a new client gets the full state at once; two clients see the same; a client that vanishes does not disturb
      the run; no message contains anything that `Lab` does not know (compare the keys and values with `Lab`'s own state); speed and
      pause reach the clock.
- [x] Implement. Look at it in a browser at 1440x900 and 390x844, light and dark: `spin_rounds` at speed 20, arm and plate in the
      right places at each hand-over, no console errors. `docs/lab-view.html` still passes its own checks. Commit.

### Task 13: the learning page, and the end check

**Files:** `docs/cell/first-experiment.md`, `docs/cell/README.md`, `docs/LOG.md`, `docs/HANDOFF.md`, state file.

- [x] `first-experiment.md`, short and in plain words: what a driver, a mock server and an experiment are; `spin_rounds.py` line by line;
      what happens below, down to the text on the wire (a real excerpt from a run); five small tasks, from "spin for 10 minutes" to
      "write an experiment that takes a plate to the Tecan and back", each with a way to check the result.
- [x] `README.md`: install, run, stop, where the logs are, what is a mock server and what only a stand-in.
- [x] Success check 1 of the design in both rooms; the whole `tests_cell` suite; the 516 old tests in `.venv`. Write the numbers
      into `docs/LOG.md`. Stop here: Sirio starts and changes an experiment alone, before plan 15 (faults) is written.

### Task 14: the same lab simulated inside PyLabRobot (added on 2026-12-26, wish of the project owner; built before Task 13)

Facts and limits: [plr-simulation.md](../equipment/deep-dive/plr-simulation.md). Mock servers stay the main version.

**Files:** `src/cell/control/simulated.py`, `tests_cell/test_simulated.py`; modify `src/cell/workflow/run.py`, `src/cell/__main__.py`. Start from
`prototypes/plr-simulation/`.

**Interfaces, produces:** PyLabRobot-only versions of `ArmControl`, `IncubatorControl` and `CentrifugeControl` with the same methods, on one PyLabRobot
resource tree of the room. Chosen by `python -m src.cell run EXPERIMENT --simulated`. `Lab`, journal, locks, rooms, clock, page and experiments
are shared and do not know which version runs. `--viewer` also opens PyLabRobot's own 3D viewer. The start text says what this version cannot
show: machine messages, silence, lost answers.

- [x] Failing tests: `spin_rounds` and `tour` run unchanged with `--simulated` and end with the same plate table as with the mock servers; after
      every step the plate's parent in PyLabRobot's tree is the place in the journal; an occupied place is refused.
- [x] Implement, pass, commit.
