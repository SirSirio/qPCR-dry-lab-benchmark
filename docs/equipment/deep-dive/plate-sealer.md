# Plate sealer: Azenta Automated Roll Heat Sealer (formerly a4S)

Date: 2026-12-26. Code claims say "installed" (PyLabRobot 1.0.0b1 in our `.venv`) or "main d176232".
Labels: `published` (maker's document), `reseller`, `code`, `measured` (we ran or measured it), `estimate`, `not found`.
Short source names such as [MAN] are listed in section 14.

## 1. In short

- A **plate sealer** presses a hot block on a piece of film. The film melts onto the rim of the plate.
- **Build:** a mock of the **Azenta a4S**. It is the only sealer that PyLabRobot rates "full". It needs no compressed air. Its command manual is public.
- **Proof:** the real, unmodified driver talked to our stand-in process. Setup, close, open, seal and stop all worked.
- **Biggest catch, biology:** most films are gas-tight. Living cells need gas exchange. Only a **gas-permeable film** may go on a culture plate that returns to the incubator.
- **Biggest catch, software:** the driver can say "temperature reached" from an **old** message. It also never reads the warning number, so "film empty" gives at best a late timeout.
- **Place in layout D:** on a low stand at the back wall, between the STARlet and the Cytomat. Plate seat 350 mm above the floor. The manual bench cannot be reached. The free shelf of rack 3 can be reached, but it is too tight for the maker's 300 mm rule.
- **Peeler:** not needed now.

## 2. Which model, and why this one

"Rating" is PyLabRobot's own word in `docs/_static/devices.json` (main). All these drivers exist in the installed version and in main, with the same code. All use a **serial** cable (RS-232, an old and simple connection that sends one byte after the other). None uses the network. **None has a simulator.** All have a 3D file in PR 1484.

| Sealer | Rating | Serial speed | Outer size, W x D x H mm | Weight | Compressed air | Plate height | Fits our 44.24 mm plate | Robot can load it |
|---|---|---|---|---|---|---|---|---|
| **Azenta a4S** | **full** | 19200 | 230 x 507 x 276 `published` [MAN] | 27 kg | **no** | 4-53 mm (web page: 3-60) `published` [MAN] | yes, no adapter | yes, tray comes out |
| Agilent PlateLoc | mostly | 19200 | 216 x 399 x 584 `published` [PL]; 3D file is 300 deep | 20 kg | 6.2 bar, 70 L/min | `not found`; "deep well" is named | probably | yes |
| KBiosystems Ultraseal PRO | mostly, tested on hardware | 9600 | 200 x 440 x 440 `published` [UP]; 3D file 195 x 630 x 450 | 15 kg | 5.5-6.5 bar, 50 L/min | 9-48 mm (FAQ: 7-47) | yes | yes |
| KBiosystems Ultraseal ePRO | wip, not tested | 9600 | 234 x 510 x 525 `published` [UE] | 25 kg | **no** | 9-48 mm | yes | yes |
| KBiosystems Ultraseal XT PRO | wip, not tested | 9600 | 175 x 625 x 440 `published` [UX] | 15 kg | yes | 9-76 mm | yes | yes |
| KBioscience KUBE | wip, not tested | 9600 | 310 x 313 x 313 `published` [KU] | about 28 kg | 6 bar, 90 L/min | 9-45 mm | only just, 0.8 mm left | yes |
| Thermo ALPS 5000 | wip, not tested | 9600 | 235 x 506 x 518 `published` [A5] | 25 kg | **no** | 8-46 mm | yes, 1.8 mm left | yes |
| Thermo ALPS 3000 | wip, not tested | 9600 | 185 x 414 x 350 `published` [A3] | 12 kg | yes, pressure `not found` | `not found` | unknown | yes |
| Thermo ALPS 300 | wip, not tested | 9600 | 279 x 635 x 406 `measured`, 3D file only | `not found` | `not found` | `not found` | unknown | unknown |

"wip" means work in progress. "Robot can load it" means that a tray comes out. The makers sell these machines for automation. We did not test it.

**Recommendation: the a4S, for the mock and for the layout.** Reasons:

1. PyLabRobot lists its driver as verified, without the note "needs hardware testing".
2. Its commands, answers and error numbers are published. The manual even shows a recorded stream.
3. It needs no air. The container then needs no compressor for the sealer.
4. It is low (276 mm). Our deep-well plate needs no adapter.
5. The maker offers a gas-permeable film on a roll for it.

Second choice without air: Ultraseal ePRO or ALPS 5000. Both drivers are untested.

**If the lab uses another one:**

| Changes | PlateLoc | Ultraseal, ALPS, KUBE |
|---|---|---|
| Messages | question and answer, for example `ST 0.175`; answers end in `AK` or `NK(message)` | the machine repeats the command and adds `ok`: `A160` gives `A160ok`; the driver asks for the state with `?` |
| Status | asked, not sent by itself. The real block temperature is not shown | one byte in hex, with bits for "no film", "no plate", "low air" |
| New faults | low air pressure | low air pressure (not ePRO, ALPS 5000); "no film" and "no plate" become **loud** |
| Room | air supply; 584 mm high | air for most; other hand-over height |
| Mock | new protocol, same world model | one mock can serve this whole family, with a different bit table for each model |

## 3. How it works

1. The **tray** (the maker says carrier or shuttle) is outside, in front of the machine. This is its normal rest position.
2. The arm puts the plate on the tray, without lid.
3. The host sets temperature and time. The block heats.
4. The host sends "seal". The tray goes in.
5. A gripper pulls film from the roll. A cutter cuts it. **Vacuum cups** (small suction cups) hold the piece.
6. The hot block comes down. It presses the film on the plate for 0.1 to 10 s.
7. The block goes up. The tray comes out with the sealed plate.

Whether the seal command moves the tray in and out by itself is `not found`. Our stand-in assumes it does.

**Sensors** ([CMD], [MAN]): tray middle, open and closed; clean door; film roll; heater up and down; block temperature; motor current; a foil sensor at the rear.
**No sensor for:** film type, plate direction, quality of the seal.

## 4. Physical facts

| Value | Figure | Label, source |
|---|---|---|
| Outer size, tray in | 230 W x 507 D x 276 H mm. More height with a large roll | `published` [MAN] |
| Body only | 223 mm wide, without the knob of the inspection door | `measured` in photos, corrected 2026-12-27, [model notes](../../../src/plr_models/a4s_sealer/NOTES.md) |
| Depth with tray out | 676 mm. The tray stands out 169 mm | `measured` (±1.5) in photos and a video, corrected 2026-12-27, same |
| With a film roll of 250 mm | **393 mm high, and 91 mm more behind the back** | `measured` in photos, corrected 2026-12-27, same. The published size leaves the roll out |
| Weight | 27 kg without roll, two people lift it | `published` [MAN] |
| Free space | **300 mm on all sides, rear included** | `published` [MAN] p.9 |
| Power | 100-240 V AC, 700 W at most, 8 A fuse | `published` [MAN] |
| Compressed air, CO2 | none | `published` [MAN] |
| Connections | power, RS-232, USB (a serial converter inside) | `published` [MAN] |
| Room | 10-30 °C, 0-85 % humidity | `published` [MAN] |
| Sealing | 100-195 °C, 0.1-10 s. The command manual allows 50-200 °C | `published` [MAN], [CMD] |
| Film roll | 78 mm wide, up to 265 mm across, 5000 seals per 610 m | `published` [MAN] |
| Noise, steady heat, weight of a roll | `not found` | looked in [MAN], [CMD], [BRO] |

**Cooling:** the container report needs about 3.4 kW of cooling. One unit gives 3.5 kW (`container-room.md`, section 5). Up to 0.7 kW from the sealer does not fit in that margin during heating. This is one more reason for the second unit.

## 5. Handing over a plate, and the place in layout D

### The point

| Item | Value | Label, source |
|---|---|---|
| Plate seat above the bench, plates of 34-53 mm | **78.3 mm** on the bare tray | `measured` (±1.5) in photos, corrected 2026-12-27, [model notes](../../../src/plr_models/a4s_sealer/NOTES.md) |
| Plate seat, flat plates of 4-20 mm | **109 mm**, on adapter B | `estimate` from measured parts (±3), 2026-12-27, same |
| Plate centre | **94 mm in front of the front face**, tray out | `measured` (±3), corrected 2026-12-27, same |
| Direction | **portrait**: the long side points away from the machine | `published` [MAN] |
| Free zone for fingers | Bare tray: eight lugs 7.2 mm above the seat, 50 mm free between them on the long sides, 31 on the short ones: **grip at least 26 mm above the seat**. Adapter B: corners 13 mm high, 84 and 60 mm free | `measured`, 2026-12-27, same |
| Plate height | 34-53 mm without adapter. Lower plates need adapter A or B | `published` [MAN] |
| Lid | must be off | `estimate`: the film must touch the rim |

- Teach height and depth at a real machine before any real use.
- The places below were worked out with the older 80 and 90 mm. The difference is 2 and 4 mm; for a flat plate on adapter B add 29 mm to every seat height.
- **Grip:** on the long sides, as at the Cytomat and the Cytation. The MicroSpin wants the short sides (`microspin.md`). A plate that goes between them needs a new grip on a nest.
- A grip on the short sides, coming from the side, also has a solution on paper. Only about 30 mm is free between the plate and the machine front there. Finger thickness must still be checked.
- The tray is open at the top. PyLabRobot's normal pick, from 100 mm above, works here.
- A PF400 on a rail or an arm with the same reach can load it. The Hamilton iSWAP cannot in this proposal: it works around deck height, about 900 mm and higher in layout D (`hamilton-star.md`, section 5; `estimate`).

### Three places, checked with numbers

We loaded `prototypes/container-room/layoutd.py` without changing it and added the sealer. The script checks reach, the arm's joint limits and a 20 mm gap to all boxes (`measured`, in the model only). "Rail" gives the shoulder positions that work. The rail allows x 546 to 2546.

| Place | Plate centre x, y | Seat above floor | Standard arm | Extended arm | Verdict |
|---|---|---|---|---|---|
| Manual bench, x 4300 | 4415, 1592 at best | 830 mm | **no**: 1947 mm away, reach 575 | **no**: reach 731 | out. The Cytomat is also in between |
| Rack 3, free shelf at 1100 mm | 2050, 740 | 1180 mm | rail 1606-2386 | rail 1416-2486 | reachable, but only 140 mm free at the sides and 143 mm behind. The maker asks for 300 |
| **Back wall, low stand** | **2540, 1295** | **350 mm** | rail 2056-2546 | rail 1876-2546 | **recommended** |

### Proposal

**The sealer stands on its own low frame at the back wall, between the STARlet and the Cytomat. Its front looks at the rail.**

- Box: x 2425-2655, y 1385-1892. Top of the frame at z 270.
- **Hand-over: plate seat at 350 mm, grip at about 370 mm** above the floor. The 1160 mm column reaches 159 to 1319 mm (`pf400.md`).
- Free space: 301 mm to the STARlet, 295 mm to the plate station of the Cytomat (471 mm to its body), 300 mm behind. The rule is met, except for 5 mm of air at the plate station.
- Tray tip at y 1220. The moving carriage goes up to y 1162. So 58 mm stay free.
- All other machines keep the same rail positions as before.
- **Why so low?** The extended arm can turn from wall to wall only at rail positions 2146-2546, just in front of this place. A sealer at bench height (750 or 900 mm) blocks that. In our check **no turning place was left**. At 270 mm the arm turns above the sealer. **Not with a large roll** (correction 2026-12-27): then the top is at 663 mm, and the arm turns at 630 mm.
- The standard arm does not have this problem. Then the sealer can stand at 750 mm, with the seat at 830 mm.
- **Weak points:** a person must kneel to change the roll. The inspection door is on the left side, towards the STARlet.

**Plan B: the shelf of rack 3.** It is better for a person (1100 mm high). It needs the maker's agreement for less free space. No place on the rack wall gives 300 mm behind the machine: at most 236 mm, because the tray would enter the path of the carriage.

The arm type is still open: layout D was drawn with the standard arm, `pf400.md` recommends the extended one. This place works with both.

## 6. How it communicates

**Connection:** RS-232, 19200 baud, 8 data bits, no parity, 1 stop bit (main `a4s.py:71-78`). The port opens in `pylabrobot/io/serial.py:259` (main) or `:244` (installed).

**The machine talks all the time.** Once per second it sends its state. The host sends commands in between. There is no direct "done" answer. The driver must read the state until it changes.

### Format

```text
host:     *  00  DH  =0170  zz  !
          |  |   |   |      |   end
          |  |   |   |      checksum (zz = do not check)
          |  |   |   value
          |  |   command
          |  index (00 = do not check)
          start
```

- A **checksum** is a small number made from all bytes. It shows if a byte was damaged. The driver always sends `zz` and never checks the checksum of an answer.
- Each message of the machine ends with one CR (byte 13), without LF.

**We found that the real stream uses another checksum rule than the manual** (`measured`, recalculated). The manual adds up all bytes. That fits the manual's own examples. In the recorded stream the first `*` and the last `!` are **left out**. All five recorded messages we checked fit this second rule. The mock uses it. (The manual's `*N010G!` fits neither rule, probably a printing error.)

