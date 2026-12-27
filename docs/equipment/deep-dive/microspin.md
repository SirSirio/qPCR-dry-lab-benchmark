# HighRes Biosolutions MicroSpin: plate centrifuge

Research snapshot: 2026-12-26. Code claims were checked in two places: "installed" is PyLabRobot 1.0.0b1 in `.venv`, "main" is commit d176232. For this machine the two are identical.

Labels: `published` = read in a maker's document. `reseller` = read on another seller's page. `code` = read in PyLabRobot source, docs or pull requests. `measured` = measured from a file, video or program run. `estimate` = reasoning, written out. `not found` = searched, nothing there. Source codes such as [S1] are listed in section 12. `backend.py` means `pylabrobot/legacy/centrifuge/highres/microspin_backend.py`; `mock_server.py` is in the same folder.

## 1. In short

- The MicroSpin spins **plates, not tubes**. It is sometimes called "the microcentrifuge", but a microcentrifuge is a small machine for 1.5 mL tubes. This one holds two SBS-size plates (SBS = the standard 127.76 × 85.48 mm plate footprint). Tubes only fit when they stand in a plate-size rack.
- A filled 24 deep-well plate **fits**: it is 44.24 mm tall and the limit is 65 mm. Cells need only 100-300 g; the machine reaches 3000 g.
- **A counterweight plate is needed for our plate.** The machine tolerates up to 75 g of difference. Our liquid alone weighs 72-120 g.
- PyLabRobot's shipped mock server works as a separate process with the real driver over TCP. We ran it. It is a good protocol copy and a poor machine copy: no plates, no weight, no rotor speed, and spins that last 1/200 of the real time.
- **Build:** a subclass of that mock. Subclassing is enough, but handlers must be registered again in the `_handlers` table, or the new code is silently never called.
- **Biggest catch:** with one driver object you **cannot abort a running spin**. `abort()` waits until the spin ends, or never leaves the computer. This also breaks the recovery that PyLabRobot documents for a stuck rotor. Use a second, new `MicroSpin` object (section 7).
- The 3D model in pull request 1484 has the wrong shape (a box with a hinged lid). The real machine is a **cylinder with one sliding door**. Rebuild it from simple shapes (section 10).

## 2. Which model exactly

There is one current model, the MicroSpin. The rotor is fixed and cannot be exchanged [S1].

| Version | Difference | Source |
|---|---|---|
| Current | 3000 g, 43 kg, 65 mm plates | `published` [S1] [S2] |
| Early (about 2013) | 5000 g, "optional chilled spin chamber". The brochure gives 88 lb and 92 lb in the same table | `published` [S3] |

Model the current one. **It has no cooling in the current specification**, so do not offer a temperature setting. The firmware seen by PyLabRobot reports version `MS-1.3.3` and product name `RandomServe` (`code`, [S5]).

## 3. How it works

1. **Rotor.** A central vertical shaft carries an arm. A bucket hangs at each end.
2. **Swing-out buckets.** Each bucket hangs on two pivot pins, like a swing seat. At rest it hangs down and the plate is level. At speed the bucket swings outward, so the force pushes towards the bottom of the wells. Cells collect at the well bottom, not on a side wall.
3. **Presenting a bucket.** The command `open 1` or `open 2` turns that bucket to the opening, holds it still with a nest-lock pin, and opens the door. "Nest" means the seat that holds a plate. There is no command to open the door without choosing a bucket (`code`, backend.py:304-316).
4. **One door, two openings.** The user-facing words "top door and side door" describe **one L-shaped door**. It has a flat top part and a curved front part. It slides around the vertical axis, inside the outer housing. When it is open, the top and the front are both open (`published` in the patent [S4]; `measured` in two maker videos [S6] [S7]).
5. **Closing.** `spin` and `home` close the door by themselves. The door is locked during a spin by a pneumatic lock (moved by compressed air). The nest lock is released for the spin (`code`, backend.py:311-316).
6. **Spin.** Speed up, hold, brake, then wait for the "spindle stopped" sensor. Only then does the machine answer `OK!`.

**After a spin the door stays closed.** To get the plate, send `open 1` or `open 2` again.

**Sensors.** Known: spindle position, door position, home state, spindle stopped. The settings of the HighRes firmware family also name three inputs `microspin_balance_sense_a`, `_b`, `_c` (`code`, main `pylabrobot/high_res/settings.py:393-395`), so balance detection exists. No plate-present sensor appears in the driver, the command list or the settings names. We treat it as absent (`estimate`).

### Why a counterweight

Two buckets sit opposite each other. If one side is heavier, the shaft is pulled sideways on every turn. The pull is mass difference × radius × speed², which is the same as **mass difference × g-force**. A 100 g difference at 300 g pulls like a 30 kg weight; at 3000 g like 300 kg.

| Limit | Value | Label |
|---|---|---|
| Tolerated difference, maximum | 75 g | `published` [S2] |
| Tolerated difference at full speed | 15 g | `code`, quoting manual §§5.3, 7, 8 [S5] |
| Speed at which 75 g becomes 15 g | not found | the manual is not public |

The maker says one microplate can be spun alone. This is true for a light plate. It is **not** true for ours:

- 24 wells × 3-5 mL = 72-120 mL, so about 72-120 g of liquid (`estimate`: medium taken as 1.0 g/mL).
- Against an empty bucket, add the mass of the plate itself (`not found`).
- Against an identical empty plate, the difference is still 72-120 g.

**Rule for the scheduler:** put an identical plate with the same volume in the other bucket. Best is a second culture plate, so no dummy is needed. Keep the difference below 15 g, which is 0.6 mL per well over 24 wells (`estimate`: 15 / 24). The load must also be balanced *inside* each plate, so do not fill only one half.

### g-force and rpm

The maker's formula: `g = 1.12 × R × (rpm/1000)²`, R ≈ 119.78 mm (`published` [S1]). We checked it: 4729 rpm gives 3000 g.

