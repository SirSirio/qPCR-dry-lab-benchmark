# What PyLabRobot can simulate by itself

2026-12-26. PyLabRobot `main`, commit `d176232`, as installed in `.venv-cell`. Labels: `code` = read in the source, `measured` = seen by
running it, `published`, `estimate` (our reasoning), `not found`. Paths are inside the package `pylabrobot/`. This report builds on
[mock-servers.md](mock-servers.md) §2 and [pf400.md](pf400.md) §7 and §9 and does not repeat them.

## 1. Summary

- **Yes, a small version of the lab runs inside PyLabRobot alone.** One plate went incubator → turning place → centrifuge → turning place →
  incubator in one resource tree, in about 2 seconds, with 94 + 99 lines of our own code (`measured`, [prototype](../../../prototypes/plr-simulation)).
- **The simulators are very uneven.** STARlet: very good. Arm: joints only. Incubator, centrifuge, readers: they print a line and say yes.
  Sealer, capper, BenchCel and the Cytation's camera: nothing.
- **Between machines PyLabRobot moves nothing.** The arm refuses every pick and every place. The hand-over, the rail in the picture and the
  turning are ours: that is the 94-line file.
- **The 3D viewer shows the whole room, live**, with real models for the STARlet and the arm and plain boxes for everything else.
- **Recommendation:** add it as a second set of machine adapters behind our `Lab`. Same experiments, journal, locks and rooms. Do it after
  Task 9 of plan 14, and only the first three machines. It is good for writing and testing experiments. It cannot teach diagnosis.

## 2. The machines

"Old" = `pylabrobot/legacy/` (front end + backend). "New" = one device class with its own driver. Is it a `Resource`? Only then can it stand in the tree.

| Machine | Class at this commit | Built-in simulator | Tree follows the plate? | In the 3D viewer |
|---|---|---|---|---|
| Hamilton STARlet | **new** `hamilton.star.STARlet`, a Resource. Old: `LiquidHandler` | **yes, good**: `STARlet(simulation=True)`. Old: `LiquidHandlerChatterboxBackend`, `STARChatterboxBackend` | **yes**, on its own deck: carrier → gripper tool → carrier | own model, moving parts |
| PF400 with rail | **new** `brooks.precise_flex.PreciseFlex400`, a Resource | **half**: `simulation=True`. Joints yes; pick, place and rail move no | **no** | own model, moves; the rail does not |
| Cytomat C450-LiN (warm) | **old** `Incubator` + `CytomatBackend` | two that print: `IncubatorChatterboxBackend`, `CytomatChatterbox` | **yes**: slot ↔ tray | box; racks and plates visible |
| Cytomat C425-LiN (cold) | same, type `C2C_425_LIN` | same two | **yes** | same |
| MicroSpin | **old** `Centrifuge`, made by `MicroSpin(...)` | prints: `CentrifugeChatterboxBackend`. Also the separate mock server we already use | holds plates in two buckets; **never moves one** | box |
| Cytation 5 | **new** `agilent.biotek.Cytation5`, **not** a Resource; only its `plate_holder` is one. Old: `CytationBackend` | **none** for the new class. Old `PlateReader` + `PlateReaderChatterboxBackend`: all values 0.0. Pictures: none | holder only | nothing; draw a box |
| Tecan Infinite M Plex | **old** `PlateReader` + `ExperimentalTecanInfinite200ProBackend` (M Plex not named) | `PlateReaderChatterboxBackend`: all values 0.0 | holds one plate; refuses a second | box |
| Azenta a4S | **new** `azenta.a4s.A4S`, not a Resource. Old: `Sealer`, also not one | **none** | **no place for a plate** | nothing; draw a box |
| IntelliXcap 96 | **new** `azenta.fluidx.FluidXIntelliXcap96`, not a Resource | **none** | **no place for a rack** | nothing; draw a box |
| BenchCel 4R | **new** `agilent.benchcel.BenchCel4R`, a Resource of size 0 | **none** | **yes** in code: stack ↔ tray | size must be given; box |
| Liconic STX44 | **old** `Incubator` + `ExperimentalLiconicBackend` | no own one; `IncubatorChatterboxBackend` works | **yes**: slot ↔ tray | box |

3D files in the package for our machines: only the STARlet (`hamilton/star/resource_model/`), the arm (17 files,
`brooks/precise_flex/resource_model/`) and some Hamilton labware (`measured`, list of all `.glb` files). Pull request 1484 has more;
see [integration-3d.md](integration-3d.md) §3.

## 3. What each simulator really does

**STARlet, new** (`hamilton/star/driver/simulator.py`)
- State: tips, volumes, channel positions, liquid height (`code`). 50 µL moved from well A1 (200) to B1 gave 150 and 50 (`measured`).
- Time: off by default. With `simulate_motion_time=True` a move takes time (lines 1848-1849): setup and one tip pickup took 1.6 and 3.3 s
  instead of 0.01 and 0.1 s at scale 1.0 (`measured`). It is a real `asyncio.sleep` (line 2055), so it does not follow our lab clock.