### A real recording ([CMD] p.7, a screenshot in the manual)

```text
*D031=0006397834,0000001119,1750,030,005FC!<CR>
*C=1005LK!<CR>
*T00:11:06=1751,0,1,00,00,01066,000,0,0JH!<CR>
```

**`T`, the state.** `1751` = 175.1 °C. Then:

| Field | Example | Meaning |
|---|---|---|
| 2 system | 0 | 0 idle, 1 sealing, 2 repeat mode, 3 error, 4 finished |
| 3 heater | 1 | 0 off, 1 ready, 2 heating, 3 cooling, 4 settling |
| 4 error | 00 | see below |
| 5 warning | 00 | numbers `not found`, "see service manual" |
| 6 sensors | 01066 | sum of bits: 1 tray middle, 2 open, 4 closed, 8 clean door, 16 film roll, 32 heater up, 64 heater down. 1024 is not explained |
| 7 time left | 000 | countdown |
| 8, 9 | 0,0 | not in the manual |

**`D`, the operation data:** running seconds, **number of seals**, set temperature x 10, set time x 10, one unknown field. The seal counter is very useful after a lost connection. The driver does not read it. **`C`:** not explained.

The manual text describes an **older format**: only 7 fields in `T`, three digits for the sensors, no `C` message.

### Message catalogue

