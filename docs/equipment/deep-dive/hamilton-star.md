# Hamilton Microlab STAR family: STARlet, STAR, STARplus, with the iSWAP gripper

Snapshot: 2026-12-26. PyLabRobot "installed" means `1.0.0b1` in the project's `.venv`. "main" means commit `d17623222` (2026-12-25).

Labels: `published` = read in a manufacturer's document. `reseller` = read on a third-party page. `code` = read in PyLabRobot source. `measured` = measured from a 3D model or by running code. `estimate` = reasoning, written out. `not found` = searched, no answer.

Short names used for sources: **[Man]** = Hamilton Operator's Manual 627043_04, page numbers as printed. **[Bro]** = Hamilton brochure, pages 36-37. Links are in section 12. File paths starting with `star/` mean `pylabrobot/hamilton/star/`. Line numbers are for the installed version unless "main" is written.

## 1. In short

- The STAR is a liquid handler: a machine that moves liquid with pipettes on an arm. Its plate gripper, the **iSWAP**, rides on the same arm.
- **Build a separate mock process that speaks the Hamilton text protocol over TCP.** Plug it in through the `io=` argument of `STARDriver`. About 18 lines of glue are needed. The driver and its parsing code stay unmodified. This was built in a scratch folder and it works on installed, on main and on the legacy driver (section 9).
- Model the **STARlet**, with 8 channels of 1000 µL, an iSWAP, and the left side open.
- **Biggest catch, liquid:** with default settings a clog is **silent**. PyLabRobot sends no pressure limits, so the STAR reports success. Even when a clog is reported, PyLabRobot books the piston travel as liquid taken. The volume record is then wrong.
- **Biggest catch, plates:** both 24 deep-well plates in PyLabRobot are 44.0-44.2 mm high. Hamilton's iSWAP limit is 43 mm and 300 g.
- **Biggest catch, layout:** the iSWAP reaches only about 92-97 mm past the left wall and about 27 mm past the right wall. It reaches nothing behind. It can serve one well-chosen neighbour on the left. The other machines need another transport.
- **Biggest catch, restart:** a plain `setup()` on a STAR that is already running throws away mounted tips with their liquid, and parks the iSWAP without asking whether it holds a plate.

## 2. Which model exactly

| Model | Deck tracks | Outer width | Weight, 8 channels | Label, source |
|---|---|---|---|---|
| STARlet | 30 | 1124 mm | 135 kg | published, [Man] §7.1 p.167 |
| STAR | 54 | 1664 mm | 145 kg | published, [Man] §7.1 p.167 |
| STARplus | 71 | 2160 mm | 205 kg | published, [Man] §7.1 p.167 |

A **track** is one 22.5 mm slot on the deck. Carriers (metal frames that hold plates or tips) slide onto tracks.

STARplus tracks disagree between sources: 71 ([Man]), 82 (older brochure MR-0805-03), 76 (PyLabRobot recording), 78 (PyLabRobot deck). This does not matter if the STARlet is chosen.

Options that change the machine:

- **Channels:** up to 16 independent pipettes of 1000 µL, or up to 8 of 5 mL.
- **CO-RE 96 head** (also "multi probe head"): 96 pipettes that move together. It adds about 263-326 mm of width.
- **iSWAP:** the plate gripper on the arm. Revision 03 and later reach lower than revisions 00-02 (section 5).
- **CO-RE grippers:** two paddles that two pipetting channels pick up to carry a plate. Deck only.
- **Autoload:** a sled that pulls carriers in and reads barcodes. It adds depth at the front.
- **TADM:** pressure monitoring (section 8). It is "a software option and therefore not available by default" (published, [Man] §2.1.11 p.43).

**Recommendation: STARlet.** It is the narrowest, the project already simulates it, and its 30 tracks hold five 6-track carriers (`estimate`: 30 / 6). That is enough for tips, 24-well plates, medium and waste. A STAR costs 540 mm more wall length. The iSWAP reaches the same distance past the walls on both, so a STAR does not help the neighbours.

## 3. How it works, step by step

1. One **X-arm** carries everything and moves left-right over the deck.
2. The **channels** hang on the arm. Each moves by itself front-back (Y) and up-down (Z). Neighbours must stay at least 9 mm apart (18 mm for 5 mL channels) (published, [Man]).
3. A channel pushes into a tip, and an O-ring expands to hold it. A sleeve sensor says "tip present".
4. To aspirate, the channel goes down to the liquid. It finds the surface with **cLLD** (capacitance liquid level detection: the electrical signal changes when a conductive tip touches liquid) or **pLLD** (the same idea with air pressure). It can also go to a computed height without any detection.
5. A piston moves up inside the channel. Air pressure pulls liquid into the tip. A pressure sensor sits in this air column.
6. To dispense, the piston moves down.
7. The channel drops the tip into waste or back into its rack.
8. The **iSWAP** has five drives: Y, Z, elbow, wrist, gripper. X comes from the shared arm. While the iSWAP works the channels cannot, because they share the arm.

Sensors that matter for faults: tip-present sleeve per channel, pressure sensor per channel, capacitance per channel, gripper force and jaw position, front cover switch, carrier-present sensors (with autoload).

The front cover is a hinged hood that a person opens. There is **no service door that a robot can open**.

## 4. Physical facts

Width = left-right when facing the front. Depth = front-back. Height = up from the bench.

