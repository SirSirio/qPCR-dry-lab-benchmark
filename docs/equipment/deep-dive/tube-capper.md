# Tube capper/decapper: LVL Technologies SAFE CAP, and the Azenta IntelliXcap 96

Snapshot: 2026-12-26. "Installed" = PyLabRobot 1.0.0b1 in `.venv`. "Main" = PyLabRobot `main`, commit d176232.
Labels: `published`, `reseller`, `code`, `measured` (we ran or measured it), `estimate` (with reasoning), `not found`.
Short names: **LVL** = LVL SAFE CAP 96 Channel. **IXC** = Azenta FluidX IntelliXcap 96. Sources [L1] to [A3] are in section 12.
Driver line numbers: `driver` = `pylabrobot/azenta/fluidx/intellixcap96.py` on main.

## 1. In short

- A **decapper** unscrews the caps of a whole rack of tubes at once. A **capper** screws them on again. This machine does both.
- **LVL:** the right model is the fully automatic **SAFE CAP 96 Channel XT**, article `CDC-96CH-XT-DD`. Its size and its hand-over point are published. **Its command set is not public**, and PyLabRobot has no driver for it.
- **Recommendation:** build the mock as an **IntelliXcap 96**, with **LVL tubes and racks**. Azenta sells an IntelliXcap cartridge for LVL external-thread tubes (48-8013-10), so this is a real combination. This changes the machine the user named, so **the user must agree**.
- **A separate program can replace the IXC.** We ran the unmodified driver against our own stand-in, over TCP.
- **Biggest catch:** one operation sends one rack-wide "done". Nothing tells the driver *which* tube failed, how tight a cap is, or which rack is on the tray. The worst faults are silent.
- **Second catch:** the driver homes the machine by itself after some errors, even with 96 caps in the head.
- **Place:** rack 2, shelf at 700 mm. Second choice: rack 3, shelf lowered to 1000 mm. The old manual bench is out of the arm's reach.
- **Plain passaging does not need this machine.** Taking samples into tubes and making a cell bank do.

## 2. Which model exactly

| LVL product | Works on | How | Robot loading |
|---|---|---|---|
| **SAFE CAP 96 Channel XT**, `CDC-96CH-XT-DD` | full rack of 96, external thread | fully automatic | **yes**: "integrable" |
| 96 Channel IT, `CDC-96CH-IT-DD` | full rack of 96, internal thread | fully automatic | yes |
| 96 Channel Acoustic, `CDC-96CH-AC-DD` | full rack of 96, acoustic tubes | fully automatic | yes |
| 48 Channel XT, `CDC-48CH-XT-DD` | full rack of 48 | fully automatic | yes |
| 24 Channel XT, `CDC-24CH-XT-DD` | full rack of 24 | fully automatic | yes |
| 8 / 6 / 4 channel | one row | hand-held, semi-automatic | no |
| 1 channel | one tube | manual, or semi-automatic | no |

All `published` [L1] [L2] [L3]. XT = external thread, IT = internal thread.

- **How sure is the match?** High that "SAFE capper/decapper" for a robot means this fully automatic family: LVL calls only these "integrated and standalone" [L2]. Medium for the 96 XT version: "SAFE" is the name of the whole LVL range, not of one machine. The five versions share size and weight on LVL's pages, so the choice changes only the tubes.
- **Why 96 XT?** 96-position racks have a 9 mm grid, which fits the pipettes of the STARlet. It is also the version nearest to the PyLabRobot driver.
- One reseller text says that heads can be swapped on one device; LVL's own pages list a separate machine per format. We did not find a manual to settle it.
- Do not confuse it with the LVL *push cap* tools. Those handle rubber mats, not screw caps.

### Two ways to model it

| | (a) LVL with our own small protocol | **(b) IntelliXcap 96 with LVL tubes (recommended)** |
|---|---|---|
| Messages | invented by us, must be marked "not the real one" | known from code; the driver says main operations were checked on hardware (`driver:517`) |
| Driver | we must write that too | exists, 80 tests, unmodified |
| Error codes | none known | about 60, printed in the maker's manual |
| What the player learns | our own invention | how a real machine fails |
| 3D file | none | exists in pull request 1484 |
| Same tubes and racks | yes | yes, with cartridge 48-8013-10 [A1 p.65] |
| Against it | breaks the rule "the real driver talks to the mock" | it is another maker's machine, longer and with a straight tray |

**Take (b).** The purpose is to practise diagnosing real failures, and only (b) has real messages. Call it "IntelliXcap 96" everywhere; do not put an LVL name on it.
Ask LVL for its integration guide at the same time. If it comes, write an LVL driver and change the body. Both machines fit the proposed places.
If the user wants to *see* the LVL machine now, draw the LVL body from section 10 and show the note "speaks the IntelliXcap protocol". That is a mixture that does not exist in reality.

## 3. How it works

| Step | LVL | IXC |
|---|---|---|
| 1. Load | Door opens. A **swing arm** turns the rack holder out to the front | Safety door opens. A **straight tray** slides out |
| 2. Go in | Arm turns back. The rack turns by 90° on the way (`estimate`, below) | Tray slides back |
| 3. Check height | "automatic height detection" [L2]; method not found | A **light curtain** (a row of light beams) looks for caps and measures height [A1 p.16] |
| 4. Unscrew | **The rack is lifted to the head.** 96 drivers turn, spring-loaded steel balls hold the caps [L2] | **The head comes down.** Drivers in an exchangeable **cartridge** grip the caps |
| 5. Keep the caps | Hold them on the drivers, or put them on a **cap rack** | Hold them on the pins, or drop them into a carrier ("waste" or "store") |
| 6. Give the open rack out | same as 1 | same as 1 |
| 7. Screw on | Rack back in, caps on, to a set torque | same |