| Host sends | Meaning | Machine answers | Status of the answer |
|---|---|---|---|
| `*00SR=zz!` | reset, clear errors | `*Y..!` then state 0 | from manual |
| `*00DH=0170zz!` | set 170 °C, heater on | `*Y..!`, temperature in `T` moves | from manual |
| `*00DT=0031zz!` | sealing time 3.1 s (0001-0100) | `*Y..!`, set time in `D` | from manual; field in `D` recorded |
| `*00H1ZZ` / `*00H0ZZ` | heater on / off (no `!`, as in the manual) | `*Y..!`, heater field | from manual |
| `*00MO=zz!` | tray out | `*Y..!`, sensor bit 2 | from manual, bits inferred from the parser too |
| `*00MC=zz!` | tray in | `*Y..!`, sensor bit 4 | from manual |
| `*00GS=zz!` | seal | `*Y..!`, state 1, then 0 or 4 | from manual; order inferred from the parser |
| `*00GF=0002zz!` to `0004` | steps to load a new film | `*Y..!` | from manual; not used by the driver |
| anything wrong | | `*N..!` rejected | from manual; **the driver ignores it** |
| anything while busy | | `*X00PN!` busy | from manual; **the driver ignores it** |
| nothing | every second | `D`, `C`, `T` | **recorded** |

`*Y01PL!` is the manual's example of "accepted".

**Error numbers** (`published`, [MAN] p.64): 01 heater above 210 °C; 02 heater cannot go up; 03 tray does not close; 04 tray does not open; 05 temperature detection abnormal; 06 temperature not reached; 07 temperature inaccurate; 09 too much current, tray motor; 10 too much current, heater motor; 11 no signal from the heater home sensor; 12 temperature value not updated for more than 10 s. There is no 08. The manual's advice for all: call service.

## 7. PyLabRobot

**Class:** `pylabrobot.azenta.A4S` (main `azenta/a4s.py`, 246 lines). The installed file is the same, except for line endings.
**Constructor:** `A4S(port: str, timeout: int = 20)`.
It is only a driver. It is **not a resource**, so it has no size and no place for a plate. We must add a plate holder ourselves. The old form is `pylabrobot.legacy.sealing.Sealer` with `A4SBackend`.

| Method | What it does | Line |
|---|---|---|
| `async setup()` | opens the port, resets | 80 |
| `async stop()` | heater off, closes the port | 85 |
| `async send_command(command: str)` | sends text, waits 0.1 s | 92 |
| `async read_message() -> str` | next message, up to CR | 96 |
| `async request_status() -> A4SStatus` | next `T` message | 115 |
| `async wait_for_status(statuses)` | waits up to 20 s | 149 |
| `async wait_for_shuttle_open_sensor(shuttle_open: bool, timeout: float = 30.0)` | waits for the tray | 166 |
| `async system_reset()` | `SR` | 177 |
| `async set_heater(on: bool)` | `H1` / `H0` | 181 |
| `async set_time(seconds: float)` | `DT`. **Whole numbers only**, see F19 | 186 |
| `async request_remaining_time() -> int` | countdown | 193 |
| `async seal(temperature: int, duration: float)` | heat, set time, seal, wait | 197 |
| `async open()` / `async close()` | tray out / in | 206 / 211 |
| `supports_active_cooling -> bool` | always `False` | 217 |
| `async set_temperature(temperature: float)` | 50-200 °C, waits up to 300 s | 220 |
| `async request_current_temperature() -> float` | block temperature | 238 |
| `async deactivate()` | heater off | 244 |