| g | 30 | 60 | 100 | 200 | 300 | 500 | 1000 | 3000 |
|---|---|---|---|---|---|---|---|---|
| rpm | 473 | 669 | 863 | 1221 | 1495 | 1931 | 2730 | 4729 |

The driver sends **g**, never rpm. The maker does not say where R is measured. If R is the nest floor, the top of 4 mL liquid in our plate is about 20 mm closer to the shaft and feels about 17 % less force (`estimate`: 20 / 119.78).

### Settings for CHO cells

CHO = Chinese hamster ovary cells, the usual cells for making antibodies.

| Force and time | Situation | Label |
|---|---|---|
| 60 g, 5 min | CHO in 24-well **microwell** plates, plate centrifuge, medium exchange | `published` [S8] |
| 100 g, 5-10 min | CHO suspension, medium renewal and harvest | `published` [S9] |
| 200 g, 5 min | ExpiCHO cells, pellet and discard medium | `published` [S10] |
| 300 g, 7 min | CHO, shake tubes, complete medium exchange every day | `published` [S11] |

**Suggested default: 200 g, 5 min, acceleration 0.5, deceleration 0.5** (`estimate`, the middle of the list). Do not go below 30 g: see fault F04.

## 4. Physical facts

| Fact | Value | Label and source |
|---|---|---|
| Height | 381 mm | `published` [S1] |
| Width × depth | 406 × 406 mm. The maker writes "H x W x L". The body is round, about 406 mm across. Whether cables and side vents are included is not stated | `published` [S1] |
| Weight, empty | 43 kg (94 lb) | `published` [S1] |
| Capacity | 2 plates or racks, SBS footprint | `published` [S1] |
| Maximum labware height | 65 mm | `published` [S1] |
| Maximum force | 3000 g = 4729 rpm | `published` [S1] |
| Minimum force accepted by the driver | 1 g; warning below 30 g | `code`, backend.py:472, 128 |
| Maximum mass per bucket | not found (maker page, brochures, reseller, PyLabRobot docs) | `not found` |
| Power | 120/240 VAC, 50/60 Hz | `published` [S1] |
| Current or watts | not found | `not found` |
| Compressed air | **required**, 70-135 psi (4.8-9.3 bar) | `code`, quoting the manual [S5]. The product page does not mention air |
| Air flow, tube size | not found | `not found` |
| Data connection | Ethernet, TCP port 1000, factory address 192.168.127.60 | `code`, microspin.py:46-50 |
| Free space around it | not found | `not found` |
| Noise, heat | not found | `not found` |
| Biological sealing | **none**. Do not spin hazardous, flammable or corrosive material | `code`, quoting the manual [S5] |

**PyLabRobot has the width wrong.** `microspin.py:25-27` uses 381 wide × 406.4 deep × 381 high. The maker gives 406 × 406 × 381. Our `equipment.json` is right.

**Will the 24 deep-well plate survive?** The Axygen P-DW-10ML-24-C is 44.24 mm tall (`code`, `pylabrobot/resources/corning/axygen/plates.py:32`). Corning's page gives no force limit. Similar 10 mL plates are sold for up to 4000 g (`reseller` [S12] [S13]). At 100-300 g there is a wide margin. The machine's own limit for our load above that is unknown, because the mass limit per bucket is unknown. **Do not simulate our filled plates above 1000 g as if it were proven** (`estimate`).

**Safety interlocks.**

- The door closes and locks before a spin. The firmware refuses to spin with the door open (`code`, backend.py:27).
- The machine must be homed before `open` or `spin` (`code`, backend.py:24, 534-542).
- After an abort, from software or from the front-panel button, motion stays blocked until `clearbuttonabort` (`code`, backend.py:564-567).
- After an imbalance abort, manual §7.2 asks for a new `home` (`code`, backend.py:540).
- An opened door during rotation was not tested by anybody we can cite.

## 5. Where a robot hands over a plate

| Item | Value | Label |
|---|---|---|
| Hand-over point | the seat of the presented bucket, at the front opening | `measured`, videos [S6] [S7] |
| Orientation | long side of the plate faces the front, left to right | `measured`, videos |
| How the maker's arm grips | two fingers on the **short** sides, plate about level | `measured`, videos |
| Opening width | 174 mm outside, 167 mm between the inner walls | `measured` (±3), corrected 2026-12-27, [model notes](../../../src/plr_models/microspin/NOTES.md) |
| Height of the lower edge of the opening | 256 mm above the base. **A black lip behind it stands at 260 mm** | `measured` (±2), corrected 2026-12-27, same |
| Height of the seat | **252 mm**, 129 below the top of the cover. So the seat lies 8 mm **below** the lip. Up to 263 above the table if the published 381 mm leaves out part of the feet | `measured` (±1.5), corrected 2026-12-27, same |
| Seat centre, distance from the front of the body | **130 mm** | `measured` (±4), corrected 2026-12-27, same. The 3D file of PR 1484 (77.5 mm) is wrong |
| Plate height limit | 65 mm | `published` [S1] |
| Lid | not stated by the maker. **Take a loose lid off**: it adds height and mass and nothing holds it | `estimate` |
| Exact coordinates | not found. On a real machine the arm must be taught | `not found` |

**Way in and out** (2026-12-27, [model notes](../../../src/plr_models/microspin/NOTES.md)): level, with the underside of plate and fingers at 264 mm or more; at the seat centre straight down; the same way back. Straight
fingers cannot hold a flat plate (14 mm) on the seat: they would stand in the lip. Fingers that hang below the hand can.

How the first estimates (170, 245 and 75-115 mm) were made, before the measurement. In the maker's render of the open machine, the opening takes 36 % of the body height, about 135 mm of 381. Its two edges are about 50° apart on a 203 mm radius, which gives about 170 mm. In the front video the plate (127.76 mm) gives a scale for the opening of 150-170 mm.

**Which way in?**