- The LVL screen shows four buttons: DECAP, CAP, STORE, RETRIEVE, and the text "NO CAPS IN DECAPPER" (`published`, photo [L4]). So it knows whether it holds caps, and it can fetch caps from a cap rack.
- *90° turn:* in the drawing the rack comes out with its short side along the front. In the photo of the inside, 12 caps stand along the front [L4] [L5]. So the rack must turn.
- IXC motors: M1 head up/down, M2 tray, M3 cartridge, M4 safety door [A1 p.18]. Sensors: end switches, light curtain, emergency-stop button.
- If a tube stays closed, the IXC tries again by itself. Then it stops with an error [A1 p.93].
- **At power-on the IXC opens its door and moves the tray out by itself** [A1 p.58]. The arm must not stand there.
- **While caps are held, the machine is busy with this rack.** It cannot take a second rack until the caps are back or stored.
- LVL can read the **rack barcode** [L2]. The IXC driver has no such function.
- **Torque** (turning force): LVL says 7 Ncm for 96-racks, 15 Ncm for 48 and 24 [L6]. Validated for 15 open/close cycles per cap [L7].
- The IXC manual says it is **not for frozen tubes** [A1 p.16]. For LVL: not found.

## 4. Physical facts

Width = left-right facing the front. Depth = front-back.

| Fact | LVL 96 XT | IXC 96 | Source |
|---|---|---|---|
| Width | **387 mm** | 256 mm | `published`: drawing [L5]; [A1 p.24] |
| Depth, closed | **236 mm** (+ about 11 mm socket at the rear) | 464 mm | same; 11 = 385 - 236 - 138, `estimate` |
| Depth, rack holder out | **385 mm** | 585 mm (tray out 121), 671 mm (207) | same; the IXC sums are `estimate` |
| Height | **416 mm** with feet | 340 mm with emergency stop | same |
| Weight | 23 kg | 22 kg | `published` [L2]; [A1 p.24] |
| Power | 110/230 V; watts not found | 100-120 or 220-240 V; 500 W max, 100 W idle | [L2]; [A1 p.26] |
| Compressed air, gas | none mentioned | none mentioned | same |
| Noise | not found | under 70 dB(A) | [A1 p.26] |
| Heat | not found | at most the electric power, `estimate` | |
| Climate | not found | 0-40 °C, 10-90 % humidity in operation. **No hydrogen peroxide gas** | [A1 p.25] |
| Data connection | **not found** | serial cable, RS-232 | [A1 p.26, 95] |
| Free space around it | not found | "well ventilated", number not found | [A1 p.22] |
| Speed | decap 42 s, cap 45 s | 20-40 s | `published` [L2]; [A1 p.55] |
| Life | "more than 100,000 cycles" | cartridge about 5,000 cycles, warning every 2,500 | [L2]; [A1 p.87] |

**LVL's page mixes up its own axes.** The table says "height 408, width 234, depth 388". The text above it says "footprint 408 x 234, height 388". The drawing and the photo agree with each other: about 387 wide, 236 deep, 416 high with feet (408 without, `estimate`). **Use the drawing.**

Hydrogen peroxide gas is a common way to clean a cell-culture room. The PF400 allows it, the IXC does not.

## 5. Hand-over, tubes, workflow and place

### 5.1 The hand-over point

| | LVL | IXC, normal tray | IXC, long tray |
|---|---|---|---|
| Seat height above the base | **149.2 mm** (`published` [L5]) | **31.5 mm** (`published` [A1 p.24]) | same |
| Rack centre in front of the body | **69 mm** (`measured` in [L5]) | **69 mm** (`measured` in [A1 fig. 3-1]; the 3D file says 68) | 155 mm (`measured`) |
| Rack centre from the left side | 216 mm (180.08 + 36.1 from [L5]) | 128 mm, the middle | same |
| Long side of the rack | points **away** from the front | lies **along** the front | same |
| The gripper, coming straight in, holds | the long sides (85.5 mm apart) | the short sides (127.8 mm apart) | same |
| Same grip as | Cytation 5, Cytomat | MicroSpin and the STARlet nest | same |

- This is a point for the IXC: rack from the STARlet nest to the decapper **without changing the grip**. The LVL needs a turning place in between.
- On the LVL the rack ends only about 5 mm from the housing (69 - 63.9). The holder walls are open for 53.8 mm in the middle of the long sides, room for gripper fingers [L5].
- **Added 2026-12-27** (`measured`, [model notes](../../../src/plr_models/intellixcap96/NOTES.md)): four corners of the IXC tray stand 6.5 mm above the seat, and the fingers of a PF400 always pass over one of them. Keep the underside of the
  fingers 8 mm or more above the seat. A grip 20 mm above the seat, as planned below, can be too low. The open safety door ends 93.6 mm above the bench.
- **The long tray (207 mm) cannot be ordered through the driver as one move.** `extend_tray()` raises `NotImplementedError` (`driver:949`), because firmware V49 ignored the command. Plan with 121 mm.
- The driver cannot ask where the tray is. The bit `stage_pos` exists, its meaning is not documented (`driver:364`).
- No plate lids. A rack with its lid must lose the lid first: LX1000 with lid is 52.6 mm high.

### 5.2 Tubes and racks

SBS = the standard outer size of plates and racks, 127.76 x 85.48 mm. All LVL racks have it, ±0.25 mm [L8].

