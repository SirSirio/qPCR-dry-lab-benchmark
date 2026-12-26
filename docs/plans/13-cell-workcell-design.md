# Plan 13: the cell workcell. Design

2026-12-26. Status: **approved by Sirio on 2026-12-26**, with the wish to get the lab running soon. Nothing is built yet.
Decisions and open points: [13-cell-workcell-state.md](13-cell-workcell-state.md). Research: [../equipment/deep-dive/](../equipment/deep-dive/README.md).
Room: [../lab-view.html](../lab-view.html).

## 1. One-page summary

**What it is.** A digital model of an automated lab in a container. Every machine is a separate program that answers like the
real one. One control program runs the lab. Things go wrong, and you find out what happened.

```text
   YOU  <--->  SCREEN: the 3D room, alarms, plate list, machine messages
                 |
         CONTROL PROGRAM  (PyLabRobot, the real drivers, unchanged)
                 |
        +--------+---------+
        |        |         |
    incubator   arm    centrifuge ...      one mock server per machine
        |        |         |
   HIDDEN WORLD: where every plate really is
        |
   REFEREE: chooses the faults, keeps them secret, scores at the end
```

**What a run looks like.** Four plates live in the incubator. Three times in a simulated day they go through the centrifuge and
back. Each plate may stay outside for a limited time only.

| Mode | What happens |
|---|---|
| 1. Healthy | Everything works |
| 2. Known faults | You choose what breaks and when |
| 3. Hidden faults | Something may break, or nothing. You investigate, hand in your answer, then see the truth and your score |

**Who fixes a fault.** The program fixes the simple, safe cases. It calls you when it does not know where a plate is, when a
plate is stuck or lost, or when its one attempt did not work.

**What we build first: a running lab.** Incubator, arm and centrifuge as real mock servers, all other machines as simple stand-ins,
the live 3D page, and experiments as short Python files you can read and change. Then the faults and the hidden mode. Then an AI that
runs the lab with the same buttons as you. Then the room comparison, and one stand-in after the other becomes a real mock.

**Choices made for you. Change any you do not like:**

1. All plates are flat 96-well plates. They fit every machine, also both readers.
2. A plate may be outside the incubator for 30 minutes. This is a game setting, not a biological fact.
3. When the program calls you, the lab clock slows to real speed. You may pause, and pauses are counted.
4. You may look through a camera, also in hidden mode. It shows what a person would see and reads plate labels, but not the inside
   of a closed machine.
5. In hidden mode about one run in four has no fault, and you know this rule.
6. The live screen is built from the 3D page you already have.
7. You can send service commands to a machine, also harmful ones. The screen explains them but does not stop you.

## 2. Why, and what counts as success

Sirio wants a lab that is up and running, to run different experiments in it, to be tested on faults, and later to let an AI run it.
On the way: how such a lab is set up, how machines talk, what a PyLabRobot program looks like, and how faults are noticed,
understood and repaired. The design serves that. Biology is set aside: a plate is an object with a name, a
place, a size and a deadline.

**Goals**

- A new experiment is one short file, written with PyLabRobot, and needs no change anywhere else.
- The unmodified PyLabRobot drivers talk to machines that behave like independent, sometimes unreliable equipment.
- Faults look the way they would look in a real lab: a clear error, a wrong "success", or silence.
- Every fault can be found with the means the player has.
- The same work runs in both room versions, so they can be compared.

**Non-goals**

- No real hardware, and no claim that a real machine would behave exactly the same.
- No cell growth, images or measured values in the first piece.
- No planner that finds the best schedule. Simple rules first.
- No AI in the first piece. Everything a person can do goes through one set of commands, so that an AI can use the same ones (stage 6).
- The qPCR project does not change.

**What would make it a failure even if it runs**

- The player can see, or guess from side effects, whether a fault was planned.
- The mock's guesses are presented as facts about real machines.
- A fault cannot be solved with the information available.
- The program quietly "repairs" its own plate list, so that nobody notices a lost plate.

**The first piece works when** all of this is true:

| # | Check |
|---|---|
| 1 | Healthy mode, both room versions, 4 plates, 3 rounds: every plate ends in its slot, none is late, and the plate list equals the hidden world after every step |
| 2 | Every fault of section 8 gives its listed symptom, can be found with the means of section 7, and its listed recovery ends with a true plate list |
| 3 | The same seed gives the same faults and the same true events |
| 4 | Nothing the player can read differs between a healthy and a hidden run before the first symptom |
| 5 | Killing the supervisor leaves no process behind |
| 6 | The 516 tests of the qPCR project still pass, in their own environment |
| 7 | Sirio plays one hidden run from start to score without help |

## 3. Approaches

| | A. Separate mock servers, real drivers | B. PyLabRobot's own simulators | C. Pure timetable simulation |
|---|---|---|---|
| Machine messages, silence, lost answers | real | none | none |
| Faults | anywhere: world, machine, cable | hardly | only delays |
| Work | most | least, but the arm's simulator cannot pick or place at all | little |
| Good for | learning to diagnose | geometry | comparing room versions quickly |

**Chosen: A** (Sirio, 2026-12-26). C is used in one place: after the first piece, machines without a mock yet are replaced by
simple stand-ins that only take time. So the whole lab runs early, and the two rooms can be compared.

## 4. Constraints

- **PyLabRobot `main`, commit `d17623222b13e44484bda24b2a2cac8581fb6c35`**, in its own environment `.venv-cell`, with `pyserial`.
  The installed version lacks the C450-LiN incubator and a fixed arm driver. Both call themselves 1.0.0b1, so only the
  commit identifies it. The existing `.venv` is not touched.
- Python 3.10 on Windows 11. No `tomllib` there, so settings are JSON.
- No driver code is changed or patched, with one exception in the start-up code: the serial line for Windows
  (`mock-servers.md` §3).
- Public repository: no photos, no third-party 3D files, no container number, no local paths.
- Every reply text of a mock carries a label: `recorded`, `manual`, `inferred` or `invented`. Unknown machine texts start with
  `SIM-UNVERIFIED`.
- No invented error codes. If the code is not known, the text says so.

## 5. Parts

Code goes to a new package `src/cell/`, tests to `tests_cell/` (outside `tests/`, because they need the other environment).

| Part | Its job | Knows the truth? |
|---|---|---|
| `experiments/` | the experiments, one short file each | no |
| `workflow/` | starts an experiment, one task per plate | no |
| `control/` | locks, the plate list (journal), hand-overs, recovery rules, one adapter per machine | no |
| `rooms/` | places, arm paths, sizes for room versions G and F | no |
| `screen/` | the live 3D page and its small local server | no, until the reveal |
| `mocks/` | one program per machine | its own state only |
| `proxy/` | stands between driver and mock; loses, delays, cuts or garbles messages | cable faults only |
| `world/` | the true place and state of every plate; one private process | yes |
| `clock/` | the lab clock | time only |
| `referee/` | starts and stops all processes, draws and seals the faults, reveals, scores | yes |

Fixed rules:

1. Machines never talk to each other. They touch the same world.
2. `experiments/`, `workflow/`, `control/` and `screen/` may not import `mocks/`, `world/` or `referee/`. A test checks this, as
   `tests/test_agent_isolation.py` does today.
3. The control program gets machine addresses and the clock's address. Nothing else.
4. All processes start in every mode, also the proxies.
5. Which machine is reached how stands in one file, `machines.json`. To use a real machine, only this file changes.

### How the three first machines are connected

| Machine | Real link | Here | Driver |
|---|---|---|---|
| MicroSpin | TCP, port 1000 | TCP, another address | `legacy.centrifuge`, `MicroSpin` |
| Cytomat 2 C450-LiN | serial, 9600 baud | `socket://` address, one start-up line | `legacy.storage.cytomat`, `CytomatBackend("C2C_450_LIN", ...)` |
| PF400 with rail | TCP, port 10100 | TCP, another address | `brooks.precise_flex`, `PreciseFlexDriver(has_rail=True, ...)` |

- MicroSpin: subclass the mock that PyLabRobot ships. Add ramps, coasting, two bucket positions, seating, door lock and
  label (`microspin.md` §9, "Is subclassing enough?").
- Cytomat: write from `cytomat.md` §9, only the C450-LiN language.
- PF400: write from `pf400.md` §9. It must answer the sixth axis (the rail) everywhere.

### Hand-over between the arm and a machine