### Smallest example (ran against our stand-in)

```python
import asyncio, types, serial, serial.tools.list_ports
import pylabrobot.io.serial as plr_serial
plr_serial.serial = types.SimpleNamespace(                 # only for a mock: allows socket:// addresses
    Serial=lambda port, **kw: serial.serial_for_url(port, **kw),
    SerialException=serial.SerialException, tools=serial.tools)
from pylabrobot.azenta.a4s import A4S

async def main():
    sealer = A4S(port="socket://127.0.0.1:5704")           # a real machine: "COM3"
    await sealer.setup()
    await sealer.open()                                    # the arm places the plate here
    await sealer.io.reset_input_buffer()                   # throw away old status messages
    await sealer.seal(temperature=170, duration=2)         # whole seconds
    await sealer.stop()
asyncio.run(main())
```

`pyserial` is not in our `.venv` yet. The mock needs it on the driver side (`pip install pylabrobot[serial]`).

### Six traps in the driver (all seen in our runs, installed version)

1. **Old messages.** Before a command the driver does not empty the input. We let the block cool from 60 to 40 °C, then asked for 60 °C. The answer came after **0.1 s: "reached"**. In real use this happens after the power-saving pause.
2. **Whole seconds only.** `seal(60, 2.0)` waits for the heat and then fails.
3. **Every second message is lost.** `read_message()` throws away all bytes up to the first CR. The state comes every 2 s, not every 1 s.
4. **Possible endless loop.** With the older format (two messages per second) the driver may read only `D` messages and wait forever. `request_status()` has no time limit. In our run it was still waiting after 15 s. Put your own limit around each call.
5. **Refused commands are ignored.** `set_time(20)` returned "ok". The machine had answered `*N`, and the old time stayed.
6. **`close()` returns too early.** It comes back when the tray has left the open position. The tray is still moving.

**Pull requests:** none open with "a4s", "sealer", "azenta" or "xpeel" in the title (GitHub search, 2026-12-26). The driver came in with PR 304.

## 8. States, timing and faults

```text
          DH                    GS                      done
 IDLE ---------> HEATING ---> READY ---> tray in -> block down -> press -> block up -> tray out ---> IDLE
  ^                                         |            |                    |            |
  |                                         +------------+----- ERROR (3) ----+------------+
  +------------------------- SR (only if the cause is gone) ------+
```

| Step | Time | Label, source |
|---|---|---|
| Whole seal cycle | under 15 s | `published` [BRO] |
| Pressing | 2 s at 170 °C, or 3 s at 175 °C, for the breathable film | `published` [COMP], [MAN]: they differ |
| Heating up, tray in or out | `not found` | [MAN], [CMD], [BRO] |
| Standby | after 1 h the block goes to 100 °C, on by default | `published` [MAN] p.36 |
| Status message | every 1 s | `published`, recording in [CMD] |
| Driver limits | 20 s for a state, 30 s for the tray, 300 s for heating | `code`, `a4s.py:62, 167, 200` |

### Fault table

"No answer" means that the job never reports an end. In F07, F08 and F09 the text on the screen is published. What goes over the cable is **not** known.

