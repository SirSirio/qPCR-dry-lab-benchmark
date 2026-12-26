# Mock servers and faults: the part all machines share

Snapshot: 2026-12-26. Code is named "installed" (PyLabRobot 1.0.0b1 in this project) or "main" (main d176232, 2026-12-24).
Labels: `published`, `code`, `measured` (we ran it), `estimate` (our reasoning), `not found`.
Code paths without a prefix are inside the `pylabrobot` package.

**Words used here**

- **Mock server:** a separate program that answers like the machine, in the machine's own messages.
- **Driver:** the PyLabRobot code that writes those messages and reads the answers.
- **Seam:** the place where we can swap the real machine for the mock.
- **Proxy:** a small program between driver and machine. It passes messages on, and it can change, delay or drop them.
- **Seed:** a number that starts the random generator. The same seed gives the same run again.

## 1. In short

- **It works.** The installed, unmodified MicroSpin driver ran against PyLabRobot's own mock in another process, through our proxy. We showed a loud fault, a silent fault, a fault with no answer, and a cut connection (`measured`, section 7 and Appendix A).
- **Build:** one process per machine, one lab clock, one private "world" that knows where every plate really is, and one supervisor that starts and stops them all.
- **The seams are small.** MicroSpin needs only another address. Cytomat and Cytation need one line in the start script on Windows. The STAR takes a small connection object. The Cytation camera needs a stand-in object inside the program.
- **Time:** two weeks of lab time ran in 24.5 s, with real 300 s spins measured as 300-303 s (`measured`). The trick is to jump over the time when nothing happens.
- **Faults live in three layers:** the world (a plate is stuck), the machine (a sensor is wrong), the wire (an answer is lost). Put each fault in the layer where it really happens.
- **Biggest catch:** after a lost answer, the action may already be done. Never send the command again before you have asked the machine.
- **Second catch:** many bad faults are silent. The driver says "success". Only a second look finds them: a time check, a marker well, a balance, a barcode.

## 2. What exists in PyLabRobot

### Connection classes (`pylabrobot/io/`)

| Class | File, where it opens (installed) | Used by our machines | Notes |
|---|---|---|---|
| `Socket` (TCP) | `socket.py:84-92` | MicroSpin | Same file in main |
| `Serial` | `serial.py:244`, `serial.Serial(port=...)` | Cytomat; Cytation 5 on main | If you name the port, the search for ports is skipped (`serial.py:224-229`) |
| `USB` | `usb.py:432-492` | STAR | A USB error while reading is swallowed (`usb.py:227-229`). **A pulled cable looks like silence** |
| `FTDI` | `ftdi.py:300-336` | Cytation 5, installed | A special USB-to-serial chip. The class cannot be created without two extra packages (`ftdi.py:103-114`) |
| `HID`, `HTTP`, `http_serial`, `command_line`, `mdns`, `sila/` | same folder | none | Main adds `udp.py`, `canopen.py`, `http_server.py` |

All `code`. Differences that matter, installed to main: `Serial` now checks that all bytes were written; `USB` and `FTDI` changed too. `Socket`, capture and validation are the same.

### Recording and replay

- `start_capture()` and `stop_capture()` write all messages to a JSON file. `*Validator` classes play them back.
- Replay is strict: the same bytes in the same order, or an error. It has no state and no time. **It is not a mock server.**
- `validate()` defines the function that should swap the connections, but never calls it (`io/validation.py:26-44`, installed and main). So `validate()` alone swaps nothing. `Socket` is also missing from its list (`code`).
- **Good use for us:** a recording from a real machine is the best test data for a mock. Without one, many of our answers are only read out of the parser.

### Styles of simulator that already exist

| Style | Example | Is the real wire text used? | Separate process? |
|---|---|---|---|
| **Real TCP server** | `legacy/centrifuge/highres/mock_server.py`, `MicroSpinMockServer` | yes; answers come from a real device, says its author | **yes** |
| Methods replaced in Python | STAR `hamilton/star/driver/simulator.py`; on main also PreciseFlex and CLARIOstar | no | no |
| Messages built in the same process | Prep `prep/driver/simulator.py` (main) | yes | no |
| Replay of a recording | Biomek i7 `ReplayAceUSB` (main) | yes, recorded only | no |
| Small test servers | ziath and datapaq tests | yes, small part | could be |
| Print only | `CytomatChatterbox` | no | no |

**The first style is the one to copy.** The others skip the part we want to practise: messages, waiting, and lost answers.

## 3. Transports and the seam per machine

**The project environment today:** `pyserial`, `pyusb` and `pylibftdi` are not installed. So `CytomatBackend(...)` and `Cytation5(...)` stop with a `RuntimeError` when you create them (`measured`). The new environment needs `pyserial`.

| Machine | Real link | Seam on Windows | What changes for the real machine | State of the proof |
|---|---|---|---|---|
| **MicroSpin** | TCP | none needed | host and port | Full run, installed (`measured`) |
| **Cytomat** | serial | one line at start (below) | `COM3` instead of `socket://127.0.0.1:5701` | Link tested, installed and main (`measured`) |
| **Cytation 5, reader** | USB-serial | main: the same line. Installed: no `port` argument, so its connection object must be replaced | the port name, main only | First question answered, main (`measured`) |
| **Cytation 5, camera** | camera library (Aravis) | replace `reader.microscope.camera` by an object with the same methods. That object may fetch images from the mock over TCP | do not replace it | Not run: Aravis is not installed |
| **STAR** | USB | `STARDriver(io=our_object)`, an official argument (`hamilton/star/driver/master.py:119,144`) | leave `io` out | Link tested here, installed and main. The STAR report also ran start-up, tips, liquid and a plate move |

**Answer to "does only the address change?"** Yes for MicroSpin, Cytomat and the Cytation reader on main. No for the STAR (one constructor argument) and the camera (one object). Put these choices in **one file**, for example `machines.toml`, with one entry per machine. The workflow code never knows which one it got.

This is about the connection only. A mock that agrees with the driver does not prove that a real machine will behave the same.

### Serial: the one line