The arm's mock tells the world "jaws closed at x, y, z". The world compares this with the true places, within 2 mm, and answers
*moved*, *nothing there* or *crash*. The machine mocks ask the world what stands on their plate spot, as their sensor would.
So a plate that was never picked up is really missing at the next machine. No fault has to be programmed twice.

## 6. The control program

### What an experiment looks like

Two layers, both readable. The upper one says **what** happens:

```python
async def spin_round(lab, a, b):
    """Two plates go to the centrifuge and back."""
    await lab.move(a, "centrifuge.bucket1")
    await lab.move(b, "centrifuge.bucket2")
    await lab.centrifuge.spin(g=300, duration=300)
    await lab.move(a, "incubator")
    await lab.move(b, "incubator")
```

The lower one, one small file per machine, says **how**, in plain PyLabRobot:

```python
# inside lab.centrifuge.spin(...)
await self.cf.spin(g=g, duration=duration, acceleration=0.5, deceleration=0.5)      # PyLabRobot's Centrifuge
# inside lab.move(plate, ...), when the plate is in the incubator
await self.incubator.fetch_plate_to_loading_tray(plate.name)                         # PyLabRobot's Incubator
```

- `lab.move` finds the way, the grip, the turning place, the locks and the journal. An experiment never contains a coordinate.
- Pipetting is written with PyLabRobot's own `LiquidHandler` calls. Until the STARlet has a mock server, they run on PyLabRobot's
  own simulator inside the program.
- Three experiments come with the first piece: *one plate around the lab* (visits every machine once, a tour for learning),
  *spin rounds* (section 1), and *sample and read* (incubator, pipetting robot, reader, waste).
- `docs/cell/first-experiment.md` explains the first one line by line and gives small tasks to try.

### Moving a plate

One function moves every plate. It writes a journal line to disk **before** and **after** each physical act.

```text
planned -> in hand -> placed
     \         \-> uncertain: "in the hand, or at the target"
      \-> uncertain: "still at the start, or in the hand"
```

- A plate changes its place in the list only after a sign that it happened: jaw width, machine sensor, or a person.
- `uncertain` blocks the plate and both places until it is resolved.
- The arm follows the checked paths of the room: `src/cell/screen/page/plan/paths_g.json` and `paths_f.json` (fold pose, way to the
  front of the place, straight in). Rail and height change **only** in the fold pose, with one exception: the plate goes in
  10 mm high, is lowered at the place, and is lifted 10 mm before it leaves. Checked: 10 mm higher works at every place in both rooms.
- PyLabRobot refuses pick and place on a rail. We use its allowed single moves: joints, rail, jaws (`pf400.md` §9).
- After every grip the program checks jaw width and "fully closed". The driver does not raise an error for an empty grip.
- Where two machines hold the plate differently, the plate goes over the nearest free turning place.

### Several plates at once

- One task per plate. One lock each for the arm, every place, the centrifuge and the incubator's hand-over spot.
- **Reserve the target and the turning place before lifting a plate.** Otherwise two plates can wait for each other for ever.
- Who goes first: the plate with the least time left.
- Plates go to the centrifuge in pairs, P1 with P2 and P3 with P4: 300 g for 300 s, 50 % speed-up and brake. If one of a pair is
  lost, the other is spun alone. The maker allows that for one light plate (`microspin.md` §3). Mass of a filled plate: 65 g, our
  estimate; weigh one.
- The incubator has two 23 mm Tower Shakers, 32 slots (`cytomat.md` §2, factory `cytomat_c2_tower_shaker_23mm_16`).
- One place is always kept empty: the rescue place. It is a flat shelf and takes a plate held on its long or its short sides.
  The path for the long sides is checked (shoulder x 452 to 692) and must be added to the room data.

### Time

- The lab clock runs at a chosen speed while something works, and jumps when nothing does (`mock-servers.md` §5).
- Speed is 1 to 200. The screen starts at 20, because an arm move at 200 cannot be followed by eye.
- The clock starts paused, until every task has joined.
- The program has **its own time limit** for every command, in lab time. The drivers' limits are in real seconds and much too long.
- When the program calls the player, the speed falls to 1.

### Recovery

After any error or missing answer:

1. Save the first error, word for word.
2. Do not send the command again.
3. Ask the machine, if needed over a new connection with a **new driver object**. (An old MicroSpin object stays stuck.)
4. Compare three things: the journal, the machine's answer, one independent sign.
5. Decide:

| Finding | Program does |
|---|---|
| It was done | correct the list, go on |
| The machine confirms that nothing moved, and no plate is at risk | repeat **once** |
| Plate's place not certain | stop work that needs these places, call the player |
| A plate got part of its treatment (for example half a spin) | call the player. Never repeat a spin blindly |
| Same fault a second time | call the player |

- Other plates go on if they do not need the blocked machine or place.
- **The arm never homes, and the driver's normal `setup()` or `recover_from_fault()` is never called, while a plate may be in the
  hand.** Both open the jaws. Reconnect with `setup(skip_home=True)`.
- **The incubator is never initialised while its shovel may hold a plate.**
- On an error the arm stops where it is. If the way is known to be free, it puts the plate on the rescue place.

## 7. The player

### Screen

The 3D page becomes live. It shows what the **program believes**, not the truth: a lost plate is still drawn where the program
thinks it is.

| Area | Shows |
|---|---|
| Room | machines, arm, plates, for the chosen room version |
| Alarms | what failed, when, the first error, which plates are concerned |
| Plates | place, certain or not, minutes outside, time left |
| Machine | state, last commands and answers in the machine's own words |
| Clock | lab time, speed, pause |

A test compares the page's content with the program's own data only. The world's address is not known to it.

### What the player can do

| Action | Costs lab time | Notes |
|---|---|---|
| Read messages, journal, alarms | no | |
| Ask a machine: state, errors, sensors | the machine's answer time | goes through the driver |
| Look with the camera at one place | 10 s | shows plates, doors and the **label** of a plate that stands outside a machine or is in the gripper. Never the inside of a closed machine |
| Tell the program: retry, skip, use the rescue place, plate is at ..., plate is lost | no | written to the journal with "by the player" |
| Service a machine | the machine's own time | sends one driver command: clear error, clear abort, initialise, home, open or close, power on, reconnect, teach a place again |
| Go inside | 5 min, and the arm stops | then: take a plate away, put it somewhere, seat it properly, free a stuck part, clear the rail, plug in a cable |
| Change the CO2 bottle | 5 min | it stands outside the room; the arm goes on |
| Hand in the report | ends a hidden run | |

- Service commands are **not** protected. Initialising the incubator with a plate on its shovel, or homing the arm with a plate in
  the hand, does its damage. The score counts it as a harmful act. The screen explains each command, but does not warn at
  the moment of use.
- The costs are settings, chosen by us. The camera and "go inside" are answered by the referee, which passes on only what is
  visible.
- The same actions work from the command line and on the page. This one set of commands is also what the AI gets in stage 6.

### When is a plate safe?

The hidden world records for each plate: every trip outside with its minutes, every spin with force and seconds, falls, tilts,
and time in the incubator with CO2 out of limits.

| Verdict | Rule |
|---|---|
| Lost | it fell, or nobody knows its place at the end |
| Doubtful | more than 30 min outside in one trip; a spin too many, too few, or more than 5 % off in force or time; more than 60 min in the incubator with CO2 below 4 %; in a slot that the plate list gives to another plate |
| Safe | everything else |

A late plate keeps running through the workflow. The limits are game settings.

### Report and score (hidden mode)

The report: when noticed; up to three causes, each with a percentage; what was done; each plate safe, doubtful or lost.
Causes are picked from **one public list**: all faults of section 8, about as many others that never occur in this version, and "no
fault". The list is the same in every run, so it tells nothing. Each fault record holds its accepted and partly accepted
answers; the builder writes them from the machine reports, and Sirio reads them only after having played.

If the program solves a fault alone, the player still has to say what happened. "Noticed" and "diagnosed" then count for the
player, "recovered" shows "by the program". For a silent fault, the time to notice starts when the first sign **could** be
seen with the means above, for example when the wrong label stands outside.

The score has separate columns and no total: noticed (and how long after the first visible sign), diagnosed, recovered, harmful
acts, plates saved, honesty of the plate list, time used, pauses. Details: `mock-servers.md` §8.

### Keeping it secret