- **From the front:** a SCARA arm (an arm that moves in a flat plane, such as the PF400) pushes the plate in level, then lowers it. The maker's video shows this [S6].
- **From the top:** an arm that comes straight down. The maker's "top" video still shows a SCARA arm that comes from the front, over the edge, and then down [S7].
- **For our PF400: use the front.** The gripper must hold the short sides, or a turning station is needed first. Check this against the PF400 report.
- **Hamilton iSWAP:** not verified. The machine would have to stand inside the reach of the gripper beside the deck. The working height of 252 mm and the walls of the opening make this doubtful (`estimate`).

The two buckets use the **same** hand-over point. Load bucket 1, send `open 2`, load bucket 2. The arm must be out of the opening before every `open`, `home` and `spin`, because the door and rotor move. **No software check exists for this.**

In PyLabRobot both buckets sit at coordinate (0, 0, 0) with height 0 (`centrifuge.py:116-135`, marked TODO). An arm command to `cf.bucket1` therefore goes to the machine's corner until we set the locations ourselves.

## 6. How it communicates

### Transport

The driver opens a plain TCP connection. The call is `asyncio.open_connection` in `pylabrobot/io/socket.py:86`. The `Socket` is created in backend.py:160 and opened in backend.py:180. **A separate process can stand there with no change to the driver**: give its host and port to `MicroSpin(...)`. We proved this in section 9.

### Message format

ASCII text. The command ends with CR LF (`\r\n`). Every reply line ends with CR LF.

```
>>> spin 200 50 50 300
<<< ACK! spin 200 50 50 300 10         accepted; 10 is the command number
<<< (data lines, only for some commands)
<<< OK! spin 200 50 50 300 10          finished
```

The last line starts with `OK!`, `ERROR!` or `ABORTED!`. Before `ERROR!` the machine writes error lines:

```
Error 1: (12:12:27) -12: device is not homed
         time       code  text
```

These lines are the **stored error list, up to 10 entries**, not only the new error (`code`, mock_server.py:64-67). Old errors appear again. In the mock the newest is last. The sister driver for HighRes plate stores also says the last line is "generally the most pertinent" (`code`, main `high_res/sample_storage/driver/errors.py`).

### Message catalogue

"Recorded" means the PyLabRobot author states that the text was captured from a real machine (mock_server.py:41-44). Nobody else has confirmed it.

| Driver call | Bytes sent | Data lines before `OK!` | Origin of the reply |
|---|---|---|---|
| `home()` | `home\r\n` | none | format recorded |
| `is_homed()` | `hss\r\n` | `homed` or `not homed` | `code`, from parser and docstring |
| `go_to_bucket1()` | `open 1\r\n` | none | format recorded |
| `go_to_bucket2()` | `open 2\r\n` | none | format recorded |
| `spin(g=200, duration=300)` | `spin 200 50 50 300\r\n` | none. Order: g, acceleration %, deceleration %, seconds | recorded, including a real 5 s spin at 300 g [S14] |
| `request_status()` | `status\r\n` | `Spindle Position: 1958` and `Door Position: -457` | docs example [S5] |
| `abort()` | `abort\r\n` | `Issue the "clearbuttonabort" (cba) command to re-enable the machine` | recorded |
| `clear_button_abort()` | `clearbuttonabort\r\n` | none | format recorded |
| `request_errors(10)` | `errors 10\r\n` | `Error N: (HH:MM:SS) code: text` | format recorded |
| `request_version()` | `version\r\n` | nine `name: value` lines | layout recorded, serial number replaced |

Behaviour that matters:

- `abort` and `clearbuttonabort` answer **immediately**. They do not mean "the rotor has stopped".
- `status` answers only when the rotor **has** stopped. Use it as the "is it safe" question.
- `hss` answers at once, even during motion (`code`, mock_server.py:551).
- `status` has **no** speed, no state word, no door word and no plate information.

### Error codes

| Code | Text | Origin |
|---|---|---|
| -12 | `Command "x" not recognized!`, `Abnormal number of parameters (n) for command "x".  Min: a, Max: b` | in the mock, described as firmware behaviour (`code`) |
| -12 | `device is not homed` | exact text **inferred**. The driver docs say only that commands fail with "not homed" errors (backend.py:537) |
| imbalance, door, air, motor | **not found** | the manual (1058675) is not public |
| 13 | `Unable to close all doors` | **sister machine only.** Recorded on a HighRes SteriStore when `home` failed without air (main `high_res/sample_storage/tests/driver_tests.py:22, 73-78`). It shows the family style. It is not proof for the MicroSpin |

## 7. PyLabRobot

Only the older "legacy" interface exists: `pylabrobot.legacy.centrifuge`. `pylabrobot.centrifuge` still works with a deprecation warning.

```python
MicroSpin(name, host, port=1000, timeout=30.0, backend=None) -> Centrifuge
MicroSpinBackend(host, port=1000, timeout=30.0)
```

**On the `Centrifuge` object (`cf`)**

| Method | What it does here |
|---|---|
| `setup()`, `stop()` | open and close the TCP connection. `setup()` does **not** home |
| `go_to_bucket1()`, `go_to_bucket2()` | turn, lock, open the door |
| `spin(g, duration, acceleration=0.5, deceleration=0.5)` | closes the door and spins. Returns when the rotor has stopped |
| `open_door()`, `close_door()`, `lock_door()`, `unlock_door()`, `lock_bucket()`, `unlock_bucket()` | always raise `NotImplementedError` (backend.py:325-415) |
| `at_bucket`, `door_open` | memory of the program, not a reading of the machine. **`door_open` stays `False` for ever** on this machine |
| `bucket1`, `bucket2` | plate holders. Nothing checks height, mass or balance |

**On `cf.backend`**