- Errors: rules and geometry only, no machine faults. Taking 50 µL from an **empty** well succeeds with a log line, "the rest is air"
  (`features/pipettes.py:7395`, `measured`). The old `LiquidHandler` raises `TooLittleLiquidError` for the same (`measured`).
- Moving a plate on the deck works with the two-channel gripper tools: `core_grippers.pick_up_resource`, `place_resource` (`measured`). The new
  iSWAP class offers single moves only, no public pick or place (`measured`, list of its methods).

**PF400** (`brooks/precise_flex/driver/simulator.py`), all `measured`, on an arm for which we declared a rail:

| Call | Answer |
|---|---|
| `arm.move_to_joint_state({RAIL: x})`, jaws | works; time zero |
| `rail.move_rail`, `move_to_location(..., rail_position=)` | `NotImplementedError: a simulated arm sends nothing, and 'Rail' is not simulated` |
| `pick_up_at_location`, `drop_at_location` with rail | the same, already at the word `Rail` |
| `pick_up_at_joint_state` | `... 'GraspData' is not simulated`, with **and** without a rail |
| place without a rail | `... 'locXyz' is not simulated` |
| `gripper.sense_fully_closed()` | `... 'IsFullyClosed' is not simulated`. So our "is the grip empty?" check cannot run |

- Behind this stands a second refusal in the driver: "a pick or a place is not supported on a rail-equipped arm yet" (`features/arm.py:442`, `code`).
- **Useful:** the real driver's guard runs too. It refuses joint moves in which the arm would hit its own column or base plate. It knows nothing about the room.
- **For Task 8 of plan 14:** all 309 ways in `paths_g.json` and `paths_f.json`, plus our straight entry, pass this guard (`measured`), if the wrist
  value is written as direction − shoulder − elbow **+ 360**. After `setup()` the wrist stands at +180. Without the + 360 the first move is
  almost a full turn, and it is refused: "gripper_finger_right would stand 4.7 mm from the column".

**Incubator, print only** (`legacy/storage/chatterbox.py`)
- The front end moves the plate in the tree after the backend says yes (`legacy/storage/incubator.py:118-119, 170-171`, `code`).
- `get_temperature()` is always 37.0, also after `set_temperature(4)` or `(-20)` (`measured`). So it is wrong for the cold store and the freezer.
- **It accepts a second plate on a full tray.** Afterwards both plates are children of the same tray, without an error (`measured`).
- Racks get no position in the room (`incubator.py:90`, `code`); we set one.
- `CytomatChatterbox` prints the real command texts (`mv:st 0001`), but reading the temperature raises `ValueError`, and shaking raises
  `RuntimeError: No tower shaker is active` (C450) or `NotImplementedError` (C425) (`measured`). Use the plain one.

**Centrifuge, print only** (`legacy/centrifuge/chatterbox.py`)
- **`spin` has no `deceleration`** (line 38). The call in our design, `spin(g, duration, acceleration, deceleration)`, gives a `TypeError` (`measured`).
- It accepts 99999 g, an open door, and spinning before `setup()` (`measured`). A spin takes no time.
- Both buckets are at position 0, 0, 0 of the machine (`centrifuge.py:133-135`, "TODO", `code`); we set the position.

**Readers.** `PlateReader` refuses to measure without a plate (`NoPlateError`) and refuses a second plate (`measured`). All values are 0.0. A
picture fails: the chatterbox has no `capture` (`measured`).

**BenchCel, a4S, IntelliXcap, Cytation 5 (new class).** Without a machine, `setup()` fails with a connection error (`measured`). They need a mock
server or our stand-ins; there is no switch for simulation.

**Two general traps**
- `holder.assign_child_resource(plate)` lets two plates into one holder. `holder.check_can_drop_resource_here(plate)` refuses (`measured`). Always call it first.
- Two parts we can use: `pylabrobot.events.EventBus` reports most calls ("incubator.fetch_plate", "centrifuge.spin") and could feed the page's
  message list; `pylabrobot.manual_operator` moves a plate in the tree when a person confirms, with check and undo (`measured`). It fits our "call the player".

## 4. The proof

`python prototypes/plr-simulation/one_plate.py` (add `--view` for the picture). `one_plate.py` holds the room, the machines and the experiment;
`arm_on_rail.py` holds what PyLabRobot lacks. Positions come from `layout_g.json`, arm ways from `paths_g.json`.