The referee draws the faults from the seed, adds random text, and writes them to a private folder outside the project. The
player sees a run number and a fingerprint (SHA-256). At the end the file is opened and the fingerprint can be checked. The seed
is shown only at the end. This protects against accidents, not against somebody who opens the private folder.

## 8. Faults of the first piece

Sixteen faults. IDs and details are in the machine reports. "Program" and "Player" say who is expected to solve it.

| # | Machine | Fault | How it shows | Kind | Solved by |
|---|---|---|---|---|---|
| 1 | Cytomat | Slot is empty (`slot_empty`) | storage error | loud | Player: where is the plate? |
| 2 | Cytomat | Plate stuck half-way on the shovel (`shovel_stuck`) | "shovel not retracted", gate stays open | loud | Player goes inside |
| 3 | Cytomat | Gate does not close (`gate_not_closed`) | error 07, temperature starts to fall | loud | Program, if the shovel is empty: clears the error, closes once. Then Player |
| 4 | Cytomat | Wrong plate comes out (`wrong_plate`) | nothing in the messages. The label is wrong | silent | Player, by reading labels with the camera |
| 5 | Cytomat | CO2 falls, bottle empty (`co2_drift`) | only the measured value; temperature stays right | silent | Program raises an alarm below its own limit, Player finds the cause and changes the bottle |
| 6 | Cytomat | Line lost during a move (`comms_lost`) | incomplete answer | no answer | Program reconnects with `connect()`, asks, goes on |
| 7 | MicroSpin | Plate not seated in its bucket (F11), leads to an imbalance stop (F02) | stops while speeding up, then "not homed" | loud | Player: open, look, go inside, seat the plate, home |
| 8 | MicroSpin | Last answer lost on the cable (`mock-servers.md` §7, example 3) | no answer | no answer | Program: new driver object, asks, plate **is** spun |
| 9 | MicroSpin | Rotor too slow or too short (`mock-servers.md` §7) | "OK", but too early | silent | Program notices the time, Player decides about the plates |
| 10 | MicroSpin | Somebody pressed abort: before a spin (F06), or in the middle of one (F07) | "ABORTED!" | loud | Before: Program clears it once and starts. In the middle: Player, the plates got half a spin |
| 11 | MicroSpin | Connection cut during a spin (F16) | connection error | loud | Program waits for the stop, asks |
| 12 | PF400 | Jaws close on nothing (`empty-grip-jaws`) | driver only writes a log line | silent for the driver | Program sees it by jaw width, Player finds the plate |
| 13 | PF400 | Plate falls on the way (`dropped`) | nothing until the next check | silent | Program's check before placing, then Player |
| 14 | PF400 | Machine was moved a few mm (`nest-moved`) | same place fails again and again | silent, later loud | Player: teach this place again |
| 15 | PF400 | Cable pulled while moving (`link-lost`) | no answer. The arm finishes its move | no answer | Program reconnects without homing, compares the position |
| 16 | PF400 | Something lies on the rail (`rail-obstacle`) | the **next**, innocent command gives the crash error | loud, but late | Player goes inside |

- A fault is a record with the fields of `mock-servers.md` §7. Faults live in three layers: world, machine, cable.
- **Cascades come from the world, not from a script.** Example: the wrong plate comes out (4) and nobody reads the label. Then one
  plate is spun twice and another never, and both go back into slots that belong to somebody else.
- Fault 8 is a cable fault. The similar machine fault "rotor stop not detected" (F04) happens only below about 30 g and comes later.
- Mode 2 reads a scenario file: which fault, at which command, time or plate. The sixteen above come as ready files.
- Mode 3 draws **none** (25 %) or **one** fault. Two at once come later, when single ones feel easy.
- Before the drawn moment, a hidden run must be identical to a healthy one.
- Limits, fault texts and durations that no maker publishes stand in one settings file, marked as teaching values.

## 9. Comparing the two rooms