| Fault | Physical cause | What the machine sends | What PyLabRobot raises | Kind | What a person sees | How to tell it apart | Right recovery | Label, source |
|---|---|---|---|---|---|---|---|---|
| **F01 Heater does not reach the temperature** | Weak or broken heater, wrong target, cold room | First only normal `T` frames with heater state 2 (heating). Later perhaps error code 06 | TimeoutError after 300 s, a4s.py:235. With code 06: RuntimeError, a4s.py:127 | **loud** | Temperature stays low, the Seal icon stays grey | Code 06 and a flat temperature curve. A stale buffer (F14) shows no curve at all | Stop using the sealer. Heater off, call service. Keep the plate on another station | `published`: [MAN] p.64 (codes); a4s.py:235 |
| **F02 Heater too hot, or its sensor is wrong** | Sensor or control failure: codes 01 (over 210 °C), 05 (detection abnormal), 07 (inaccurate), 12 (value not updated for 10 s) | `T` frame, system state 3, error field 01, 05, 07 or 12 | RuntimeError, a4s.py:127 | **loud** | Error window on the screen | The two digits in the message | Take the plate away if the tray is out. Power off, call service | `published`: [MAN] p.64 |
| **F03 Tray does not close** | Something in the way: a cut seal, a badly seated plate, the arm still there | `T` frame, system state 3, error field 03 | RuntimeError, a4s.py:127 | **loud** | Tray stops half way | 03 = closing, 04 = opening. The arm must be out | Arm away, look, remove the obstacle, `system_reset()`, `open()` | `published`: [MAN] p.64; exception seen in the stand-in run |
| **F04 Tray does not open, the plate is locked in** | Film jam, plate stuck, motor or sensor fault | `T` frame, system state 3, error field 04 | RuntimeError, a4s.py:127 | **loud** | Plate stays inside | The open bit stays 0 | Heater off first, because the block is just above the plate. A person frees it | `published`: [MAN] p.64 |
| **F05 Heater block cannot go up, or the plate sticks to it** | Molten film on the block, broken drive: codes 02 and 11 | `T` frame, system state 3, error field 02 or 11 | RuntimeError, a4s.py:127 | **loud** | Block stays down, tray cannot move | Heater-up bit 0, heater-down bit 1 | **Heater off at once** and note the time: the cells are warming. A person frees the plate | `published`: [MAN] p.64; exception seen in the stand-in run |
| **F06 Motor blocked (over-current)** | Jammed film, plate too high, mechanical damage: codes 09 (tray motor) and 10 (heater motor) | `T` frame, system state 3, error field 09 or 10 | RuntimeError, a4s.py:127 | **loud** | Machine stops | 09 or 10 instead of 02, 03, 04 | Power off, remove the jam, check the plate height. Service if it returns | `published`: [MAN] p.64 |
| **F07 Film roll empty, or film not picked up** | Roll finished, or the film fell off the vacuum cups | On-screen message, needs a finger on the screen. What goes over the cable: **not found**. Perhaps warning field not 0 | The driver never looks at the warning field. Likely TimeoutError after 20 s, a4s.py:162 | **no answer** | "Seal film has run out!" or "No sealing film detected!" | Count the seals yourself (5000 per 610 m roll). Print `warning_code` | A person loads a new roll at the screen. Then check the plate: is there a seal or not? | `estimate`: [MAN] pp.59-63 (texts); the wire part is a guess |
| **F08 No plate, or adapter missing** | Arm dropped the plate, or a plate below 34 mm stands without an adapter | On-screen message. Wire: **not found** | Likely TimeoutError after 20 s, a4s.py:162 | **no answer** | "Seal incomplete. Refer to manual for suitable plate support and press OK to resume" | Same exception as F07. Ask the arm: did the gripper feel a plate? | Person presses OK, removes the loose film from the tray, then retry | `estimate`: [MAN] pp.59-63 (texts); the wire part is a guess |
| **F09 Inspection door open** | Door on the left side not closed after a check | On-screen message, needs a power cycle. Wire: **not found** | Unknown. If the stream stops: TimeoutError, a4s.py:110 | **no answer** | "Safety fault detected! Please power off the unit..." | The screen text. The clean-door bit (8) may change | Close the door, switch off and on, `setup()` again, heat again | `estimate`: [MAN] pp.59-63 (texts); the wire part is a guess |
| **F10 Plate turned by 180°** | Arm or a nest turned the plate | Normal frames | none | **silent** | Nothing. The nest has corner guides, no key | Barcode side, camera, or a marker well in the reader | Correct the plate map, or turn the plate. No need to unseal | `estimate`: [MAN] describes no orientation key |
| **F11 Seal wrinkled or open at some wells** | Dirty block, liquid on the rim, worn film, time or temperature wrong for this film | Normal frames, state goes 1 then 0, cycle counter +1 | none | **silent** | Only a look at the plate shows it. Later: evaporation, leaks in the centrifuge | Weigh the plate before and after storage, or use a camera | Seal a second time or replace the film. Never spin a doubtful plate | `code`: a4s.py:204 returns on idle; stand-in run |
| **F12 Gas-tight film on living cells** | Wrong roll loaded. The machine does not know which film it has | Normal frames | none | **silent** | Cells stop growing after hours or days | Read the film number at loading and store it in the program | Open or pierce the seal as soon as possible, move the cells to a breathing cover | `estimate`: No film-type field exists in [CMD] |
| **F13 Command refused or machine busy** | Value out of range, bad checksum, or a command during a cycle | `*N..` or `*X..`, then normal frames | None for `set_time()`. `close()`: TimeoutError after 30 s, a4s.py:175 | **silent** | Nothing moves, or the old sealing time is used | Look for `*N` or `*X` in the log of the bytes | Check the values before sending: time 0.1 to 10 s. Wait for idle, send again | `published`: [CMD] (answers); effect seen in the stand-in run |
| **F14 Driver reads old status frames** | The machine sends a status every second. The driver does not empty the buffer first | Correct frames, but old ones | none | **silent** | "Temperature reached" after 0.1 s, but the block is cold | The clock inside the `T` frame is old | Call `await sealer.io.reset_input_buffer()` before every command | `measured`: a4s.py:96, 115; stand-in run |
| **F15 Block has gone to standby** | Power saving is on by default: after 1 h the block goes to 100 °C | `T` frames with falling temperature | none | **silent** | First seal after a pause is late or weak | Temperature about 100 °C, nobody asked for it | Switch power saving off at the screen, or set the temperature again after emptying the buffer (F14) | `published`: [MAN] pp.36-37 |
| **F16 Loose cut film on the tray** | "Close" at the touch screen cuts a film, which then lies on the tray. Not known if the remote close does the same | Normal, or later error 03 | none, or RuntimeError, a4s.py:127 | **silent** | Loose film on or under the plate | Camera, or the plate sits too high for the arm | Remove the film before the next plate | `published`: [MAN] (tray and warning sections) |
| **F17 Cable or link lost during a seal** | Serial cable pulled, machine without power | Silence | TimeoutError about 20 s after the last byte, a4s.py:110. A dead USB adapter: SerialException | **no answer** | The machine finishes the seal alone, or stops without power | `request_status()` fails too. In F07 and F08 it still works | Do **not** send the seal again. New connection, read status and the cycle counter: did it go up by 1? | `measured`: stand-in run (20.2 s) |
| **F18 Damaged frame** | Electrical noise, bad cable | `T` frame with a wrong byte | UnicodeDecodeError, a4s.py:111, or ValueError / IndexError, a4s.py:122-146. A wrong digit gives no error | **loud** | Single failure, next call works | The driver never checks the checksum | Read the status again. Do not repeat the movement blindly | `measured`: stand-in run |
| **F19 Sealing time given as 2.0 or 2.5** | Driver bug: the text format needs a whole number | The heat command is sent, the seal command never | ValueError `Unknown format code 'd'`, a4s.py:190 | **loud** | Block gets hot, nothing is sealed | Comes after the heating wait, not at once | Use whole seconds (`2`). For 2.5 s send `*00DT=0025zz!` and `*00GS=zz!` with `send_command()` | `measured`: stand-in run |
| **F20 Error stays, reset and stop fail too** | The fault is still there, so each new status raises again | `T` frame with the same error field after `*00SR=zz!` | RuntimeError, a4s.py:127 from `system_reset()` and `stop()` | **loud** | The heater may stay on. The port stays open | Same code again and again | Remove the cause. If needed switch the machine off. Then `await sealer.io.stop()` closes the port | `measured`: stand-in run |

**The driver cannot detect at all:** F10, F11, F12, F14, F15 and F16. It also ignores the number in the warning field and the answers in F13.

**Low air pressure:** not possible here. The a4S has no air supply. This fault exists on the PlateLoc, Ultraseal PRO, Ultraseal XT PRO and KUBE.

**Three timeouts that look the same:** film empty, no plate, cable lost. First step: call `request_status()`. If it fails, the link is lost. If it works, somebody must look at the screen. Never send the seal command again before you know if the plate already has a seal.

