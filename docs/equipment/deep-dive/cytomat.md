# Cytomat automated incubator: deep dive

Snapshot: 2026-12-26. PyLabRobot main at commit `d17623222` (called "main"), installed version `1.0.0b1` (called "installed").

**Labels.** `published` = read in a manufacturer document. `code` = read in source code. `measured` = we ran it or measured the file.
`estimate` = our own number, with the reason. `not found` = we looked and did not find it. Source numbers like [S1] are in section 12.
Line numbers are for main, in `pylabrobot/legacy/storage/cytomat/`, unless another folder is named.

## 1. In short

- An automated incubator keeps plates warm, with CO2. A small robot inside brings one plate at a time to a shelf outside, the **transfer station**.
- **Build the Cytomat 2 C450-LiN with two Tower Shakers, 7 plates each.** In PyLabRobot it is `CytomatType.C2C_450_LIN`, on main only.
- "Cytomat 2 C450 SHAKE" is not a current Thermo product name. It is probably an older C450 with the same option. Its PyLabRobot type cannot set temperature or CO2.
- **"Cytomat 5" is a real machine, still in the catalogue, but it does not shake.** Suspension cells would sink. See section 2.
- The driver uses a serial port. A separate mock program can stand there with **no change to the driver on Linux** (tested). On Windows one line must change, or a virtual COM port is needed.
- The published hand-over point in our README (654 mm high) belongs to the **under-bench** version. The bench version hands over at **214 mm**.
- **Biggest catch:** the machine never checks *which* plate it moves, and the driver never reports climate or shaker problems by itself. The worst faults are silent.
- **Second catch:** the Tower Shaker orbit is 3 mm. We found no published 24-well CHO culture at 3 mm. Thermo's own example uses 96-well plates.

## 2. Which model exactly

Words: **stacker** = a removable tower of shelves. **Pitch** = distance from one shelf to the next. **Deep-well plate** = a tall plate, about 44 mm here.
**LiN** = the current Cytomat 2 body. **ToS** = Tower Shaker, a stacker that shakes its plates.

| | Cytomat 2 C425-LiN | "Cytomat 2 C450 SHAKE" | **Cytomat 2 C450-LiN + ToS** | Cytomat 5 (5 C, C425, C450) | Cytomat 10 C450 |
|---|---|---|---|---|---|
| Stackers | 2 | 2 | **2** | 5, on a turntable | 10, on a turntable |
| Standard plates | 42 | 32 with ToS | **42, or 32 with ToS** | 105 | 210 |
| Deep-well plates | 20 | see next column | **20, or 14 shaking (pitch 52)** | 50 | 100 |
| Shaking | sources disagree: the 2025 brochure marks it as able, the 2026 one calls it "Storage", the flyer offers it for C450 and C470 only (corrected 2026-12-27) | yes | **yes, 2 or 3 mm orbit** | **no** | no |
| Temperature | 4 to 25 °C | 4 to 50 °C | **4 to 50 °C** | 5 C: room +10 to 50. C425: 4 to 25. C450: 4 to 50 | 4 to 50 °C |
| CO2 | not listed | 0 to 20 % | **0 to 20 %** | 5 C and C450: 0 to 20 %. C425: not listed | 0 to 20 % |
| Humidity | up to 90 % | up to 80 % with shaking | **up to 95 %. Up to 80 % at 37 °C with the shaking control** | up to 95 % (98 % option) | up to 95 % |
| Mean access time | 12 s | 12 s | **12 s** | under 10 s | under 10 s |
| Body W x D x H, mm | 572 x 511 x 905 | same LiN body in the 2018 flyer | **572 x 511 x 905** | 764 x 822 x 911 (drawing), 800 x 822 x 915 (catalogue) | 764 x 822 x 915 (drawing), 800 x 822 x 915 (catalogue) |
| Weight | 90 kg | not found | **90 kg** | not found | not found |
| Still sold | yes | not under this name | **yes** | yes, "request for quote" | yes, "request for quote" |
| PyLabRobot type | `C2C_425_LIN` | `C2C_450_SHAKE` | **`C2C_450_LIN`** | `C5C` | `C10` |
| Can PyLabRobot set the climate? | yes, on main | **no** | **yes, on main** | **no** | yes, on main |

All `published` [S1-S9], except the last two rows, which are `code`. The shaking row for Cytomat 5 and 10: Thermo's 2026 brochure lists shaking only for
the Cytomat 2 [S1], and PyLabRobot refuses it too (L654 for the 5C).

**Is C450 SHAKE a different machine?** Thermo's 2018 flyer sells "Cytomat 2 C450-LIN ToS" (230 V: 50122537) [S3]. The 2021 flyer sells a C450-LiN plus Tower
Shakers plus a shaking control [S4]. So "C450 SHAKE" is most likely an earlier firmware of the same family. This is our conclusion, not a Thermo statement.

**Recommendation: Cytomat 2 C450-LiN, two Tower Shakers, pitch 52 mm, gate at the rear bottom ("B1").** Three reasons:

1. It is the only current Cytomat in Thermo's catalogue that shakes deep-well plates in CO2.
2. Its driver type can set and read the climate, start the shakers and check them.
3. Drawings, plate limits and error tables exist for it.

**If the user's machine is a 5C, this changes:**

| Topic | C450-LiN | 5C |
|---|---|---|
| Biology | plates shake inside | **no shaking.** Needs another shaking incubator, or adherent cells. The machine is then only warm storage |
| Body | 572 x 511 mm, 90 kg | 764 x 822 mm, weight not found |
| Inside | 2 fixed stackers | 5 stackers on a turntable. One more moving part and one more fault |
| Hand-over | 105 mm behind, 214 mm high, 252.5 mm from the left | 73.5 mm behind, 260 mm high, 153 mm from the right |
| Slot address | 4 digits: `mv:ts 0001` | 3 digits: `mv:ts 001` |
| Line end from the driver | CR | CR LF |
| Speed of the driver | fast, reads until CR | slow, every query waits a full second |
| After an error | driver leaves the error, we must reset it | driver resets the error by itself |
| Climate | set and read | read only |
| Error names | new tables (`c10_...`) | old tables |

One warning: the new error list contains `er 75` "unavailable on Cytomat 5/10" (`errors.py`). So a *newer* Cytomat 5 may speak the new language,
and `C5C` would be wrong for it. Check the firmware number on the unit.

**Cytomat 2 Selector.** This model has a 25 mm orbit, better for 24 deep-well plates. But its three catalogue pages say "discontinued" [S10], while the May 2026
brochure still lists it [S1]. PyLabRobot has no type for it.

## 3. How it works