- A room version is data: places, arm paths, and for each machine who carries the plate (the arm, or the pipetting robot's gripper).
  The workflow names stations only ("picture reader"), never positions.
- Machines without a mock are **stand-ins**: a small object with the same adapter that takes time and reports success. Where
  PyLabRobot has a simulator (STARlet), the stand-in uses it. It has no faults, and the screen says "stand-in".
- The same jobs, with the same seed, run in G and F with 1, 4, 8 and 16 plates. **The mix of jobs decides the winner**, so there are
  three mixes, each from the jobs already used in `compare.py`:

  | Mix | Share of jobs |
  |---|---|
  | Culture | 60 % incubator, picture, incubator; 30 % incubator, centrifuge, incubator; 10 % incubator, pipetting robot, incubator |
  | Assay | 60 % new plate from the pipetting robot, picture, waste; 30 % new plate, Tecan, waste; 10 % tips to the robot |
  | Mixed | half of each |

  The shares are our invention. Sirio may replace them by real ones.
- Measured: time until all is done, how busy the arm and the pipetting robot are, waiting time, minutes outside per plate, empty
  rides, and hand-overs.
- Times come from published speeds where they exist and from labelled estimates elsewhere. The result says which room is faster
  **under these assumptions**. Each uncertain time is varied by half and double, to see if the winner changes.

## 10. Build stages

Each stage ends with something that runs, and its tests.

| Stage | Build | Done when |
|---|---|---|
| 0 | `.venv-cell`, package skeleton, `machines.json`, import test | all three drivers can be created; the qPCR tests still pass in `.venv` |
| 1 | Supervisor, lab clock, hidden world, MicroSpin mock, healthy | a small PyLabRobot program homes and spins it; the hold time of a 300 s spin is 300 s of lab time within 2 % at speed 200 (speed-up and brake come on top, about 140 s by our estimate); a killed supervisor leaves nothing running |
| 2 | Cytomat and PF400 mocks, healthy; arm control on the rail; hand-over with journal | a plate goes from the incubator over the turning place to the centrifuge and back; the rescue place takes plates both ways; 1000 random moves never put a plate in two places |
| 3 | Stand-ins for all other machines, locks and deadlines, the three experiments, the live 3D page | **the lab is up and running**: success check 1; Sirio starts and changes an experiment alone |
| 4 | Proxy, the sixteen faults, recovery rules, player actions on the command line and on the page, plate verdicts | success check 2; mode 2 works |
| 5 | Hidden mode, sealing, report, score | success checks 3, 4 and 7; mode 3 works. **The first piece is finished** |
| 6 | An AI runs the lab: it starts experiments, watches alarms and uses the player's commands, nothing else | the AI finishes a healthy run and one hidden run; its report is scored like a person's |
| 7 | The room comparison of section 9 | the table, for the three mixes |
| 8+ | Stand-ins become mock servers with faults, one at a time: STARlet first, then Cytation 5 and Tecan, sealer, capper, stacker, cold Cytomat, freezer | each with its faults and its place in the experiments |

After stages 3 and 5 we stop and look at it together.

For stage 6 the AI gets the same limits as in the qPCR project: an allow-list of commands and no access to the private folder
(`src/agent/guard.py`, `workspace.py`). Before an AI is scored, the referee runs under a separate computer account, because an AI
with a shell could otherwise read the sealed plan (`mock-servers.md` §11).

The machine reports already hold the mock design for all but the Tecan, the stacker and the freezer. Those three need a short
research step first.

## 11. Known weak points

- Most reply texts come from reading the drivers, not from real machines. One recording from a real machine would help more than
  any extra code.
- How the arm reports a crash on the rail is our reading of the code.
- Room positions are proposals. Tray and seat heights of several machines are assumptions (state file, "Still open").
- The arm paths are checked in a grid of 6 degrees and 5 mm. They are good for a model, not for a real robot.
- The live screen draws on the page's own arm paths. If the program moves the arm differently, the page must follow the
  reported joint values, not its own animation.

## 12. Left to the builder

File names inside the packages, message formats between our own processes, the look of new panels (in the style of the present
page), test names, and the split into tasks. Not left to the builder: the rules of section 5, the recovery rules of section 6, what
the player may see, and the labels on uncertain values.

## Changes

- 2026-12-26: first draft.
- 2026-12-26: Sirio: get the lab running soon, different experiments, an AI that runs it, learn what a PyLabRobot program looks like.
  New: experiment files, a tour for learning, stand-ins from stage 3, AI in stage 6, stages reordered.
- 2026-12-26: after a builder check: service commands and labels for the player, plate verdicts, public list of causes, spin values,
  incubator towers, job mixes; faults 5, 7, 8 and 10 changed; recovery rule, rescue place, lift and stages corrected.