| What | Value | Label, source |
|---|---|---|
| STARlet width × depth × height | 1124 × 795 × 903 mm, without autoload | published, [Man] §7.1 p.167 |
| STARlet depth with autoload | 1006 mm | published, [Man] §7.1 p.167 |
| STARlet depth, brochure | 781 mm manual load, 1011 mm autoload | published, [Bro] |
| STARlet depth with autoload tray in carrier load position | **1236.5 mm** | published, [Man] §8.3 drawings |
| STARlet width with 96 head | 1450 mm ([Man]) or 1387 mm ([Bro]) | published, sources disagree |
| STAR width × depth × height | 1664 × 795 (autoload 1006) × 903 mm | published, [Man] §7.1 p.167 |
| STAR width with 96 head | 1927 mm ([Bro]) or 1990 mm (MR-0805-03). [Man] prints 1450, which is smaller than the plain STAR, so it looks like a typing error | published |
| STARplus width | 2160 mm; 2486 mm with 96 head | published, [Man] §7.1 p.167 |
| Weight STARlet | 135 kg; 150 kg with 96 head | published, [Man] §7.1, [Bro] |
| Weight STAR | 145 kg; 160 kg with 96 head | published, [Man] §7.1, [Bro] |
| Weight STARplus | 205 kg; 220 kg with 96 head | published, [Man] §7.1 |
| Weight STARlet in a real product | about 170 kg, in a configuration with a decapper | published, flyer F-2306-02 |
| Deck surface above the bench | **178.5 mm**, feet included | published, [Man] §8.3 drawings |
| Highest labware on the deck | 140 mm above the deck | published, [Man] §7.1, [Bro] |
| Feet, STARlet | 800 mm apart in width (first one 163 mm from the left), 500 mm apart in depth (rear one 91 mm from the back) | published, [Man] §8.3 |
| Hamilton's own bench for a STARlet | 1824 × 1007 mm with doors, table 822.5 mm high; includes PC space on the left | published, [Man] §8.3 |
| Total height on that bench | 1725.5 mm; deck surface 1001 mm above the floor | published, [Man] §8.3 |
| Service clearance | No number is given. The manual says the front and the sides must be accessible | `not found`; text in [Man] p.6 |
| Power, 600 VA version | 100/115/230 VAC, 50/60 Hz, fuse 6.3 A (100/115 V) or 3.15 A (230 V) | published, [Man] §7.5 p.171 |
| Power, 1000 VA version | 115/230 VAC, fuse 10 A or 5 A | published, [Man] §7.5 p.171 |
| Standby | 100 VA | published, [Man] §7.1 |
| Heat | All power becomes heat: 600 W at full load | published, [Man] §7.5 p.172 |
| Compressed air, gas, water | None is listed in the technical data | `not found` as a requirement; [Man] §7 |
| Plugs | Left side; mains plug at the front of the left side | published, [Man] §7 |
| Data link | USB cable to a PC; Ethernet or USB with the LAN board; RS-232 is no longer supported | published, [Man] |
| Filter hood | SCAP: a HEPA filter hood that blows clean air from the top down over the deck. Fits all three sizes and can be added later; a UV light is an option. Useful for cell culture. Its size and mass: `not found` | published, [Man] §2.4.13 p.87 |
| Room | 15-35 °C, 30-85 % humidity without condensation, up to 2000 m altitude, no direct sunlight | published, [Man] §7.5 and p.6 |
| Noise | below 65 dB(A) running, below 46 dB(A) standby | published, [Man] §7.5, [Bro] |

**For the container.** Three things need room:

- The front: people load carriers there and open the hood. With autoload, the tray needs 1236.5 mm of depth measured from the rear of the machine.
- The left side: plugs, and the only useful iSWAP window.
- Humidity: a container needs climate control, because 85 % without condensation is the limit.

**The project's equipment list** should use 135 kg for a bare STARlet with 8 channels. Add the iSWAP and carriers. The mass of the iSWAP alone was `not found`.

## 5. Where a robot hands over a plate

### Limits of the plate

| Limit | Value | Label, source |
|---|---|---|
| Plate height for iSWAP | 5-**43** mm | published, [Man] §7.15 p.177 |
| Mass for iSWAP | "300 g filled Deep Well Plate" | published, [Man] §7.15 p.177 |
| Same limits for the CO-RE gripper | 43 mm, 300 g | published, [Man] |
| Gripper opening | 72-108 mm, or 72-132 mm (Landscape version) | published, [Man] §7.15 |
| Grip force | 5-16 N, 9 N by default | published, [Man] §7.15 |
| Placement repeatability | ±0.5 mm | published, [Man] §7.15 |

**This is a conflict to settle before buying anything.** The 24 deep-well plates in PyLabRobot are higher than 43 mm:

| Plate definition | Height | Well | Label, source |
|---|---|---|---|
| `cor_axy_24_wellplate_10mL_Vb` (installed) | 44.24 mm | 17 × 17 mm, 42 mm deep, V bottom, about 11.2 mL | code |
| Thomson 931568 (main only) | 44.0 mm | 10 mL, U bottom | code |

Mass (`estimate`): 24 wells × 5 mL = 120 g of liquid, at about 1 g/mL. That leaves 180 g for the plate and lid. The mass of an empty 24 deep-well plate was `not found`, so weigh one. PyLabRobot checks neither height nor mass, so the mock should.

The gripper itself fits: the plate is 85.5 mm wide on the short side.

### Reach of the iSWAP

Hamilton's drawings and the PyLabRobot code were compared. They agree.

| Side | Plate centre can be this far outside the wall | Label, source |
|---|---|---|
| Left, STARlet | 97 mm (no extension housing) / 92 mm (with housing) | published, [Man] §8.3 drawings; `measured` from code: 97.1 mm |
| Right, STARlet | 27 mm / 26 mm | published, [Man] §8.3; `measured` from code: 29.1 mm |
| Left / right, STAR | 93 / 27 mm | published, [Man] §8.3; `measured` from code: 97.1 / 32.1 mm |
| Rear, all | None. The grip centre stays at least 61 mm **inside** the rear wall | `measured` from code |
| Front, all | Reaches about the front wall, but the front cover is there. Not usable | `measured` from code, [Man] §7.15 |

How this was computed (`measured`): elbow X = arm X − 32.8 mm. Arm links are 137.8 mm and 137.7 mm, so the straight arm adds 275.5 mm. The arm X range comes from PyLabRobot's recorded configuration. The STARlet result is −213.3 to 1042.9 mm in deck coordinates. Assumption: arm fully straight, nothing in the way.

**What this means on the left.** A plate that sticks out sideways (127.8 mm long in X) with its centre at 97 mm has its near edge about 33 mm from the wall and its far edge about 161 mm away (`estimate`: 97 ± 63.9). So the neighbour's nest must be **almost touching the STARlet**. Its nest centre must be within 97 mm of its own side wall.

**On the right** the plate stays half inside the STAR. Only a tray that slides *into* the STAR would work.

**Usable band in depth, left side:** 469 mm long, starting 123-124 mm from the rear (published, [Man] §8.3).

**Height.** The manual gives grip height Z 0 to +282 mm for iSWAP revision 03 or later, and +100 to +282 mm for revisions 00-02 (published, [Man] §7.15). The deck surface is at Z 100. The deck surface is 178.5 mm above the bench. So the gripper works from about 78.5 mm to 360.5 mm above the bench (`estimate`: 178.5 − 100 and 178.5 + 182). For old revisions it cannot go below the deck surface.

### Which neighbours can it serve without another arm?

| Neighbour | Answer | Why |
|---|---|---|
| Reader or imager with a sliding tray | Possible on the left | Only if the tray, fully out, puts the plate centre within 97 mm of the STARlet wall, 78-360 mm above the bench |
| Incubator transfer station | Possible on the left | Same test. It competes for the same single place |
| Plate centrifuge | Unlikely | Rotor buckets sit deep inside the housing. A loader tray that comes out is needed |
| All three at once | **No** | There is one usable side, 469 mm deep |

The real test for each machine is one number: the distance from its side wall to its plate centre with the tray out. A shuttle (a small sliding tray) or an external arm solves the rest.

The STAR side of an external hand-over: a plate position on a carrier near the front, or a tray that sticks out on the left. An external arm must not enter while the X-arm moves. The STAR offers no "deck is free" signal of its own in PyLabRobot, so the orchestrator must hold that lock.

### Low-level commands for off-deck places