## 9. The seals: what may go on living cells

| Seal | Gas exchange | Can the a4S apply it? | Use |
|---|---|---|---|
| **Gas Permeable Heat Seal 4ti-0598**, woven, pores under 20 µm | **yes**: 180 m³/m²/day | **yes**, 78 mm roll | "suitable for cell culture, overnight incubations" `published` [GAS] |
| Clear seal with 3 mm slits, 4ti-0540/SLIT | open slits | yes | seeds and insects. **Not for sterile cells** |
| Clear, peelable, foil, pierceable, weld films | no | yes | storage, PCR, transport |
| Adhesive cell culture seal 4ti-0517, paper-like | yes | **no**, single sheets, by hand | cell culture `published` [ADH] |
| Lid with filter and silicone sheet ("sandwich lid") | yes, through small filtered holes | no, a clamp holds it | CHO cells in 24 deep-well plates, 4.0 mL at the start `published` [CHO] |

- **A gas-tight film stops the oxygen supply.** Use it only when the plate does not go back to the incubator.
- **The breathable film is only half an answer.** The maker says "overnight". Our plates stay for days and are shaken. We found no test of this film with shaken CHO cells.
- **Sterile?** The rolls are not sold as sterile. Only single sheets are (4ti-0597/ST). `published` [GAS]
- **Each passage needs the plate open.** A sealed plate must be peeled or pierced each time. A lid that the robot can lift is simpler.
- For 24 deep-well CHO cultures over two weeks, the published work we read used the sandwich lid, because it makes evaporation equal in all wells [CHO].

### Does the heat harm the cells?

For a normal 2-4 s seal: **probably not.** We found no measurement. One film maker warns that heat "may reach samples", "especially critical for ... cells" [GBO]. So we calculated an upper limit (`estimate`):

- 4 mL in a 17 x 17 mm well stands about 14 mm high. The film is about 28 mm above it.
- Film at 170 °C, liquid at 37 °C. Heat radiation gives at most 1660 W/m². Conduction through the air gives about 140 W/m² (air: 0.03 W/m/K, a textbook value).
- On one well (2.9 cm²) that is 0.5 W. In 4 s: 2.1 J. This warms 4 mL by **0.1 °C**.
- In the plastic wall the heat travels only about 1-2 mm in 4 s (textbook value for polypropylene).

**But a stuck plate is different.** After 60 s under the block the same limit gives about 2 °C. After 10 min it is far too much. So F04 and F05 need a clock. Drops on the rim are heated fully, and they also spoil the seal.

### What a sealer is really good for here

1. **Sample plates**, for example cell supernatant for later analysis. A flat 96-well plate needs adapter A or B on the tray.
2. **Storage and transport**: cold, no evaporation, no spills.
3. **A plate at the end of its life**: a closed waste plate.
4. **Spinning**: a film stops spills. But for a normal passage it costs a seal and an opening each time. A lid is quicker.
5. Culture plates: only with the breathable film, and only after a test.

### Is a peeler needed?

**No, not now.** Sample plates can leave the workcell sealed. Heat films can also be pierced by pipette tips or needles. A peeler becomes necessary only if the **same** plate must be sealed and opened again without holes.

If it is needed: **Azenta XPeel**, 373.9 W x 637.8 D x 373.4 H mm, 35 kg, RS-232 at 9600 baud (`published` [XP]). PyLabRobot rates it "full". Use main: PR 1473 repairs the status reading and the time setting in `peel()`. The installed version does not have it.

## 10. Simulating it

- **What exists:** nothing for the a4S. No simulator and no unit test in main.
- **What we ran:** a stand-in as its own process with one TCP port. The driver runs unmodified. Only the one start-up line of section 7 is added. Installed and main both work.

```text
== healthy  (pylabrobot installed)
  setup()                             2.1 s  ok
  close()                             1.0 s  ok T=25.0 idle err=0 warn=0 open=False closed=False roll=False
  open()                              1.0 s  ok T=25.0 idle err=0 warn=0 open=True closed=False roll=False
  seal(60, 2)                        23.0 s  ok T=60.0 idle err=0 warn=0 open=True closed=False roll=False
  stop()                              1.3 s  ok
== tray_jam
  close()                             1.0 s  RuntimeError: An error occurred: response *T01:10:38=250,3,0,03,00,01065,000,0,0MF
  system_reset()                      1.0 s  ok
== link_lost
  seal(60, 2)                        36.2 s  TimeoutError: Timeout while waiting for response
  request_status()                   20.2 s  TimeoutError: Timeout while waiting for response
== film_out  (the wire behaviour is our guess)
  seal(60, 2)                        37.0 s  TimeoutError: Timeout while waiting for response
  request_status()                    2.0 s  ok T=60.0 single_cycle err=0 warn=1 open=False closed=True roll=False
== partial_seal
  seal(60, 2)                        23.0 s  ok T=60.0 idle err=0 ...        <- silent fault
== power_saving
  set_temperature(60) again           0.1 s  ok                              <- the block was at 40
```

- **What we could not run:** a real a4S, a real serial cable, and the full 300 s heating limit (we stopped at 60 s).
- **Not known, so invented in the stand-in:** heating speed (3 °C/s), tray time (2 s), block time (1.5 s), warning number 1. The low 60 °C is only there to keep the runs short.

### Design for the project

1. One process, `port=0`, prints `{"ready": "a4s", "port": n}` like the other mocks.
2. Three parts: **protocol** (messages and checksum), **machine** (tray, block, heater, film counter, standby), **world** (is a plate there, which way round, which film, how good is the seal).
3. Send `D`, `C`, `T` every second of **lab time**. The driver measures its limits in real time. At a faster clock the limits must be adapted, as in `mock-servers.md`.
4. Keep the older two-message format as a switch. It triggers trap 4.
5. Put faults F01-F06 in the machine, F07-F12 and F16 in the world, F13, F17 and F18 on the wire. F14, F15, F19 and F20 then come by themselves.
6. Mark F07-F09 as "guess" in the fault file. Change them after one look at a real machine.
7. The mock must also count seals in the `D` message. This is the only way to find out what happened after a lost link.