| Method | Default time limit |
|---|---|
| `home()` | 120 s |
| `is_homed() -> bool` | 30 s |
| `abort(*, timeout=None)` | 180 s |
| `clear_button_abort()` | 30 s |
| `reset(*, abort_timeout=None, settle_timeout=None, swallow_abort_errors=True, wait_for_settle=True)` | abort + clear + wait for stop |
| `request_status(*, timeout=None) -> dict` | 30 s |
| `wait_for_spindle_stopped(*, timeout=1800.0, poll_interval=60.0) -> dict` | 1800 s |
| `request_version() -> dict`, `request_errors(n=10) -> list` | 30 s |
| `send_command(command, *, timeout=None) -> list` | 30 s |
| `spin(...)` | hold time + 180 s |
| `go_to_bucket1/2()` | 60 s |

**Verified minimal example** (run against the mock on port 10001):

```python
import asyncio
from pylabrobot.legacy.centrifuge import MicroSpin

async def main():
    cf = MicroSpin("microspin", host="127.0.0.1", port=10001)
    await cf.setup()
    if not await cf.backend.is_homed():
        await cf.backend.home()
    await cf.go_to_bucket1()      # arm loads plate 1, then leaves
    await cf.go_to_bucket2()      # arm loads the counterweight, then leaves
    await cf.spin(g=200, duration=300, acceleration=0.5, deceleration=0.5)
    await cf.go_to_bucket1()      # arm takes plate 1
    await cf.stop()

asyncio.run(main())
```