| | **MX500** | **LX1000** | XLX2000 (48-rack) |
|---|---|---|---|
| Working volume | 500 µL | 1000 µL | 2000 µL |
| Rack height, capped / open | 28.6 / 26.8 mm | 48.9 / 47.1 mm | 46.0 / 44.5 mm |
| Rack body; straight lower part | 26.1; 11.3 mm | 41.65; 31.35 mm | not read |
| Tube height without cap | 26.5 mm | 46.8 mm | 44.0 mm with cap off [L10] |
| Inner width at the top; bottom | 6.55 mm; round, radius 2.65 | same | wider |
| Floor of the tube above the rack base | 1.5 mm (0.3 + 1.2) | 1.5 mm | not read |

`published`, drawings and pages [L8] [L9] [L10].

**Can the PF400 carry a rack?** Limits: fingers open 69-134 mm, 500 g ([pf400.md](pf400.md)).

| Check | Result |
|---|---|
| Width | Yes on both sides. On the short sides (127.8 mm) only about 3 mm is free per finger |
| Mass, full LX1000 | about **250 g** (220-300), under 500 g. `estimate`: 96 tubes at 0.8 g, 96 caps at 0.25 g, 96 g liquid, rack about 50 g |
| Mass, full MX500 | about **150 g** (130-190). `estimate`, same way. **Real masses: not found. Weigh one** |
| Power failure | The gripper spring alone holds about 200 g. A full LX1000 rack can slip |
| Height | LX1000: easy, straight wall up to 31 mm. MX500: the wall steps in above 11.3 mm, by about 1-2 mm per side (`measured` in the drawing). Teach its grip width separately |

**Can the STARlet pipette from these racks?** Yes, with open tubes:

- The grid is 9 mm, so 8 channels can work on one column at once.
- PyLabRobot main has **no LVL rack or tube**, and none for Micronic, Matrix or FluidX racks. The general classes `TubeRack` and `Tube` are enough. We wrote both racks from the drawings, and they went onto a plate carrier (`measured`, main):

```text
LX1000 A1 centre (118.38, 145.74) cavity bottom z 187.65 rim z 233.25
MX500  A1 centre (118.38, 241.74) cavity bottom z 187.65 rim z 212.95
Aspirating:  p0: 200.0  samples_tube_A1 ... p7: 200.0  samples_tube_H1      (legacy LiquidHandler, print-only backend)
```

- **Tip check still open.** The tube is 6.55 mm wide at the top and narrower below. Hamilton tips are 8.2 mm at the collar (`code`, `tip_creators.py:28`). PyLabRobot does not know their shape lower down. Expect 300 µL tips to fit; whether a 1000 µL tip reaches the bottom of an LX1000 was not found.
- **The STARlet's own gripper (iSWAP) takes at most 43 mm height and 300 g** ([hamilton-star.md](hamilton-star.md)). MX500 passes. LX1000 (48.9 mm) and XLX2000 do not.

**Recommendation: MX500** for samples. It is the only one that every gripper may carry.

### 5.3 What it does in a CHO workflow

Medium goes from a trough into the plates, so the basic loop (count, spin, change medium, dilute) uses no tubes. The decapper serves four extra steps:

| Step | Tubes | Order of work |
|---|---|---|
| **Samples for later analysis** (best first use) | MX500, 24 cultures x 1 tube per passage; one rack = 4 passages | decap, STARlet adds 200-400 µL, recap |
| **Cell bank** (freezing cells) | LX1000, 1 mL | decap, STARlet adds cells in freezing medium, recap at once |
| **Starting cultures** from a bank | LX1000, **thawed first** | decap, STARlet moves cells to the plate |
| **Small reagents**, stock solutions | MX500 or LX1000 | decap, use, recap |

- **The room has no freezer** and no controlled freezing device. Frozen racks must come in and go out. The first use, samples, has the same limit: tubes need a cold place.
- Freezing medium with DMSO harms cells at room temperature. So for a cell bank, a decapper that stops half-way costs cells, not only time.
- One full cycle on the machine takes about 2 minutes (section 8). Tubes are open during pipetting.

### 5.4 Place in layout D

Computed with `prototypes/container-room/layoutd.py`, unchanged, on a copy of its boxes (`measured`; positions are our proposal, `estimate`). The manual bench was removed. Tool length 162 mm (v23 gripper, as `pf400.md` advises), 20 mm of air. The rack end may be nearer to the decapper itself, as with the Cytation tray.

| | **First choice: rack 2** | | **Second choice: rack 3** | |
|---|---|---|---|---|
| Machine | IXC | LVL | IXC | LVL |
| Low corner x, y, z | 1272, 80, 700 | 1206, 164, 700 | 1922, 80, 1000 | 1856, 250, 1000 |
| Shelf | top at 700, as today | same | **lowered from 1100 to 1000** | same |
| Other changes | **rack 2 deeper: 600, not 400**; shelf 3 from 1100 to 1200 | shelf 3 from 1100 to 1200 | none | none |
| Rack centre x, y | 1400, 613 | 1422, 469 | 2050, 613 | 2072, 555 |
| **Seat above the floor** | **731.5 mm** | **849.2 mm** | **1031.5 mm** | **1149.2 mm** |
| Grip (seat + 20) | 752 | 869 | 1052 | 1169 |
| Shoulder positions, standard arm | 1066-1616 | 1296-1516 | 1716-2266 | 1796-2266 |
| Shoulder positions, extended arm | 886-1696 | 1006-1696 | 1536-2346 | 1586-2366 |
| Free width to the STARlet table, tray out | 696 mm | 823 mm | 696 mm | 711 mm |
| Overlaps | none | none | none | none |