The complete stand-in is in section 13.

## 11. 3D model

- **File:** `pylabrobot/azenta/resource_model/azenta_a4s.glb` in [PR 1484](https://github.com/PyLabRobot/pylabrobot/pull/1484), not merged. The repository has the MIT licence. Link to it, do not copy it.
- **Size** (`measured`): 230 x 507 x 283.9 mm. The roll stands out at the top, so it is higher than the 276 mm in the manual. 513,948 bytes, 125,370 triangles, Draco compressed.
- **Position:** metres, Z up, origin at a lower corner, front at y = 0, tray in.
- **Moving parts:** there are named joints for tray, door, heater, cutter, roll and side panel. **They are empty.** Moving them moves nothing.
- **For us** (2026-12-27): not used. `src/plr_models/a4s_sealer` is our own model with moving tray, door and rolls. The door has no motor: the tray pushes it open.

## 12. Open questions

1. What does the machine send when the film is empty, the plate is missing or the inspection door is open? The warning numbers are in a service manual that is not public.
2. Does the seal command move the tray by itself? Does it end in state 0 or 4?
3. Does the remote close command cut a film, as "close" on the touch screen does?
4. Heating time, noise, steady heat, weight of a full roll: `not found`.
5. What do bit 1024, the last two `T` fields, `005` and the `C` message mean?
6. The film-roll bit is 0 in both healthy examples of the manual. Does 0 mean "film present"?
7. May the free space at the sides be less than 300 mm? This decides if rack 3 is possible.
8. **For the user:** breathable film or reusable lid on the culture plates? The sealer does not decide this.

**Differences from older project notes**

- `docs/equipment/README.md` says that sealers and peeler have no 3D model. PR 1484 has one for each.
- `docs/RESEARCH-NOTES.md:599` calls the a4S the only real sealer backend. That is true for the old `legacy` part only. Main has drivers for eight more models.
- Layout D uses the standard arm. `pf400.md` recommends the extended arm.

## 13. The stand-in, complete

Our own test code. Python standard library only. Example: `python a4s_mock.py --port 5704 --fault tray_jam`.

<details><summary>a4s_mock.py</summary>

```python
"""Stand-in for the a4S sealer. Own process, one TCP port instead of the serial cable.
usage: a4s_mock.py [--port N] [--speed N] [--fault NAME] [--manual-format]"""
import argparse, json, random, select, socket, sys, time
def crc(body, new=False):            # body: '*' and everything before the CRC. new: the recorded frames leave '*' and '!' out of the sum
    s = (0x100 - sum(body.encode()) + (0x2A if new else -0x21)) & 0xFF
    return "ABCDEFGHIJKLMNOP"[s >> 4] + "ABCDEFGHIJKLMNOP"[s & 15]
NEW = True
def frame(body): return (body + crc(body, NEW) + "!\r").encode()
class A4S:
    HEAT, MOVE, PRESS = 3.0, 2.0, 1.5     # degC/s, s, s: estimates, no published value
    def __init__(s, fault, speed, manual):
        s.fault, s.speed, s.manual = fault, speed, manual
        s.t = 0.0; s.temp = 25.0; s.set = 100; s.time = 30; s.heat = False
        s.pos = 1.0; s.goal = 1.0; s.sys = 0; s.err = 0; s.warn = 0; s.steps = []; s.cycles = 1119; s.sec = 6397834
        s.last = 0.0; s.film = fault != "film_out"; s.sealed = False; s.mute = False; s.block = "up"
    def cmd(s, c):
        if not c.startswith("*") or len(c) < 5: return "*N"
        name, par = c[3:5], c[5:].lstrip("=").rstrip("!")[:-2]
        if s.fault == "busy": return "*X"
        if name == "SR": s.err, s.warn, s.sys, s.steps = (s.err if s.fault == "hard_error" else 0), 0, 0, []
        elif name == "DH":
            if not 50 <= int(par) <= 200: return "*N"
            s.set, s.heat = int(par), True
        elif name == "DT":
            if not 1 <= int(par) <= 100: return "*N"
            s.time = int(par)
        elif name in ("H1", "H0"): s.heat = name == "H1"
        elif name == "MO": s.goal = 1.0
        elif name == "MC": s.goal = 0.0
        elif name == "GS": s.start()
        elif name != "GF": return "*N"
        return "*Y"
    def start(s):
        s.sys = 1; s.steps = [("in", 0), ("down", s.PRESS), ("press", s.time/10), ("up", s.PRESS), ("out", 0)]
    def fail(s, code): s.err, s.sys, s.steps = code, 3, []
    def tick(s, dt):
        goal = s.set if s.heat else 25
        if s.fault == "power_saving" and s.sec > 6397834+35: goal = 40; s.HEAT = 3.0   # standby, shortened from 1 h to 35 s
        if s.fault == "heater_weak": goal = min(goal, 120)
        step = s.HEAT*dt; s.temp += max(-step, min(step, goal-s.temp))
        if s.pos != s.goal:
            if s.fault == "tray_jam" and s.goal == 0 and s.pos < .6: return s.fail(3)
            m = dt/s.MOVE; s.pos += max(-m, min(m, s.goal-s.pos))
        if s.steps:
            n, left = s.steps[0]
            if n == "in": s.goal = 0.0
            if n == "out": s.goal = 1.0
            if n in ("in", "out"): done = s.pos == s.goal
            else:
                s.block = "down" if n == "press" else "moving"; left -= dt; s.steps[0] = (n, left); done = left <= 0
                if n == "up" and s.fault == "block_stuck": s.block = "down"; return s.fail(2)
                if n == "down" and s.fault in ("no_plate", "film_out"): s.warn = 1; s.sys, s.steps = 1, []; return   # waits for a person (code 1 is a placeholder)
                if n == "press" and s.fault == "link_lost": s.mute = True
            if done:
                s.steps.pop(0)
                if n == "up": s.block = "up"; s.cycles += 1; s.sealed = s.fault != "partial_seal"
                if not s.steps: s.sys = 0
    def group(s):
        s.sec += 1; bits = (s.pos == 1)*2 + (s.pos == 0)*4 + (0 < s.pos < 1)*1 + 8 + (s.block == "up")*32 + (s.block == "down")*64 + 1024
        hb = 0 if not s.heat else 1 if abs(s.temp-s.set) < .5 else 2 if s.temp < s.set else 3
        left = next((int(l*10) for n, l in s.steps if n == "press"), 0)
        clock = time.strftime("%H:%M:%S", time.gmtime(s.sec)); t = f"*T{clock}={round(s.temp*10)},{s.sys},{hb},{s.err:02d},{s.warn:02d},"
        if s.manual: return frame(f"*D511A={s.sec:010d},{s.cycles:010d}") + frame(t + f"{bits & 1023:03d},{left:03d}")
        g = frame(f"*D031={s.sec:010d},{s.cycles:010d},{s.set*10:04d},{s.time:03d},005") + frame("*C=1005") + frame(t + f"{bits:05d},{left:03d},0,0")
        return g.replace(b",0", b",\xff", 1) if s.fault == "garbled" and random.random() < .5 else g
def main():
    global NEW
    a = argparse.ArgumentParser(); a.add_argument("--port", type=int, default=0); a.add_argument("--speed", type=float, default=1)
    a.add_argument("--fault", default=""); a.add_argument("--manual-format", action="store_true"); a.add_argument("--log", default=""); o = a.parse_args()
    L = socket.create_server(("127.0.0.1", o.port)); print(json.dumps({"ready": "a4s", "port": L.getsockname()[1]}), flush=True)
    NEW = not o.manual_format; m = A4S(o.fault, o.speed, o.manual_format); log = open(o.log, "w") if o.log else None
    if o.fault == "hard_error": m.err, m.sys = 9, 3
    while True:
        c, _ = L.accept(); buf = b""; prev = nextg = time.time()
        def send(x):
            if m.mute: return
            c.sendall(x)
            if log: log.write(x.decode("latin-1").replace("\r", "<CR>\n")); log.flush()
        try:
            while True:
                r, _, _ = select.select([c], [], [], .01); now = time.time(); dt = (now-prev)*o.speed; prev = now
                while dt > 0: d = min(dt, .05); m.tick(d); dt -= d
                if now >= nextg: nextg += 1/o.speed; send(m.group())
                if r:
                    x = c.recv(256)
                    if not x: break
                    buf += x
                    while True:
                        ends = [i for i in (buf.find(b"!")+1, (buf.find(b"ZZ")+2) if b"ZZ" in buf else 0) if i > 0]
                        if not ends: break
                        k = min(ends); one, buf = buf[:k], buf[k:]
                        if log: log.write(f"   >> {one.decode('latin-1')}\n")
                        ans = m.cmd(one.decode("latin-1")); send(frame(ans + one.decode("latin-1")[1:3]))
        except OSError: pass
        c.close()
if __name__ == "__main__": main()
```

</details>

## 14. Sources

Opened on 2026-12-26.

| Name | Document |
|---|---|
| [CMD] | Azenta, Integration Mode Command Set, 357454 Rev. D, 2025; not linked: the maker gives it to customers only, not for distribution |
| [MAN] | Azenta, Automated Roll Heat Sealer User Manual, 347598 Rev. E, 2023; not linked: the maker gives it to customers only, not for distribution |
| [BRO] | Azenta brochure, copy at a reseller: <https://n-genetics.com/files/co/Documents/productcatalog/azenta_30002.pdf> |
| [COMP] | Azenta, seals and instruments table, 40001-CAT-034: <https://web.azenta.com/hubfs/azenta-files/resources/brochures-flyers/40001-CAT-034-1221-Heat-Sealing-Comparison-Instruments-Compatibility-Table.pdf> |
| [GAS] | Azenta, gas permeable heat seal: <https://www.azenta.com/products/gas-permeable-heat-seal> |
| [ADH] | Azenta, cell culture adhesive seal: <https://www.azenta.com/products/cell-culture-adhesive-seal> |
| Web page | Azenta, product page: <https://www.azenta.com/products/automated-roll-heat-sealer-formerly-a4s> |
| [XP] | Azenta, XPeel manual 440140 Rev. AJ; not linked: the maker gives it to customers only, not for distribution |
| [PL] | Agilent PlateLoc data sheet 5990-3483EN, archived copy: <https://web.archive.org/web/2015id_/http://htbc.stanford.edu/equipment/PlateLoc.pdf> (Agilent's own site refused the download) |
| [UP], [UE], [UX] | KBiosystems: <https://www.kbiosystems.com/product/ultraseal-pro>, <https://www.kbiosystems.com/product/ultraseal-epro>, <https://www.kbiosystems.com/product/ultraseal-xt-pro> |
| [KU] | KUBE data sheet: <https://biosearchassets.biosearchtech.com/assetsv6/kube.pdf> |
| [A5] | ALPS 5000 data sheet: <https://assets.thermofisher.com/TFS-Assets/LED/Specification-Sheets/ALPS%205000%20Automated%20Plate%20Sealer.pdf> |
| [A3] | ALPS 3000 product page AB-3000 on thermofisher.com, archived copy in web.archive.org |
| [CHO] | Shaken 24 deep-well fed-batch culture of CHO cells, sandwich lid: <https://pmc.ncbi.nlm.nih.gov/articles/PMC11839547/> |
| [GBO] | Greiner Bio-One, Forum No. 6, sealers: <https://www.gbo.com/fileadmin/media/GBO-International/01_Downloads_BioScience/SALES_Scientific_Publications/F073013_Forum_No._6_Sealers.pdf> |
| Code | PyLabRobot main d176232 and installed 1.0.0b1: `azenta/a4s.py`, `azenta/xpeel.py`, `io/serial.py`, `agilent/plateloc/`, `kbiosystems/`, `kbioscience/kube.py`, `thermo_fisher/alps/`, `docs/_static/devices.json` |
| Project | `prototypes/container-room/layoutd.py`, `container-room.md`, `pf400.md`, `microspin.md`, `mock-servers.md` |