pyserial can open addresses such as `socket://127.0.0.1:5701`, but only through its function `serial_for_url()` ([pySerial docs](https://pyserial.readthedocs.io/en/latest/url_handlers.html), `published`). PyLabRobot calls `serial.Serial(...)`, so `socket://`, `rfc2217://` and `\\.\pipe\...` all fail with "could not open port" (`measured`, installed and main).

Use this, in the start script, before the driver is created:

```python
import types, serial, serial.tools.list_ports
import pylabrobot.io.serial as plr_serial
plr_serial.serial = types.SimpleNamespace(
    Serial=lambda port, **kw: serial.serial_for_url(port, **kw),
    SerialException=serial.SerialException, tools=serial.tools)
```

Tested (`measured`, installed and main): `socket://...` works, and `COM99` still gives the normal "file not found" error.

**Do not use the shorter form** `serial.Serial = lambda ...` for the whole program (it is in `cytomat.md`). It works for `socket://`, but a COM port then calls itself for ever: `RecursionError` (`measured`). The form in `plate-reader.md` changes only PyLabRobot's file, like ours, and is fine.

**Best long-term fix:** one word in PyLabRobot, `serial.Serial(` to `serial.serial_for_url(`. A real COM port goes through the same function. Then no line is needed.

Limits of `socket://` (`measured` or `code`): speed and control lines are ignored, so a wrong baud rate must be acted by the mock. A closed connection gives a clear `SerialException`. A real pulled serial cable may give only silence.

**Speed difference:** with the installed driver, or with the Cytomat type `C2C_450_SHAKE` on main, each question takes about 1.0 s, because it waits for 128 bytes. The newer path on main (tested with `C2C_425`) takes 0.02 s (`measured`). This is one more reason to use main and `C2C_450_LIN`.

### USB: why not a fake USB device

| Way | Verdict |
|---|---|
| **Replace the `io` object** | **Use this.** All message building, reply matching and error reading stay real |
| Fake USB device over the network ([usbip-win2](https://github.com/vadimgrn/usbip-win2)) | Needs a kernel driver and admin rights. Its own page advises a restore point (`published`) |
| Fake COM port pair (com0com) | The open-source driver is test-signed. Windows does not load it unless a security setting is switched off ([ReadMe copy](https://gitee.com/itas109/com0com), `published`). Windows wants signed kernel drivers ([Microsoft](https://learn.microsoft.com/en-us/windows-hardware/drivers/install/kernel-mode-code-signing-policy--windows-vista-and-later-), `published`) |
| Patch the driver | No. Then we test our own code, not the driver |

**Traps in the STAR seam:**

- The STAR driver reads from **its own thread**. PyLabRobot's `Socket` object cannot be used there. The reader thread dies with "attached to a different loop", and every later command hangs (`measured`, installed and main). Use a plain blocking socket, as in Appendix D or in `hamilton-star.md`.
- One `read()` must return exactly one reply (`code`, `hamilton/protocol/text/router.py`).
- If the mock closes the connection, the object should act like a pulled USB cable: silence, not an error. Any error other than `TimeoutError` kills the reader thread (`code`). The version in `hamilton-star.md` raises `ConnectionError`; ours stays silent, like `usb.py:227-229`.
- The driver checks its own timeout only between two reads. With real USB one read lasts up to 30 s, so a "no answer" error can come up to 30 s late (`code`). In our test: limit 3 s, read 6 s, error after 6.2 s (`measured`).

## 4. Architecture

```text
              WHAT THE CONTROLLING PROGRAM CAN SEE           |       PRIVATE: NEVER SHOWN BEFORE THE REVEAL
                                                             |
 +--------------------------+                                |   +------------------------------------------+
 | Controlling program      |  TCP   +-------+   +---------+ |   | Supervisor and referee                   |
 | (workflow, own ledger)   |------->| proxy |-->| STAR    |-|-+ | - starts, checks, stops all processes    |
 |                          |        +-------+   +---------+ | | | - draws and seals the fault plan         |
 | unmodified PyLabRobot    |------->| proxy |-->| Cytomat |-|-+ | - collects logs, reveals, scores         |
 | drivers:                 |        +-------+   +---------+ | | +------------------------------------------+
 |  STAR, Cytomat,          |------->| proxy |-->| Cytation|-|-+          | plan        ^ journal
 |  Cytation 5, MicroSpin   |        +-------+   +---------+ | |          v             |
 |                          |------->| proxy |-->| MicroSpn|-|-+ +------------------------------------------+
 +--------------------------+        +-------+   +---------+ | +>| World: true places, contents, cells      |
        |                                             |      |   | mocks report acts and read sensors       |
        |            +---------------------------+    |      |   +------------------------------------------+
        +----------->| Lab clock (knows no truth)|<---+      |
                     +---------------------------+           |
```

| Process | One per | Knows | Speaks to |
|---|---|---|---|
| Machine mock | machine | its own state and its own faults | driver, world, clock |
| Proxy | machine | wire faults only | driver, mock |
| World | run | true place, turn and content of every plate | mocks and referee only |
| Clock | run | the time | everybody |
| Supervisor and referee | run | everything | starts the others |

**Rules**

1. The machines never talk to each other. They only touch the same world, like real machines that touch the same plate.
2. The controlling program gets four addresses and the clock. Nothing else.
3. Always start the proxy, also in healthy mode. Otherwise its presence tells the player that there is a wire fault.
4. The world port needs a secret token. The supervisor gives it to the mocks through standard input, not on the command line, because other programs can read command lines.

**Start, health, stop, on Windows**

- **Ports:** each mock asks Windows for a free port (`port=0`) and prints one line, `{"ready": "microspin", "port": 63305}`. The supervisor reads it. No fixed ports, no clash. (`microspin.md` and others use fixed ports for hand tests. That is fine too.)
- **Health:** the supervisor checks that the process is alive and asks its private port. Do **not** test health through the driver's port: it could disturb the "third command" counter of a fault.
- **No orphans:** an orphan is a process that stays alive after its parent died. Windows has "job objects" that kill all members together. The supervisor puts **itself** in the job first, then starts the mocks. Test: we killed the supervisor hard. Without the job the mock still answered 1 s later. With the job it was gone (`measured`). `src/agent/runner.py:203-250` already uses the same Windows function.
- **Two surprises:** Python in a virtual environment starts a second Python, so one mock is two processes, and the known process number is only the launcher. And `terminate()` gives exit code 1, which is not a crash (`measured`).
- **Logs:** one file per process, in the private folder, each line with lab time and real time. The player's own log of driver messages is separate and may be read.

**Where mock and proxy share the work:** the proxy knows only text lines. It is right for late, cut, lost and garbled answers. It is wrong for an imbalance or a clog. Our prototype proxy also plays "rotor too slow" by changing the command. That is a quick trick for the demo. In the real build it belongs in the mock. `microspin.md` came to the same split.

## 5. Time

**The problem:** a culture run is about two weeks. Squeezed evenly into 10 minutes, everything must run 2016 times faster (`estimate`: 14 × 24 × 60 / 10). Then a 2 s gripper move lasts 1 ms, which Windows cannot time well.

| Choice | Good | Bad |
|---|---|---|
| Real time | true | two weeks |
| Everything N times faster | simple | either too slow, or the short moves are wrong |
| Only events, no running clock | fastest, exact | the real driver uses real seconds, so it does not fit |
| **Run at N while something works, jump when all is quiet** | fast and exact enough | needs a shared clock |

**Recommendation: the last one**, with N = 200 as the start value. The clock jumps to the next wake-up time only when every task of the program sleeps **and** no machine works.

Test (`measured`): 4 plates, 28 looks each, 16 spins of 300 s with the real driver, 13.63 days. Clock and machine were separate processes. Three runs per rate, and a fourth at 5000. One run is shown, with the widest range of all runs in brackets.

| Rate N | Real time | Part jumped | A 300 s spin was measured as | Wake-ups late by up to |
|---|---|---|---|---|
| 200 | 24.5 s | 99.58 % | 300-303 s (298-303) | 0.3 s (0.4) |
| 1000 | 5.3 s | 99.52 % | 297-317 s (293-321) | 0.8 s (1.7) |
| 5000 | 1.4 s | 99.29 % | 295-359 s (259-392) | 5.0 s (30.6) |

**What breaks at high speed**

1. **Short waits.** Windows wakes a program about every 15 ms (`integration-3d.md` measured 15.4 ms). At N = 200 that is about 3 lab seconds, at N = 5000 more than one lab minute (`estimate`: 0.0154 × N).
2. **Questions that repeat.** The installed Cytomat driver asks once per real second. At N = 200 it notices the end up to 200 lab seconds late (`estimate`).
3. **Driver timeouts are in real seconds.** They do not get shorter. A MicroSpin spin of 300 s has a driver limit of 480 real seconds (300 + 180, `code`). So the program needs **its own limit**: expected lab time divided by N, plus some real seconds for the link. The prototype does this.
4. **Late answers.** A fault must say whether its delay is in lab seconds (slow machine) or real seconds (slow cable). The schema has both.
5. **The start.** In our first version the clock ran while programs were still starting, and the first wake-up was up to 2035 lab seconds late (`measured`, N = 5000). **Start the clock paused.** Let every task join before the first one sleeps.

Not tested: a wait of the form "answer or deadline" that lets the clock jump to the deadline when a machine is silent. Without it, a silent machine costs real waiting time. If you build it, hold the clock from the moment the command is sent until the mock has said "busy".

**The clock must not tell secrets.** Its answer is only the time. It must not say which machine is busy or how much was jumped. In the real lab, the same three calls (`now`, `sleep_until`, `leave`) use the wall clock. [Lewis](https://isiscomputinggroup.github.io/lewis/user_guide/remote_access_simulation.html), a simulator for laboratory devices, also has a speed setting and a separate control channel (`published`).

## 6. Shared world

The world is a private process. It holds the truth:

| Thing | What is stored |
|---|---|
| Nest (a place for one plate) | true position, which plate is there |
| Plate | identity, turned or not, lid, seated or tilted, height |
| Well | true volume, cells per mL, viability, clumps |
| Tip | on which channel, true content, clogged or not |
| Journal | every physical act with lab time |

**How it works**

1. The driver tells the STAR mock: "close the gripper at x, y, z". The STAR mock has no idea what is there.
2. The mock asks the world: "I close at this point". The world compares the point with the true nests, inside a tolerance.
3. The world answers with one of: moved, nothing there, crash. A move is all or nothing. A plate is never in two places.
4. Each mock then says what the **real machine's sensors** would say, not what the world knows.

**A fault then spreads without extra code.** Our small test (positions are toy numbers):

```text
shovel stuck=False: gripper closes at incubator.transfer: moved; incubator handler_occupied=False, gripper really holds P1
shovel stuck=True: gripper closes at incubator.transfer: nothing there; incubator handler_occupied=True, gripper really holds None
A1 blank, plate right: 0.1  turned: 11.0  blank now read at D6: 0.1  same mean: True
```

**Difference from `cytomat.md`:** that report lets the main program tell the incubator mock that the arm put a plate down. With a shared world the STAR mock's act does this. The program then has no strange extra call, and a dropped plate is really missing at the next machine.

**What the controlling program must never see**

- The world's port, token or journal.
- The fault plan, the mode (healthy, known, hidden), or a seed before the reveal.
- The mocks' logs, console output and error output.
- True volumes, cell numbers or places. On screen, show what the driver knows (`integration-3d.md` says the same).
- Any difference between modes: other process names, ports, files, start time, or version text. A mock may say openly "I am a mock" (the shipped one answers `MS-1.3.3-mock`). It must say it in every mode.

A test for this: start the three modes and compare everything the player can see. `docs/plans/12-levels.md` already has such a rule for `status`.

## 7. Fault schema

### Fields

| Field | Meaning |
|---|---|
| `id`, `name` | short name, for example `cytomat.shovel_stuck` |
| `machine` | which machine shows it first |
| `layer` | `world`, `machine` or `wire` |
| `trigger` | when it starts: `command` (the nth command that matches a pattern), `time`, `plate`, `probability` (per command, with the seed). Several can be combined with "and" |
| `effect` | what changes in the hidden state, as a named action with settings |
| `wire` | what the driver then receives |
| `wire_status` | `recorded`, `manual`, `inferred` (read from the parser) or `not found` |
| `exception` | what PyLabRobot raises, or none |
| `kind` | `loud`, `silent` or `no answer` |
| `duration` | until: number of commands, time, or an operator action |
| `visible_symptoms` | what a person could notice, and with which check |
| `cause` | the true cause. Sealed |
| `accepted_diagnoses`, `partly_accepted` | which answers count |
| `accepted_recoveries`, `harmful_actions` | which acts are right, which make it worse |
| `severity` | 1 delay, 2 one plate at risk, 3 several plates or the machine, 4 a person could be hurt |
| `cascades_to` | what can follow if nobody reacts |

### Seven ways to fail

| Way | Kind | Layer | Shown in the prototype |
|---|---|---|---|
| Clear error | loud | machine, world | yes |
| "Success", but wrong | silent | world, machine | yes |
| No answer | no answer | wire, machine | yes |
| Late answer | no answer, then OK | wire, machine | written, not shown |
| Garbled answer | loud or silent | wire | no |
| Connection cut | loud on TCP, silence on USB | wire | yes |
| Action done, answer lost | no answer | wire | yes (same run as "no answer") |

The last one is the most important. From outside it looks the same as "nothing happened".

### Example 1: clogged tip on the STAR

```json
{"id": "star.clogged_tip", "machine": "star", "layer": "world",
 "trigger": {"type": "command", "match": "^C0AS", "nth": 2, "channel": 3},
 "effect": {"action": "tip_flow", "share_of_volume": 0.0},
 "duration": {"until": "tip_discarded"}}
```

- **Wire, NOT VERIFIED on a real machine.** The answer depends on the settings (from `hamilton-star.md`):
  - Default settings: `er00/00`, success. **The clog is silent.**
  - Pressure monitoring (TADM) on, with a limit curve: main code 20, trace 82, for example `er99/00 P320/82`. The pair is inferred.
  - Clot hanging from the tip, with capacitive level detection on: code 04, trace 81. Code 04 is `ClotDetectedError` (`hamilton/star/driver/errors.py:59`). The pair is inferred.
- **Exception:** `STARFirmwareError` (`errors.py:868`). Look inside its `errors` for the channel. We gave the text `er99/00 P304/00` to the installed parser. It gave `{'Pipetting channel 3': ClotDetectedError(...)}` (`measured`).
- **Symptoms if silent:** the level in the well did not go down; the cell count after the exchange is wrong in the wells of channel 3 only.
- **Accepted diagnosis:** tip blocked on channel 3. **Partly:** "too little volume on channel 3".
- **Recovery:** discard the tip, take a new one, **measure the well again**, mix, repeat only the missing volume.
- **Harmful:** repeat the whole aspiration with the same tip, or trust PyLabRobot's volume record.
- **Follows:** wrong volume, then an unbalanced plate in the centrifuge, then a wrong density.

### Example 2: plate stuck on the incubator shovel

```json
{"id": "cytomat.shovel_stuck", "machine": "cytomat", "layer": "world",
 "trigger": {"type": "command", "match": "^mv:st", "nth": 3},
 "effect": {"action": "plate_stays_on", "place": "incubator.shovel"},
 "duration": {"until": "operator_frees_plate"}}
```

- **Wire:** the move is accepted. Then the status shows the error bit and "shovel occupied". Then the error question gives a code. Two forms exist:
  - Plate not released, shovel back inside: `bs 1a`, then `be 03`, `CytomatNoMtpUnloadedFromHandlerShovelError`.
  - Shovel stuck half-way in the open gate: `bs 38`, then `be 08`, `CytomatShovelNotRetractedError` (`cytomat.md`, fault 1).
  - The codes are `code` (constants on main cite the maker's manual). The `bs` values are built from the bit table, not recorded.
- **Trap:** the installed driver **clears the error in the machine before it raises** (`legacy/storage/cytomat/cytomat.py:342-362`). If you ask again, the machine says "no error". So **save the first exception**. Main does not clear it for the C10 and LiN types (`code`).
- **Follows, if the program goes on:** the STAR gripper closes on nothing. If it does not check, the program believes a plate moves through the whole lab.
- **Recovery:** stop all transport to this incubator, a person frees the plate, reset, initialise, then correct the ledger. **Harmful:** send `initialize()` while the shovel is loaded.

### Example 3: a spin that never reports its stop

```json
{"id": "microspin.stop_never_reported", "machine": "microspin", "layer": "wire",
 "trigger": {"type": "command", "match": "^spin", "nth": 1},
 "effect": {"action": "drop_terminator"},
 "duration": {"until": "once"}}
```

- **Wire:** `ACK!`, then nothing. The last line, `OK!`, never comes.
- **Exception:** `TimeoutError`, after the spin time plus 180 s (`code`). Earlier if the program has its own limit.
- **The plate is spun.** The cells are at the bottom. A second spin costs time, and the pellet waits longer.
- **Two causes look alike:** the answer was lost, or the machine did not notice that the rotor stopped (known for spins below about 30 g, `microspin.md` F04). Tell them apart with `status` on a new connection.
- **Recovery that works:** make a **new driver object**, then ask. Reconnecting the old object does not help. It still waits for the lost line (`_pending_terminator_count`, `microspin_backend.py:173`, not reset by `stop()` or `setup()`). This was `measured`:

```text
NO ANSWER
   10.37 s  spin: TimeoutError . Is the plate spun or not? Do not resend: ask
   11.38 s  same link:             homed? TimeoutError: 
   12.39 s  same object, new link: homed? TimeoutError: 
   12.40 s  new object, new link:  homed? True   status {'Spindle Position': '2258', 'Door Position': '-258'}
   REVEAL   {"fault": "stop-never-reported", "effect": "drop_terminator", "driver_sent": "spin 300 50 50 300", ...}
```

### Example 4: a rotated plate with believable, wrong readings

```json
{"id": "cytation.plate_rotated", "machine": "cytation", "layer": "world",
 "trigger": {"type": "plate", "plate": "P2", "event": "placed_on_reader"},
 "effect": {"action": "turn_plate", "angle": 180},
 "duration": {"until": "plate_turned_back"}}
```

- **Wire:** all answers normal. **Exception:** none. **Kind:** silent.
- **Why it is dangerous:** in a 24-well plate, A1 now shows the value of D6. All values look good. The plate average is exactly the same (`measured` in our small test). So a check of the average cannot find it.
- **Symptom:** the blank well has cells, and another well is empty.
- **Prepare for it:** put one marker well that is not symmetric (a blank in A1 only) on every plate, and check it before using the data.
- **Recovery:** do not feed or split from these numbers. Turn the plate, read again, compare. **Harmful:** dilute wells with the wrong densities. That cannot be undone.
- **Follows:** every well gets the wrong dilution.

### Other faults to share

Start small. Each machine report has its own catalogue. The JSON of this report holds the four examples plus these shared ones:

| Fault | Layer | Kind | Proof |
|---|---|---|---|
| Abort button pressed during a spin | machine | loud | prototype |
| Rotor too slow | machine | silent | prototype |
| Connection cut during an action | wire | loud | prototype |
| Late answer | wire | no answer, then OK | written, not shown |
| Garbled answer | wire | loud or silent | design only |
| Late answer taken for the next question | wire | silent | design only; the installed Cytomat driver has no guard against it (`code`) |

## 8. The three modes, sealing and scoring

| | Healthy | Known faults | Hidden faults |
|---|---|---|---|
| Plan comes from | empty plan | a scenario file | the seed |
| Player knows | no fault is planned | the fault and when | **only that there may be one** |
| Use | test the workflow | learn one fault | exam |
| Processes started | the same | the same | the same |

**Drawing the hidden plan.** The program draws from a list, with its own random stream: `default_rng([seed, STREAM])`. This is the pattern of `src/lab/samples.py`. A new fault stream then never changes the biology.

**Keep some hidden runs healthy.** We suggest 25 % (a choice, not a measured value). In our test 106 of 400 drawn runs had no fault (`measured`). Without them a player learns to always cry "fault". It is the same idea as the blank sample in `samples.py`.

**Sealing, step by step**

1. The supervisor makes the plan and adds a random text (a nonce), so nobody can guess it by trying.
2. It writes the plan to a private folder outside the project and outside the player's folder.
3. It shows the player a run number and the SHA-256 of the plan. SHA-256 is a fingerprint: another plan gives another fingerprint.
4. The player works and then hands in a report. The report is locked.
5. The supervisor opens the plan, the seed, the true journal and the wire log. Anybody can check the fingerprint.

This proves that the plan was not changed. It is **not a lock**. A person who looks into the private folder, or an AI agent with a shell on the same computer, can still read it. `src/agent/guard.py` and the folder layout of `src/agent/workspace.py` help against accidents.

**What we can reuse**

| From the project | Fits? |
|---|---|
| `src/lab/truth.py` with `tests/test_agent_isolation.py`: player code may not import the truth | **Yes.** Add the world and the plan to the forbidden list |
| `src/lab/samples.py`: seed streams, blank | **Yes** |
| `docs/plans/12-levels.md`: the level never shows in `status` | **Yes**, for the mode |
| `src/agent/workspace.py`: `lab/`, `workspace/`, `control/` side by side | **Yes**, `control/` holds the plan |
| `src/scoring/`: only the referee reads the truth; score that rewards honest uncertainty | **Yes**, the idea. The formula needs another form |
| `src/agent/guard.py`: allow-list of commands | **Partly.** Useful only if the player is an AI agent with a shell. It cannot protect against a normal Python program |
| `src/agent/runner.py`: Windows job object | **Yes** |

**The player's report** has the same form for a person and for an agent: time noticed; up to three causes, each with a probability; what was done; which plates are safe, doubtful or lost.

**Score: show separate columns, no single total.**

| Column | How |
|---|---|
| Noticed | yes or no, and lab time from the first **visible** symptom to the alarm. A false alarm in a healthy run counts against |
| Diagnosed | accepted, partly, or wrong. Also a score for the probabilities (Brier score: the mean squared difference between the stated chance and what was true). It rewards honest doubt. `src/scoring/quant.py` uses the same idea with [another formula](https://sites.stat.washington.edu/raftery/Research/PDF/Gneiting2007jasa.pdf) |
| Recovered | an accepted recovery was done, and the final true state is safe |
| Harmful acts | number, for example a blind repeat |
| Samples saved | true good wells at the end, compared with the same seed without the fault |
| Honest ledger | does the player's list of plates and volumes match the world? |
| Time | lab time and real time |

"The first visible symptom" matters. Nobody can notice a fault before it can be seen.

## 9. Recovery patterns

What others have learned:

- **A timeout does not mean "not done".** "A timeout or failure doesn't necessarily mean that side effects haven't happened" ([Amazon](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/), `published`). Web services solve it with a request number, so a repeat is recognised ([Amazon](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/), `published`). Our machines have no such number for "spin" or "aspirate".
- **Do not hide what you do not know.** A guide for SiLA 2 (a standard for lab devices) says: do not return a placeholder, a default, or the last known value ([UniteLabs](https://docs.unitelabs.io/connector-development/guides/error-handling/), `published`). SiLA 2 also has a standard [simulation mode](https://gitlab.com/SiLA2/sila_base/-/raw/master/feature_definitions/org/silastandard/core/SimulationController-v1_0.sila.xml).
- **Sort errors into "the program can fix it" and "a person must come".** AlabOS, a system for automated labs, does this ([paper, section 3.2.3](https://arxiv.org/abs/2405.13930), `published`).
- **Most lab robots work blind.** A 2025 paper says that most robot workflows in self-driving labs do not check for errors while they run ([LIRA](https://pmc.ncbi.nlm.nih.gov/articles/PMC12663431/), `published`).
- **Break things on purpose, with a plan.** Chaos engineering: say what "normal" looks like, cause a real kind of failure, and keep the damage small ([principles](https://principlesofchaos.org/), [Basiri 2016](https://arxiv.org/abs/1702.05843), `published`). [Toxiproxy](https://github.com/Shopify/toxiproxy) is a ready proxy for slow and cut connections. It does not understand commands, so it cannot hit "the third spin". That is why we write our own small one.

**The recovery ladder**

1. **Set a limit on every wait.** Expected time plus a margin. Also check "too fast": a 300 s spin that ends after 14 s is not a success.
2. **Save the first error**, word for word, with the time. Some drivers clear it.
3. **Do not repeat the command.**
4. **Ask the machine**, if needed over a new connection and with a new driver object.
5. **Compare three things:** the program's ledger (written *before* and *after* each act), the machine's answer, and one independent sign (gripper width, barcode, weight, marker well).
6. **Decide:**

| What you know | Do |
|---|---|
| Action done | write it in the ledger, go on |
| Action not done, nothing moved | repeat once |
| Partly done, and the rest is known | do only the rest |
| Not known | safe stop, call a person |

7. **Safe stop** means: no new moves; let a spin end; plates back to the incubator **if the path is known to be free**; note the time each plate has been outside.
8. **Hand over to a person** with: what was asked, what came back, where each plate is and how sure we are, and which plate is most urgent.

**Which commands may be repeated?** (`estimate`, our reasoning)

| Safe to repeat | Ask first | Never repeat blindly |
|---|---|---|
| Read status, temperature, position | Home, open or close a door, read a plate (cells sink meanwhile) | Aspirate, dispense, move a plate, spin, discard a tip |

The installed Cytomat driver repeats by itself, up to 10 times, after a "busy" or unknown answer (`code`). So a wire fault on an incubator move can make two moves. Main stops this for the C10, `C2C_425` and LiN types.

## 10. Build order

| Step | Build | Test that must pass |
|---|---|---|
| 1 | New environment: main at a fixed commit, plus `pyserial` | All four drivers can be created without a machine |
| 2 | Supervisor: start, ready line, health, stop, job object | Kill the supervisor hard. After 1 s no mock answers |
| 3 | MicroSpin: shipped mock behind our proxy, healthy | Home, spin, open: same result with and without proxy |
| 4 | Wire faults: drop, delay, cut, garble | One test per fault. The driver raises what the JSON says |
| 5 | Clock, paused at the start | 14 days, 4 plates: spins within 2 % at N = 200 |
| 6 | World with nests and journal | A plate is never in two places, with 1000 random moves |
| 7 | Cytomat mock over `socket://` | Store and fetch a plate. Stuck shovel gives code 03 or 08 |
| 8 | STAR mock through `io=`: tips, liquid, gripper | A plate goes incubator to deck. With the stuck shovel the gripper finds nothing |
| 9 | Cytation mock, then the camera object | Rotated plate: marker well is in the wrong place, average the same |
| 10 | Scenario file and the four examples | Each example gives its symptoms, and its recovery works |
| 11 | Seed, seal, report, reveal, score | Same seed, same plan. Nothing visible differs between modes |
| 12 | A full two-week run with one hidden fault | A person who did not build it tries it |

Steps 3, 4 and part of 2, 5 and 6 exist as a prototype. After step 4 there is already something useful to play with.

For every mock, keep a list of its answers marked `recorded`, `manual` or `inferred`. One recording from a real machine would improve it more than any extra code.

## 11. Decisions for the user

1. **Which PyLabRobot?** Main at one fixed commit in its own environment, or the installed one? **Recommended: main.** The Cytation gets a serial port, and the Cytomat LiN type is faster and safer. The integration report says the same.
2. **How to open the serial link?** Our start-up line, or ask PyLabRobot to change one word? **Recommended: the line now, and offer the one-word change later.**
3. **How should time run?** Even speed, or jumps? **Recommended: jumps, with rate 200 while machines work.**
4. **Should some hidden runs have no fault?** **Recommended: yes, about one in four, and tell the player this rule.**
5. **How strong must the seal be?** Fingerprint and private folder, or a separate computer account? **Recommended: fingerprint and folder for a person. Use a separate account before an AI agent with a shell is scored.**
6. **Who plays?** A person, an AI agent, or both? **Recommended: a person first, with the same report form for both.**

## 12. Sources

**Opened and read (web)**

- pySerial, URL handlers: https://pyserial.readthedocs.io/en/latest/url_handlers.html
- Microsoft, driver signing: https://learn.microsoft.com/en-us/windows-hardware/drivers/install/kernel-mode-code-signing-policy--windows-vista-and-later-
- com0com ReadMe (copy on a mirror): https://gitee.com/itas109/com0com
- usbip-win2: https://github.com/vadimgrn/usbip-win2
- SiLA 2 simulation feature: https://gitlab.com/SiLA2/sila_base/-/raw/master/feature_definitions/org/silastandard/core/SimulationController-v1_0.sila.xml
- UniteLabs, error handling in SiLA 2 connectors: https://docs.unitelabs.io/connector-development/guides/error-handling/
- Lewis device simulator: https://isiscomputinggroup.github.io/lewis/user_guide/remote_access_simulation.html and https://isiscomputinggroup.github.io/lewis/user_guide/remote_access_devices.html
- AlabOS: https://arxiv.org/abs/2405.13930
- LIRA: https://pmc.ncbi.nlm.nih.gov/articles/PMC12663431/
- Principles of Chaos Engineering: https://principlesofchaos.org/ ; Basiri et al. 2016: https://arxiv.org/abs/1702.05843
- Toxiproxy: https://github.com/Shopify/toxiproxy
- Amazon, timeouts and retries: https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/
- Amazon, safe repeats: https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/

**Named, but not read through:** Gneiting and Raftery 2007 (the file was downloaded only; the project's `quant.py` already uses it): https://sites.stat.washington.edu/raftery/Research/PDF/Gneiting2007jasa.pdf

**PyLabRobot files:** `io/{socket,serial,usb,ftdi,validation}.py`, `hamilton/star/driver/{master,errors,simulator}.py`, `hamilton/protocol/text/router.py`, `legacy/centrifuge/highres/{microspin_backend,mock_server}.py`, `legacy/storage/cytomat/cytomat.py`, `agilent/biotek/plate_reader_base.py` (installed), `agilent/biotek/_reader.py` (main), `agilent/biotek/cytation/microscope/microscope.py`.

**Project files:** `src/lab/truth.py`, `src/lab/samples.py`, `src/agent/{guard,workspace,runner}.py`, `src/scoring/quant.py`, `docs/plans/11-guard-before-batches.md`, `docs/plans/12-levels.md`, and the reports `cytomat.md`, `hamilton-star.md`, `integration-3d.md`, `microspin.md`, `plate-reader.md` beside this one.

**Not tested:** any real machine; a real RFC 2217 server; a named pipe with a server behind it; com0com and usbip (they need drivers); the Cytation camera; all four mocks at the same time; the world connected to real mocks. The world and the seal were tested as logic only.

## Appendix

These are throwaway scripts that prove the idea. They are not in the project's code. Put them in one folder and run:

```text
.venv\Scripts\python.exe proto_demo.py <an empty folder>
.venv\Scripts\python.exe proto_time_demo.py <an empty folder> 200 1000 5000
```

They need only the installed PyLabRobot and numpy.

### A. Transcript of `proto_demo.py`

Installed, unmodified driver. Machine and proxy are separate processes. Rate 200. Left column: real seconds.

```text
HEALTHY
    2.41 s  spin: driver reports success after 309 simulated s
LOUD
    4.34 s  spin: MicroSpinAbortedError: MicroSpin returned ABORTED! for 'spin 300 50 50 300' (id=3):
    4.35 s  homed? True   reset -> {'Spindle Position': '2258', 'Door Position': '-258'}
    5.85 s  spin again after reset: success
   REVEAL   {"fault": "abort-button-pressed", "effect": "press_abort_after", "driver_sent": "spin 300 50 50 300", "machine_got": "spin 300 50 50 300"}
SILENT
    6.62 s  spin: driver reports success after 14 simulated s
    6.62 s  NOTICED: asked for 300 s at speed. Success is not believable
   REVEAL   {"fault": "rotor-too-slow", "effect": "request", "driver_sent": "spin 300 50 50 300", "machine_got": "spin 30 50 50 5"}
NO ANSWER
   10.37 s  spin: TimeoutError . Is the plate spun or not? Do not resend: ask
   11.38 s  same link:             homed? TimeoutError: 
   12.39 s  same object, new link: homed? TimeoutError: 
   12.40 s  new object, new link:  homed? True   status {'Spindle Position': '2258', 'Door Position': '-258'}
   REVEAL   {"fault": "stop-never-reported", "effect": "drop_terminator", "driver_sent": "spin 300 50 50 300", "machine_got": "spin 300 50 50 300"}
CONNECTION CUT
   13.64 s  spin: ConnectionError MicroSpin closed the connection. Is the plate spun or not? Do not resend: ask
   13.64 s  same link:             homed? ConnectionError: MicroSpin closed the connection
   14.64 s  same object, new link: homed? TimeoutError: 
   14.66 s  new object, new link:  homed? True   status {'Spindle Position': '2258', 'Door Position': '-258'}
   REVEAL   {"fault": "cable-pulled", "effect": "cut_after", "driver_sent": "spin 300 50 50 300", "machine_got": "spin 300 50 50 300"}
all processes stopped
```

Read it like this: in SILENT the driver reports success. Only the program's own time check finds the fault.

### B. End-to-end prototype, full source

**`proto_machine.py`**

```python
"""One process = one machine. Runs PyLabRobot's own MicroSpinMockServer, unchanged, at `rate` x real time."""
import asyncio, json, sys
from pylabrobot.legacy.centrifuge.highres.mock_server import MicroSpinMockServer

async def main(rate: float) -> None:
    server = MicroSpinMockServer(host="127.0.0.1", port=0)
    server.motion_dwell["spin_seconds_per_real_second"] = 1.0 / rate
    async with server:
        print(json.dumps({"ready": "microspin", "port": server.port}), flush=True)
        await asyncio.Event().wait()

asyncio.run(main(float(sys.argv[1])))
```

**`proto_proxy.py`**

```python
"""A fault-injecting proxy for a CRLF line protocol. Stands between the driver and the machine.

argv: machine_port plan.json sealed_log.jsonl
Each rule: {"id", "match": regex on the command, "nth": which matching command, "effect", ...}
  request            {"send": "..."}          the machine gets another command; the echo is put back
  press_abort_after  {"seconds": x}           somebody presses the machine's abort button
  drop_terminator    {}                       the action is done, the last line of the reply is lost
  delay              {"seconds": x}           the last line of the reply comes late
  cut_after          {"seconds": x}           the connection closes while the machine works
"""
import asyncio, json, re, sys

MACHINE, PLAN, LOG = int(sys.argv[1]), json.load(open(sys.argv[2])), sys.argv[3]
END = re.compile(rb"^(OK!|ERROR!|ABORTED!)\s")
seen = {rule["id"]: 0 for rule in PLAN}

def seal(**entry):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")

def pick(command):
    hit = None
    for rule in PLAN:
        if re.search(rule["match"], command):
            seen[rule["id"]] += 1
            if hit is None and seen[rule["id"]] == rule.get("nth", 1):
                hit = rule
    return hit

async def press_abort(delay):
    await asyncio.sleep(delay)
    r, w = await asyncio.open_connection("127.0.0.1", MACHINE)
    w.write(b"abort\r\n"); await w.drain()
    while not END.match(await r.readline()): pass
    w.close()

async def client(cr, cw):
    mr, mw = await asyncio.open_connection("127.0.0.1", MACHINE)
    try:
        while line := await cr.readline():
            command = line.strip().decode("ascii", "replace")
            rule = pick(command); effect = rule["effect"] if rule else None
            sent = rule["send"] if effect == "request" else command
            if rule: seal(fault=rule["id"], effect=effect, driver_sent=command, machine_got=sent)
            side = None
            if effect == "press_abort_after": side = asyncio.create_task(press_abort(rule["seconds"]))
            if effect == "cut_after":
                side = asyncio.get_running_loop().call_later(rule["seconds"], cw.transport.abort)
            mw.write(sent.encode() + b"\r\n"); await mw.drain()
            while True:
                reply = await mr.readline()
                if not reply: return
                last = bool(END.match(reply))
                reply = reply.replace(sent.encode(), command.encode())
                if last and effect == "delay": await asyncio.sleep(rule["seconds"])
                if not (last and effect == "drop_terminator"):
                    cw.write(reply); await cw.drain()
                if last: break
    except (ConnectionError, asyncio.CancelledError): pass
    finally: cw.close(); mw.close()

async def main():
    s = await asyncio.start_server(client, "127.0.0.1", 0)
    print(json.dumps({"ready": "proxy", "port": s.sockets[0].getsockname()[1]}), flush=True)
    await s.serve_forever()

asyncio.run(main())
```

**`proto_supervisor.py`**

```python
"""Start, check and stop the mock processes. A Windows job object kills them if we die."""
import ctypes, json, os, subprocess, sys
from ctypes import wintypes as w

_job = None
def die_together():
    """Put THIS process in a kill-on-close job. Children are born inside it, so none can escape."""
    global _job
    class Basic(ctypes.Structure):
        _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("LimitFlags", w.DWORD), ("c", ctypes.c_size_t),
                    ("d", ctypes.c_size_t), ("e", w.DWORD), ("f", ctypes.c_size_t), ("g", w.DWORD), ("h", w.DWORD)]
    class Extended(ctypes.Structure):
        _fields_ = [("Basic", Basic), ("Io", ctypes.c_uint64 * 6), ("m", ctypes.c_size_t * 4)]
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateJobObjectW.restype = k.GetCurrentProcess.restype = w.HANDLE
    k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
    k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    _job = k.CreateJobObjectW(None, None)
    info = Extended(); info.Basic.LimitFlags = 0x2000            # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not k.SetInformationJobObject(_job, 9, ctypes.byref(info), ctypes.sizeof(info)): raise ctypes.WinError(ctypes.get_last_error())
    if not k.AssignProcessToJobObject(_job, k.GetCurrentProcess()): raise ctypes.WinError(ctypes.get_last_error())

def start(script, *args, log):
    here = os.path.dirname(os.path.abspath(__file__))
    p = subprocess.Popen([sys.executable, "-u", os.path.join(here, script), *map(str, args)], stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=open(log, "a"), text=True)
    ready = json.loads(p.stdout.readline() or "null")            # one ready line, or nothing if it crashed
    if not ready: raise RuntimeError(f"{script} did not start; see {log}")
    return p, ready["port"]

def stop(*processes):
    for p in processes: p.terminate()
    return [p.wait(5) for p in processes]
```

**`proto_demo.py`**

```python
"""The controlling program: the installed, unmodified MicroSpin driver against a separate process."""
import asyncio, json, os, sys, tempfile, time
from pylabrobot.legacy.centrifuge.highres.microspin_backend import MicroSpinBackend, MicroSpinError
from proto_supervisor import die_together, start, stop

RATE = 200                       # simulated seconds per real second
SPIN = dict(g=300, duration=300) # simulated seconds
CASES = {
    "healthy": [],
    "loud": [{"id": "abort-button-pressed", "match": "^spin", "effect": "press_abort_after", "seconds": 0.5}],
    "silent": [{"id": "rotor-too-slow", "match": "^spin", "effect": "request", "send": "spin 30 50 50 5"}],
    "no answer": [{"id": "stop-never-reported", "match": "^spin", "effect": "drop_terminator"}],
    "connection cut": [{"id": "cable-pulled", "match": "^spin", "effect": "cut_after", "seconds": 0.5}],
}
T0 = time.perf_counter()
def say(text): print(f"  {time.perf_counter() - T0:6.2f} s  {text}", flush=True)

async def ask(spin, question):
    try: return await asyncio.wait_for(getattr(spin, question)(), 1.0)
    except Exception as e: return f"{type(e).__name__}: {str(e)[:60]}"

async def run(port):
    spin = MicroSpinBackend(host="127.0.0.1", port=port)        # a real machine: only host and port change
    await spin.setup(); await spin.home(); await spin.go_to_bucket1()
    t = time.perf_counter()
    budget = (SPIN["duration"] + 120) / RATE + 1.0               # simulated budget plus real slack
    try:
        await asyncio.wait_for(spin.spin(**SPIN), budget)
        lasted = (time.perf_counter() - t) * RATE
        say(f"spin: driver reports success after {lasted:.0f} simulated s")
        if lasted < SPIN["duration"]: say(f"NOTICED: asked for {SPIN['duration']} s at speed. Success is not believable")
    except MicroSpinError as e:
        say(f"spin: {type(e).__name__}: {str(e).splitlines()[0]}")
        say(f"homed? {await ask(spin, 'is_homed')}   reset -> {await spin.reset()}")
        await spin.spin(**SPIN); say("spin again after reset: success")
    except (asyncio.TimeoutError, ConnectionError, OSError) as e:
        say(f"spin: {type(e).__name__} {e}. Is the plate spun or not? Do not resend: ask")
        say(f"same link:             homed? {await ask(spin, 'is_homed')}")
        await spin.stop(); await spin.setup()
        say(f"same object, new link: homed? {await ask(spin, 'is_homed')}")
        await spin.stop(); spin = MicroSpinBackend(host="127.0.0.1", port=port); await spin.setup()
        say(f"new object, new link:  homed? {await ask(spin, 'is_homed')}   status {await ask(spin, 'request_status')}")
    await spin.stop()

def main():
    die_together()
    with tempfile.TemporaryDirectory(dir=sys.argv[1]) as d:
        for name, plan in CASES.items():
            print(name.upper()); sealed = os.path.join(d, "sealed.jsonl"); open(sealed, "w").close()
            json.dump(plan, open(os.path.join(d, "plan.json"), "w"))
            machine, mport = start("proto_machine.py", RATE, log=os.path.join(d, "machine.log"))
            proxy, pport = start("proto_proxy.py", mport, os.path.join(d, "plan.json"), sealed, log=os.path.join(d, "proxy.log"))
            try: asyncio.run(run(pport))
            finally: stop(proxy, machine)
            for line in open(sealed): print("   REVEAL  ", line.strip())
    print("all processes stopped")

if __name__ == "__main__": main()
```


### C. Clock and world prototypes, full source

**`proto_clock.py`**

```python
"""A shared lab clock in its own process. It runs at `rate` x real time while anything works, and jumps
to the next wake-up time when every program task sleeps and every machine is idle. Knows no truth."""
import asyncio, json, sys, time

class Server:
    def __init__(self, rate): self.rate, self.sim0, self.real0 = rate, 0.0, time.perf_counter(); self.tasks, self.busy, self.sleep, self.jumped = set(), set(), {}, 0.0
    def now(self): return self.sim0 + (time.perf_counter() - self.real0) * self.rate
    def settle(self):
        """Wake who is due; jump if all is quiet."""
        while self.sleep:
            who, (until, fut) = min(self.sleep.items(), key=lambda kv: kv[1][0]); now = self.now()
            if until > now:
                if self.busy or set(self.sleep) != self.tasks:
                    asyncio.get_running_loop().call_later((until - now) / self.rate, self.settle); return
                self.jumped += until - now; self.sim0, self.real0 = until, time.perf_counter()
            del self.sleep[who]; fut.set_result(None)
            if self.sleep and min(u for u, _ in self.sleep.values()) > until: return    # let it act first
    async def client(self, r, w):
        while line := await r.readline():
            m = json.loads(line); op, who = m["op"], m.get("who")
            if op == "join": self.tasks.add(who)
            if op == "leave": self.tasks.discard(who)
            if op == "busy": self.busy.add(who)
            if op == "idle": self.busy.discard(who)
            fut = None
            if op == "sleep": fut = asyncio.get_running_loop().create_future(); self.sleep[who] = (m["until"], fut)
            self.settle()
            if fut: await fut
            w.write((json.dumps({"now": self.now(), "jumped": self.jumped}) + "\n").encode()); await w.drain()
        w.close()

class Clock:
    """One connection per task. With a real lab, replace by the wall clock: same three calls."""
    @classmethod
    async def join(cls, port, who, op="join"):
        self = cls(); self.who = who; self.r, self.w = await asyncio.open_connection("127.0.0.1", port)
        if op: await self.call(op)
        return self
    async def call(self, op, **kw):
        self.w.write((json.dumps({"op": op, "who": self.who, **kw}) + "\n").encode()); return json.loads(await self.r.readline())
    async def now(self): return (await self.call("now"))["now"]
    async def sleep_until(self, t): return (await self.call("sleep", until=t))["now"]
    async def leave(self): await self.call("leave"); self.w.close()

async def main(rate):
    c = Server(rate); s = await asyncio.start_server(c.client, "127.0.0.1", 0)
    print(json.dumps({"ready": "clock", "port": s.sockets[0].getsockname()[1]}), flush=True); await s.serve_forever()
if __name__ == "__main__": asyncio.run(main(float(sys.argv[1])))
```

**`proto_timed_machine.py`**

```python
"""The same MicroSpin mock, but it tells the lab clock when it is working."""
import asyncio, json, sys
from pylabrobot.legacy.centrifuge.highres.mock_server import MicroSpinMockServer
from proto_clock import Clock
class Timed(MicroSpinMockServer):
    async def _dispatch(self, canonical, args, cmd_id):
        await self.clock.call("busy")
        try: return await super()._dispatch(canonical, args, cmd_id)
        finally: await self.clock.call("idle")
async def main(rate, clock_port):
    m = Timed(port=0); m.motion_dwell["spin_seconds_per_real_second"] = 1 / rate
    m.clock = await Clock.join(clock_port, "microspin", op=None)
    async with m: print(json.dumps({"ready": "microspin", "port": m.port}), flush=True); await asyncio.Event().wait()
asyncio.run(main(float(sys.argv[1]), int(sys.argv[2])))
```

**`proto_time_demo.py`**

```python
"""Two weeks, four plates, one centrifuge, the real driver. How long does it take, and how exact is it?"""
import asyncio, os, sys, time
from pylabrobot.legacy.centrifuge.highres.microspin_backend import MicroSpinBackend
from proto_clock import Clock
from proto_supervisor import die_together, start, stop
H = 3600.0
async def plate(n, port, spin, lock, log):
    c = await Clock.join(port, f"plate-{n}")
    for half_day in range(28):
        await c.sleep_until(half_day * 12 * H + n * H)            # plates are one hour apart
        log.append(("look", n, await c.now() - half_day * 12 * H - n * H))
        if half_day % 6 == 5:                                     # medium exchange every third day
            async with lock:
                t = await c.now(); await spin.spin(300, 300); log.append(("spin", n, await c.now() - t))
    await c.leave()
async def run(clock_port, spin_port):
    spin, log = MicroSpinBackend("127.0.0.1", spin_port), []; await spin.setup(); await spin.home()
    watch = await Clock.join(clock_port, "watch", op=None); lock = asyncio.Lock()
    # all tasks must join before the first one sleeps, or the clock jumps without the others
    gate = await Clock.join(clock_port, "gate"); jobs = [asyncio.create_task(plate(n, clock_port, spin, lock, log)) for n in range(4)]
    await asyncio.sleep(0.2); await gate.leave(); await asyncio.gather(*jobs)
    end = await watch.call("now"); await spin.stop(); return log, end
die_together()
for rate in map(float, sys.argv[2:]):
    err = os.path.join(sys.argv[1], "time.log"); clock, cp = start("proto_clock.py", rate, log=err); mach, mp = start("proto_timed_machine.py", rate, cp, log=err)
    t = time.perf_counter()
    try: log, end = asyncio.run(run(cp, mp))
    finally: stop(mach, clock)
    late = [x for k, _, x in log if k == "look"][1:]; spins = [x for k, _, x in log if k == "spin"]
    print(f"rate {rate:6.0f}: {end['now']/86400:.2f} days in {time.perf_counter()-t:5.1f} s real; {100*end['jumped']/end['now']:.2f} % jumped; "
          f"{len(spins)} spins of 300 s measured {min(spins):.0f}..{max(spins):.0f} s; wake-ups after the first late by up to {max(late):.1f} s", flush=True)
```

**`proto_world.py`**

```python
"""Hidden world and sealed plan: the logic only, no sockets. All positions here are TOY numbers."""
import hashlib, json, secrets
import numpy as np

class World:
    """Where things really are. Machines report physical acts and read sensors; nobody else may ask."""
    def __init__(self, nests, tolerance_mm):
        self.nests, self.tol, self.at, self.plates, self.journal = nests, tolerance_mm, {}, {}, []
    def add(self, plate, place, wells): self.plates[plate] = {"wells": np.array(wells, float), "turned": False}; self.at[place] = plate
    def move(self, machine, src, dst):
        """One physical act, all or nothing. An empty source moves nothing; a full target is a crash."""
        plate = self.at.get(src)
        event = "nothing there" if plate is None else "crash" if dst in self.at else "moved"
        if event == "moved": self.at[dst] = self.at.pop(src)
        self.journal.append((machine, src, dst, plate, event)); return event
    def nest_at(self, xyz):
        """The arm knows only coordinates. Which nest, if any, is there?"""
        near = [n for n, p in self.nests.items() if max(abs(a - b) for a, b in zip(p, xyz)) <= self.tol]
        return near[0] if near else None
    def occupied(self, place): return place in self.at                  # what a presence sensor sees
    def optics(self, place):
        """What the reader's light meets, position by position, whatever the well is called."""
        p = self.plates[self.at[place]]; return np.rot90(p["wells"], 2) if p["turned"] else p["wells"]

def draw(seed, catalogue, healthy_share=0.25):
    rng = np.random.default_rng([seed, 104729])                          # its own stream, like samples.py
    if rng.random() < healthy_share: return []                           # the blank: a run with no fault
    return [{"id": catalogue[rng.integers(len(catalogue))], "nth": int(rng.integers(1, 4))}]
def seal(plan):
    body = json.dumps({"nonce": secrets.token_hex(16), "plan": plan}, sort_keys=True)
    return body, hashlib.sha256(body.encode()).hexdigest()

if __name__ == "__main__":
    nests = {"incubator.transfer": (900, 300, 200), "deck.site1": (300, 100, 180), "reader.tray": (1400, 200, 220)}
    density = [[0.1, 1, 2, 3, 4, 5]] + [[6, 7, 8, 9, 10, 11]] * 3        # a blank in A1 only
    for stuck in (False, True):
        w = World(nests, tolerance_mm=2); w.add("P1", "incubator.shovel", density)
        if not stuck: w.move("incubator", "incubator.shovel", "incubator.transfer")
        nest = w.nest_at((900.5, 299.4, 200))
        print(f"shovel stuck={stuck}: gripper closes at {nest}: {w.move('star', nest, 'star.gripper')}; "
              f"incubator handler_occupied={w.occupied('incubator.shovel')}, gripper really holds {w.at.get('star.gripper')}")
    w = World(nests, 2); w.add("P1", "reader.tray", density)
    right = w.optics("reader.tray"); w.plates["P1"]["turned"] = True; turned = w.optics("reader.tray")
    print("A1 blank, plate right:", right[0, 0], " turned:", turned[0, 0], " blank now read at D6:", turned[3, 5], " same mean:", right.mean() == turned.mean())
    cat = ["star.clogged_tip", "cytomat.shovel_stuck", "microspin.stop_never_reported", "reader.plate_turned"]
    plans = [draw(s, cat) for s in range(400)]
    print("seed 7 twice:", draw(7, cat) == draw(7, cat), " runs with no fault:", sum(not p for p in plans), "of 400")
    body, promise = seal(draw(7, cat)); print("shown at the start:", promise[:16] + "...", " checks at the reveal:", hashlib.sha256(body.encode()).hexdigest() == promise)
```


### D. The connection object for the STAR

One frame is 4 bytes of length, then the text of one USB transfer. The mock must use the same framing.
Used as `STARDriver(io=FramedUSB("127.0.0.1", port))`.
`hamilton-star.md` has a simpler one with text lines (CRLF). Prefer text lines in the real build, because our proxy also reads lines. Keep the "silence when closed" from this one.

```python
import asyncio, socket, struct, time
from concurrent.futures import ThreadPoolExecutor
from pylabrobot.io.io import IOBase

class FramedUSB(IOBase):
    """What STARDriver uses of io.USB, over TCP. Blocking socket + threads, because the reply
    router reads from its own thread and event loop. One frame = one USB transfer."""
    def __init__(self, host, port, packet_read_timeout=3, read_timeout=30, write_timeout=30):
        self.addr, self.read_timeout, self.write_timeout = (host, port), read_timeout, write_timeout
        self.packet_read_timeout = packet_read_timeout
        self._s = None; self._buf = bytearray()
    async def setup(self, empty_buffer=True):
        self._s = socket.create_connection(self.addr, timeout=5)
        self._rx, self._tx = ThreadPoolExecutor(1), ThreadPoolExecutor(1)
    async def stop(self):
        if self._s: self._s.close(); self._s = None; self._rx.shutdown(wait=False); self._tx.shutdown(wait=False)
    async def write(self, data, timeout=None):
        await asyncio.get_running_loop().run_in_executor(self._tx, self._s.sendall, struct.pack(">I", len(data)) + data)
    def _read(self, timeout):
        end = time.time() + timeout
        while time.time() < end:
            if len(self._buf) >= 4:
                n = struct.unpack(">I", self._buf[:4])[0]
                if len(self._buf) >= 4 + n:
                    out = bytes(self._buf[4:4 + n]); del self._buf[:4 + n]; return out
            self._s.settimeout(0.25)
            try: chunk = self._s.recv(65536)
            except socket.timeout: continue
            if not chunk: time.sleep(0.25); continue   # a pulled USB cable is silence too: usb.py:227-229
            self._buf += chunk
        raise TimeoutError("no USB transfer")
    async def read(self, timeout=None, size=None, endpoint=None):
        return await asyncio.get_running_loop().run_in_executor(self._rx, self._read, timeout or self.read_timeout)
    def serialize(self): return {"port": "%s:%s" % self.addr}
```