- The arm's fingers reach 143 to 1303 mm above the floor (`container-room.md`; `pf400.md` says 154 to 1314 with the v23 gripper). All four places are inside. The other four stations keep their shoulder positions, and turning from wall to wall is not affected: the script gives the same places as before. (The two reports disagree on where the extended arm can turn; `pf400.md` says everywhere.) Paths between the places were not checked.
- **Why rack 2 first?** It is lower and nearer to the middle of the arm's range, beside the Cytation and opposite the STARlet, where racks go. A person lifts 22-23 kg to 700 mm, not to 1000 mm. It also leaves rack 3, the deep one, free as the sealer's plan B.
- **Price of rack 2 with the IXC:** a person loading the STARlet has 761 mm instead of 961 mm. The LVL has no such price.
- **Do not push the LVL to the wall.** At 60 mm from the wall its rack is at y = 365. The *standard* arm then reaches it from **no** position; the extended arm can.
- Rack 3 at 1100 mm works too. For the LVL the grip is then 1269 mm, only 34-45 mm below the arm's limit. At 1000 mm, 179 mm stay free above the MicroSpin.
- **The old bench place (x 4300) is not usable.** The shoulder stops at x = 2546. The nearest corner is 1837 mm away; the arm reaches 579 mm (standard) or 734 mm (extended). The Cytomat also stands in between.
- **With the sealer** ([plate-sealer.md](plate-sealer.md)): its proposed place is the back wall between STARlet and Cytomat (x 2425-2655, seat 350 mm). We added its box: no overlap, and all our shoulder positions stay the same (`measured`). Its plan B is rack 3 at 1100 mm. Then our second choice is gone, but the first still works.
- Turn off the IXC safety door only if the room door stops everything; the manual allows it in a guarded robot cell [A1 p.15].

## 6. How it communicates

### LVL: not public

We looked at the product pages, FAQ, flyers, download page, catalogue and drawing of LVL, reseller pages, and the web for drivers.
Result: "can be integrated into robotic processes, automated storage systems, and liquid-handling platforms" [L7]. A search result for AutoGen, a US seller, mentions integration "via API"; the page refused our download, so this is **not confirmed**.
Port type, commands, status words, error codes, SiLA (a common lab-device standard): all `not found`. **We do not guess any of them.**

### IXC: transport

- RS-232 serial: 9600 baud, 8 data bits, no parity, 1 stop bit, no handshake (`driver:557`).
- The port opens in `pylabrobot/io/serial.py:259`, `serial.Serial(...)`. **A separate process can stand there** with the start-up line from [mock-servers.md](mock-servers.md) section 3 and the port `socket://127.0.0.1:<port>` (`measured`). A real COM port needs no line.
- `pyserial` is not installed in the project's `.venv`. The class can be created there; `setup()` needs pyserial.
- The real machine must be set to "IntelliXcap mode" (setpoint 86 = 2) on its screen. There is no serial command for it.
- Azenta says the commands differ between firmware versions, and gives the list only on request [A1 p.95].

### IXC: message format

The PC sends one character and ETX (byte 03). The machine answers in **frames**: STX (byte 02), text, ETX. First ACK (byte 06), then the echo, then the result.

```text
PC sends     h ETX
machine      STX 06 ETX   STX hOK ETX                      accepted, starts to move
PC sends     a ETX        (asks about every 1.8 s)
machine      STX 06 ETX   STX aOK ETX   STX StatusBUSY ETX
machine      STX 06 ETX   STX aOK ETX   STX StatusRECAP ETX    done, holds the caps
```

### Commands for the workflow

Origin of the replies: "tests" = the driver's test file, written with the maker's command list and hardware tests. There is no raw recording in the repository.

| Send | Meaning | Reply after `ACK`, `<cmd>OK` | How the end is known |
|---|---|---|---|
| `a` | status | one status word | - |
| `f` / `g` | tray out / in | nothing, or `CommandIgnore` if already there | `StatusOK` or `StatusRECAP`, or `OpenDONE` / `CloseDONE` |
| `h` | decap | nothing | `StatusRECAP` or `DecapDONE` |
| `i` | recap | nothing | `StatusOK` or `RecapDONE` |
| `b` | release caps into a carrier | nothing | `StatusOK` or `StoreDONE` |
| `Q` | one more decap try (echo is `hOK`) | nothing | `StatusRECAP` |
| `Z` | home all, clears errors | nothing | `StatusOK` or `ZDONE` |
| `8` | error code | three digits, `000` = none | - |
| `e` | 12 flags as 0/1 | `100011100000` | - |
| `E` | profile, retry limits | `16032` | - |
| `N` | cartridge number, cycles, serial | `016,000123,00000000` | - |
| `V` | firmware | `0044,0014,0003` | - |
| `l` / `L` | light curtain check off / on | `ErrorDetectOFF` / `ErrorDetectON` | - |
| `j` / `k` | sleep / wake | nothing | `StatusSLEEP` / `StatusOK` |
| `5` `6` `7` `z` | drop caps, head up, door open, home and keep caps | `EjectDONE`, `HeadDONE`, `DoorDONE`, `zDONE` | only in `StatusMANUAL` |

Also there: `c` `C` cartridge out/in, `X` reset counter, `d` `D` dry run, `s` `S` tray step, `+` `-` safety door (`driver:22-54`).

**Status words:** `StatusOK` idle; `StatusBUSY` moving or locked; `StatusRECAP` caps held; `StatusERROR` error, homing clears it; `StatusMANUAL` stopped, a person must look; `StatusSLEEP`; `StatusCAREJECT` cartridge out.

**The 12 flags of `e`, left to right:** caps_on_pins, dry_run_enabled, light_curtain_disabled, safety_door_rs232_disabled, stage_enabled, screw_caps_on, cartridge_installed, standby_active, stage_pos, recover_mode, estop_active, time_for_service.

### A contradiction in the error codes

The driver names the manual (Rev. E) as its source. Some codes do not match the manual page that we opened [A1 p.90, 93]:

| Code | Manual Rev. E | Driver (`driver:166-193`) |
|---|---|---|
| 135 | cap detected; **also** max. decap attempts | cap detected |
| 136 | **max. recap attempts** (repeated on p. 93) | **max. decap attempts** |
| 137 | M3 bottom switch, motor still moving | max. recap attempts |
| 138 | tray open failure | M3 bottom switch |
| 139 | no cartridge; also "cartridge ejected" | tray open failure; no cartridge |
| 148 | light curtain calibration | tray open failure |
| 149 | tray open failure | not in the driver |

The driver also uses a "command list" that is not public, so its numbers may be right for newer firmware. **Not settled.** The mock should follow the driver, and the player should see the raw number. On a real machine, read the screen as well.

## 7. PyLabRobot

- **LVL:** no trace in installed, in main d176232, in any fetched branch, or in the commit messages. (`error_codes.py` of the EL406 matches "lvl", but it means "level".)
- **IXC:** `pylabrobot.azenta.fluidx.FluidXIntelliXcap96`. **Installed and main are identical** for all three files. History: added by #1175 (2026-07-23), error codes and full command set by #1187 (2026-07-28). Device list: status "mostly", kind "decapper". No open pull request changes it; 1484 adds only a 3D file.

```python
FluidXIntelliXcap96(port, timeout=5.0, command_delay=0.3, frame_gap=0.5,
                    poll_interval=1.0, auto_recover=True, recover_timeout=30.0)
```

| Group | Methods (all `async`, default limits in seconds) |
|---|---|
| Link | `setup()`, `stop()`, `send_command(command) -> list` |
| Work | `open_tray(15)`, `close_tray(15)`, `decap(60)`, `recap(60)`, `retry_decap(60)`, `waste(60)` |
| Ask | `request_status()`, `request_error_code()`, `request_extended_status()`, `caps_on_pins()`, `request_firmware_versions()`, `request_cartridge_info()`, `request_profile()` |
| Recover | `home(30)`, `reset_error(None)`, `initialize_keeping_caps_on_pins(30)`, `eject_caps(30)`, `head_up(30)`, `open_safety_door(15)` |
| Tray steps | `step_tray_out(15)`, `step_tray_in(15)`; `extend_tray`, `retract_tray` always raise `NotImplementedError` |
| Cartridge | `eject_cartridge(60)`, `load_cartridge(60)`, `reset_cartridge_counter()` |
| Settings | `set_error_detection_enabled(bool)`, `set_dry_run_enabled(bool)`, `set_safety_door_enabled(bool)`, `standby(15)`, `ready(30)` |

- It is a plain class. It is **not a resource**: it has no size, no rack place and no 3D body. Our world must keep "which rack is on the tray" and "whose caps are in the head".
- **One exception class** for everything: `FluidXError` (`driver:255`), with `title`, `message`, `error_code`, `recoverable`. A broken link gives `serial.SerialException` instead.
- **Every question costs about 0.8 s** (0.3 s wait + 0.5 s silence at the end), `measured`.
- No simulation switch. The tests hold a small `FakeXcapSerial` with scripted replies; it has no state.

What makes this driver a good model for others: it names each reply, separates "accepted" from "finished", reads the error code after a failure, treats "already there" as success only for the tray, and says openly what was not tested on hardware.

## 8. States, timing and failures

### State machine

```text
                 +------------ recap / waste ------------+
                 v                                       |
 off --> IDLE (StatusOK) --decap--> BUSY --> CAPS HELD (StatusRECAP)
            |  ^                      |            |  tray out and in are allowed, caps stay
      sleep |  | wake                 v            v
          SLEEP             ERROR (113 114 117 118 142 143 144)  --home-->  IDLE, or CAPS HELD
                            MANUAL (all other codes)  --person looks, then reset_error()-->  same
```

| Refused | By whom | Result |
|---|---|---|
| decap while caps are held | driver | `FluidXError`, no code |
| recap or waste without caps | driver | `FluidXError`, no code |
| any work in MANUAL | driver | `FluidXError` with the stored code |
| any work with emergency stop pressed | machine | `CommandIgnore`; `setup()` sees `StatusBUSY` and raises |
| cartridge change with caps held | driver | `FluidXError` |

**Nothing checks** that the arm is away, that a rack is on the tray, or that it is the right one.

### How long it takes

| Action | Time | Label |
|---|---|---|
| Decap / recap, LVL | 42 / 45 s | `published` [L2] |
| Decap or recap, IXC | 20-40 s | `published` [A1 p.55] |
| Tray in or out, IXC | about 3 s: tray 0.75 s, door 2.0 s | `measured` in a video of the older machine, corrected 2026-12-27, [model notes](../../../src/plr_models/intellixcap96/NOTES.md) |
| Home | about 15 s | `estimate`: up to four motors one after the other |
| Driver's own delay | 2-3 s per action | `measured` |
| **Decap, tray out, tray in, recap, tray out** | **116 s** | `measured` with 42, 45 and 5 s in our stand-in |

Our `measured` cycle, unmodified driver, real speed:

```text
   0.9 s  setup: OK  (0.8 s)
  45.3 s  decap: OK  (44.3 s)
  53.2 s  open_tray: OK  (7.9 s)
  61.1 s  close_tray: OK  (7.9 s)
 109.3 s  recap: OK  (48.2 s)
 117.2 s  open_tray: OK  (7.9 s)
```

The driver's limit is 60 s. If the machine retries a 42 s stroke by itself, 60 s is too short. Use `decap(timeout=150)`.

### Fault catalogue

`S` = the status word, `C` = the code from command `8`. Codes as in the driver. "Inferred" = from the driver's reading of replies.
Which code belongs to which fault is stated by the manual or driver unless marked.