The legacy driver has two commands for exactly this: `C0PO` (get from "hotel") and `C0PI` (put into "hotel"). They approach sideways with a depth `hd` of 0-300.0 mm. The comments name "a cytomat or a centrifuge" as examples. They are in `star.unsafe`, `legacy/liquid_handling/backends/hamilton/STAR_backend.py` from line 14153 (code).

## 6. How it communicates

### Connection

- USB, vendor `0x08AF`, product `0x8000` (code, `star/driver/master.py`). It is not a serial port.
- The driver writes text to a USB endpoint and reads text back. A reader thread matches replies to waiting commands by the `id` number.
- Main also contains `hamilton/transport/text_tcp/io.py`, class `HamiltonTextTCP`, port 24652, lines ending CRLF. Its notes say the same text protocol runs over a socket on the STAR V. So a TCP mock is not an invention: a real machine does the same.

### Format of a command

```
C0   TP   id0123   xp05004 05004 00000&   yp2418 2328 0000&   tm1 1 0&   tt01 ...
|    |    |        |
|    |    |        two-letter parameter, then one value per channel; "&" closes a short list
|    |    four-digit counter, repeated in the reply
|    two-letter command
two-character module
```

(Spaces between fields are added here for reading. The wire has none.) Most lengths are in 0.1 mm and volumes in 0.1 µL. Commands sent straight to a drive use motor steps, called increments.

| Module | Meaning |
|---|---|
| `C0` | master, coordinates everything |
| `X0` | X-arm |
| `P1`...`PG` | pipetting channels 1-16 |
| `R0` | iSWAP |
| `H0` / `D0` | 96 head / 384 head |
| `I0` | autoload |

### Format of a reply

- `C0TPid0123er00/00`: success. First number = main error, second = trace (detail) code.
- `C0ASid0148er99/00 P120/82`: `99` means "a submodule has the error". Then each faulty module follows: `P1`, main code `20`, trace code `82`.
- `er00` or `er94` (no slash): reply from a module that was addressed directly. Only a trace code.
- Query replies carry data: `C0RTid0136er00/00rt1 1 0 0 0 0 0 0` = tips on channels 1 and 2.

A command to several channels can fail on one channel and succeed on the others. The driver reports which ones (`channels_that_faulted`, `star/driver/errors.py:875`).

### Message catalogue for the workflow

Reply labels: **recorded** = found in a PyLabRobot test or shipped recording that came from a device. **inferred** = built to satisfy the parser, and accepted by the unmodified driver in our run. No reply below was taken from a manual, because no public firmware command set was found.

| Step | Command sent (real text from our run) | Reply | Reply label |
|---|---|---|---|
| Discover hardware | `C0RMid0001` | `C0RMid0001kb07kp08` | inferred |
| Extended configuration | `C0QMid0002` | `...ka010001ke00000000xt30xa30xw08000xl03xn00xr00xo00xm03500xx06000xu3540xv3700kc0kr0ys090kl360km360ym6065yu0060yx0060` | inferred |
| X limits | `C0RUid0003` | `...ru00950 08002 00000 00000` | inferred, values from the shipped recording |
| Arm size | `C0UAid0004` | `...ua05952 00000 -03232 +09772 00000 00000` | inferred, values from the shipped recording |
| Serial number | `C0RIid0005` | `...si0000snMOCK` | inferred |
| Firmware version | `C0RFid0006` | `...rf7.6S 25 2021_11_05 (GRU C0)` | value recorded, framing inferred |
| Already initialised? | `C0QW` | `qw0` or `qw1` | inferred |
| Initialise instrument | `C0VI` | `er00/00` | inferred |
| Initialise channels, **discard tips** | `C0DI` | `er00/00` | inferred |
| Initialise iSWAP | `C0FI` | `er00/00` | inferred |
| Park iSWAP | `C0PG` | `er00/00` | inferred |
| All channels up | `C0ZA` | `er00/00` | inferred |
| Move X-arm | `C0KX...xs#####` | `er00/00` | inferred |
| Tip pick-up | `C0TPid0123xp05004 05004 00000&yp2418 2328 0000&tm1 1 0&tt01tp2264tz2164th2476td0` | `C0TPid0123er00/00` | inferred |
| Tips present? | `C0RTid0136` | `C0RTid0136er00/00rt1 1 0 0 0 0 0 0` | inferred |
| Piston position | `P1RDid0154` | `P1RDid0154rd11057` | inferred |
| Aspirate | see below | `C0ASid0148er00/00` | inferred |
| Dispense | `C0DSid0165dm2 2 2&tm1 1 0&xp02978 ... dv05183 ... ta300 ... lm0 0 0&...` | `C0DSid0165er00/00` | inferred |
| Tip drop | `C0TRid0170xp05004 05004 00000&yp2418 2328 0000&tm1 1 0&tp2264tz2184th2476te2476ti1` | `C0TRid0170er00/00` | inferred |
| Get plate (legacy) | `C0PPid0044xs03254xd0yj3062yd0zj2193zd0gr1th2800te2800gw4go1308gb1245gt20ga0gc0` | `C0PPid0044er00/00` | inferred |
| Put plate (legacy) | `C0PRid0045xs03254xd0yj4022yd0zj2193zd0th2800te2800gr1go1308ga0gc0` | `C0PRid0045er00/00` | inferred |
| Plate in gripper? | `C0QP` | `ph0` or `ph1` | inferred |
| Cover closed? | `C0QC` | `qc0` or `qc1` | inferred |

A full aspirate command, as sent:

```
C0ASid0148at0 0 0&tm1 1 0&xp02798 02798 00000&yp3332 3152 0000&th2450te2450
lp2302 2302 2302&ch000 000 000&zl1876 1876 1876&po0100 0100 0100&zu0032 0032 0032&
zr06180 06180 06180&zx1876 1876 1876&ip0000 0000 0000&it0 0 0&fp0000 0000 0000&
av05183 05183 05183&as1000 1000 1000&ta000 000 000&ba0000 0000 0000&oa050 050 050&
lm0 0 0&ll1 1 1&lv1 1 1&zo000 000 000&ld00 00 00&de0020 0020 0020&wt10 10 10&
mv00000 00000 00000&mc00 ...
```

(Cut at the end.) `tm` = which channels, `xp`/`yp` = position, `zl` = liquid height, `av` = volume, `as` = speed (100.0 µL/s), `lm0` = liquid level detection off. We asked for 500 µL and the driver sent 518.3 µL. This is the **liquid class** correction: a table that adjusts the piston for each liquid and tip.

Two parser traps for whoever writes the mock (`measured`):

- Position replies need **two** numbers, for example `P8RZid0450rz+14909 +14914` (recorded). One six-character number does not parse.
- A reply **without any `er` field counts as success**. `C0ASid0001` alone is accepted.

### Error codes

All tables are in `star/driver/errors.py`. The file is identical on main.

Main codes, with the class that PyLabRobot raises inside `STARFirmwareError.errors` (code):