**Installed against main:** the whole `legacy/centrifuge` folder and `io/socket.py` are identical. **Pull requests:** [#1047](https://github.com/PyLabRobot/pylabrobot/pull/1047) (driver and mock) and [#1103](https://github.com/PyLabRobot/pylabrobot/pull/1103) (docs) are merged. [#1484](https://github.com/PyLabRobot/pylabrobot/pull/1484) is open and adds the 3D file. The MicroSpin guide of #1047 is no longer in the docs of main; read it with `git show 50f08a479:docs/user_guide/01_material-handling/centrifuge/highres_microspin.ipynb`.

**Evidence from real hardware:** one spin, 300 g for 5 s, and tests of slow braking. The author wrote this in #1047. After that test the network layer was rewritten; the thread shows no second hardware test.

### Driver problems we found by running it

These are `measured`: a script counted what the server received (section 9).

| Situation | What happens |
|---|---|
| Task A runs `spin()`, task B calls `abort()` on the same object | B waits for the lock. The server receives `abort` only **after** the spin has finished |
| The spin task is cancelled or times out, then `abort()` on the same object | The driver first waits for the missing reply of the spin. `abort` is **never sent**. After the time limit: `TimeoutError` |
| `reset()` on the same object after a stuck spin | same: nothing is sent, `TimeoutError` |
| `stop()` during a spin | waits until the spin ends |
| `stop()` + `setup()` + `reset()` on the same object | still fails. The counter of missing replies (`_pending_terminator_count`, backend.py:173) is not cleared by `setup()` |
| **A new `MicroSpin` object**, then `reset()` | **works**: `abort`, `clearbuttonabort`, `status` arrive at once |

So the recovery text in backend.py:450-452 cannot work on the connection that hangs. Whether the real machine accepts a second client during a spin is not confirmed; it has `whoami` ("client number"), which suggests several clients (`estimate`).

**Rule for our program:** keep a second `MicroSpin` object only for emergencies. After any timeout, throw the old object away.

## 8. States, timing and failures

### State machine

| State | Allowed | Goes to | Refused |
|---|---|---|---|
| OFF | power on | NOT_HOMED | everything (no connection) |
| NOT_HOMED | `home`, `hss`, `status`, `errors`, `version` | HOMING | `open`, `spin`: `ERROR!` |
| HOMING | `abort`, `hss` | READY_CLOSED | other motion: not found, treat as waiting |
| READY_CLOSED | `open n`, `spin`, `home` | PRESENTING, ACCELERATING, HOMING | |
| PRESENTING | `abort`, `hss` | OPEN_AT_1 or OPEN_AT_2 | |
| OPEN_AT_1 / OPEN_AT_2 | arm may enter; `open n`, `spin`, `home` | PRESENTING, ACCELERATING, HOMING | |
| ACCELERATING → HOLD → BRAKING | `abort`, `hss`; `status` waits | READY_CLOSED | door is locked |
| COASTING (after abort) | `clearbuttonabort`, `hss`; `status` waits | ABORT_LATCHED | motion: `ABORTED!` |
| ABORT_LATCHED | `clearbuttonabort` | READY_CLOSED or NOT_HOMED | motion: `ABORTED!` at once, no error line |
| FAULT (imbalance) | `errors`, `clearbuttonabort`, then `home` | NOT_HOMED | `open`, `spin` |

### Timing

| Action | Time | Label |
|---|---|---|
| Door slides open or closed | about 0.7 s (corrected 2026-12-27) | `measured` in the videos at 10 frames/s, if they play at real speed |
| `open n` complete (turn, lock, door) | not found. Placeholder 4 s | `estimate`: under the driver limit of 60 s |
| `home` | not found. Placeholder 15 s | `estimate`: under the driver limit of 120 s |
| Brake, 1000 g, 20 % | about 7 min | `code`, tested on the real machine, backend.py:129-133 |
| Brake, 1000 g, 10 % | over 17 min in one test, over 30 min without an end in another | `code`, backend.py:134-138, 667-669 |
| Real test spin, 300 g for 5 s | total time not written down | [S14] |
| Acceleration | not found. Placeholder 65 rpm/s at 100 % | `estimate`, a free choice |
| Brake rate | placeholder 32.5 rpm/s at 100 % | `estimate`: 2730 rpm / 420 s at 20 %, scaled to 100 % |

The real brake has **two rates**: fast above 300 g and slow below (setting `CENTRIFUGE_DECEL_THRESHOLD_G`, `code`, backend.py:434-436). The rates are not known, so our straight line is a simplification. With it (`estimate`):

| Brake time (s) | 100 % | 50 % | 40 % | 20 % |
|---|---|---|---|---|
| from 200 g | 38 | 75 | 94 | 188 |
| from 300 g | 46 | 92 | 115 | 230 |
| from 1000 g | 84 | 168 | 210 | 420 |

One medium-exchange spin at 200 g for 5 min, 50 % / 50 %: 38 s up + 300 s + 75 s down = **about 7 min** (`estimate`). Add two `open` commands and arm moves on each side.

**Trap: the driver's time limit is hold time + 180 s.** `spin(g=1000, duration=10, deceleration=0.2)` needs about 7 minutes to brake. The driver raises `TimeoutError` after 190 s although the machine is healthy.

### Fault catalogue

"Aborted" is `MicroSpinAbortedError` (raised at backend.py:285). It is a subclass of `MicroSpinError` (backend.py:286). `ConnectionError` is raised at backend.py:200. Command time limits come from backend.py:227.

| ID | Fault and cause | What the machine sends | What PyLabRobot does | Kind | What an operator sees; how to tell it apart | Recovery |
|---|---|---|---|---|---|---|
| F01 | **Not homed**: power was cycled, or an imbalance stop | `Error n: (time) code: ...not homed...`, `ERROR!`. Exact text inferred | `MicroSpinError` | loud | `is_homed()` is `False` | `home()` |
| F02 | **Imbalance**: missing or lighter counterweight, wrong volume, plate not seated | code and text `not found`. The docs call it both "imbalance trip" and "imbalance abort", so `ERROR!` or `ABORTED!` | `MicroSpinError` or its subclass | loud | shaking, stops early while speeding up; not homed afterwards | wait for stop, clear, `open`, check both plates, balance, `home`, spin again |
| F03 | **Small imbalance**, below the trip level | nothing special, `OK!` | nothing | silent | more noise and vibration; poor pellet | weigh both plates before the spin |
| F04 | **Rotor stop not detected**: spin below about 30 g, sensor does not latch | `ACK!`, then nothing | `UserWarning` before the spin; `TimeoutError` after hold + 180 s | no answer | rotor is still, door locked. `hss` still answers from a new connection | new object, `reset()`; if it fails, power cycle, `home()` |
| F05 | **Brake too gentle**: deceleration under 40 % | `ACK!`, a long wait, then `OK!` | `UserWarning`; perhaps `TimeoutError` on a healthy machine | no answer, then OK | rotor is **still turning**. This separates it from F04 | wait with `wait_for_spindle_stopped()` on a new object; use at least 50 % |
| F06 | **Abort latched**: somebody pressed the front button, or the program aborted | `ACK!` then `ABORTED!` at once, no error line | Aborted | loud | every motion fails immediately; `hss` works | find out why, `clear_button_abort()`, check home, continue |
| F07 | **Aborted during a spin** | `ABORTED!` for the spin. The rotor still turns | Aborted | loud | comes in the middle of a spin, not at the start | wait with `status`, clear, spin the full time again |
| F08 | **Door blocked**: arm, plate edge or tube in the way | code and text `not found` | `MicroSpinError` expected | loud | stops before the rotor turns; door half open | remove the arm, inspect plate, `home()` |
| F09 | **No or low compressed air**: door lock and nest lock do not move | code and text `not found`. Sister machine: `13: Unable to close all doors` | `MicroSpinError` expected | loud | also fails at `home`; other air users fail too | restore 70-135 psi, `home()` |
| F10 | **Plate missing**: arm dropped it or never placed it | nothing, `OK!` (no plate sensor known) | nothing | silent; may turn into F02 | empty bucket when it opens; gripper closes on nothing | find the plate, clean; use the gripper's own grip check |
| F11 | **Plate not seated**: one corner is on the edge | nothing at loading | nothing | silent, then F02 or a broken plate | plate is tilted; spill after the spin | stop, clean, teach the position again |
| F12 | **Wrong bucket**: the program and the machine disagree | `OK!` | nothing | silent | wrong barcode comes out; volumes do not match | read the barcode after unloading |
| F13 | **Pellet disturbed by hard braking** | `OK!` | nothing | silent | cloudy liquid above the cells; many cells in the waste; lower count later | spin again with a softer brake before taking liquid off |
| F14 | **Weak pellet**: g or time too low, or minutes given where seconds are needed (`duration=5`) | `OK!` | nothing | silent | same look as F13, but the spin was short. Check the log | spin again with correct values |
| F15 | **Leaking plate or loose membrane** | `OK!` | nothing | silent, later F02 | wet bucket, low volumes, less mass | discard plate, clean the chamber (it is not bio-sealed) |
| F16 | **Connection closed during a spin** (controller restarted) | end of the TCP stream | `ConnectionError: MicroSpin closed the connection` | loud | error comes at once. The rotor may still turn | new object, `status` to wait for stop, `is_homed()` |
| F17 | **Cable out during a spin** | nothing at all | `TimeoutError` after hold + 180 s | no answer | ping fails. This separates it from F04 and F05 | repair network, new object, `status`. The spin probably finished |
| F18 | **Old error shown again**: the stored list is sent with each new error | several `Error n:` lines | `MicroSpinError` with old and new lines | loud, but misleading | first line may be hours old; look at the times | read the last line |
| F19 | **Cells sat too long** as a pellet, because of a queue or a slow brake | `OK!` | nothing | silent | lower viability next day | deadline in the scheduler |

**Faults the driver cannot detect at all:** F03, F10, F11, F12, F13, F14, F15, F19. It can also not see that the arm is inside the opening. To detect them, use other machines: gripper check, barcode reader, scale, pipetting pressure, cell image.

**How to tell the three "no answer" faults apart:** ping the machine. No ping: F17. Ping works: open a new connection and send `hss`. Then look at the rotor: turning is F05, still is F04. A 10 s wait on `status` alone cannot separate F04 from F05.

## 9. Simulating it

### What we ran

The shipped mock ran as **its own process**. The real installed driver connected over TCP. A small relay between them recorded both directions. The 73 shipped MicroSpin tests also pass here (`python -m unittest`, 6.6 s).

```
$ python -m pylabrobot.legacy.centrifuge.highres.mock_server --port 10001
MicroSpin mock listening on 127.0.0.1:10001 (Ctrl-C to stop)
```

Transcript, shortened. Times in seconds:

```
  0.344 >>> hss
  0.344 <<< ACK! hss 1
  0.344 <<< not homed
  0.344 <<< OK! hss 1
  0.344 >>> spin 200 50 50 300
  0.344 <<< ACK! spin 200 50 50 300 2
  0.344 <<< Error 1: (12:12:27) -12: device is not homed
  0.344 <<< ERROR! spin 200 50 50 300 2                 -> MicroSpinError
  0.344 >>> home
  0.344 <<< ACK! home 3
  0.406 <<< OK! home 3
  0.406 >>> status
  0.406 <<< ACK! status 5
  0.406 <<< Spindle Position: 1958
  0.406 <<< Door Position: -258
  0.406 <<< OK! status 5
  0.406 >>> open 1
  0.406 <<< ACK! open 1 7
  0.469 <<< OK! open 1 7                                (status now: door 19242)
  0.469 >>> open 2
  0.469 <<< ACK! open 2 9
  0.531 <<< OK! open 2 9
  0.531 >>> spin 200 50 50 300
  0.531 <<< ACK! spin 200 50 50 300 10
  2.063 <<< OK! spin 200 50 50 300 10                   a "300 s" spin took 1.5 s
  2.063 >>> spin 1000 50 50 600
  2.063 <<< ACK! spin 1000 50 50 600 12
  2.578 >>> abort                                       from a SECOND connection
  2.578 <<< ACK! abort 13
  2.578 <<< ABORTED! spin 1000 50 50 600 12             -> MicroSpinAbortedError
  2.578 <<< Issue the "clearbuttonabort" (cba) command to re-enable the machine
  2.578 <<< OK! abort 13
  2.578 >>> home
  2.578 <<< ACK! home 14
  2.578 <<< ABORTED! home 14                            the latch is set
  2.578 >>> clearbuttonabort
  2.578 <<< ACK! clearbuttonabort 15
  2.578 <<< OK! clearbuttonabort 15
  2.578 >>> hss  ...  homed                             still homed after an abort
  (reset() = abort, clearbuttonabort, status: all OK, returned the status)
  7.594 >>> spin 1000 50 50 600                         mock process killed after 0.5 s
        ConnectionError: MicroSpin closed the connection
```

### What the shipped mock models

- All 16 public commands and their short names; the ACK / data / end format; a rising command number.
- Home state, abort latch, `ABORTED!`, stored error list.
- `status` waits for motion; `hss` does not.
- Wrong command, wrong number of parameters, g outside 1-3000, bucket other than 1 or 2.
- A stuck-rotor switch.

### What it gets wrong or leaves out

All `measured` or `code` (mock_server.py).

| Topic | The mock | Needed |
|---|---|---|
| Spin time | hold time × 0.005; ramps and brake ignored (line 669) | real ramps with one speed factor for the simulation |
| `home`, `open` | 0.05 s | seconds |
| Rotor after abort | "stopped" at once | keeps turning; `status` waits |
| Imbalance | absent | mass per bucket |
| Plate presence, plate height, seating | absent | hidden truth, never sent on the wire |
| Door | one number, jumps. No lock, no "blocked" | door motion, lock, block, air |
| Wrong bucket | `at_bucket` exists, but the spindle reads 1958 for both buckets | two positions half a turn apart |
| Second client | may `open` the door **during a 3000 g spin**; the mock says `OK!` with the door open and the rotor spinning | refuse or wait |
| Home after imbalance | not modelled | home state lost |
| Acceleration and brake values | not checked: 0 and 200 accepted | 0-100 check |
| Order of checks | `spin` looks at home before the latch; `open` the other way round | one order |
| `disconnect` | says `OK!` and stays connected | close |
| `whoami` | returns the command number | client number |
| `commandstat` | always an error | command history |
| `errors 0` | returns everything | nothing |
| `errors abc` | replies with an "internal mock crash" line (from the code path) | parameter error |
| Lost connection, silent network, late reply | absent | needed for F16, F17 |
| Real-looking serial | `HRB-MOCK-0000001`, version `MS-1.3.3-mock` | keep. It shows honestly that it is a simulation |

### The built-in stuck-rotor fault

Trigger: `server.state.simulate_low_g_hang = True`. It has no wire command and no command-line option, so **it cannot be switched on in a separate process** as shipped. It also differs from the real fault:

| | Real machine (as documented) | Shipped mock (`measured`) |
|---|---|---|
| `spin` | no `OK!` ever | **`OK!` comes normally** |
| next `status` | no answer | no answer |
| depends on g | yes, below about 30 g | no, any g; `home` and `open` trigger it too |
| `abort` + `clearbuttonabort` | documented as the way out | does not free `status` |
| switch the flag off | - | `status` still hangs until a new `home` or other motion ends |

So in the mock the hang appears **one command later** than in reality. Our version must hold back the `OK!` of the spin.

### Is subclassing enough? Yes, with three rules

We proved it with a throwaway subclass and the unmodified driver:

```
1. healthy, two balanced plates
  spin 300 g 300 s, brake 50 %: None [512 simulated s]
2. client cancelled, new client asks status while the rotor is still turning
  rotor rpm in mock 2730
  reset on new object: {...} [129 simulated s]      rotor rpm 0
3. imbalance: one filled plate, empty partner
  spin: MicroSpinError: ... Error 1: (12:17:22) 9002: SIM: imbalance [20 simulated s]
  homed?: False
4. rotor stop not detected
  spin with own deadline: TimeoutError
```

(512 s and not 438 s: one-second steps and Windows timer rounding at 60 times speed.)

1. **Register handlers again.** The mock calls functions from the class dictionary `_handlers` (line 699). Only overriding `_h_spin` has **no effect**. We tested this: the old code ran. Write `_handlers = {**MicroSpinMockServer._handlers, "spin": _h_spin, ...}` in the subclass.
2. **Replace `_begin_motion`** or do not use it. Its `finally` marks the rotor as stopped immediately after an abort.
3. **Extend `MockState`** with a dataclass subclass and pass it as `state=`. Write our own `main()` for options and faults.

Wrapping (a relay in front of the mock) is good only for network faults: late, cut or missing replies. It cannot know mass or rotor speed. **Use the subclass for the machine and a small relay layer for F16 and F17.** Each client is served one command at a time, so a second command on one connection waits; keep this until the real behaviour is known.

### Design for the stand-in

**Process:** `python -m <our package>.microspin --port 10001 --seed 7 --speed 60 --fault F02@spin:2`. The port for the driver speaks only the machine's protocol. A **second port** is for the simulation: the arm says "plate P placed in the open bucket", the 3D view reads the pose, the teacher sets faults. The driver must never use it. This keeps "machines never talk to each other" true.

**State to hold**

| Field | Changed by |
|---|---|
| `homed`, `abort_latched`, `errors`, `next_command_id` | commands |
| `rpm`, `rotor_angle`, `phase` | clock |
| `door` 0-1, `door_locked`, `nest_locked`, `air_ok` | `open`, `spin`, `home`, faults |
| `bucket[1]`, `bucket[2]`: plate id, mass, height, seated, leaking | simulation port only |
| `stop_sensor_ok`, `network` | faults |
| `log`: g × time received, brake used, minutes as a pellet | clock; read by the cell model |
| `sealed_answer`: chosen faults and seed | program start |

**Command effects**

| Command | Steps |
|---|---|
| `home` | refuse if latched; close door; turn slowly to zero; `homed = True` |
| `open n` | refuse if latched or not homed; unlock nest; turn to n (positions 4096 counts apart if 8192 counts = one turn, which is itself a guess from line 681); lock nest; slide door 0.7 s |
| `spin g a d t` | check values; close and lock door; speed up; check balance; hold; brake; wait for sensor; `OK!` |
| `abort` | set latch at once; answer at once; rotor slows down on its own |
| `status` | wait until `rpm == 0` **and** the sensor is good |

**Balance rule** (`estimate`): stop if the mass difference is above 75 g at any speed, or above 15 g at 3000 g, with a straight line between. Trip at about 400 rpm. The real trip rule is not known.

**Pellet rule** (`estimate`): needs the cell model. Give it `g × seconds` and the brake percentage. Below about 60 g × 300 s the pellet is weak. A brake near 100 % lifts part of it. Keep these numbers in a settings file and mark them as teaching values.

**Unknown messages.** For F02, F08 and F09 the real text is not known. Do not make it look real. Send a clearly marked text such as `SIM-UNVERIFIED: imbalance` with a code outside the known range, and keep the texts in one file, so they can be replaced when the manual is available.

**Time.** The driver's limits run in **real** time. At 60 times speed, a stuck spin of 300 s still blocks the driver for 480 real seconds. Wrap each call: `asyncio.wait_for(cf.spin(...), limit / speed)`. Afterwards use a **new** object. Catch both `asyncio.TimeoutError` and `TimeoutError`; they are different classes in Python 3.10.

**Known faults:** F01, F02, F04-F09, F16, F17 are set by name and by "nth command". **Hidden faults:** choose from all, with a seed. Write the answer to a sealed file. Do not put fault names in the console output or the error text.

**Tests to write first:** override really runs; `status` waits during coasting; second client cannot open the door while spinning; filled plate against empty bucket stops; two equal plates pass; same seed gives the same faults.

## 10. 3D model

File: `pylabrobot/legacy/centrifuge/highres/resource_model/HighRes Biosolutions MicroSpin.glb` in branch `pr-1484` (commit d0f554fa6). 25,612 bytes. The repository licence is MIT; no separate licence for the model was found. Compressed with Draco, so the viewer needs a Draco decoder.

`measured`:

| Item | Value |
|---|---|
| Size | 406 wide × 406.2 deep × 381 high mm |
| Units, axes | metres; **Z is up**, front is at small Y (glTF files normally have Y up) |
| Origin | front, bottom, left corner of PyLabRobot's 381 mm box. The body runs from X = -12.5 to 393.5 mm |
| Meshes | brand text, lower housing, rotor arm, front vents, buckets |
| Buckets | both in one mesh; seats centred at Y = 77.5 and 231.7 mm; Z = 257-307 mm |
| Joint nodes | `JOINT_Centrifuge access door` and `JOINT_Two-bucket rotor` are **empty**: no mesh and no children. Turning them moves nothing |
| Door | not a separate part. It is inside the housing mesh |
| Note in the file | "Representative motion; travel/pivot not manufacturer verified" |

**Not good enough.** It shows a square box with a lid that tips up around a horizontal hinge. The real machine is a cylinder with a door that slides around a vertical axis [S4] [S6] [S7].

### Build it from simple shapes

**Corrected on 2026-12-27.** The model in `src/plr_models/microspin` replaces this table; its numbers are `measured` ([model notes](../../../src/plr_models/microspin/NOTES.md)). Body 400 mm across, the side vents make it 406; opening 81° wide
from 256 mm up; the door opens by 147°, not 60°; bucket pins 70 mm from the axis, 298 mm high; plate seat at 252 mm, 70 mm in front of the axis.

Origin: centre of the base, on the floor. X to the right, Y to the back, Z up. The front is at Y = -203. "Real" sizes are the outer size and R; the rest are estimates from the maker's pictures.

| Part | Shape, mm | Parent, motion | Label |
|---|---|---|---|
| Base ring, dark blue | cylinder, diameter 406, Z 0-60 | fixed | `estimate` |
| Body, white | hollow cylinder, diameter 406, wall 3, Z 60-373. Cut-out 81° wide at the front, from Z 256 up | fixed | diameter `published`, cut-out `measured` |
| Top, dark blue | disc, diameter 406, Z 373-381. Cut-out 170 wide at the front, narrower towards the centre, about 160 deep | fixed | `estimate` |
| Chamber, black | hollow cylinder, diameter about 330, Z 150-365 | fixed | `estimate` |
| **Door**, white | curved plate, radius 195, 54° wide, Z 243-370, plus a flat top part to the centre | turns about the **vertical centre axis**, 0° closed to 147° (±3) open, 0.7 s | motion `published` [S4], angle `measured` |
| **Rotor** | arm 180 × 40 × 20 at Z about 320, with a hub | turns about the vertical centre axis | `estimate` |
| **Bucket 1, bucket 2** | U-shaped yoke and a floor plate 140 × 98 × 5 | child of the rotor; swings on a pin line parallel to the plate's long side; 0° at rest, 90° at speed | `estimate` |
| Plate seat | empty node on the bucket floor, centre, Z 252 | child of the bucket; the plate attaches here | `measured` |

At 90° the bucket floor should be 119.78 mm from the axis. This fits if R is the bucket floor. With tan(angle) = g, the bucket is already at 89° at 60 g.

Above about 60 rpm, draw a blurred disc and not the real rotation. The bucket is not visible anyway: the door is closed.

## 11. Open questions and what was not found

1. **The manual.** "MicroSpin User Manual", HighRes document 1058675, Rev C. Not public. It would settle most points below. The current brochure is behind a form: https://www.highres.com/microspin-brochure-download (not filled in).
2. Imbalance: message, code, trip level, and the speed where 75 g becomes 15 g.
3. Door-blocked and air-loss messages.
4. Maximum mass per bucket. **This decides whether two plates with 5 mL per well are allowed.**
5. Where R = 119.78 mm is measured.
6. Real times for `home`, `open`, speeding up, and the two brake rates.
7. Does the real machine accept a second TCP client during a spin? Does it read `abort` on the connection that waits for the spin?
8. Does it stay homed after a normal abort? The mock says yes.
9. Is there a plate sensor? We found none.
10. Exact hand-over coordinates, service clearance, electrical power, noise.
11. Empty mass of the 24 deep-well plate and its force limit from Corning.
12. The driver writer's reports are the only hardware evidence. Two of them differ on 10 % braking (over 17 min, and over 30 min without an end).

Searched without result: the maker's site and archived pages, Tekmatic, web search for the manual number, and the PyLabRobot repository.

## 12. Sources

All opened on 2026-12-26.

- [S1] HighRes product page and FAQ: https://www.highres.com/lab-instruments/microspin-centrifuge
- [S2] HighRes "Lab Essentials" brochure, Nov 2024: https://43688375.fs1.hubspotusercontent-na1.net/hubfs/43688375/PDF%20Content/HRB044%20Lab%20Essentials%20Brochure%20NOV24_SINGLE.pdf
- [S3] Early MicroSpin brochure, archived 2013: http://web.archive.org/web/20130916153326/http://www.highresbio.com/pdf/HighRes_Bio_MicroSpin.pdf
- [S4] Patent application US20140135197A1, granted as US9492828B2: https://patents.google.com/patent/US20140135197A1/en
- [S5] PyLabRobot MicroSpin guide, commit 50f08a479 in the local clone; it quotes the manual
- [S6] HighRes video, front loading: https://highresbio.com/hubfs/VD-DIG-230815-01_RevA%20(MicroSpin%20Front%20Load-Unload)%20.mp4
- [S7] HighRes video, top loading: https://highresbio.com/hubfs/VD-DIG-230815-02_RevA%20(MicroSpin%20Top%20Load-Unload).mp4
- Render used for the opening estimates: https://highresbio.com/hubfs/2024%20Site%20Images/Alt%20Content/AP-MicroSpin%20(Door%20Open)%20-%20alt.webp
- [S8] Tregidgo and others, Biochem. Eng. J. 195 (2023) 108906: https://discovery.ucl.ac.uk/10167967/1/1-s2.0-S1369703X23001018-main.pdf
- [S9] Thermo Fisher, CD CHO Medium guide MAN0007311: https://documents.thermofisher.com/TFS-Assets/LSG/manuals/MAN0007311_CD_CHO_Medium_UG.pdf
- [S10] Thermo Fisher, ExpiCHO stable cell line bulletin MAN0017764: https://assets.thermofisher.com/TFS-Assets/LSG/manuals/MAN0017764_CreatScaleup_StableCellExpiCHO_UB.pdf
- [S11] Mayrhofer and others, 2021, shake-tube perfusion: https://kuhner.com/wAssets/docs/download/Publikationen/Nicht-schwenkbare-Halter/J-of-Chemical-Tech-Biotech-2021-Mayrhofer-Shake-tube-perfusion-cell-cultures-are-suitable-tools-for-the-prediction.pdf
- [S12] 24-well 10.4 mL plate, 4000 g: https://www.cplabsafety.com/10-4ml-24-well-deep-well-plate-u-bottom-square-well-sterile-5-per-pack-50-per-case/nst-504362
- [S13] 24-well 10 mL plate, 4000 g: https://galacticslabs.com/product/10ml-deep-24-well-plates-square-well-u-bottom/
- [S14] Pull request 1047 and its comments: https://github.com/PyLabRobot/pylabrobot/pull/1047
- Reseller page that repeats 75 g, 65 mm and the size: https://tekmatic.com/product/highres-bio-microspin/
- Corning plate page (no force limit given): https://ecatalog.corning.com/life-sciences/b2b/US/en/Genomics-&-Molecular-Biology/Automation-Consumables/Deep-Well-Plate/Axygen%C2%AE-Deep-Well-and-Assay-Plates/p/P-DW-10ML-24-C

Pictures, videos and PDFs belong to their owners. They are linked here, not copied.