| # | Fault | Cause | What the machine sends | PyLabRobot | What an operator sees | Kind | Tell it apart | Recovery |
|---|---|---|---|---|---|---|---|---|
| 1 | **No rack on the tray** | arm dropped it, or wrong order | S `StatusERROR`, C `113` (recap `117`) | `FluidXError` 113, `driver:794` | head searches, finds nothing | loud | 113 = saw nothing at all; 114 = saw a wrong height | look, load the rack, home, decap |
| 2 | **Wrong rack or tube height** | LX1000 in an MX500 profile; lid still on | S `StatusERROR`, C `114` (recap `118`) | same, 114 | rack too high or low | loud | check the labware record | change rack or cartridge |
| 3 | **One cap stays on, seen** | cap too tight, worn driver, frozen | own retry, then S `StatusMANUAL`, C `136` (manual: `135`) | `FluidXError` 136, `driver:804`. **It does not say which tube** | 95 caps in the head, 1 on a tube | loud | open the tray and look; a rack photo helps | person removes the cap or tube; then decide about the 95 held caps |
| 4 | **One cap stays on, not seen** | light curtain check switched off with `l` | `StatusRECAP`, normal | **none** | tube still closed | **silent** | `request_extended_status().light_curtain_disabled` | `retry_decap()`; switch the check on again |
| 5 | **Tip hits a cap** (follows 4) | pipette goes into a closed tube | STAR: Z drive error, `er99/00 P102/62`, **inferred** | `HardwareError`, see [hamilton-star.md](hamilton-star.md) fault 11 | noise, bent tip | loud, late | only one channel fails; the cause is one machine earlier | clear the deck, new tips, check all tubes |
| 6 | **Recap fails, seen** | cap crooked on the thread (cross-threaded) | S `StatusMANUAL`, C `137` (manual: `136`) | `FluidXError` 137 | caps partly on | loud | 118 is height, 137 is failed tries | person inspects; new cap; `reset_error()` |
| 7 | **Cap too loose** | worn driver, torque set too low | `StatusOK`, normal | **none** | nothing at first. Days later less liquid | **silent** | weigh the rack, or test torque. Cycle counter from `N` is a hint | recap again; change cartridge; mark samples as doubtful |
| 8 | **Cap too tight** | torque set too high | `StatusOK`, normal | **none** now; fault 3 at the next decap | cracked cap, thread damage | **silent** | fault 3 repeats on the same rack | correct the profile; new caps |
| 9 | **Caps on the wrong tubes** | rack swapped or turned by 180° between decap and recap | `StatusOK`, normal | **none** | everything looks right | **silent** | only rack barcode, camera or our own journal. Turned: A1 gets the cap of H12 | do not use these samples. New caps, record the event |
| 10 | **Caps dropped on the open tubes** | `waste()` with the tube rack still inside | `StatusOK`, normal | **none** (warned in `driver:1170`) | caps lie on the tubes, not screwed | **silent** | `caps_on_pins()` is false but no recap was sent | person removes them; new caps |
| 11 | **Home with caps in the head** | next call after a 117/118 error; driver homes by itself (`driver:1015`) | `Z`; then `StatusRECAP`, or `ZDONE`, or caps fall. **Real behaviour unknown** | none, or `FluidXError` "timed out" after 30 s | caps move, maybe fall | silent or loud | read `caps_on_pins()` before the next call | **set `auto_recover=False`** |
| 12 | **Power lost with caps held** | power cut between decap and recap | no answer; later unknown. `S` after restart: `not found` | `FluidXError` "No status reply" or timeout | caps still on the pins; tray moves out at power-on | no answer | after restart ask `e`, first flag | manual: "Attempt recap" on the screen [A1 p.93]. First check that the *same* rack is there |
| 13 | **Emergency stop pressed** | person or loose plug | `StatusBUSY`; `e` flag 11 = 1; C `238` | at `setup()`: `FluidXError` "not ready". During work: timeout or 238, inferred | red button down | loud or no answer | flag 11 separates it from a long move | release, look, `reset_error()` |
| 14 | **Tray blocked** | arm or rack in the way, dirt | S error, C `151`, `153`, `154` closing; `148`, `139` opening | `FluidXError` with code | tray stops half-way | loud | codes name the direction | free it by hand, home |
| 15 | **Safety door blocked** | rack stands too high, cable | C `112`, `115`, `116`, `119`, `121`, `141` | same | door stops | loud | door codes, not tray codes | free it, home |
| 16 | **Tube comes up with its cap** | tube stuck in the cap, rack not holding it | C `152`: tube seen after the retry, caps screwed back | same, 152 | tube hangs from the head | loud | 152 against 136 | open slowly, look under the head |
| 17 | **Light curtain dirty or dead** | dust, loose cable | C `200`, `201`, `145` to `147` | same | red light | loud | it fails with every rack | clean the window [A1 p.86], service |
| 18 | **Wrong cartridge** | internal-thread cartridge with external-thread tubes | `N` gives another number; the stroke fails as 3, 2 or 7 | none before the stroke | caps not gripped | loud or silent | compare the cartridge number at every start | change it |
| 19 | **Link cut** | cable or USB adapter gone | nothing; TCP closes | `serial.SerialException` | **decap goes on and finishes** | loud | new link: `StatusBUSY`, then `StatusRECAP` | do not send decap again. New driver, wait, ask |
| 20 | **Cable silent** | loose wire, wrong mode (setpoint 86) | nothing | "Decapping timed out", then "No status reply: []" | machine works normally | no answer | the machine's own screen | same as 19 |
| 21 | **Flag answer has 11 characters** | firmware difference | 11 digits instead of 12 | `FluidXError` "Unexpected extended status width", `driver:391` | nothing wrong | loud | `request_status()` still works | use the status word; do not guess the flags |