| Code | Class (line) | Meaning |
|---|---|---|
| 01 | `CommandSyntaxError` (32) | wrong command text |
| 02 | `HardwareError` (39) | drive blocked, low power |
| 03 | `CommandNotCompletedError` (49) | an earlier error stopped it |
| 04 | `ClotDetectedError` (59) | clot found by capacitance |
| 05 | `BarcodeUnreadableError` (69) | barcode |
| 06 | `TipTooLittleVolumeError` (79) | too little liquid |
| 07 | `TipAlreadyFittedError` (90) | tip already there |
| 08 | `HamiltonNoTipError` (100) | no tip |
| 15 | `NotAllowedParameterCombinationError` (171) | parameters conflict |
| 16 | `CoverCloseError` (181) | cover |
| 17 | `AspirationError` (191) | aspiration failed |
| 20, 26 | `TADMMeasurementError` (222) | pressure curve left its band |
| 21 | `NoElementError` (232) | expected plate is missing |
| 22 | `ElementStillHoldingError` (242) | plate still in gripper |
| 23 | `ElementLostError` (252) | plate lost |
| 24 | `IllegalTargetPlatePositionError` (262) | bad iSWAP target, or iSWAP not parked |
| 25 | `IllegalUserAccessError` (273) | cover opened or carrier removed while running |
| 27 | `PositionNotReachableError` (283) | out of reach |
| 28 | `UnexpectedLLDError` (293) | liquid found where it should not be |
| 29 | `AreaAlreadyOccupiedError` (303) | area blocked |
| 99 | `SubsystemError` (355) | look at the submodule |

Trace codes that matter (code, line in `errors.py`):

- Channels: 52 dispensing drive movement (693), 54 outside permitted area (695), 55 Y-drive blocked (696), 57 Y movement (698), 60 Z-drive blocked (699), 62 Z movement (701), 65 squeezer blocked (703), 70 no liquid level found (707), 71 not enough liquid (708), 75 no tip picked up (713), 76 tip already picked up (714), 77 tip not dropped (715), 80 not correctly aspirated (717), 81 clot detected (718), 82 below lower pressure limit (719), 83 above upper pressure limit (720), 36 stop during execution (688).
- iSWAP: 52/53 Y (803-804), 62/63 Z (807-808), 72/73 elbow (811-812), 82/83 wrist (815-816), 92/93 gripper (822-823), 94 plate not found (824), 96 plate not available (825), 97 unexpected object found (826).
- X-arm: 50-55 (845-850).
- Autoload: 36 "Hamilton will not run while the hood is open" (642), 81 no carrier present (657).

**Which pairs are real?** Only these pairs of main code and trace code appear in PyLabRobot's tests: `08/75`, `07/76`, `99/00`, `02/98`, `H002/11`, `C0XL er12/00` and `er02/00`. All other pairs in this report (for example `20/82` or `21/94`) are **inferred** by joining the two tables. A web search for recorded ones found nothing.

**The two drivers raise different things.** v1 raises `STARFirmwareError`, and the class from the table is inside its `errors` dictionary. Only the legacy driver then translates some of them into general PyLabRobot errors (`errors.py:939`, called at `STAR_backend.py:224`): code 07 becomes `HasTipError`, code 08 or trace 75 becomes `NoTipError`, trace 70 or 71 becomes `TooLittleLiquidError`, trace 54 becomes `TooLittleVolumeError`.

## 7. PyLabRobot

There are two drivers:

| | v1: `pylabrobot.hamilton.star` | legacy: `pylabrobot.legacy...STARBackend` |
|---|---|---|
| Entry point | `STARlet`, `STAR`, `STARPlus` | `LiquidHandler(backend=STARBackend(), deck=...)` |
| Pipetting | yes, high level | yes, high level |
| Move a plate with one call | **no**, single joints only | **yes**, `lh.move_plate(...)` |
| Simulation | `STARlet(simulation=True)` | `STARChatterboxBackend` prints commands |
| Our mock works | yes | yes |

This matters: a workflow with plate moves uses legacy for the gripper, or writes its own get/put from v1 joints. `docs/RESEARCH-NOTES.md` already says there is no high-level iSWAP move. That is right for v1 only.

### Constructors (installed)

```python
STARlet(deck, simulation=False, declared_configuration_json=None, driver=None, name=...,
        size_x=..., size_y=..., size_z=..., extension_housing=True, left_side_panel_installed=False)
await star.setup(skip_device_initialization, skip_pipettes, skip_iswap, skip_head96,
                 skip_head384, skip_autoload)          # all optional
await star.stop()
STARDriver(deck=deck, io=None, read_timeout=..., ...)  # star/driver/master.py:109-119
```

`STAR` and `STARPlus` take the same arguments.

### Public methods (installed; number = line in the feature file under `star/driver/features/`)

**`star.pipettes`** (`pipettes.py`)

- Main actions: `pick_up_tips` 4223, `aspirate` 5993, `dispense` 6818, `drop_tips` 4489, `return_tips` 4615, `discard_tips` 4649, `empty_tip` 2080, `empty_tips` 2128, `initialize` 2187, `consolidate_tip_inventory` 4685.
- Questions: `sense_tip_presence` 490, `request_y_positions` 866, `request_stop_disc_z_positions` 925, `dispensing_drives_request_uL_positions` 1751.
- Moves: `move_to_x_position` 1303, `move_to_y_positions` 1437, `move_to_safe_z` 1718, `probe_z_max` 1699.
- Probing: `probe_x_using_clld` 2354, `probe_y_using_clld` 2464, `probe_z_using_clld` 2704, `probe_z_using_plld` 3062, `probe_z_using_ztouch` 3257, `probe_liquid_heights` 3649, `probe_liquid_volumes` 3744, `probe_z_heights_using_ztouch` 3861, `probe_tip_presence_via_pickup` 4756, `probe_tip_inventory` 4806.
- Pressure: `request_channel_pressure` 4857, `set_tadm_mode` 4887, `start_tadm_monitoring` 4931, `read_tadm_curve` 5004, plus request 4901, clear 4911, reset 4920, stop 4969.

```python
aspirate(containers, volumes, use_channels, resource_offsets, liquid_heights, lld_mode, flow_rates, *,
         hamilton_liquid_classes, jet, blow_out, piston_volumes, search_speed=10.0, approach_speed=125.0,
         clot_detection_heights, limit_curve_indices, ...)
```

`dispense` is similar. Liquid heights and flow rates are per channel.

**`star.iswap`** (`iswap.py`)

- `initialize` 945, `park(traverse_height=None)` 3151, `request_is_parked(tolerance_increments=2)` 3052, `make_space` 1366.
- `elbow_move_to_x_position` 1161, `elbow_move_to_y_position` 1264, `elbow_move_to_z_position` 1506, `rotate_to_angles` 1836.
- `gripper_open` 2512, `gripper_close` 2523, `gripper_close_with_force_sensed_width_window(width, grip_strength=5, width_tolerance=2.0)` 2566, `gripper_probe_for_object(expected_width, band, stop_trigger, current_limit)` 2663, `recover_gripper_drive` 2834.
- `request_joint_state` 2928, `request_pose` 3018, `request_plate_gripped` 2354, `gripper_request_counters` 2294, `gripper_request_latest_force_applied` 2317, `gripper_request_width` 2337.