1. The robot arm puts a plate on the **transfer station** behind the machine. A sensor sees the plate.
2. The program sends "store in slot 1" (`mv:ts 0001`).
3. The **automatic gate**, a small heated door, opens.
4. The **shovel**, a flat fork, goes out under the plate, lifts it and pulls it in. A sensor checks that the plate is on the shovel.
5. The gate closes, so little heat and CO2 is lost.
6. The **handler** turns and moves up or down to the slot. It has three stepper motors: height, rotation, shovel. Correction 2026-12-27: in the current C-LiN the whole column also
   drives sideways, between tower 1 and the station (`measured` in the maker's pictures and video, [model notes](../../../src/plr_models/cytomat/NOTES.md)). There is no carousel and no turntable in a Cytomat 2.
7. The shovel goes into the slot, lowers the plate and comes back empty. The sensor checks that it is empty.

To fetch a plate (`mv:st 0003`) the same steps run in reverse. Thermo calls the whole handler the **Plate Shuttle System (PSS)**.

**Slots.** Numbers start at the lowest shelf of stacker 1 and continue in stacker 2. With pitch 52: tower 1 is 0001-0007, tower 2 is 0008-0014 (`measured` with the driver).

**Stackers and plate height** (`published` [S1, S2], `code` for the last two rows):

| Stacker | Pitch mm | Plates per stacker | Tallest plate mm | 24 deep-well plate (44 mm)? |
|---|---|---|---|---|
| Tower Shaker | 23 | 16 | 18 | no |
| Tower Shaker | 27 | 13 | 22 | no |
| **Tower Shaker** | **52** | **7** | **47** | **yes, 3 mm free. Low lid only** |
| Tower Shaker | 60 | 6 | 55 | yes, with the Enzyscreen robot lid |
| Normal | 50 | 10 | 45 | yes, without a lid. No shaking |
| Normal | 69 | 7 | 64 | yes |

The 2018 and 2021 flyers call the 52 mm tower "pitch 50" [S3, S4]. The later brochures say 52.

**Shaker.** 300 to 1200 rpm in the brochures [S1, S2], 100 to 1200 rpm in the flyers [S3, S4]. The orbit is 3 mm (2 mm optional). A clamp holds the plate and the lid.
The load limit is 850 g *per tower* at 1200 rpm [S2]; the flyers say 850 g *per position* [S3, S4]. Use the lower one: 850 / 7 = 121 g per plate at 1200 rpm.
Thermo's own test ran seven plates of about 152 g, so about 1063 g, at 900 rpm [S11]. When a plate is taken from one tower, the other tower keeps shaking [S2].

**Climate.** CO2 is added from a bottle and mixed by a fan. Humidity comes from a water tank or the HydraSmart vaporizer. Cooling needs an outside water chiller,
200 x 430 x 581 mm, with 2 m hoses [S5]. At 37 °C in a normal room no cooling is needed.

**Cleaning.** ContraCon is Thermo's automatic hot cleaning program. Temperature and time for the LiN: `not found`. H2O2 ports are an option [S1]. All plates must be out.

**Sensors** the driver can read with `ch:ts` (`code`, constants.py L193-214): height start, facing stacker, facing transfer, shovel in, shovel out, plate on shovel,
plate in stacker (optional), gate open, gate closed, plate on transfer station.

## 4. Physical facts (Cytomat 2 C450-LiN, bench version, gate B1)

| Fact | Value | Label | Source |
|---|---|---|---|
| Body, W x D x H | 572 x 511 x 905 mm. Height includes the 10 mm feet. Without transfer station, door handle and cables | published | [S5, S6] |
| Depth with transfer station | 687 mm (station sticks out 176 mm at the rear) | published | [S5] |
| Weight | 90 kg | published | [S6] |
| Feet | 24 mm wide, 405 x 360 mm apart | published | [S5] |
| Space for the front door to swing | about 600 mm | estimate | One door over the full 572 mm width, plus the handle |
| Space at the sides | not found for the LiN. A related Cytomat hotel asks for 50 mm | not found | [S12] |
| Space at the rear | at least 176 mm plus the robot gripper | estimate | From the drawing |
| Mains | 100, 120 or 230 V versions | published | [S6] |
| Power of the LiN | not found. The older C450 (2007) has 0.25 + 2.3 / 1.4 kW | published, older model | [S9] |
| Heat into the room | not found for the LiN. Older C450: 0.4 kWh per hour | published, older model | [S9] |
| CO2 range | 0 to 20 % | published | [S1] |
| CO2 pressure | not found for the LiN. Related incubator 240i: 0.8 to 1.0 bar, purity 99.5 % | published, related model | [S13] |
| Noise | not found for the LiN. Related incubator 240i: under 50 dB(A) | published, related model | [S13] |
| Room | not found for the LiN. 240i: 18 to 33 °C, up to 80 % humidity | published, related model | [S13] |
| Rear connections | N2/O2, CO2, RS232 for handler and incubator, RS232 for thermostat, plate sensor and spare, Ethernet (optional), alarm contact, mains | published | [S5] |

## 5. Where a robot hands over a plate

**The README figures belong to another version.** It says 105 mm out, 654 mm up, 224.5 mm from one side. That is the drawing for the *under-bench* unit [S7],
with the gate at the top. The bench unit is different:

| Point: centre of the plate | **Bench, gate B1 (use this)** | Under-bench, gate at the top | Cytomat 5 (2018) | Cytomat 10 |
|---|---|---|---|---|
| Behind the rear wall | **105 mm** | 105 ±7.5 mm | 73.5 mm | 73.5 mm |
| Height of the shelf | **214 mm above the bench** | 654 ±6 mm above the base, about 664 above the floor | 260 mm | 260 mm |
| Sideways, seen from the front | **252.5 mm from the left** | 224.5 ±5 mm from the right | 153 mm from the right | 153 mm from the right |
| Source, all `published` | [S5] | [S7] | [S8] | [S14] |

- As a coordinate: origin at the front left bottom corner, x to the right, y to the back, z up from the bench. The point is **x 252.5, y 616, z 214 mm** (511 + 105 = 616).
- **Orientation: portrait.** The long side of the plate points away from the machine [S1, S5]. A 90° turning station is an option.
- PyLabRobot's loading tray is 127.76 x 85.48 mm, so landscape (`incubator.py` L83-85). **Rotate it by 90° in our model.**
- Correction 2026-12-27: "from the left" means the left of a person in front of the people's door. An arm behind the machine sees the point 252.5 mm from the **right** edge. Our room files
  F and G had it 66.5 mm to the side. Fingers are free on all four sides when their underside is 3 mm or more above the shelf (`measured`, [model notes](../../../src/plr_models/cytomat/NOTES.md)).
- The nest is 99 x 142 mm. Free height at the gate is 83.5 mm above the shelf [S5].
- Other gate positions exist: rear top, left, right. A swap station and plate lifts (400 or 500 mm) are options too [S2, S4, S7].
- Tallest plate: pitch minus 5 mm (`code`, L170-201). PyLabRobot adds only 3 mm for any lid (`incubator.py`, `_plate_height`). A 44 mm plate with a lid counts as 47 mm and just fits pitch 52. The Axygen 24 deep-well plate in PyLabRobot is 44.24 mm: **with a lid it counts as 47.24 mm and is refused** (from the code). Without a lid it fits (`measured`).

**Which arm?**

- **PF400.** Reach 579 mm, or 734 mm extended (from the project brief). It must stand *behind* the incubator. The incubator front needs free space for people, so the arm and the operator are on opposite sides. The low height (214 mm above the bench) is near the bottom of a plate arm's travel: check it in the layout.
- **iSWAP (inside the STAR).** It only reaches near its own deck. The rear of the incubator would have to stand right next to the deck at a matching height. Not checked. Plan with the PF400.

## 6. How it communicates

### Transport

- **RS-232 serial line**, 9600 baud, 8 data bits, no parity, 1 stop bit, plain text (`published` [S15], `code` L124-133).
- `CytomatBackend.__init__` makes the port object at **cytomat.py L124-133**. The port opens in **`pylabrobot/io/serial.py` L259**, `serial.Serial(port=...)` (installed: L244). It is called by `connect()`.
- **The port name is not checked.** No USB number is asked for. So any serial port will do.

| Where | Can a separate mock process stand there? | Label |
|---|---|---|
| Linux or WSL | **Yes, with the unmodified driver.** A pseudo terminal (pty, a software serial cable) gives a path such as `/dev/pts/1` | measured |
| Windows with a virtual COM pair (for example com0com) | Should work. Needs a driver installation. Not tested | estimate |
| Windows without it | Not directly. `socket://127.0.0.1:5701` as port name fails: "could not open port". **Smallest honest seam:** before the import, replace `serial.Serial` by pyserial's own `serial_for_url`. The driver file stays the same | measured |

The seam, two lines, in our start script only:

```python
import serial
serial.Serial = lambda port, **kw: serial.serial_for_url(port, **kw)   # then port="socket://127.0.0.1:5701"
```

### Message format

`family:command parameters` and then CR (carriage return, byte 0x0D). Families: `ch` ask, `mv` big move, `ll` small move, `rs` reset, `se` settings.

| Answer | Meaning |
|---|---|
| `ok XX` | Accepted. XX is the status byte. **It does not mean finished** |
| `er XX` | Refused. Nothing moved. XX says why |
| `bs XX`, `be XX`, `it +37.0 +34.1` ... | Answer to a question: same letters, then the value |

After `ok`, the driver asks `ch:bs` again and again (every 0.1 s) until the machine is not busy and is ready.

### The status byte (overview register, `ch:bs`)

A register is one number where every bit is a yes/no answer. `published` [S15], same in `code`.

| Bit | Value | Meaning |
|---|---|---|
| 0 | 01 | busy |
| 1 | 02 | ready |
| 2 | 04 | warning |
| 3 | 08 | error |
| 4 | 10 | plate on the shovel |
| 5 | 20 | gate open |
| 6 | 40 | front door open |
| 7 | 80 | plate on the transfer station |

Example: `bs 82` = 80 + 02 = plate on the station, ready. **The ready bit can be read only once after a move, then the machine clears it** ([S15] p. 23-24, older Cytomat 2).

### Message catalogue, C450-LiN

Every line ends with CR. **No reply here is proven to be recorded from a real machine.** "Manual" = [S15], for the older Cytomat 2.
"Test" = written in PyLabRobot's `cytomat_tests.py`; its author does not say if a machine sent it. "Parser" = we concluded it from the driver.

| Driver method | Sent | Reply | Origin of the reply |
|---|---|---|---|
| `initialize()` | `ll:in` | `ok 01`, then poll | test, manual |
| | `ch:pb 01` | `pb 0001` (number of shakers) | test |
| | `ll:vi` | `ok 01`, then poll | parser |
| wait after every move | `ch:bs` | `bs 01` busy, `bs 02` or `bs 82` done | manual, test |
| store a plate | `mv:ts 0001` | `ok 01`, then poll | manual (3 digits), test |
| fetch a plate | `mv:st 0003` | `ok 01`, then poll | manual (3 digits), test |
| `start_shaking(300)` | `ch:pb 30`, `ch:pb 31` | `pb 0001` = tower is active | test |
| | `se:pb 20 0300`, `se:pb 21 0300` | `ok 02` | test |
| | `ll:va` | `ok 01`, then poll | test |
| `stop_shaking()` | `ll:vd` | `ok 01`, then poll | parser |
| `get_shaking()` | `ch:as` | `as 0` none, `as 1`, `as 2`, `as 3` both | test for `as 1`, else parser |
| `get_shaking_frequency(1)` | `ch:pb 20` | `pb 0300` | parser |
| `set_temperature(37)` | `ll:it 37.0` | `ok 02` | test |
| `set_co2(5)` | `ll:ic 05.0` | `ok 02` | parser |
| `set_humidity(80)` | `ll:ih 80.0` | `ok 02` | parser |
| `get_temperature()` | `ch:it` | `it +37.0 +34.1` (wanted, real) | test |
| `get_co2()` | `ch:ic` | `ic +05.0 +04.8` | test |
| `get_humidity()` | `ch:ih` | `ih +80.0 +78.0` | parser |
| `get_incubator_state()` | `?:2000:00::c2` | `!:2000:21:00002000;0002;0000;0000;0000;0000:e4` | test |
| `get_sensor_register()` | `ch:ts` | `ts 00cc218c` | test |
| `get_warning_register()` | `ch:bw` | `bw 00` | manual |
| `get_error_register()` | `ch:be` | `be 00`, `be 13` | manual, test |
| `reset_error_register()` | `rs:be` | `ok 00` | manual |
| `open_door()` / `close_door()` | `ll:gp 002` / `ll:gp 001` | `ok 01`, then poll | manual |
| `shovel_out()` / `shovel_in()` | `ll:sp 002` / `ll:sp 001` | `ok 01`, then poll | manual |

`?:2000` is a different, older incubator format with a checksum: start with 0xFF, XOR all characters up to the last colon (`_incubator_checksum`, L70).
The bits in its answer are explained only in manual 50132654, which we could not find in public.

**A difference to know.** The 2007 manual shows `ch:it` answered with the letters `tb` and `ch:ic` with `cb`. The driver accepts only `it` and `ic`. If a unit answers `tb`,
the driver raises `ValueError: Unknown Cytomat response` (`measured` with a mock). Our mock should send `it`.

### Refusals (`er`), most useful ones

`code`, errors.py L183-267, which cites Thermo manual 50132654 rev. E table 76. We did not see that manual.

| Code | Meaning | Code | Meaning |
|---|---|---|---|
| 01 | busy | 31 | transfer station empty |
| 02 | unknown command | 32 | transfer station occupied |
| 03 | wrong message structure | 40 | front door open |
| 04 | wrong parameter | 42 | gate not open |
| 05 | unknown slot | 61 | no tower shaker active |
| 09 | ContraCon cleaning active | 62 | shaking is active |
| 12 | shovel is out | 64 | tower shaker not initialised |
| 21 / 22 | handler occupied / empty | 69 / 70 | not shaking / already shaking |
| 28 / 29 | slot occupied / empty | 87 | carriage return missing |

### Errors during a move (`be`), read after bit 08 is set

`code`, constants.py L73-121 (table 75 of the same manual). Codes 02 to 08 are also in the 2007 manual (`published`).

| Code | Meaning | Python exception |
|---|---|---|
| 02 | plate not loaded on the shovel | `CytomatNoMtpLoadedOnHandlerShovelError` |
| 03 | plate not unloaded | `CytomatNoMtpUnloadedFromHandlerShovelError` |
| 04 | shovel not extended | `CytomatShovelNotExtendedAutomaticUnitPositionError` |
| 05 | process timeout | `CytomatProcessTimeoutError` |
| 06 / 07 | gate not open / not closed | `CytomatAutomaticLiftDoorNotOpenError` / `...NotClosedError` |
| 08 | shovel not retracted | `CytomatShovelNotRetractedError` |
| 10, 11, 12 | not facing transfer, not facing stacker, turntable | plain `Exception` with the name |
| 13 / 14 | slot empty / occupied | plain `Exception` |
| 22 to 47 | motor electronics: power, low voltage, too hot | plain `Exception` |
| 60 to 65 | shaker: communication, configuration, not started, not stopped, clamp not opened, clamp not closed | plain `Exception` |

**Numbers repeat with other meanings.** `er 64` = shaker not initialised. `be 64` = shaker clamp not opened. Always say which register.

### Older types (`C5C`, `C2C_450_SHAKE`)

Same words, but CR LF at the end, 3-digit slots, and a much slower driver. It reads 128 bytes and always waits the full 1 s. Codes in the old tables: 0A motor
controller too hot, 0B other motor error, 0C station not rotated, 0D heating/gas communication, FF fatal. The 2007 manual contradicts itself about 0B and 0D (section 3.6 and Annex B).
An independent driver, open-cytomat [S16], also knows `be 0E`, `0F`, `10`, `13`, `14` for shaker faults. PyLabRobot does not: `be 0E` gives `Exception: Unknown error register value: 0E` (`measured`).

## 7. PyLabRobot

- Class: `pylabrobot.legacy.storage.cytomat.CytomatBackend(model: CytomatType | str, port: str)`. Needs `pyserial`.
- Frontend: `pylabrobot.legacy.storage.Incubator(backend, name, size_x, size_y, size_z, racks, loading_tray_location, ...)`. It keeps the list of plates.
- Print-only version: `CytomatChatterbox`, same constructor.
- `HeraeusCytomatBackend` is for a very old unit with another controller (19200-style PLC words, `ST 1801`). Not our machine.

### Public methods of `CytomatBackend` on main

| Group | Methods |
|---|---|
| Connection | `connect()`, `setup()` (= connect + initialize), `stop()`, `initialize()`, `set_racks(racks: List[PlateCarrier])`, `serialize()` |
| Plates | `take_in_plate(plate, site)`, `fetch_plate_to_loading_tray(plate)`, `action_transfer_to_storage(site)`, `action_storage_to_transfer(site)`, `action_storage_to_wait(site)`, `action_wait_to_storage(site)`, `action_wait_to_transfer()`, `action_transfer_to_wait()`, `action_wait_to_exposed()`, `action_exposed_to_wait()`, `action_exposed_to_storage(site)`, `action_storage_to_exposed(site)`, `action_read_barcode(site_number_a: str, site_number_b: str)` |
| Parts | `open_door()`, `close_door()` (this is the gate, not the front door), `shovel_in()`, `shovel_out()` |
| State | `get_overview_register()`, `get_warning_register()`, `get_error_register()`, `reset_error_register()`, `get_sensor_register()`, `get_incubator_state()`, `get_action_register()` and `get_swap_register()` (both refuse on the LiN) |
| Waiting | `wait_for_task_completion(timeout=60)`, `wait_for_transfer_station(occupied=False)` (**never times out**) |
| Shaker | `init_shakers()`, `get_installed_shakers()`, `get_active_shakers()`, `set_shaking_frequency(frequency: int, shakers=None)`, `start_shaking(frequency=None, shakers=None)`, `stop_shaking()`, `get_shaking_frequency(shaker: int)`, `get_shaking()` |
| Climate | `set_temperature(temperature)`, `set_co2(co2)`, `set_humidity(humidity)`, `set_o2(o2)`, `get_temperature()`, `get_co2()`, `get_humidity()`, `get_o2()`, `get_incubation_query(query)` |
| Low level | `send_command(command_type, command, params)`, `send_action(command_type, command, params, timeout=60)` |

All are `async`, except `serialize`.

### Minimal example (run by us against a mock, main)

```python
import serial
serial.Serial = lambda port, **kw: serial.serial_for_url(port, **kw)      # Windows + TCP mock only
from pylabrobot.legacy.storage import Incubator
from pylabrobot.legacy.storage.cytomat.cytomat import CytomatBackend
from pylabrobot.legacy.storage.cytomat.racks import _cytomat_rack
from pylabrobot.resources import Coordinate

racks = [_cytomat_rack(f"tower{i}", site_height=52, num_sites=7, model="tos_52_7", plate_height=47) for i in (1, 2)]
backend = CytomatBackend("C2C_450_LIN", "socket://127.0.0.1:5701")
incubator = Incubator(backend, "incubator", 572, 511, 905, racks, Coordinate(252.5, 616, 214))
await incubator.setup()
await incubator.start_shaking(300)            # rpm! the default 1.0 means 1 rpm
incubator.loading_tray.assign_child_resource(plate)
await incubator.take_in_plate("smallest")     # sends mv:ts 0001
await incubator.fetch_plate_to_loading_tray(plate.name)
```

PyLabRobot has a factory only for the 23 mm tower (`cytomat_c2_tower_shaker_23mm_16`). For 52 mm we must build the rack as above. The driver accepts it (`measured`).
The coordinate above is our plate centre; PyLabRobot places the tray by its corner, so the final model must subtract half a (rotated) plate.

### Installed (1.0.0b1) against main

| | Installed | Main |
|---|---|---|
| `C2C_450_LIN`, `C2C_425_LIN`, `C10` | missing | present |
| Setting temperature, CO2, humidity | missing | present for these types |
| Checking the shakers | missing | present |
| `connect()` without moving anything | missing | present |
| New error tables, `get_incubator_state()` | missing | present |
| Tests for the Cytomat | missing | present |

**So this machine needs main, not the installed version.**

- PR [#1739](https://github.com/PyLabRobot/pylabrobot/pull/1739) added all this and is merged (2026-12-14). The device list calls the C450-LiN "mostly" supported.
- Open: [#1484](https://github.com/PyLabRobot/pylabrobot/pull/1484), 3D models only. We found no other open Cytomat pull request.

### Bugs and traps we confirmed by running

1. `send_action(..., timeout=None)` crashes with `UnboundLocalError` (L329-340).
2. `Incubator.start_shaking()` without a number sends 1 rpm.
3. The driver has no lock. Two tasks at the same time give "exchange incomplete" (L251).
4. A second call of `wait_for_task_completion()` times out, because the ready bit is already used. This needs a machine that follows the 2007 rule.
5. After a failed fetch, PyLabRobot still lists the plate in its slot. That is correct if the plate did not move, wrong if it is on the shovel.
6. `CytomatChatterbox`: `get_temperature()`, `get_co2()` and `start_shaking()` crash on the LiN. It is not usable for our workflow.

## 8. States, timing and failures

### State machine

```
OFF --power--> NOT_INITIALISED --ll:in--> BUSY --ok--> IDLE (ready)
IDLE --mv / ll--> BUSY --ok--> IDLE
BUSY --machine retries by itself--> BUSY + warning
BUSY --retry failed--> ERROR (handler stopped) --rs:be--> IDLE or NOT_INITIALISED
any state --cable pulled--> the same state, but the program is blind
```

Running next to it, independent: shaker (`not initialised -> stopped -> shaking`), climate, front door.

| In this state | Refused with |
|---|---|
| BUSY, any new move | `er 01` |
| `mv:ts` with an empty station | `er 31` |
| `mv:st` with a plate on the station | `er 32` |
| `mv` with a plate on the shovel | `er 21` |
| Front door open | `er 40` |
| `ll:va` before `ll:vi` | `er 64` |
| Slot number too high | `er 05` |

Questions (`ch:`) are answered while busy. Is a move accepted while the error bit is still set? `not found`. Always reset first: if the bit stays set,
the driver raises the *old* error again after the next move.

### How long things take

| Action | Time | Label | Reason or source |
|---|---|---|---|
| Fetch or store one plate | 12 s | published | "Mean access time" [S2]. Thermo does not say what is included |
| Same, older Cytomat 2 | 20 s at most | published | [S9] |
| Gate opens or closes | 1.0 s | measured | Maker's video, corrected 2026-12-27, [model notes](../../../src/plr_models/cytomat/NOTES.md) |
| Turn and height travel, each of two | 2.5 s | estimate | Part of the 12 s |
| Shovel out, lift, shovel in | 2.5 s | estimate | Part of the 12 s, happens twice |
| Whole fetch / store in the 3D model, C450 | 10.7 to 13.9 s / 9.5 to 13.6 s, mean 12.1 / 11.4 | measured | Sum of the single motions of the video, 2026-12-27; the second half of a store is a fetch backwards (estimate) |
| Gate retry by the machine | under 10 s | published | [S15] section 5 |
| Handler retry by the machine | under 60 s | published | [S15] section 5 |
| Scan of all slots | several minutes | published | [S15] |
| `ll:in` initialise | 30 s | estimate | Driver allows 300 s and says "sometimes times out" (L443-444) |
| `ll:vi` shaker initialise | 10 s | estimate | No source. Similar to a homing move |
| `ll:va` shaker start | 5 s | estimate | Driver comment: "takes several seconds" |
| Driver gives up | 60 s fetch, 120 s store, 300 s init, 1 s without any byte | code | L329, L508, L444, L131 |

Check of the estimate for one fetch: travel 2.5 + shovel 2.5 + travel 2.5 + shovel 2.5 + gate close 1.5 = 11.5 s, plus 0.5 s waiting for the gate = 12 s.

### Fault catalogue

"L..." without a file name is `cytomat.py` on main. `code` rows that name manual 50132654 come from PyLabRobot's copy of its tables.

| # | Fault | Physical cause | What the machine sends | PyLabRobot | Operator sees | Kind | How to tell it apart | Recovery | Label: source |
|---|---|---|---|---|---|---|---|---|---|
| 1 | **Plate stuck half-way on the shovel** (`shovel_stuck`) | Plate too heavy, tilted, or caught on the gate or on a slot | `ok 01`, then `bs 38` or similar (error + shovel occupied + gate open), then `be 08` (not retracted) or `be 04` (not extended) | `CytomatShovelNotRetractedError` / `CytomatShovelNotExtendedAutomaticUnitPositionError`, raised at cytomat.py L585 | Handler has stopped, plate visible in the open gate, gate stays open | loud | Shovel bit 0x10 AND gate bit 0x20 are set. Gate fault 07 has the same bits: read `be` | Remove the plate by hand, `reset_error_register()`, `initialize()`, correct the plate list | code: Codes: constants.py L73-83 and errors.py L271-287 (cite manual 50132654 table 75). Cause and stop position: manual 50069763 p. 39-44. The `bs` value is built from the bit table |
| 2 | **Gate does not close** (`gate_not_closed`) | Foreign object or plate edge in the gate, worn motor | `be 07` after the machine tried again by itself (reopen, wait 5 s, close; under 10 s) | `CytomatAutomaticLiftDoorNotClosedError`, cytomat.py L585 | Gate open, chamber cools and loses CO2, move takes longer than normal | loud | `be 07`, not 08. Temperature and CO2 start to fall | Clear the gate, reset, `close_door()`, check the climate before going on | published: manual 50069763 section 5 and p. 39-44; same code in constants.py L82 |
| 3 | **Gate does not open** (`gate_not_opened`) | Gate frozen or blocked, motor fault | `be 06` | `CytomatAutomaticLiftDoorNotOpenError`, cytomat.py L585 | Gate closed, no plate outside | loud | Gate bit 0x20 is 0. In 07 it is 1 | Reset, `open_door()` as a test, then `initialize()` | published: manual 50069763 section 3.6; constants.py L81 |
| 4 | **Plate missing from its slot** (`slot_empty`) | Someone took it by hand, or the plate list is wrong | One of three: `er 29` at once; `ok 01` then `be 13`; or `ok 01` then `be 02`. Which one depends on the plate-detection option. Not known for a given unit | `Exception` with text STACKER_POSITION_EMPTY (L277) or STORAGE_POSITION_EMPTY (L586); or `CytomatNoMtpLoadedOnHandlerShovelError` (L585) | Handler goes to the slot and comes back empty. Transfer station stays empty | loud | Shovel bit is 0 and station bit is 0 after the error | Look in the slot. Correct the plate list, then reset. PyLabRobot still says the plate is there | code: errors.py L214, constants.py L87; 02 also in manual 50069763 p. 39-44 |
| 5 | **Slot already has a plate** (`slot_occupied`) | A plate was put in by hand, or the list is wrong | `er 28` at once, or `be 14`, or `be 03` (not unloaded) | `Exception` STACKER_POSITION_OCCUPIED (L277) or STORAGE_POSITION_OCCUPIED (L586); or `CytomatNoMtpUnloadedFromHandlerShovelError` (L585) | Handler returns with the plate still on the shovel | loud | With 03 and 14 the shovel bit stays 1. With `er 28` nothing moved | Do not send `initialize()` first: the shovel is loaded. Reset, then `action_wait_to_storage(free site)` | code: errors.py L213, constants.py L88; 03 also in manual 50069763 p. 39-44 |
| 6 | **Transfer station empty when it should hold a plate** (`station_empty`) | The robot arm dropped or missed the plate, or the plate sensor failed | `mv:ts 0001` gets `er 31` | `CytomatTransferStationEmptyError`, cytomat.py L277 | Nothing moves | loud | No motion, and station bit 0x80 is 0. If a plate IS there, suspect the sensor | Find the plate (look at the arm first). Send the command again when bit 0x80 is 1 | published: manual 50069763 section 3.4; errors.py L216 |
| 7 | **Transfer station occupied when it should be free** (`station_occupied`) | The arm did not collect the last plate, or something covers the sensor | `mv:st 0003` gets `er 32` | `CytomatTransferStationOccupiedError`, cytomat.py L277 | Nothing moves, a plate stands on the station | loud | Bit 0x80 is 1. Compare with what PyLabRobot thinks is on the loading tray | Take the plate away, then send the same command again | published: manual 50069763 section 3.4; errors.py L217-219 |
| 8 | **Wrong plate comes out** (`wrong_plate`) | Someone swapped two plates by hand | Normal: `ok 01`, `bs 01`, `bs 82` | None. The driver cannot detect it | Everything looks healthy. The barcode on the plate is wrong | silent | Only a barcode, a weight or a cell count shows it | Read the barcode outside the machine after every fetch. Then stop and check every slot | measured: Reproduced here with a mock (section 9): PyLabRobot returned plate PY while the machine held P3 |
| 9 | **Tower shakers not initialised** (`shaker_not_init`) | After `ll:in` or a restart, firmware 50168497 leaves the shakers uninitialised | `ll:va` gets `er 64` | `Exception` TOWER_SHAKER_NOT_INITIALIZED, cytomat.py L277 | Handler works, plates do not shake | loud | Storage moves still work | `init_shakers()`, then `start_shaking(rpm)`, then `get_shaking()` | code: errors.py L253; reason in the comment at cytomat.py L445-446 |
| 10 | **Shaker is not shaking, nobody asked** (`shaker_stopped`) | Power dip, a person stopped it on the display, or `initialize()` was sent again | No message at all. `ch:as` gives `as 0`, only if asked | None. The driver never asks by itself | Cells settle on the bottom, growth falls hours later | silent | `get_shaking()` returns `[]` | Poll `get_shaking()` every few minutes. Start again and mark the plates as doubtful | code: cytomat.py L677-683. That `initialize()` stops shaking is an inference |
| 11 | **Shaker turns at 1 rpm** (`shaker_1rpm`) | `Incubator.start_shaking()` has the default 1.0 and calls it Hz. This machine reads rpm | `se:pb 20 0001`, `se:pb 21 0001`, `ll:va`, all answered `ok` | None | Shaker looks still | silent | `get_shaking()` says `[1, 2]`, `get_shaking_frequency(1)` says 1 | Always give the speed in rpm. Read it back | measured: incubator.py L186 and cytomat.py L612-631; reproduced with a mock (section 9) |
| 12 | **Shaker does not start, or its clamp does not move** (`shaker_motor`) | Overloaded or unbalanced tower, bad plug contact, jammed clamp | `ok 01`, then `be 60`, `be 61`, `be 62`, `be 63`, `be 64` or `be 65` | `Exception` with text SHAKER_..., cytomat.py L586 | Noise or no motion. With 64 the plate cannot be taken out | loud | `be 64` (clamp) is NOT `er 64` (not initialised). One is the error register, the other a refusal | Reset, `init_shakers()`. If it comes back, lower the speed or the load, then call service | code: constants.py L116-121, cites manual 50132654 table 75 |
| 13 | **Temperature drifts** (`temp_drift`) | Heater, chiller or sensor fault, gate or door left open | `ch:it` gives for example `it +37.0 +34.1`. `?:2000:00::c2` gives a non-zero temperature field. Bit meaning: not found | None. The driver only returns numbers | Handler works normally | silent | CO2 still correct: heater. Both fall: gate or door open | Poll `get_temperature()` and `get_incubator_state()`. Limits and alarm belong to our program | code: cytomat.py L401-436 and L685-704; example reply in cytomat_tests.py |
| 14 | **CO2 falls** (`co2_drift`) | Empty bottle, closed valve, kinked hose, blocked filter | `ch:ic` gives for example `ic +05.0 +00.4`. CO2 field of `?:2000` non-zero. Bit meaning: not found | None | Medium turns pink-purple after some time (pH rises) | silent | Temperature still correct | Change the bottle, wait until the value is back, mark the plates | code: cytomat.py L694-695. The numbers in the example are ours, the format is from cytomat_tests.py |
| 15 | **Front door open** (`door_open`) | A person opened the door | Bit 0x40 set (`bs 40`). A move gets `er 40` | `Exception` DOOR_OPEN, cytomat.py L277. Without a move: none | Door open, moves refused | loud | `device_door_open` is True in `get_overview_register()` | Close the door, wait for the climate, then retry. Check the slots: a hand was inside | code: errors.py L229, bit from manual 50069763 p. 23. What happens when the door opens DURING a move: not found |
| 16 | **Communication lost during a move** (`comms_lost`) | Cable pulled, adapter fault, frozen controller | `mv:ts` got `ok 01`, then `ch:bs` gets no bytes | `TimeoutError` "Incomplete Cytomat response: b''", cytomat.py L234. After that every command: `RuntimeError` "exchange incomplete", L251 | The machine finishes the move alone. The program does not know | no answer | Text "Incomplete response" means the line is dead. Text "did not complete task in time" means the machine still answers | `connect()`, NOT `setup()` (setup moves the handler). Read `ch:bs`, look at the station and the slot, correct the list | measured: Reproduced here with a mock (section 9) |
| 17 | **Move takes too long** (`task_timeout`) | Slow or hanging handler, or many repeats inside the machine | `bs 01` again and again, longer than 60 s (`mv:st`) or 120 s (`mv:ts`) | `TimeoutError` "Cytomat did not complete task in time", cytomat.py L594 | Machine still busy, perhaps still moving | no answer | The machine still answers `ch:bs` | Do not send the move again. Wait for busy = 0, then compare the station and shovel bits with the list | measured: cytomat.py L329, L508 and L592-594; reproduced with a mock |
| 18 | **A second reader takes the ready bit** (`ready_eaten`) | A monitor also sends `ch:bs`. The machine withdraws ready after one read | `bs 82` goes to the monitor. The driver only sees `bs 80` | `TimeoutError` "Cytomat did not complete task in time", cytomat.py L594 | The move finished well, but the program says it failed | no answer | Busy = 0, error = 0 and the plate is where it should be | One reader only. Put one lock around the driver, and let the monitor use other queries | measured: Ready rule: manual 50069763 p. 23-24 (older machine). Reproduced with a mock that follows this rule. Not confirmed for the LiN |
| 19 | **Machine reports a process timeout** (`process_timeout`) | Handler motor blocked or lost steps, bad sensor | `be 05` | `CytomatProcessTimeoutError`, cytomat.py L585 | Handler stops after about one minute of retries | loud | The machine gives up by itself. A driver timeout has no `be` code | Reset, `initialize()`. If it repeats, call service | published: manual 50069763 sections 3.6 and 5; constants.py L80 |
| 20 | **Command sent while busy** (`busy`) | Two programs, or a program that does not wait | `er 01` | `CytomatBusyError` at once, cytomat.py L277 (the older models retry 10 times) | First move goes on normally | loud | Bit 0x01 is set | Wait for the first move. Do not reset anything | published: manual 50069763 section 3.4; errors.py L185 |
| 21 | **Slot distance set wrong in the machine** (`wrong_pitch`) | Stackers were changed, but the machine's own setting (`se:cs`) was not | Normal at first. Later 02, 03, 04 or 08 | None at first. PyLabRobot only gives a warning text | Handler goes between two slots, hits a plate or a shelf | silent | Slot 0001 works, higher slots fail. The error grows with the slot number | Stop. Set the pitch with the service software. Test with empty plates | published: manual 50069763 CAUTION at `se:cs`; warning at cytomat.py L213 |
| 22 | **Machine had trouble, then solved it** (`warning_ignored`) | First attempt failed, the repeat worked | Warning bit 0x04, `bw 07` for example, while busy | None. `wait_for_task_completion` never looks at the warning bit | Move is OK but slow (up to 10 s or 1 min longer) | silent | Call `get_warning_register()` after every move | Write it in the log. Often it is the first sign of a real failure | published: manual 50069763 section 5; cytomat.py L565-594 |

**Faults the driver cannot detect at all:** wrong plate, shaker stopped, shaker at 1 rpm, temperature or CO2 drift, water tank empty, wrong pitch (before the crash),
machine warnings, front door opened between two moves, plate badly seated on the shelf. Our own program must ask for these.

**Three rules for recovery on the C450-LiN:**

1. The driver does **not** clear the error. Call `reset_error_register()`.
2. **Look at the shovel bit before you call `initialize()`.** Is a plate on the shovel? What `ll:in` does with a loaded shovel: `not found`.
3. Compare the machine with PyLabRobot's plate list. PyLabRobot changes the list only after success.

## 9. Simulating it

### What exists

| Tool | What it does | What it does not do |
|---|---|---|
| `CytomatChatterbox` | Prints the commands | No state, no time, no faults. Crashes for climate and shaking on the LiN |
| `cytomat_tests.py` on main | Fixed list of messages. We ran it: 40 passed, 1 failed on Windows | Not a machine. The failed test uses `timeout=0`; most likely the coarse Windows clock, not the driver |
| Thermo simulator | not found | |

### What we ran

A small throwaway mock (separate process, about 100 lines, not in the project) and the real driver from main. Times are 20 times faster than real.

Linux, pty, **driver unmodified, no seam**:

```
port /dev/pts/1 <class 'serial.serialposix.Serial'>
OverviewRegisterState(transfer_station_occupied=False, ..., ready_bit_set=True, busy_bit_set=False)
temperature 37.0
```

Windows, TCP, with the seam from section 6. Messages on the line:

```
'll:in' -> 'ok 01'        'ch:bs' -> 'bs 81'       'ch:bs' -> 'bs 82'
'ch:pb 01' -> 'pb 0002'   'll:vi' -> 'ok 01'       'mv:ts 0001' -> 'ok 01'
'mv:st 0003' -> 'ok 01'   'se:pb 20 0300' -> 'ok 80'   'll:va' -> 'ok 01'   'ch:as' -> 'as 3'
```

Faults, as the driver reports them:

```
[shovel_stuck] CytomatShovelNotRetractedError: Shovel not retracted
[gate]         CytomatAutomaticLiftDoorNotClosedError: Automatic lift door not closed
[empty_slot]   Exception: Cytomat error register 0x13: STORAGE_POSITION_EMPTY     (model still says: tower1-3)
[door_open]    Exception: Cytomat info register 0x40: DOOR_OPEN
[vi_noop]      Exception: Cytomat info register 0x64: TOWER_SHAKER_NOT_INITIALIZED
[lost]         TimeoutError: Incomplete Cytomat response: b''
  next command RuntimeError: Cytomat exchange incomplete; reconnect before sending another command
[wrong plate]  fetch PY: OK Plate(name='PY', ...)        <- the machine held P3
[2nd reader]   TimeoutError: Cytomat did not complete task in time     <- the move had worked
```

Not run: a real machine, a virtual COM pair on Windows, the Heraeus backend.

### Design of the stand-in

**One program, `cytomat_mock`, in its own process.** It opens a TCP port (Windows) or a pty (Linux) and speaks section 6. A second, private control port is for the teacher:
choose a fault, read the true state, change the speed. The driver never sees this port.

**State it must hold:**

| Part | State |
|---|---|
| Slots 1-14 | plate or empty. Each plate has a **true identity** and height |
| Transfer station, shovel | plate or empty |
| Handler | position (stacker, transfer, wait), height, shovel in or out |
| Gate, front door | open, closed, stuck |
| Registers | busy, ready, warning code, error code |
| Shaker 1 and 2 | initialised, active, speed, shaking, clamp |
| Climate | wanted and real value of temperature, CO2, humidity |
| Settings | pitch, number of shelves, slot sensor yes/no |
| Line | connected yes/no |

**How commands change it:**

| Command | Checks, in this order | Change | Time |
|---|---|---|---|
| `ll:in` | busy, door | handler to wait position, gate closed, shakers **not** initialised, shaking off (estimate) | 30 s |
| `ll:vi` | busy | both shakers initialised | 10 s |
| `se:pb 20 rrrr` | number | speed of tower 1 (21 = tower 2) | at once |
| `ll:va` / `ll:vd` | busy, initialised | shaking on / off | 5 s |
| `mv:ts n` | busy, door, slot number, station has a plate, shovel empty | station -> shovel -> slot n | 12 s |
| `mv:st n` | busy, door, slot number, station empty, shovel empty | slot n -> shovel -> station. The tower of slot n stops while it is opened; the other one goes on [S2] | 12 s |
| `ll:it`, `ll:ic`, `ll:ih` | number | wanted value | at once. The real value follows slowly |
| `rs:be` | none | error = 0 | at once |

**Rules that make it honest:**

- Run every move as **small steps** (gate, turn, shovel, plate sensor). A fault stops the sequence at one step, so shovel, gate and station bits are automatically right.
- Clear the ready bit after the first `ch:bs` that follows a move. Make this a switch, because it is not confirmed for the LiN.
- **Only the C450-LiN language, only the codes listed here.** Unknown commands get `er 02`.
- Climate: let the real value move toward the wanted value step by step. The time constant is `not found`; choose one and mark it as an estimate. An open gate or door makes the values fall.
- One setting `speed` divides all times. The driver's timeouts do **not** get shorter, so test driver timeouts at speed 1 or with a very slow move.
- Moving plates between the arm and the station is not on this line. Machines do not talk to each other. **The main program must tell the mock through the control port** that the arm put a plate down or took one away. This is the least natural point of the whole design.

**Three modes:**

1. **Healthy.** No faults.
2. **Known fault.** For example `fault=gate_not_closed, when=3rd mv:st, step=gate_close`. Triggers: the n-th command, a slot number, or a time.
3. **Hidden faults.** A seed chooses fault, moment and slot. The user sees only driver messages, plus what a person would see (gate open? plate outside? temperature on the display). The answer goes to a file that is opened at the end. Print a hash of it at the start, to prove that it did not change.

**Build first:** `station_empty`, `station_occupied`, `slot_empty`, `gate_not_closed`, `shovel_stuck`, `wrong_plate`, `shaker_stopped`, `co2_drift`, `comms_lost`.
These nine need all three kinds of thinking: loud, silent, no answer.

## 10. 3D model

Two files are in PR [#1484](https://github.com/PyLabRobot/pylabrobot/pull/1484), folder `pylabrobot/legacy/storage/cytomat/resource_model/`. The repository licence is MIT. We did not copy them.

| | `thermo_cytomat.glb` | `heraeus_cytomat.glb` |
|---|---|---|
| Model, from its README | Cytomat 2 C450-LiN | Heraeus Cytomat 2 C (old) |
| Size, W x D x H mm | 572 x 687 x 905 | 491 x 710 x 1101 |
| Size of the file | 98 KB | 76 KB |
| Units and origin (`measured`) | metres. Origin at the front left bottom corner, x right, y to the back, z up | same |
| Nodes that can move | `JOINT_Handler_rotation`, `JOINT_Handler_height`, `JOINT_Radial_shovel`, `JOINT_Rear_automatic_gate`, `JOINT_Right_manual_door` | same names |
| Missing | plates, separate stackers, Tower Shakers, animations | same |

- The README there says: for viewing only, not for collision checks. The files use Draco compression, so the viewer must support it.
- **Catch:** in `thermo_cytomat.glb` the gate is 659 mm high and 347.5 mm from the left. That is the *under-bench* layout (654 mm, 224.5 mm from the right). It does not fit the bench drawing (214 mm, 252.5 mm).
- So choose one: bench version with a moved gate, or under-bench version with this file as it is. **The under-bench height (about 664 mm above the floor) may even suit an arm better. This is a layout decision for the user.**

**Box model for the bench version** (mm, origin front left bottom, x right, y back, z up):

| Box | Size x, y, z | Position (low corner) | Label |
|---|---|---|---|
| Body | 572, 511, 895 | 0, 0, 10 | published [S5] |
| Transfer station plate | 99, 142, 10 | 203, 545, 204 | size and centre published [S5], 10 mm thickness estimate |
| Gate opening | 188 wide, lower edge at z 192 | 158.5, 511, 192 | measured (±4), corrected 2026-12-27, [model notes](../../../src/plr_models/cytomat/NOTES.md). The gate goes up by 133 mm behind its cover; the lower edge of the cover is at z 297.5 |
| Front door (hinge at the right) | 572, 40, 895 | 0, -40, 10 | estimate |
| Tower Shaker, two times | 109, 142, 541 | inside, position not found | size from PyLabRobot, "roughly measured" (racks.py L20-22) |
| Chiller (optional) | 200, 430, 581 | beside, 2 m hoses | published [S5] |

Movable: gate (up and down), shovel (out along y), handler (z and rotation), front door.

## 11. Open questions and what was not found

1. **Which machine does the user have?** Read the type plate: model, article number, and the firmware number on the display. "C450-LiN" or "5 C" settles section 2.
2. **Does 3 mm orbit keep CHO cells in 24 deep-well plates in suspension?** Thermo shows it for *96* deep-well plates at 900 rpm; 600 rpm was poor above 0.3 mL [S11]. For 24-well: not found. This is a question about biology, not software.
3. Software manual **50132654 rev. E**, the base of the new driver tables: not public. We looked on knowledge1.thermofisher.com, thermofisher.com and by web search. So the bits of `?:2000` stay unknown.
4. Operating manual of the Cytomat 2 LiN: not found. Missing for that reason: CO2 pressure, noise, heat, side clearances, ContraCon temperature and time.
5. What the machine does when the door opens *during* a move, after a power cut, or at `ll:in` with a loaded shovel: not found.
6. Which code a C450-LiN sends for an empty slot (`er 29`, `be 13` or `be 02`): not found. It depends on the sensor option.
7. Does the LiN clear the ready bit after one read, like the 2007 machine? Not confirmed.
8. Weight of a filled 24 deep-well plate with lid. Must stay under 121 g each at 1200 rpm with 7 plates per tower; the limit at lower speed is not found.
9. Thermo application note AN10221 (Selector, 24 deep-well plates): title and URL known, access refused (403), not read. https://assets.thermofisher.com/TFS-Assets/CMD/Application-Notes/an-10221-la-cytomat-2-selector-an10221-en.pdf

**Points in our project documents to correct:** `docs/equipment/README.md` ("Still missing"): 654 mm / 224.5 mm is the under-bench version, and the Cytomat 5 and 10 also have a published hand-over point.
Same statement in `docs/plans/13-cell-workcell-brief.md`, where decision 7 should also name the C450-LiN. `equipment.json`: the 511 mm depth is without the 176 mm transfer station.

## 12. Sources

| No. | Document |
|---|---|
| S1 | Brochure BR81011 (May 2026), Cytomat series. https://documents.thermofisher.com/TFS-Assets/CMD/brochures/br-905099-cytomat-incubators-br905099-en.pdf |
| S2 | Brochure FL81014 (Aug 2025), Cytomat 2 C-LiN. https://assets.thermofisher.com/TFS-Assets/CMD/brochures/br-90468-cytomat-2-c-lin-br90468-en.pdf |
| S3 | Flyer FL90601 (2018), Cytomat 2 shaking. https://assets.thermofisher.com/TFS-Assets/CMD/Flyers/fl-90601-cytomat-2-shaking-fl90601-en.pdf |
| S4 | Flyer FL90654 (2021), Tower Shaker. https://qa1-assets.thermofisher.cn/TFS-Assets/CMD/Flyers/FL-LA-ToS-Cytomat-FLLAToS-EN.pdf |
| S5 | Drawing 50160113-A (2019), Cytomat 2 LiN, gate B1. https://qa1-assets.thermofisher.cn/TFS-Assets/CMD/Specification-Sheets/ps-90629-cytomat-2-underbench-ps90629-en.pdf (the file name says "underbench", the drawing shows gate B1) |
| S6 | Catalogue page C450-LiN. https://www.thermofisher.com/order/catalog/product/51033035 . C-LiN: /51032950. Cytomat 5: /51031526, /51031529, /51031534. Cytomat 10: /51031166 |
| S7 | Drawing 50118298 (2010), Cytomat 2 under-bench LiN. https://assets.thermofisher.com/TFS-Assets/CMD/Specification-Sheets/PS-50118298-Cytomat-2-C4xx-LIN-UB-Dimensions-PS50118298-EN.pdf |
| S8 | Drawing 50151939 (2018), Cytomat 5. https://assets.thermofisher.com/TFS-Assets/CMD/Specification-Sheets/ps-90619-cytomat-5-benchtop-option1-ps90619-en.pdf . An older 5 C (2010-13) is 709 x 716 mm with other hand-over figures: https://assets.thermofisher.com/TFS-Assets/CMD/Specification-Sheets/PS-50127037-Cytomat-5-C-Dimensions-PS50127037-EN.pdf |
| S9 | Specification sheet (2007). https://web.archive.org/web/2015/http://htbc.stanford.edu/equipment/Cytomat.pdf |
| S10 | Catalogue pages Cytomat 2 Selector: https://www.thermofisher.com/order/catalog/product/51035241 , /51035242, /51035243. Flyer: https://qa1-assets.thermofisher.cn/TFS-Assets/CMD/Flyers/fl-10211-cytomat-2-selector-fl10211-na-en.pdf |
| S11 | Application note 81004, ExpiCHO in 96 deep-well plates. https://documents.thermofisher.com/TFS-Assets/DSD/Application-Notes/Cytomat-Automated-Small-Scale-Suspension-Cell-Culture-App-Note-EN.pdf |
| S12 | Manual Cytomat MPH hotel (German), related machine. https://knowledge1.thermofisher.com/@api/deki/files/2574/50074174-DE_-_Rev_C_-_Heraeus_Cytomat_MPH_-_Betriebsanleitung.pdf?revision=1 |
| S13 | Manual Cytomat Heracell 240i, related machine. https://knowledge1.thermofisher.com/@api/deki/files/5079/50156913_-_Cytomat_Heracell_240i_Operating_Instructions.pdf?revision=1 |
| S14 | Drawing 50138797, Cytomat 10. https://assets.thermofisher.com/TFS-Assets/CMD/Specification-Sheets/PS-50138797-Cytomat-10-C-Dimensions-PS50138797-EN.pdf |
| S15 | Software manual 50069763 (02.2007), Cytomat 2. **The main source for the protocol.** https://knowledge1.thermofisher.com/@api/deki/files/5074/50069763_-_Cytomat_2_Software_Documentation.pdf?revision=1 |
| S16 | open-cytomat 0.1.3, independent driver, MIT licence. https://pypi.org/project/open-cytomat/ |
| S17 | PyLabRobot main, commit d17623222. https://github.com/PyLabRobot/pylabrobot/tree/main/pylabrobot/legacy/storage/cytomat |