**What the driver can never detect:** faults 4 (when the check is off), 7, 8, 9, 10, and which tube is concerned in 3 and 6.

### Real output of the stand-in (`measured`)

```text
===== no-rack
   6.2 s  decap: FluidXError code=113 recoverable=True | ... no light curtain trigger was detected while scanning for caps ...
  11.2 s  next call, open_tray: OK  (4.9 s)          <- the driver homed by itself; the error is gone from the machine
===== cap-left-silent
   6.2 s  decap: OK  (4.3 s)                         <- one tube is still closed
===== recap-height
  10.3 s  recap: FluidXError code=118 recoverable=True | ... Invalid tube height detected ...
  11.1 s  caps_on_pins: OK True
 [IntelliXcap96 socket://...] latched in StatusError; homing to recover before continuing.
  43.7 s  open_tray (auto_recover): FluidXError | Homing (error recovery) timed out: did not reach ('StatusOK',) within 30.0s
===== link-cut
   4.8 s  decap: SerialException | read failed: socket disconnected
   7.1 s  new object, setup: FluidXError | Decapper is not ready (StatusBUSY) ... The E-STOP reads as released ...
===== silent-cable
  15.4 s  decap: FluidXError | Decapping timed out: did not reach ('StatusRECAP',) within 12s
  16.2 s  request_status: FluidXError | No status reply: []
```

- **After `recap-height`:** in our stand-in the caps stay up, so the status is `StatusRECAP` after homing. The driver waits only for `StatusOK` or `ZDONE`. When our stand-in also sent `ZDONE`, the same call worked. What the real machine sends is not known.
- **After `link-cut`:** a new `setup()` fails while the machine still moves, and names the emergency stop as a possible cause. That is a false trail. Wait and try again.

### Rules for our workflow program

1. Create the driver with `auto_recover=False`. A program should not move a head with caps in it without a decision.
2. Keep a journal: which rack, which way round, whose caps. Recap only if it is the same rack.
3. Read the `error_code` before any other call.
4. Check before pipetting: `caps_on_pins()` true, light curtain check on, status `StatusRECAP`.
5. Move the arm away before every tray command and before power-on.

## 9. Simulating it

**What exists:** nothing with a state. `FakeXcapSerial` in the tests replays fixed answers. We ran the 80 tests of main: all pass (`measured`).
**What we ran:** a throwaway stand-in as a separate process, about 70 lines, with the unmodified main driver over TCP. Tested: 12 different runs, healthy and faulty.
**Not run:** the real machine, a real COM port, LVL's interface, cartridge change, `waste()`, and the four manual-mode commands.

### Design of the stand-in to write

Physical state (machine):

| Name | Values |
|---|---|
| `tray` | in, out, moving, blocked |
| `door` | open, closed, blocked |
| `head` | 96 places, each empty or a cap with an identity |
| `cartridge` | number, thread type, cycles, wear |
| `mode` | ok, busy, error, manual, sleep; `error_code` |
| `detect`, `dry_run`, `door_enabled`, `estop`, `powered` | yes / no |
| `motion` | command, end time in lab time |

Shared world: rack on the tray (identity, turned or not, lid), and per tube: cap identity, tightness in Ncm, thread damage, volume, open since when.

| Command | Change | Time |
|---|---|---|
| `f`, `g` | tray and door; the rack goes with the tray | 5 s (`estimate`) |
| `h` | check height; each cap moves from tube to head; tightness decides about fault 3 | 42 s, or draw 20-40 s for the IXC |
| `i` | caps go to the tube **below them now**; new tightness 7 Ncm | 45 s, or 20-40 s |
| `b` | caps leave the head; if a tube rack is there, they lie loose on it | 45 s (`estimate`) |
| `Z` | clears the error; caps stay or fall: a setting, default **stay**, marked unknown | 15 s (`estimate`) |

- Send `StatusBUSY` from the moment of acceptance. The driver may ask 0.8 s later. If it sees `StatusOK` then, it believes the tray has already moved.
- Accept a new connection at any time and keep moving without one. That makes faults 19 and 12 honest.
- Put faults 1-11 and 14-18 into the machine or world, faults 19-21 into the proxy (see [mock-servers.md](mock-servers.md)).
- Evaporation (`estimate`, for a visible effect only): a closed tube loses nothing, a loose one a little per day. No source for a rate was found.
- Good hidden faults: 7, 9 and 4 followed by 5. In these the first message comes from another machine, or never.

If the user prefers way (a) after all: one JSON line per message over TCP, version text `lvl-safe-cap-SIMULATED-PROTOCOL/0`, the words DECAP, CAP, STORE, RETRIEVE from the real screen, and error *names* without numbers. Say "not LVL's protocol" in the first answer.

## 10. 3D model

**IXC:** `pylabrobot/azenta/fluidx/resource_model/azenta_intellixcap96.glb` in pull request 1484 (not in main).

- 82 kB, compressed with Draco, so the viewer needs the Draco decoder. Licence: the repository is MIT; the file names no other licence.
- Outer size 256 x 466.3 x 340 mm with the logo, 464.4 deep without it (`measured`). That fits the manual. Units are metres, y up in the meshes. Origin: front-left-bottom corner, x to the right, y to the back, z up (`measured` from the node positions).
- **No part moves as delivered.** Three nodes for joints exist but they are empty; door, tray and head are merged into other meshes (`measured`). The tray is drawn inside the machine.
- **But the empty nodes carry useful data** (`measured`: read from the file; its author marks the strokes as estimated or derived):

| Node | Moves | Stroke | Its rule |
|---|---|---|---|
| `JOINT_Front_access_door` | up | 116 mm, `estimate` | only when the head is up; stays up while the tray is out |
| `JOINT_Rack_stage_eject` | to the front | 148 mm: from 80 mm inside to 68 mm in front | only with door and head up |
| `JOINT_96_spindle_head_lift` | up | 58 mm, `estimate` | only with door closed and tray in |