**`star.core_grippers`**: `pick_up_tools` 492, `pick_up_resource` 766, `drop_resource` 885, `return_resource` 989, `probe_resource_exists_using_ztouch` 1036, `return_tools` 548, `request_tool_attached` 129.

**`star.head96`**: `initialize` 553, `pick_up_tips` 664, `drop_tips` 756, `return_tips` 828, `discard_tips` 864, `probe_z_using_clld` 1078, `probe_liquid_height` 1198, `aspirate` 2078, `dispense` 2665, `mix` 2919.

**Others**: front cover `request_state` 53, `enable_control` 79, `disable_control` 87. X-arm `request_position` 439, `move_to_x_position` 483, `move_x_relative` 570. Autoload `load_carrier` 1578, `unload_carrier` 1467, `sense_carrier_presence_on_deck` 1085.

This list covers the methods found useful for the workflow. Small internal and conversion helpers are left out. For the exact signature of one method, use `inspect.signature`.

### Minimal example, checked by running it against the mock

```python
deck = STARLetDeck(name="deck")
star = STARlet(deck=deck, driver=STARDriver(deck=deck, io=TcpTextIO("127.0.0.1", port)),
               extension_housing=False)
await star.setup()
```

`TcpTextIO` is in section 9. Output (`measured`):

```
setup ok in 1.88s, 242 lines, driver=STARDriver
[Hamilton STAR] Connected on TcpTextIO
  Firmware: master 7.6S 25 2021_11_05 (GRU C0), pipettes 4.0S j 2022-03-16, ... iswap 4.1S 2011-12-19
      channels: 8 (1000uL) | 96-head: none | 384-head: none | iSWAP: wide gripper
```

### Installed against main: differences that matter here