```text
Fetching plate Plate(name='P1', ...) to loading tray
  P1 is in turn.middle; the arm brought it within 0.00 mm
Going to bucket 1
  P1 is in centrifuge_bucket1; the arm brought it within 0.00 mm
Starting spin cycle with g: 300, duration: 300, acceleration: 0.5
  P1 is in turn.middle; the arm brought it within 0.00 mm
  P1 is in incubator_tray; the arm brought it within 0.00 mm
Taking in plate Plate(name='P1', ...) at site PlateHolder(name='tower1-1', ...)
end: P1 is in tower1-1
```

- "0.00 mm" compares the plate's centre, carried by the simulated joints, with the nest of the layout. So layout, checked ways and PyLabRobot's own
  arm geometry agree. It says nothing about a real arm.
- The plate lies turned by 180° on the turning place and the right way round again in the incubator (`measured`). The tree keeps this.
- The experiment function contains only `lab.move` and `lab.centrifuge.spin`, no simulator.
- Simplified: one plate, two fixed routes, no locks, no journal, the grip always succeeds.

### What the viewers show (`measured`, own Chrome window)

**3D viewer (`visualizer3D`).** It starts with any resource as the world. 377 parts, no browser errors, still right after reloading the page.
- The STARlet looks real, with its name on the front. The arm is real too: column, links and gripper turn, and **the plate hangs in the gripper
  and travels with it**. Arm and column move along the rail, because we move the whole arm in the tree after each joint move.
- Everything else is a pale yellow, see-through box without a label. Together they are hard to read; names appear only in the list at the side
  or after a click. The two incubator towers are visible inside the box.
- No door opens, no rotor turns, and the gripper goes straight through the wall of the centrifuge box. In our picture the plate inside that box was not visible.
- There is no clock, no speed control and no message list. Our own page shows the room better.

**2D viewer (`visualizer`).** It draws the room as flat brown rectangles from above. The arm's links turn, but the arm stayed at its start corner
instead of riding on the rail, and the browser log repeats "resource not found: P1". Not usable for this lab.

## 5. Recommendation

**Built** (Task 14 of plan 14): `src/cell/control/simulated.py` and `simulated_room.py`. The times moved to `src/cell/times/`, which the mocks and this
version share. The rest of this section is the recommendation as it was written before.

**Build a second set of adapters, not a second lab.** In plan 14, `Lab` speaks to `ArmControl`, `IncubatorControl` and `CentrifugeControl`. Write a
PyLabRobot-only version of these three with the same methods, and choose with one option, for example `run spin_rounds --machines plr`.

| Part | Shared? |
|---|---|
| Experiments, `workflow/`, `Lab.move`, journal, locks, `rooms/`, the live page | yes, unchanged |
| Clock | yes. PyLabRobot's simulators take no time, so each adapter adds `clock.work(seconds)` from the mocks' `timing.json` |
| Stand-ins for the other machines | the same idea, but they move plates in the tree instead of in the hidden world |
| Mocks, proxies, world, faults, referee | not used |

- **Smallest useful piece:** one tree of the room, the three adapters, the arm from `arm_on_rail.py`. Check: `spin_rounds` ends with the same journal
  places in both versions. The other machines stay stand-ins.
- **Cost:** about 250 more lines and one test file, no new package (`estimate`, from the 193 lines of the prototype). It must wait for `Lab` (Task 9).
- **Gain:** starts at once, one process, no ports. Good for writing an experiment, for quick tests of `Lab`, and for seeing pure PyLabRobot objects.
- **Keep our page** as the main picture. Offer PyLabRobot's viewer as an extra (`--view`).
- Do not patch PyLabRobot's simulators to look more real. Each hour there is better spent on a mock server.

**What it cannot teach**
- **Messages.** Nothing is sent, so there is nothing to read on the wire.
- **Silence, late and lost answers, a pulled cable.** Every call returns at once and says yes.
- **Doubt.** The tree is both the belief and the truth. A plate can never be somewhere else than the program thinks, so there is no empty grip,
  no stuck plate and nothing to diagnose.
- **The real driver code** of the incubator and the centrifuge: the print-only backends replace it completely. An experiment that works here can
  still fail in the mock-server lab, for example at `deceleration`.

## 6. Not checked

- Several plates, room F, and the live page on top of this version.
- That the adapters really fit `Lab`: Tasks 5 to 9 are not in this branch; we read only their interfaces in plan 14.
- The model files of pull request 1484 with this proof (the MicroSpin's model name matches a file name there, `code`).
- Whether the 2D viewer's faults come from our tree or from the viewer.

## 7. Sources

Code of commit [d176232](https://github.com/PyLabRobot/pylabrobot/tree/d17623222b13e44484bda24b2a2cac8581fb6c35), files named above, and
`visualizer3D/README.md` in it. Our runs: `prototypes/plr-simulation/` and short throwaway scripts (not kept). Layout: `prototypes/container-room/layout_g.json`;
arm ways: `src/cell/screen/page/plan/paths_g.json`, `paths_f.json`.