- To animate: draw our own tray (138 wide, seat at 31.5 mm), rack and door as children, move them with these strokes, and hide nothing. A better way is to split the mesh in a 3D program.

**LVL:** no file found. Build it from boxes. Origin: front-left-bottom corner of the housing.

| Part | Size w x d x h (mm) | Low corner x, y, z | Moves | Label |
|---|---|---|---|---|
| Housing, white | 387 x 236 x 408 | 0, 0, 8 | no | `published` drawing; 8 mm feet are `estimate` |
| Opening with glass door | about 240 x 5 x 90 | 53, -3, 136 | slides sideways, `estimate` | `measured` in the drawing |
| Screen | about 160 x 3 x 95 | 117, -3, 275 | no | `measured` in the drawing |
| Rack holder | 95 x 138 x 20 | 168, -138, 136 | with the arm | `published` 168.32, 138, 136.5; width `measured` |
| Seat (empty node) | - | 216, -69, 149.2 | with the holder | `published`, `measured` |
| Swing arm | reaches to x = 315 | from the post at about x 290, y 60 | turns about 90° | 168.32 + 147.18 `published`; post `estimate` |
| 96 caps in the head | diameter 9, pitch 9 | under the head | up and down | pitch `published` [L8] |

For a simple picture let the holder slide and turn in one move.

## 11. Open questions

1. **User:** is an IntelliXcap 96 with LVL tubes accepted in place of the LVL machine?
2. **LVL's interface:** port, commands, codes, SiLA. Only LVL can answer. Contacting them is a step for the user.
3. Azenta's command list: which numbers are right for 135 to 139, 148 and 149?
4. What does homing do with held caps? What is the status after a power cut with caps held?
5. Mass of a full rack. Weigh it.
6. Tip shape against the 6.55 mm tube opening.
7. Meaning of `stage_pos`, and whether setpoint 3 equals 121 mm.
8. Where would frozen racks be kept? The room has no freezer.
9. LVL: power, noise, free space, use with frozen tubes: `not found`.

### Contradictions with project documents (we changed nothing)

- `docs/plans/13-cell-workcell-state.md`, next step 2: "use the freed manual-bench space of layout D if the arm can reach it". It cannot; about 1100 mm are missing.
- `container-room.md` places the standard arm, `pf400.md` recommends the extended arm. Our places work with both.
- `docs/equipment/README.md` line 76 lists the IntelliXcap with "none" for simulation. Still right: there is only a test helper.

## 12. Sources

LVL Technologies
- [L1] Capper overview: https://lvl-technologies.com/en/capper/
- [L2] 96 XT page: https://lvl-technologies.com/en/cappers/96-xt-version/ (also `/48-xt-version/`, `/24-xt-version/`, `/96-it-version/`, `/96-acoustic-version/`)
- [L3] Flyer 96-48-24: https://lvl-technologies.com/wp-content/uploads/2023/12/LVL_96-48-24-Capper_Flyer_EN-1.pdf ; flyer 8-6-4: https://lvl-technologies.com/wp-content/uploads/2023/12/221017_Capper_Flyer_en-1.pdf
- [L4] Photos: https://lvl-technologies.com/wp-content/uploads/2023/11/CDC-96-48-24-Channel-Capper.png and https://lvl-technologies.com/wp-content/uploads/2023/12/96ChannelCapperWhileCapping.png ; video: https://vimeo.com/896889178 (we saw only its still picture)
- [L5] **Dimension drawing**: https://lvl-technologies.com/wp-content/uploads/2023/11/Screenshot-2024-06-06-105846.png
- [L6] How to use screw caps: https://lvl-technologies.com/wp-content/uploads/2024/12/how-to-use-SCREW-CAPS.pdf
- [L7] Capper FAQ: https://lvl-technologies.com/en/safe-capper-decapper-systems-faq/
- [L8] LX1000: https://lvl-technologies.com/en/safetubes/lx1000/ ; drawings `2024-03-12_LX1000_*.png` in https://lvl-technologies.com/en/distributor-downloads/
- [L9] MX500: https://lvl-technologies.com/en/safetubes/mx500/ ; drawings `2024-03-12_MX500_*.png`, same place
- [L10] XLX2000: https://lvl-technologies.com/en/safetubes/xlx2000/
- Copyright of LVL. We link pictures and drawings and copy none.

Azenta
- [A1] IntelliXcap user manual 319430 Rev. E (2023); not linked: the maker gives it to customers only, not for distribution. Copyright of Azenta
- [A2] Driver and tests: https://github.com/PyLabRobot/pylabrobot/tree/main/pylabrobot/azenta/fluidx ; pull requests https://github.com/PyLabRobot/pylabrobot/pull/1175 and https://github.com/PyLabRobot/pylabrobot/pull/1187
- [A3] 3D file: https://github.com/PyLabRobot/pylabrobot/pull/1484

Third parties
- Reseller text with size and "under 50 seconds": https://www.selectscience.net/product/safe-r-96-48-24-channel-capper
- Refused automatic download (HTTP 403), not used: https://autogen.com/lvl-2d-tubes/safe-capper-decapper/ , https://www.thomassci.com/p/safe-cap-fully-automatic-96-channel-de-/capper-for-internal-thread-caps , https://medicalexpo.com/prod/lvl-technologies/product-112725-1065573.html , https://www.pathtech.com.au (LVL page)

Neighbour reports: [pf400.md](pf400.md), [plate-sealer.md](plate-sealer.md), [container-room.md](container-room.md), [hamilton-star.md](hamilton-star.md), [mock-servers.md](mock-servers.md).