| Topic | Installed | main |
|---|---|---|
| Pressure limits (TADM) | can read curves, cannot write limits | `set_tadm_limit_curves` (`pipettes.py:5556`), `read_tadm_curves` 5790, `tadm_monitoring` option (#1717, 2026-12-08) |
| Deck check | no | track count of the deck must match the device |
| Unsupported settings | may be found late | refused before moving (#1759, #1765) |
| Tip return | - | to the spot it came from (#1719) |
| Channel Y speed default | 250 mm/s | 275 mm/s (#1608) |
| More start-up questions | no | reads channel speeds back with `PxRA`; a mock must answer |
| Thomson 24-well plate, `PLT_CAR_L5PCR` | no | yes |
| iSWAP code, `cover.py`, `errors.py` | - | nearly the same, or the same |

**4 mL and 5 mL tips do not work.** `hamilton_24_tiprack_4000uL_filter` and `hamilton_24_tiprack_5000uL` raise `NotImplementedError: Tip diameter is not defined`. Checked by running it on installed; main has the same check.

### Open pull requests

| Branch | What it changes | Tested on hardware? |
|---|---|---|
| `pr-1735` | `park()` refuses when a plate is held | not reported |
| `pr-1736` | a read error makes all waiting commands fail, and the reader keeps reading | not reported |
| `pr-1756` | remembers where mounted tips came from, after a restart | not reported |
| `pr-1741` (draft) | models the smaller single-rail X-arm | not reported |

`pr-1735` and `pr-1736` fix real problems that we reproduced (section 8). The mock is a good test for them.

### 24 deep-well plates and gentle handling of CHO cells

- **Carrier:** `hamilton_plate_carrier_L5_ac` (182090): 5 plates, 6 tracks. The project already uses it.
- **Channels per column:** wells are 18 mm apart and channels need 9 mm. So 4 channels fill one column of 4 wells. Two channels per well are possible.
- **Volume:** a 1000 µL channel takes at most 1065 µL per stroke (code). Moving 3-5 mL takes 3 to 5 strokes per well (`estimate`: 5000 / 1065 = 4.7).
- **5 mL channels** would do it in one stroke, but PyLabRobot cannot create the tips.
- **96 head:** four tips would enter each well (`estimate`: 9 mm against 18 mm pitch). It treats all wells the same, so it cannot correct each well to its own cell count. Use it only for equal volumes.
- **Tips:** wide-bore 1000 µL filter tips, 1.20 mm opening (235677) or 3.20 mm (235541). Both can be created in PyLabRobot.
- **Speed:** Eppendorf's cell-culture advice says small openings raise shear, and aspirating is more critical than dispensing: aspirate slowly (`published`). No CHO-specific maximum speed for a STAR was found.
- **Settling:** CHO cells sink. Mix before taking a sample. Mixing time: `not found`.
- **Volume check:** the Axygen plate has no "height from volume" function in PyLabRobot, only "volume from height". Give `liquid_heights` yourself or use liquid level detection.
- `Porvair_24_wellplate_Vb` is **not** a deep-well plate (3.5 mL troughs). Do not choose it by name.

## 8. States, timing and failures

### State machine

```
OFF -> CONNECTED -> INITIALISING -> READY <-> BUSY
                                      |         |
                                      |         +-> STOPPED ON ERROR -> (questions, recovery) -> READY
                                      +-> COVER OPEN -> (close, initialise if asked) -> READY
```

The mock must hold more than one state word. What is refused depends on these separate facts:

| Fact in the mock | Values | Asked with | Changed by |
|---|---|---|---|
| initialised | yes / no | `C0QW` | `C0VI` |
| iSWAP initialised | yes / no | `R0QW` | `C0FI` |
| tip on channel n | yes / no | `C0RT` | `C0TP`, `C0TR`, `C0DI` |
| piston of channel n | steps (liquid **plus air**) | `PxRD` | `C0AS`, `C0DS`, `C0DI` |
| X, Y, Z of channels | position | `X0RX`, `C0RY`, `C0RZ` | every move |
| iSWAP joints | steps | `R0RY`, `R0RZ`, `R0RW`, `R0RT`, `R0RG` | iSWAP moves |
| plate gripped | yes / no | `C0QP` | get / put |
| cover | open / closed | `C0QC` | a person |
| liquid in each well, clog in each tip, which plate where | hidden truth | **no query exists** | - |

Refusals the mock should make: aspirate or drop without tip (`08/75`), pick-up onto a channel with a tip (`07/76`), put without a plate, pipetting while the iSWAP is not parked (main code 24), any motion with the cover open.

### Timing

| Action | Time | Label, source |
|---|---|---|
| 96 wells, 100 µL, 8 channels, with tip change | 320 s | published, [Bro] |
| 96-head plate copy | 35 s | published, [Bro] |
| Liquid flow | volume / flow rate; 518 µL at 100 µL/s = 5.2 s | estimate from the command text |
| Channel Y / Z | 250 mm/s; 125 mm/s with 800 mm/s² | code |
| Search for liquid | 10 mm/s | code |
| iSWAP Y | 220 mm/s | code |
| iSWAP Z | 118 mm/s, 644 mm/s² | code |
| iSWAP elbow / wrist | 75 °/s / 100 °/s | code |
| iSWAP jaws | 48 mm/s, closing 27.7 mm/s | code |
| X-arm | `not found` | not in the code we read |
| Get and put one plate | about 10-15 s without the X move | estimate: four Z strokes of 100 mm (3.4 s), Y 300 mm twice (2.8 s), elbow and wrist turns (about 2 × 2 s), jaws (about 1 s), plus ramps |
| Start-up (`C0VI`) | `not found`. The driver waits up to 300 s | code |

These code speeds can replace the "illustrative" iSWAP numbers in `src/twin/motion.py` (y 150 and z 60 mm/s, jaws 1.0 s, turn 1.5 s). Keep the X value and mark it as unknown.

### How a clog shows itself

The STAR has four ways to notice a problem in the tip.

1. **TADM** (pressure curve against a band). The STAR measures the pressure in the tip while the piston moves, one value every 10 ms (reseller, UniteLabs). You store a lower and an upper limit curve. Outside the band = error. Trace 82 below, 83 above.
2. **MAD** (Monitored Air Displacement). The STAR looks at the shape of the pressure curve. Individual channels only.
3. **Capacitance clot check.** After aspirating, the tip rises. If the signal stays connected to the liquid too long, a clot hangs from the tip. Error 04, trace 81. It works only when cLLD was on for that aspiration.
4. **Liquid level detection**: the surface is not where expected. Trace 70 or 71.

Shapes of the aspiration curve (published, [Man] §2.1.8 p.41, §2.1.11 p.43, and Hamilton's TADM article):

```
pressure
   0 |--.                      .---      normal: drops, flat part, comes back at the end
     |   \____________________/
     |
   0 |--.  ._______________________      air:    drops, then jumps back up early
     |   \/
     |
   0 |--.
     |   \                               clog:   drops deep and stays low
     |    \_________________________
```

| What happens | Aspiration curve | Dispense curve |
|---|---|---|
| Clogged tip | below the band | above the band |
| Short sample, air | above the band | - |
| Leak | - | below the band |

TADM is weak below 10 µL, and it does not tell you how much volume is missing (reseller, UniteLabs). That is no problem for mL volumes.

**Can PyLabRobot read the curves? Yes**, installed and main. Recorded replies from main's tests: `P8RPid0001rp-0123` (pressure now, in Pa), `P8QLid0002qm1ql0003 0001 ...` (3 points stored), `P8QNid0003qn-0439 -0434 -0434` (the points, in Pa). In a band stored in the tests, the lower limit goes from −64 to −191 Pa and the upper limit from +56 to −71 Pa.

**Can PyLabRobot set the limits?** Only main. On installed, a limit curve must already be stored in the machine. TADM mode must be switched on before the tip is picked up. Curve 0 never triggers.

**So, for our model:** in "healthy defaults", a clog returns `er00/00`. The real machine should do the same: the manual says that without TADM, blocked tips "are not detected by the system" (published, [Man] p.12), and PyLabRobot sends no limit curve and no liquid detection (code). To make a clog loud, the workflow must switch TADM on and give a limit curve. This is a good lesson for the fault modes.

### What we saw when we ran it (`measured`, installed)

```
=== clot
   EXC STARFirmwareError | {'Pipetting channel 1': TADMMeasurementError(
       'TADM measurement out of lower limit curve')}, C0ASid0148er99/00 P120/82
   wells after: [3827.3, 3500]
```

Well 1 had 4000 µL. The piston moved 172.7 µL before the stop, so the model wrote 3827.3 µL. With a clogged tip, less than that was really taken. **The model is wrong and gives no warning about it.** Channel 2 finished normally. Both tips are still mounted.

### Fault catalogue

"Recorded pair" or "inferred" tells where the main/trace pair comes from. The channel numbers are examples. All classes are in `star/driver/errors.py`, and they arrive inside a `STARFirmwareError` (868).

| # | Fault, physical cause | What is sent | Exception (line) | What an operator sees | Kind | Tell it apart by | Recovery |
|---|---|---|---|---|---|---|---|
| 1 | **Clog, TADM on.** Cells or a clump block the tip | `er99/00 P120/82`, inferred | `TADMMeasurementError` (222) | run stops, tip stays on | loud | pressure stays low until the end | discard tip and content, new tip, **measure the well again**, mix, retry |
| 2 | **Clog, default settings** | `er00/00` | none | nothing; a well with too few or too many cells | **silent** | only later: cell count, level, weight | switch TADM on; check the level after aspirating |
| 3 | **Clot hanging from tip**, cLLD on | `er99/00 P104/81`, inferred | `ClotDetectedError` (59) | string of material on the tip | loud | signal lasts while the tip rises | "Move Up" 10 mm, dispense back, new tip |
| 4 | **Short sample.** Air gets in | TADM on: `er99/00 P120/83`, inferred. Off: `er00/00` | `TADMMeasurementError` (222) or none | bubbles, tip partly empty | loud / **silent** | pressure returns early | dispense back, find the level, retry lower |
| 5 | **No liquid level found.** Empty well, foam, tip not conductive | `er99/00 P106/70`, inferred | `TipTooLittleVolumeError` (79); legacy: `TooLittleLiquidError` | tip goes down to the search end | loud | trace 70; only with LLD on | check volume and plate, then retry or skip the well |
| 6 | **Not enough liquid** for the depth | `er99/00 P106/71`, inferred | as 5 | tip near the bottom | loud | trace 71: level found, then too low | take less |
| 7 | **Aspiration failed** | `er99/00 P117/80`, inferred | `AspirationError` (191) | wrong volume | loud | trace 80 | discard, new tip |
| 8 | **No tip at pick-up.** Empty spot or rack shifted | `er99/00 P208/75`, recorded pair | `HamiltonNoTipError` (100); legacy: `NoTipError` | channel comes up without tip | loud | trace 75 on `C0TP` | ask `C0RT`, use the next spot |
| 9 | **Tip already fitted**, often after a restart | `er99/00 P107/76`, recorded pair | `TipAlreadyFittedError` (90); legacy: `HasTipError` | old tip still on | loud | trace 76 | ask piston and tips first, then empty and discard |
| 10 | **Tip lost or not dropped** | not dropped: trace 77, main code `not found`. Fell off: nothing until the next command | trace text (715) | tip on the deck | loud / **silent** | `C0RT` against the model | discard again; look at the deck |
| 11 | **Channel drive blocked.** Crash with labware | `er99/00 P102/62` (Z) or `/57` (Y), inferred | `HardwareError` (39) | noise, channel stops low | loud | trace 5x = Y, 6x = Z | person clears it, all up, initialise |
| 12 | **X-arm error** | `C0KX...er02/00` ran as `HardwareError`; submodule form with 50-55 inferred | `HardwareError` (39) | arm stops | loud | module `X0` | person checks, initialise |
| 13 | **Plate not found by the iSWAP** | `er99/00 R021/94`, inferred | `NoElementError` (232) | jaws close on nothing | loud | trace 94 | plate is still at the source, or already missing: look before retrying |
| 14 | **Plate lost while moving** | main code 23, trace 96, pair inferred | `ElementLostError` (252) | plate on the deck, spill | loud if checked | `C0QP` says 0 during a move | **stop, a person is needed**. Never retry |
| 15 | **Plate slipped or crooked, still gripped** | `er00/00` | none | plate sits on the edge of the nest | **silent** | jaw width differs from expected | check width after each grip; camera |
| 16 | **Cover opened** while running | `er99/00 P125/36 P225/36`, inferred | `IllegalUserAccessError` (273) | everything stops at once | loud | every active channel reports | close, ask the state, initialise again |
| 17 | **Machine stops answering** | nothing | `TimeoutError` after the read timeout | nothing moves | **no answer** | default wait is 300 s for aspirate and dispense, 120 s for tips | shorter timeout; then ask the state. The action may have been done |
| 18 | **Link dropped** | connection closes | none at first; see below | nothing | **no answer** | reader thread is dead | reconnect with skip options |
| 19 | **iSWAP not parked** when pipetting starts | main code 24, trace `not found` | `IllegalTargetPlatePositionError` (262) | command refused | loud | code 24 | park, if the gripper is empty |
| 20 | **Wrong plate, carrier in wrong track** | `er00/00` | none | all correct, on the wrong samples | **silent** | barcode only | read barcodes at each hand-over |

An operator at the real Hamilton software gets these choices after an error: Repeat, Available, Continue, Waste, Bottom, Air, Exclude, Move Up (published, [Man] §3.3.2.2 p.119-120). A recovery menu for the agent can copy them.

Also from the manual (p.117): when channel 1 fails, channels 2-8 may report "execution error" only because they were stopped. **Look for the first real cause.**

**Faults the driver cannot detect at all:** clog, air or short sample with default settings; wrong liquid; wrong plate; dripping during travel; cells that have settled; a plate that sits crooked; a leaking seal; contamination.

### Silence and lost connections (`measured`)

- **Hang:** the mock accepts the aspirate and never answers. Result: `TimeoutError: Timeout while waiting for response to command C0AS...`. The next command worked normally. With default settings this takes **300 s**.
- **Dropped socket:** worse. The reader thread dies. With `read_timeout=3` there was still **no exception after 8 s**. The waiting command fails only when another command starts the reader again. Same on main. `pr-1736` works on this.
- **Real USB cable pulled:** the USB read code hides the error, so it looks like a hang (code).

Advice: the orchestrator needs its **own** clock around each command. It must not trust the driver to return.

### What is true after a failure or a restart?

We started the driver against a mock that already had two tips, 500 µL in each and a plate in the gripper (`measured`, same on main):

| Start with | Sent to the machine | Result |
|---|---|---|
| `setup()` | `C0ZA`, `C0RT`, **`C0DI`**, `C0ZA`, `R0QW`, **`C0PG`** | tips and liquid thrown away; iSWAP parks while holding a plate, no `C0QP` question |
| `setup(skip_pipettes=True, skip_iswap=True)` | `C0ZA`, `C0RT`, `R0QW` | nothing lost; tips, 500 µL and gripped plate can all be read |

`stop()` is safer: it does ask, and leaves the iSWAP alone when it holds a plate (`master.py:456`).

**Rule for our program:** after a crash, always connect with both skip options first. Ask `C0RT`, `PxRD`, `C0QP`, `C0QC` and the positions. Decide. Only then initialise. Which plate and which liquid it is can only come from our own saved log.

One bug, confirmed by running: `gripper_probe_for_object` should return `None` when nothing is there. On the real-style reply `R0GB...er94` it raises `STARFirmwareError` instead (`iswap.py`, near line 2738).

## 9. Simulating it

### What exists

| Tool | What it does | Own process? | Text protocol? | Faults? |
|---|---|---|---|---|
| `STARlet(simulation=True)` → `star/driver/simulator.py` | Replaces methods inside Python. Good geometry, liquid search, tip state, optional motion time | no | commands are logged, but answers are Python values, not reply text | no |
| `STARChatterboxBackend` (legacy) | prints commands, fixed configuration | no | no reply text | no |
| `LiquidHandlerChatterboxBackend` (legacy, used by the project) | prints actions; never drives the iSWAP | no | no | no |
| `pylabrobot.io.capture` / `validation` | records USB traffic, replays the exact same order | no | yes | only what was recorded |
| Shipped JSON recordings | configuration read from a real STAR; the STARlet and STARplus files are **derived** from it | - | no | no |
| **Our scratch mock** | 128 lines, standard library only | **yes** | **yes** | **yes** |

We ran `STARlet(simulation=True)`: liquid height probing on the 24-well plate gave 17.19 mm for 4 mL, and the well showed 3500 µL after taking 500 µL. So use it as the reference for geometry. It skips the reply parser, so it cannot test error handling.

### The seam

**Bytes leave the driver at one place:** `star/driver/master.py:144`, `self.io = io or USB(...)`. After that only `self.io.write()` and `self.io.read()` are used.

Can a separate process answer on the real USB path? **Not without pretending to be a USB device** (vendor 08AF), which needs a driver-level emulator. So the smallest honest seam is the `io` argument. Everything above it, including command building, reply matching and error parsing, is the real code.

The whole seam (`measured`, works):

```python
class TcpTextIO(IOBase):
  def __init__(self, host, port, poll=0.5):
    self.host, self.port, self.poll, self.buf = host, port, poll, b""
  async def setup(self):
    self.sock = socket.create_connection((self.host, self.port))
    self.sock.settimeout(self.poll)
    self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
  async def stop(self):
    self.sock.close()
  async def write(self, data, timeout=None):
    self.sock.sendall(data + b"\r\n")
  async def read(self, timeout=None):        # runs in the driver's reader thread, may block
    while b"\r\n" not in self.buf:
      try: d = self.sock.recv(65536)
      except socket.timeout: raise TimeoutError("nothing yet")
      if not d: raise ConnectionError("mock closed the connection")
      self.buf += d
    line, self.buf = self.buf.split(b"\r\n", 1)
    return line
```

For legacy: `b = STARBackend(); b.io = TcpTextIO(host, port)`.

Tested with it: start-up, tip pick-up, aspirate, dispense, tip drop, `move_plate` (legacy), missing tip, clog, open cover, missing plate, hang, dropped link, restart. On main: start-up, one full cycle, clog, restart, dropped link.

### Design for the stand-in to write

1. **One process, one TCP port, one line in, one line out.** Same framing as `HamiltonTextTCP`: ASCII, CRLF.
2. **Two states kept apart.** *Reported* state (what the queries answer) and *true* state (liquid in each well and tip, clogs, real plate position). Hidden faults live in the difference.
3. **Physics, small:** well volumes, tip volume, piston position. Clogged tip: the piston moves, only a share of the liquid follows. Drip: true volume falls with time.
4. **Pressure curves:** for each aspirate, make a list of Pa values every 10 ms with one of the three shapes above. Compare it with the limit curve named in the command (`gj`, `gk`). No limit curve = answer `er00/00`. Answer `PxQL` and `PxQN` so the agent can look at the curve.
5. **Time:** reply only when the action would be done. Use the speeds in section 8. A speed factor makes tests fast.
6. **One action at a time per module.** The real C0 reports "busy" traces 40-53 (code).
7. **Control channel on a second port**, never seen by the driver: set a fault, read the true state, move the cover. Healthy / known / hidden modes and the sealed random seed live here.
8. **Checks that PyLabRobot lacks:** plate higher than 43 mm, heavier than 300 g, iSWAP target out of reach. Write them to the mock's log. The real machine gives no error for a plate that is too high, so do not invent one.
9. **Start condition as a parameter:** cold, or already running with tips, liquid and plate.

Size (`estimate`): the scratch mock is 128 lines and passes all tests above without autoload, 96 head and pressure curves. The complete one for this workflow is probably 400-600 lines.

**What the mock cannot prove:** that a real STAR sends exactly these replies. Most replies are inferred from the parser. One captured USB log from a real run (made with `pylabrobot.io.capture`) would turn them into recorded ones. This is the most valuable thing to ask the community for.

## 10. 3D model

Files are in `pylabrobot/hamilton/star/resource_model/`, in the installed package and in main. The repository has the MIT licence. The shapes come from the manufacturer's 3D models, and no separate licence note was found, so **use them from the package and do not copy them here**.

| File | Size W × D × H, mm (`measured`) |
|---|---|
| `STARlet.glb` | 1130 × 792.6 × 903 (133 KB) |
| `STAR.glb` | 1667 wide (90 KB) |
| `STARPlus.glb` | 2163.5 wide (168 KB) |
| dual-rail X-arm | 402.7 × 711 × 377 |
| iSWAP column | 170 × 59.3 × 424.6 |
| iSWAP link 1 | 163.4 × 25.5 × 15.3 |
| iSWAP gripper body | 59 × 90 × 20.3 |
| iSWAP finger / pad | 135 × 8 × 7 / 37 × 4 × 17 |
| autoload tray, STARlet / STAR | 935 or 1445 × 250 × 102.2 |
| left extension housing | 265 × 779 × 855 |

- **Units and axes:** metres, **Z up**. Standard GLB files are Y up, so a normal viewer shows it lying down unless you turn it.
- **Origin:** front left bottom corner.
- **Moving parts:** each file has one node and no animation. The moving parts are *separate files*. PyLabRobot places them: X-arm (X), iSWAP column (Y, Z), link 1 (elbow), gripper body (wrist), two fingers (open/close), autoload sled and tray.
- **Not moving:** the front cover. It is part of the base. For the "cover open" fault, draw your own flat panel with a hinge at the top.
- **`pr-1741`** adds the smaller single-rail arm.
- PyLabRobot is a few mm wider than Hamilton's number (1130 against 1124 mm). Its deck surface is 180.5 mm above the base; the manual says 178.5 mm. Good enough for the scene.

The models are good. No boxes are needed.

## 11. Open questions and what was not found

**To decide**

1. Which 24 deep-well plate? Both known ones are 44 mm, above the 43 mm limit. Ask Hamilton, or find a lower plate.
2. Which single neighbour gets the left side?
3. Autoload (barcodes, but 1236.5 mm depth when loading) or manual load?
4. Installed version or main? Only main can set pressure limits.

**Not found, and where we looked**

- Recorded replies for clog, short sample, plate errors and cover open: PyLabRobot tests, forum and web search.
- Public Hamilton firmware command set: web search.
- X-arm speed, start-up time: PyLabRobot code, manual, brochure.
- Service clearance as a number: manual p.6 and §7.
- Mass of an empty 24 deep-well plate; mass of the iSWAP.
- A maximum pipetting speed for CHO cells on a STAR; mixing time for 24 deep-well plates.
- Whether a STAR without stored limit curves accepts `limit_curve_indices` from the installed version.
- A public example of an iSWAP loading a centrifuge or incubator directly.

**Corrections to project documents**

- `docs/RESEARCH-NOTES.md`, "Not found: the deck surface's height above the bench": it is **178.5 mm** (published, [Man] §8.3).
- Same file, iSWAP limits marked "low" confidence for the STARlet: now confirmed by Hamilton's own STARlet drawing (97 mm left, 27 mm right). "Left side only" is right.
- Same file, Z range 0 to +282: only for iSWAP revision 03 and later. Older ones start at +100.
- Same file, "a strip about 0-210 mm left of the deck's edge": measured from the machine's outer wall, only 97 mm of that is outside.
- Same file, 140 mm labware height from a brochure snippet: confirmed in the manual.

## 12. Sources

Manufacturer (opened and read)

- **[Man]** Microlab STAR Line Operator's Manual 627043_04: https://www.gmc.vu.lt/images/GMKC/Bioinzinerijos_lab/Microlab_STAR_Line_Operators_Manual_.pdf (hosted by a university)
- **[Bro]** Hamilton brochure pp. 36-37: https://info.hamiltoncompany.com/view/449349329/36-37/
- Brochure MR-0805-03: https://www.ld.ru/catalog/images/hamilton/MR-0805-03_STAR_LINE_web.pdf
- Flyer F-2306-02, Aliquot STARlet: https://www.trillium.de/fileadmin/user_upload/F-2306-02_Aliquot_STARlet_Flyer.pdf
- STAR brochure at EPFL: https://www.epfl.ch/research/facilities/gene-expression-core-facility/wp-content/uploads/2018/08/Microlab-STAR-Brochure.pdf
- Hamilton on TADM: https://www.mynewsdesk.com/se/hamilton-robotics/blog_posts/control-the-liquid-with-tadm-10548

Third party (opened and read)

- UniteLabs, TADM on the STAR: https://docs.unitelabs.io/operate/devices/hamilton-star/tadm/
- Eppendorf, shear stress in cell culture: https://www.eppendorf.com/ie-en/lab-academy/life-science/cell-biology/how-to-avoid-shear-stress-in-cell-culture/

Known but not read: Hamilton's web pages for the STAR and its pressure-data guide, and flyer F-2505-01, returned HTTP 403. US patents 7477997 and 7867769 were not opened.

Code: https://github.com/PyLabRobot/pylabrobot, installed `1.0.0b1` and main `d17623222`; pull requests 1735, 1736, 1741, 1756.
