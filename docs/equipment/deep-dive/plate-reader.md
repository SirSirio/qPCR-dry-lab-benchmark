# Plate reader and imager: Agilent BioTek Cytation 5

Research report, 2026-12-26. Numbers for code are in [plate-reader.json](plate-reader.json).

Labels: `published` = read in a maker's document; `reseller` = read on a third-party page; `code` = read in PyLabRobot;
`measured` = found by running code or measuring a 3D file; `estimate` = our reasoning; `not found`.
"Installed" = PyLabRobot 1.0.0b1 in `.venv`. "Main" = commit d176232. Line numbers are for main.

## 1. In short

- **Biggest catch: the 24 deep-well plate does not fit.** It is 44.24 mm high. The reader takes at most 25.4 mm.
  So the culture plate can never be imaged or read here. The workflow needs one more step: the STAR takes a small sample,
  dilutes it, and puts it in a flat, clear-bottom 96-well plate. That plate goes to the reader.
- The machine has **two separate links**: a slow serial link for motors and measurements, and a fast USB3 link for the camera.
  The mock needs both, but one mock program should serve both.
- **Serial link:** simple text messages. We wrote a small throwaway mock and the real main driver ran against it.
- **Camera link:** replace the camera library (Aravis) with a fake one that returns our images. Also tried, and it works.
- **Let the mock report firmware 2.x.** With the really recorded version 1.12, main sees only 2 of 6 objectives.
- **Most dangerous faults are silent.** An error code at the end of a result is ignored; the program gets a table with holes and no error.
- After any reader error, main closes the link. You must call `setup()` again. This is the first recovery lesson.
- Use main, not the installed version: installed cannot use a COM port and does not check error codes.

## 2. Which model exactly

A **plate reader** measures light through or from each well. The Cytation 5 also has a microscope under the plate.

| Version | What it adds |
|---|---|
| Base reader | Absorbance, fluorescence, luminescence, heating to 65 °C, shaking |
| Imaging module | Camera, turret (a turning wheel) for 6 objectives, 4 colour cubes plus brightfield |
| Wide-field camera | Bigger sensor, bigger picture |
| Options | Laser autofocus, injectors (small pumps), CO2/O2 controller, BioStack plate stacker |

All `published`, [data sheet 5994-3580EN](https://pbcf.chem.columbia.edu/sites/default/files/content/Instruments/Instrument_Documents/Agilent_BioTek_Cytation_5_Specifications.pdf). The Cytation 1 has the same housing in the 3D files but no monochromator reader.

**Model this one:** imaging module, standard 1384 x 1036 camera, 4x, 10x and 20x phase objectives, heating, no injectors, no gas.
A real one, recorded in PR 1752 (firmware 1.12), had: slot 1 Olympus UPLFLN 4XPH, slot 2 UPLFLN 10XPH, slot 3 LUCPLFLN 20XPH, slot 4 empty,
slot 5 PLN 4X, slot 6 empty; cubes: laser autofocus, DAPI, RFP, Texas Red.

## 3. How it works, step by step

1. Power on. The reader tests itself and pushes the tray out. If the test fails it beeps again and again and shows a red light (`published`, IFU).
2. An arm or a person puts the plate on the **carrier** (the moving tray).
3. The program sends the plate size (command `y`). The reader needs it to know where the wells are and how high the plate is.
4. The carrier goes in (`A`). Inside, the same carrier moves the plate in x and y over the optics.
5. **Reading.** Lamp light passes a monochromator (it picks one colour) and goes through the well. A detector gives one number per well.
6. **Imaging.** The turret turns to an objective (`Y P0e..`). A cube and an LED are chosen. The carrier brings a well over the lens.
   The focus motor sets the height. The program triggers the camera; the picture comes over the USB3 link.
7. The carrier goes out (`J`).

**Sensors the program can ask:** temperature only. We found no command that tells tray position, plate present, or lamp state.

### Can suspension CHO cells be imaged in the 24 deep-well plate?

**No, for three reasons.**
1. Height: 44.24 mm (`code`, `cor_axy_24_wellplate_10mL_Vb`) against 25.4 mm (`published`, IFU PDF p.114). A brochure line "up to 1.5 inch" is about the Lionheart, another machine.
2. The bottom is polypropylene and V-shaped, so not a flat clear window. Cells slide to one point (`estimate`).
3. At 3-5 mL per well the cells lie in a thick pile, much more than one layer (`estimate`).

**What labs do instead** (all pages read):

| Example | Method |
|---|---|
| [Thermo Cytomat note](https://documents.thermofisher.com/TFS-Assets/DSD/Application-Notes/Cytomat-Automated-Small-Scale-Suspension-Cell-Culture-App-Note-EN.pdf) | ExpiCHO-S in 96 deep-well plates; sample diluted 1:4, counted on a Vi-CELL XR |
| [Beckman note](https://www.beckman.com/resources/reading-material/application-notes/a-fully-automated-plate-based-optimization-of-fed-batch-culture-conditions-for-monoclonal-antibody) | Robot moves a sample to a counter plate, then Vi-CELL BLU |
| [Molecular Devices note](https://www.moleculardevices.com/en/assets/app-note/dd/3d-biology/automated-2d-adherent-suspension-culture-on-cellxpress-ai) | Suspension CHO in flat 6-well plates, 4x transmitted light, covered area starts the passage |
| [Open-source splitter](https://www.ebi.ac.uk/europepmc/webservices/rest/PMC12750449/fullTextXML) | About 1 µL imaged at 4x in a flow cell |

**Proposed step for our model** (`estimate`): mix the deep well, take 20 µL, dilute 1:10 to 1:100 so that about 1e5 cells/mL go into the sample plate,
100 µL per well, wait or spin until the cells lie on the bottom, image at 4x brightfield or phase.
100 µL at 1e5/mL is 10,000 cells on about 37 mm² = 270 cells/mm², about 1000 cells in one 4x picture, about 4 % of the area. Undiluted 1e6/mL would cover about 42 %:
cells touch and the count is too low. Brightfield alone gives total cells. For living cells only, add a stain (then DAPI and a red cube are needed).

### Absorbance at 600 nm as a fallback

It works in principle: cells scatter light, so OD600 (light lost at 600 nm) rises with density. Limits:
- It also needs the flat 96-well plate. The deep-well plate does not fit.
- It counts living cells, dead cells and debris together. Bubbles and unsettled cells change the value.
- It is linear only at low density. The reader itself is linear to 3 OD (`published`, better than 1 %), but the cells are not. A published CHO curve for this reader: `not found`.
  Make your own curve against a counter.
- A plate reader has a shorter light path than a cuvette and it changes with volume. Use one fixed volume.
- It misses size changes: bigger cells give more OD at the same count.

## 4. Physical facts

Width = left to right seen from the front, depth = front to back. Tray inside, cables not included.

| Fact | Value | Label | Source |
|---|---|---|---|
| Width x depth x height | 416 x 514 x 445 mm | `published` | Data sheet 2024 |
| Older value | 394 x 514 x 445 mm | `published` | [IFU 2015](https://biomedcorefacilities.brown.edu/sites/g/files/dprerj1291/files/biotekcytation5usermanual.pdf) |
| Weight | 36.3 kg | `published` | Data sheet |
| Space behind | at least 152 mm (6 inches) | `published` | IFU PDF p.16 |
| Space in front for the tray | about 150 mm | `estimate` | The tray reaches 127.5 mm out (`measured`, corrected 2026-12-27), plus margin |
| Side space, noise | - | `not found` | IFU, data sheet |
| Power | max 250 W (2024), 130 W (2015); external 24 V supply, 100-240 V, 50-60 Hz | `published` | Data sheet, IFU |
| Heat into the room | up to 250 W | `estimate` | All power becomes heat |
| Gas | only with the optional CO2/O2 controller | `published` | Data sheet |
| Room | 18-30 °C, 10-85 % humidity, no vibration; isolation table for imaging | `published` | IFU |
| Heating | up to 65 °C, from 4 °C above room | `published` / `code` | Data sheet / cytation5.py |
| Absorbance | 230-999 nm, 0-4 OD, 96 wells in 11 s | `published` | Data sheet |
| Shaking | 360 to 1096 cycles per minute, settings 6 to 1 mm | `published` | IFU |
| Connections | USB (reader), USB3 (camera), power | `published` / `code` | IFU (camera was FireWire in 2015), PyLabRobot |

### Imaging facts for synthetic pictures

| Objective | µm per pixel | Picture (1384 x 1036) | PyLabRobot tile size | Depth of field | 14 µm cell |
|---|---|---|---|---|---|
| 4x | 1.61 | 2.23 x 1.67 mm | 3.474 mm square | 34.7 µm | 9 px |
| 10x | 0.645 | 0.89 x 0.67 mm | 1.388 mm | 6.3 µm | 22 px |
| 20x | 0.32 | 0.45 x 0.33 mm | 0.694 mm | `not found` | 43 px |
| 40x | 0.16 | 0.22 x 0.17 mm | 0.347 mm | `not found` | 87 px |

- µm per pixel is `estimate`: sensor pixel 6.45 µm (`published`, IFU p.72) divided by the zoom. A [core facility](https://koki.hun-ren.hu/central-units/cell-biology-unit/article/cytation_5) states 0.3 µm per pixel at 20x (`reseller`), which agrees.
- Depth of field is `published` (IFU p.72). It says how far the focus can be wrong before the picture is soft.
- The tile sizes are `code` (microscope.py:583-594). They are bigger than the standard camera picture. The likely reason: PyLabRobot was developed with a
  larger camera, [BFLY-U3-23S6M](https://www.teledynevisionsolutions.com/products/blackfly-usb3/?model=BFLY-U3-23S6M-C), 1920 x 1200 pixels of 5.86 µm. With the standard camera, tiled pictures therefore **leave gaps**. PR 1753 computes the size from the camera instead.
- Bit depth: files are 16 bit (`published`); the camera measures 14 bit (`published`, [camera manual](https://www.physics.utoronto.ca/~phy326/gran/GS3-U3-Technical-Reference.pdf)). The maker's software saves 1280 x 960 ([imaging primer](https://www.fishersci.co.uk/webfiles/uk/web-docs/11445_Cytation%20Imaging%20Primer_FS.pdf)).
- Exposure: camera 0.03 ms to 4 s; the maker's software allows up to 1 s. Gain -3.66 to 24 dB (`published`, same two documents).
- Speed: 96 wells, one colour, 4x: 6 min with image autofocus, under 3 min with laser autofocus (`published`, data sheet).

## 5. Where a robot hands over a plate

| Item | Value | Label |
|---|---|---|
| Orientation | **Portrait**: long side front to back. A1 at the **right rear** corner | `published`, IFU PDF p.71 |
| Max height, with lid | 25.4 mm | `published`, IFU PDF p.114. For this limit the sister machine Synergy H1 gives 20.3 mm for absorbance and 22.6 mm for fluorescence |
| Plate seat above the bench | **189 mm**. No maker's value exists: teach it. The 3D file of PR 1484 has 116 mm, which is wrong; Synergy H1: 89.7 mm | `measured` (±6), corrected 2026-12-27, [model notes](../../../src/plr_models/cytation5/NOTES.md) |
| Middle of the plate, tray out | **236 mm from the left, 59 mm in front of the housing**. It is 28 mm right of the middle of the machine | `measured` (±2 and ±5), corrected 2026-12-27, same |
| Grip | long sides only, about 20 mm in front of the middle of the plate, underside of the fingers at 194 mm or higher: raised rails (up to 202.8 mm) stand beside the rear half | `measured` and calculated with boxes, 2026-12-27, same |
| Pocket on the H1 | 86.2 x 128.5 mm; front edge 131.2 mm in front of the housing | `published`, [H1 manual](https://cqls.oregonstate.edu/sites/cqls.oregonstate.edu/files/synergy_h1_user_manual_sd-xb000426.pdf) Appendix C |
| Tray travel | 172 mm; the inner end is a guess | `measured`, corrected 2026-12-27, same |
| Lid | Allowed if plate + lid stay under the limit, but take it off for imaging and absorbance | `estimate` |

- PyLabRobot's plate holder for this reader is 127.76 x 85.48 mm, so **landscape** (`code`, cytation/base.py). The real tray is portrait. The model must turn it by 90°.
- An arm must turn the plate between a landscape deck and this tray. The STAR's own gripper can only reach it if the tray stands at the deck edge; a separate arm is the normal case (`estimate`).
- The machine is made for robots: BioStack, BioSpa 8 and BenchCel are listed as compatible (`published`, data sheet).
- There is no "tray is out" signal. The arm must wait for the answer to `J`.

## 6. How it communicates

### Transport

| Link | Where the driver opens it | Can another process stand there unmodified? |
|---|---|---|
| Serial, main, `port="COM5"` | `_reader.py:50`; the port really opens in `io/serial.py:259` | **Yes, with a virtual COM pair** (two linked fake ports). On Linux or macOS a pseudo-terminal. Not tested here: no such driver on this PC |
| Serial, main, `port="socket://127.0.0.1:5001"` | same | **No.** We tried: `SerialException: could not open port`. The code calls `serial.Serial`, which does not know `socket://` |
| Direct USB (FTDI chip), main without `port`, and always in installed | `_reader.py:48`, `io/ftdi.py:359` | No. It searches real USB devices |
| Camera | `microscope.py:75` makes `AravisCamera()`; library calls in `aravis_camera.py:171-235` | Not with one simple step, see section 9 |

**Smallest honest seam for the serial link** (tested): one line outside the driver replaces the port constructor. Every driver line stays real.

```python
import serial, pylabrobot.io.serial as pio
class Shim:
    def __getattr__(self, n): return getattr(serial, n)
    Serial = staticmethod(lambda port, **kw: serial.serial_for_url(port, **kw))
pio.serial = Shim()     # now port="socket://127.0.0.1:5001" works
```

Settings: 9600 baud, 8 data bits, no parity, 2 stop bits, RTS/CTS (`code`). If the first question fails, the driver tries 38461 baud once.
A TCP link has no baud rate, so the mock must **act** a wrong baud rate by answering `F8`.

### How one message works

1. PC sends **one letter**.
2. Reader answers `06` (ACK, "understood").
3. If the command has parameters, the PC sends them now.
4. Reader answers: data, then 4 hex digits of **status**, then `03` (ETX, "end"). `0000` = OK, other = error code.

Example: `J` → `06 30 30 30 30 03`, that is ACK, "0000", ETX.

**Warning for the mock:** only `z`, `y`, `t` and the shaking form of `D` end with ETX. `g`, `&`, `i`, `Y` and the measuring form of `D` have **no end mark**.
The mock must know the length of each one (table below). `D` starts with 4 digits that give the number of characters that follow.

### Message catalogue

R = reply recorded from a real reader (test data in main or in the named PR). C = inferred from the driver's parser.
Text is ASCII; `<A>` = 06, `<E>` = 03.

| Command | Meaning | PC sends after ACK | Reader answers | |
|---|---|---|---|---|
| `e` | Firmware | - | `<A>1320200  Version 1.12   0000<E>` | R (main tests) |
| `C` | Serial number | - | `<A>98765432        0000<E>` | C (number is made up in the tests) |
| `h` | Temperature, tenths | - | `<A>2360000<E>` = 23.6 °C; `111` or `999` = not available | C |
| `z` | Ask one ability | `2000<E>` | `1` + 16 characters + `0000<E>`; `0...` = not present | C |
| `&` | Tray speed | `S0` or `S1` (2) | `000000<E>` | C |
| `J` | Tray out | - | `<A>0000<E>` | R/C |
| `A` | Tray in | - | `<A>0000<E>` | R/C |
| `y` | Plate size | 38 digits + `<E>`, see below | `0000<E>` or `5B00<E>` | C; code from PR 1751 |
| `t` | Detector height | `621720<E>`: 6 = fluorescence (3 = luminescence), then 14220 + 1000 x mm | `0000<E>` | C |
| `D` | Load a measurement | 4-digit length + body + 3-digit checksum | `0350000000000000010000000000490300000<E>` | R (same form in PR 1750) |
| `D` | Load shaking | `0033010101010100002000000013960` + type + speed + `01` + 2-digit checksum + `<E>` | `0000<E>` | C |
| `O` | Start | - | `<A>0000<E>`, then the result block | R |
| `x` | Stop shaking | - (no ACK) | `<10>0000<E>` | C |
| `g` | Set temperature | `370` (tenths), or `37000` when the reader has a gradient. 2-5 digits, depends on abilities 2126 and 2088 | `0000<E>` | C |
| `i` `q1`-`q4` | Which cube | 2 | `   1225100   12250070000<E>` = DAPI | R (PR 1752) |
| `i` `o1`-`o6` | Which objective | 2 | 75 characters + status, see below | R (PR 1752) |
| `i` `h2`-`h7` | Which phase ring (firmware 2.x) | 2 | number + spaces + `0000<E>`: 1320520 (4x), 1320521 (20x), 1322026 (40x); `****` = empty | C |
| `i` `L0510` | LED on: cube 5, strength 10 | 5 | `0000<E>` | C |
| `i` `L0001` | LED off | 5 | `0000<E>` | C |
| `i` `l6` `l7` `l8` | Flash for colour brightfield | 2 | `0000<E>` | C |
| `i` `F5031917` | Focus: cube 5, 0, position 31917 = 3.0 mm | 8 | `0000<E>` | C; `570F` in a PR 1754 test |
| `i` `x` | Home all | 1 | `0000<E>` | C |
| `Y` `P0e01` | Turn to objective 1 (firmware 2.x); firmware 1.x: `P0d01` | 5 | `0000<E>` | C |
| `Y` `P1101` `P0d05` `P1002` | Brightfield path. Phase: `P1120` first. Colour cube n: `P1101` `P0d0n` `P1001` | 5 each | `0000<E>` | C |
| `Y` `W60101` | Go to well: 6, row, column | 6 | `0000<E>` | C |
| `Y` `Z1560101000000000000` | Position in the well: objective, cube, 6, row, column, y, x | 20 | `0000<E>` | C |
| `Y` `O00000098` / `O01...` | Small move in x / y, about 10.16 µm per step | 9 | `0000<E>` | C |

**Abilities to answer with `1`** for our model: 2000 (modern protocol, needed for every read), 2056, 2064, 2108, 2126, 2138, and 2088 as `1402` + zeros. Fill up to 17 characters.

**`y` in detail**, all lengths in 1/100 mm, for a Corning 96-well plate (sent by the real driver to our mock):

`08 12 01128 07428 01430 11330 08548 12776 1420 <E>` = rows, columns, first row y, last row y, first column x, last column x, plate short side, plate long side, height.
The 24 deep-well plate gives `04060157806978018301083008548127764424`: the driver sends 44.24 mm **without any warning**.

**`D` for absorbance at 600 nm, 96 wells:** `005001010108120001200100001100100000106000080000600250`. After the length and `01` come: first row, first column, last row, last column. The checksum is the sum of the body bytes modulo 256.
**The `D` answer:** length `035`, 27 characters, checksum (sum of the 27 characters modulo 256), status, ETX.

**Result block** (recorded from a Cytation 5, PR 1750, one well): `01,1,<CR>000:00:00.0,142,01,03,0000000<CR><LF>142<1A>069<1A>0000<E>`

| Part | Meaning |
|---|---|
| first 22 characters | Header. The driver skips them. `142` is unknown, perhaps temperature (`estimate`) |
| `,01,03,value` | Row, column, value. Absorbance looks like `+0.1917`. `*******` = no valid value |
| `<CR><LF>` | End of a row. The next row starts with `,`. Every second row runs backwards (snake path) |
| number `<1A>` checksum `<1A>` | Checksum = sum of bytes 6 up to the first `1A`, modulo 256. **The driver does not check it** |
| status `<E>` | **The driver does not check it** |

**An objective record:** `040000013047445745485351` + spaces + `5348443844460020564840` + spaces + `20000<E>`. `0400` = 4.00x.
The hex pairs are a private alphabet: 33-39 = A-G, 40-49 = H-Q, 50-58 = R-Z, 16-19 = 0-3, 20-25 = 4-9, 00 = space. So this is OLYMPUS, UPLFLN 4XPH.

### One brightfield picture, in order

`y` → `Y P0e01` → `i L0001` → `Y P1101` → `Y P0d05` → `Y P1002` → `i L0510` → `Y W60101` → `Y Z1560101000000000000` → camera: set exposure, gain → `i F5031917` → **camera trigger, frame** → `i L0001`.

### Error codes we may use

From the [Synergy H1 manual](https://cqls.oregonstate.edu/sites/cqls.oregonstate.edu/files/synergy_h1_user_manual_sd-xb000426.pdf) (`published`, but a sister machine). An official list for the Cytation 5: `not found`.

| Code | Meaning |
|---|---|
| `5B00` | Tray must be out, for example for a new plate height. Also used in PR 1751 for the Cytation 5 |
| `5A00`, `5A01` | Tray hit something in x or y |
| `55xy` | Motor xy did not find home |
| `570x` | Motor x blocked |
| `5003`, `5103`, `5403` | Filter cube problem |
| `4xxx` | Too much light at well xxx |
| `4Exy`, `4Fxy` | Detector saturated / fluorescence out of range |
| `2B0A` | Injector priming plate missing |
| `Axxx` | Serious: switch off and on, then service |

## 7. PyLabRobot

Class: `pylabrobot.agilent.biotek.cytation.Cytation5`. The reader methods are on the object, the camera is under `.microscope`.

```python
# main
Cytation5(name, camera_serial=None, device_id=None, imaging_config=None, use_cam=True, port=None)
# installed: the same without port
```

| Method (main) | Notes |
|---|---|
| `await setup()` / `stop()` | Connect / disconnect |
| `await open(slow=False)` | Tray out |
| `await close(plate=None, slow=False)` | Tray in. **Always give the plate**, so the reader knows the height |
| `await home()` | Move all motors to their start |
| `await set_plate(plate)` / `clear_plate()` | Send / forget the plate size |
| `await set_slow_mode(slow)` | |
| `await set_temperature(temperature, gradient=0)` | Does not wait until warm |
| `await stop_heating_or_cooling()` / `deactivate()` | |
| `await get_temperature()` / `request_current_temperature()` | |
| `await read_absorbance(plate, wells, wavelength)` | 230-999 nm |
| `await read_fluorescence(plate, wells, excitation_wavelength, emission_wavelength, focal_height, *, gain=100, dynamic_range="extended", read_from="top", excitation_bandwidth=20, emission_bandwidth=20, flashes=10, lamp_energy="high")` | Focal height 4.5-13.88 mm |
| `await read_luminescence(plate, wells, focal_height, integration_time=1, *, gain=135, dynamic_range="extended", emission_wavelength=None, emission_bandwidth=20)` | |
| `await shake(shake_type, frequency)` / `stop_shaking()` | `ShakeType.LINEAR` or `ORBITAL`, 1-6 |
| `await request_serial_number()` / `request_firmware_version()` / `query_capability(n)` | |
| `await send_command(command, parameter=None, wait_for_response=True, timeout=None)` | Raw message |
| `await microscope.capture(row, column, mode, objective, exposure_time, focal_height, gain, plate, led_intensity=10, coverage=(1, 1), center_position=None, overlap=None, auto_stop_acquisition=True)` | Exposure in ms, focus in mm. Row and column start at 1 in the message. Returns `.images` |
| `await microscope.set_objective(o)`, `set_imaging_mode(m, led_intensity)`, `select(row, column)`, `set_position(x, y)`, `set_focus(mm)`, `led_on(n)`, `led_off()`, `set_exposure(ms)`, `set_gain(g)`, `set_auto_exposure(mode)`, `get_exposure()`, `acquire_image()` | Single steps. `start_acquisition()` and `stop_acquisition()` are not async |

**Row and column:** `capture` passes them straight to the reader, and well A1 is `W60101`. So use `row=1, column=1` for A1. Zero would give `W60000`.

**Verified example** (main, against our mock, with the seam of section 6 and a fake Aravis):

```python
reader = Cytation5("reader", port="socket://127.0.0.1:5001",
                   imaging_config=CytationImagingConfig(max_image_read_attempts=3))
await reader.setup()
await reader.open()
await reader.close(plate=plate)
r = await reader.read_absorbance(plate, plate.get_all_items(), wavelength=600)
im = await reader.microscope.capture(row=1, column=1, mode=ImagingMode.BRIGHTFIELD,
       objective=Objective.O_4X_PL_FL_Phase, exposure_time=8, focal_height=3.0, gain=0, plate=plate)
```

Real output (shortened):

```
UNMODIFIED setup socket://: SerialException: could not open port ... [io/serial.py:259]
setup with seam: ok   objectives [4X_Phase, 20X_Phase, 40X_Phase, None, None, None]
absorbance: ok   row A [0.111, 0.112, 0.113, 0.114]  temp 23.6
image (1036, 1384) uint16   exp 8.0  focus 3.0
[obstructed] close: BioTekError: BioTek A: BioTek reported error 0x5A00
             next command: RuntimeError: Call setup() first for device ...
[error in result] read returned; None wells: 60      <- no exception
```

PyLabRobot's own Cytation and BioTek tests on main: 93 passed, 22 skipped (run here, no hardware).

### Installed against main

| | Installed 1.0.0b1 | Main d176232 |
|---|---|---|
| Link | Direct USB only | USB or `port="COM5"` |
| Error codes | **Not checked.** `5B00` or `5A00` passes silently. Only `O` is checked | Checked: `BioTekError` |
| After an error | Link stays open | Link closes, `setup()` needed |
| Heating | `supports_heating` is False, so `set_temperature` raises NotImplementedError | Up to 65 °C |
| Message for `D` | Other checksum, ends with ETX | As in section 6 |
| Abilities (`z`) | Never asked | Asked |
| Gain, bandwidth, flashes | Fixed | Can be set |
| Microscope code | Same file | Same file |

On this PC the installed class cannot even be created: `RuntimeError: pylibftdi is not installed`.

### Things to know in main

- **Every** exception inside a reader call closes the link, even a wrong number such as 37.05 °C.
- After a failed `setup()` the object keeps 38461 baud. Make a new object when the reader is at 9600.
- If the camera fails in `setup()`, the serial port stays open. Call `stop()`, or the next object cannot open the port.
- Firmware 1.x is treated as a Cytation 1: only objective slots 1 and 2, no phase contrast, no colour brightfield. A given `imaging_config` does not solve the phase problem.
- No autofocus and no automatic exposure in main. You give the focal height.

### Open pull requests

| PR | What it adds | Matters for us |
|---|---|---|
| 1750 draft | Time-resolved fluorescence | Its test data are real recorded replies, firmware 1.12 |
| 1751 open | Remembers the tray, repairs `5B00` by itself, frees the port after a camera error | Yes, much safer |
| 1752 draft | Uses the model name, reads slots 1-6 | Yes: firmware 1.12 then works |
| 1753 draft | Image autofocus, auto-exposure, overlapping tiles | Yes, for cell counting |
| 1754 draft | Laser autofocus | Optional |

## 8. States, timing and failures

```
OFF -> SELF_TEST -> TRAY_OUT <-> TRAY_IN(plate size known) -> READING -> TRAY_IN
                                        |-> IMAGING (LED on/off, objective, focus, well) -> TRAY_IN
                                        |-> SHAKING (16 min cycles) -> x -> TRAY_IN
any state -> ERROR (obstruction, motor) -> power cycle or home -> TRAY_IN
```

| Asked | In state | The mock should |
|---|---|---|
| `J` | tray out already | Answer 0000, no motion (`estimate`; the real answer is `not found`) |
| `y`, new height | tray in | `5B00` |
| `y`, same height | tray in | 0000 |
| `D`/`O` | tray out | Pull the tray in, then read (`estimate`; `not found`) |
| any letter | reading | No answer until ready (`estimate`) |
| `x` | shaking | Stop, `<10>0000<E>` |

The heater is independent of all this. It moves slowly to the target.

| Action | Time | Label |
|---|---|---|
| Tray out / in | 2.5 s / 1.3 s | `measured` in a video, corrected 2026-12-27, [model notes](../../../src/plr_models/cytation5/NOTES.md) |
| Absorbance, 96 wells | 11 s | `published` |
| Picture per well, 1 colour | 3.75 s with focus search, under 1.9 s with laser | `estimate` from the published 6 min and 3 min per 96 wells |
| Camera setup | 1 s | `code` |
| Change of objective | driver waits up to 60 s; real time `not found` | `code` |
| Self-test, warm-up to 37 °C | `not found` | |
| Automatic calibration | up to 15 min | `published`, IFU |

### Fault catalogue

32 faults: 12 loud (an error), 16 silent (reports OK, result wrong), 4 with no answer. Sources are in the JSON file.

| # | Fault | Cause | What the machine sends | What PyLabRobot does | What you see | Kind | How to tell it apart | Recovery | Label |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `wrong-baud` Wrong baud rate | Reader is set to a speed that is neither 9600 nor 38400, or the link is noisy | A wrong byte in place of ACK. Example F8 (reader at 38400, host at 9600) | BioTekHandshakeError, _reader.py:200, after both speeds failed | setup() fails within a second; the machine looks fine | loud | Garbage bytes come back. With no power, nothing comes back | Set the reader to 9600 or 38400. Make a new Cytation5 object, then setup() | code |
| 2 | `no-answer` Machine silent | Power off, still doing its self-test, or cable loose at the reader | nothing | TimeoutError, _reader.py:230 | setup() fails after about 2-3 s; no lamp or motor noise | no answer | The port opens (so the adapter is there) but no byte arrives | Power on, wait for the tray to come out, make a NEW object (the old one stays at 38461 baud), setup() | code |
| 3 | `port-missing` Port missing or held | USB unplugged at the PC, wrong COM number, or another program (Gen5, or an old Python object) holds it | nothing is sent | serial.SerialException, io/serial.py:259 (COM port); RuntimeError from io/ftdi.py (direct USB) | setup() fails at once | loud | Fails before any byte is written | Close the other program or old object, check the cable and port name, setup() | code |
| 4 | `tray-must-be-out` Plate geometry refused, 5B00 | A new plate height is sent while the tray is inside | 5B00 ETX as the answer to y | BioTekError code 0x5B00 command y, _reader.py:212 | No motion. close(plate) or a read fails, then every later call fails too | loud | Letter is y, code 5B00. An obstruction is 5A0x and comes from a motion | setup(), open(), close(plate=...). PR 1751 does this by itself | published |
| 5 | `tray-obstructed` Tray hits something | Lid left on, plate not seated, gripper still in the way, wrong plate height | 5A00 (x axis) or 5A01 (y axis) ETX as the answer to A or J | BioTekError code 0x5A00 or 0x5A01 command A or J, _reader.py:212 | Grinding noise, tray stops part way | loud | Comes after motion started. 5B00 comes with no motion | Do not repeat. Look, free the plate, setup(), home(), open() | published |
| 6 | `motor-not-homed` Motor did not find home | Worn or blocked axis, broken home sensor | 55xy ETX, xy = axis; which axis number is which: not found for Cytation 5 | BioTekError code 0x55xy, _reader.py:212 | Repeats after every restart | loud | Same code even with an empty tray | Power cycle once. If it returns: service | published |
| 7 | `focus-move-failed` Focus motor fails | Focus axis blocked or out of range | 570F ETX as the answer to iF... | BioTekError code 0x570F command i, _reader.py:212 | capture() fails, no image, reader link closed | loud | Letter is i. A blurred image gives no error at all | setup(), home(), retry at a safe height, then service | code |
| 8 | `self-test-failed` Self-test fails at power-on | Lamp, motor, detector or heater out of limits | not found | Probably TimeoutError at setup() if the reader does not answer: estimate | Repeated beeps, red light, tray may not come out | no answer | You hear and see it at the machine; the program only sees silence | Read the code in the maker's software, power cycle, service | published |
| 9 | `cable-drop-mid-read` Link lost during a read | USB pulled, PC sleeps, adapter resets | Rows stop in the middle, then the port disappears | serial.SerialException, io/serial.py:330 | read_...() fails. No partial data is returned | loud | The port itself fails | Reconnect, wait until the reader is idle, setup(), read the whole plate again | measured |
| 10 | `stall-mid-read` Reader stops in the middle of a read | Carrier or firmware hangs; cable fails without the port vanishing | Rows stop, no ETX | TimeoutError, _reader.py:174, after 180 s (absorbance) | Nothing for 3 minutes, then an error | no answer | Port is still there. A slow read ends before the limit | Wait for idle or power cycle, setup(), read again | code |
| 11 | `error-in-result` Error code inside the result block | Reader fails during the scan and reports it at the end | Rows, 1A, checksum, 1A, then a non-zero code (for example 4E01), ETX | none. The driver does not look at the last four digits | Result returns; missing wells are None, or nothing looks wrong | silent | Only visible in the raw bytes in the log | Log the raw body and check status and checksum yourself; read again | measured |
| 12 | `half-result` Half a plate comes back | Rows lost on the line, or the reader stopped early | Correct frame with fewer rows, status 0000 | none. Missing wells are None | A table with holes | silent | Count None among the wells you asked for | Check that no requested well is None; read again | measured |
| 13 | `saturation` Detector saturated | Too much light: gain too high, sample too bright or too dense | ******* in place of the value; the maker's software shows 99999 (4Exy) | none. The value becomes NaN | NaN in the brightest wells | silent | Follows the bright samples, not a fixed well | Lower the gain or dilute, read again | code |
| 14 | `temperature-unavailable` Temperature sensor not ready | Sensor fault, or reading not ready | 111 or 999 as the answer to h, status 0000 | RuntimeError, _reader.py:357. Also after a good read: the good data is LOST | read_absorbance() fails although the plate was read | loud | The plate moved and was read, the failure comes at the very end | setup(), ask the temperature alone, read again | measured |
| 15 | `heater-not-warming` Plate not at 37 °C | Heater fault, or the read started too early | g answered 0000; h stays low | none | Everything OK, cells or enzyme too cold | silent | get_temperature() over time does not rise | Wait and poll get_temperature() before the read | code |
| 16 | `shaking-stopped` Shaking stops after 16 minutes | The renewal every 16 min fails | any error after the first cycle | none to the caller, one line in the log (plate_reader_base.py:654) | Cells settle although the program thinks it shakes | silent | Look at the log or at the plate | Listen to the log; stop_shaking(), setup(), shake() | code |
| 17 | `plate-missing` No plate on the tray | Arm dropped or never delivered it | All answers normal | none | All wells read alike and near empty; images show no well edge | silent | Every well is affected. A rotated plate keeps its pattern | Check with a known pattern, or an arm or camera check before the read | estimate |
| 18 | `plate-rotated` Plate turned by 180° | Arm put it down the wrong way round | All answers normal | none | Values look good but A1 holds the value of H12 | silent | Put one odd well (blank in A1 only) on every plate | Check the marker well, read again after turning, or remap the data | estimate |
| 19 | `lid-left-on` Lid still on, or wrong plate type in the program | No de-lid step, or wrong Plate object | y carries a wrong height; then 0000 or 5A0x | none, or BioTekError 0x5A0x | Too high OD, foggy image, or the tray jams | silent | Offset on all wells, stronger where there is condensation | Open, remove the lid, close(plate) with the right Plate object | estimate |
| 20 | `plate-too-tall` 24 deep-well plate sent in | 44.24 mm plate, limit is 25.4 mm | The driver sends height 4424 with no complaint. Real answer: not found | none from the driver. BioTekError if the machine refuses | Plate hits the housing | silent | Only the height in the y message shows it | Check plate height + lid <= 25.4 mm before close(). Never send this plate | measured |
| 21 | `tray-state-wrong` Program and tray disagree | Somebody pressed the eject button, or a call failed half way | All answers normal | none. Main and installed versions do not track the tray | Arm puts a plate on a closed door | silent | The program has no way to ask the reader where the tray is | Always call open() again just before the arm moves | code |
| 22 | `camera-not-found` Camera not found | Camera USB cable out, wrong driver, camera held by other software | Reader link is healthy. The camera link has no device | RuntimeError 'No cameras found.', aravis_camera.py:175; wrong serial number :190; busy :198 | setup() fails although the reader answers | loud | Reads work with use_cam=False | Fix the cable or driver, call stop() on the old object first (the port stays open), then setup() | measured |
| 23 | `aravis-missing` Camera library not installed | Aravis is not on this computer | nothing is sent to the camera | ImportError, aravis_camera.py:161 | setup() fails with an install hint | loud | Text of the message | Install Aravis, or use_cam=False | measured |
| 24 | `camera-no-frame` Camera stops sending images | Camera cable out during a run, or trigger lost | Reader answers 0000. No frame | TimeoutError, aravis_camera.py:316, after 50 tries (up to about 265 s) | Program hangs for minutes, then fails | no answer | Reader commands still work | Set max_image_read_attempts=3; stop(), setup(), capture again | measured |
| 25 | `camera-bad-frame` Incomplete image | USB overload or a poor cable | Frame with a status that is not SUCCESS | RuntimeError, aravis_camera.py:319, after 50 tries | Slow captures, then an error | loud | 'incomplete frame' in the log | Other USB port or cable, fewer devices on the hub | measured |
| 26 | `blurred` Image out of focus | Wrong focal height, plate not flat, other plate type, cells not settled | iF... answered 0000 | none | Soft image; the count is too low or zero | silent | Sharpness changes when you step the focus. Dirt does not get sharp in the same place | Focus scan of 5-10 images, keep the sharpest. Reject images below a sharpness limit | code |
| 27 | `led-dead` LED or lamp failed | LED cube dead, cube loose, LED cable | iL0510 answered 0000 | none | Black or very dark image; count 0 | silent | Mean grey value near the dark level in all wells and one colour only | Reject images with a too low mean; test another cube | measured |
| 28 | `over-exposed` White image | Exposure or LED too high | normal | none | Pixels at the maximum, cells vanish | silent | Histogram is stuck at the top | Check the share of maximum pixels; lower the exposure | code |
| 29 | `dirty-bottom` Dirt, scratch, bubble or water on the well bottom | Fingerprints, drops, condensation | normal | none | Dark spots counted as cells, or a grey veil | silent | Dirt stays at the same place on the plate after shaking; cells move | Take the picture again after shaking; clean the bottom; filter by size and roundness | estimate |
| 30 | `cells-moving` Cells not settled | Image taken directly after pipetting | normal | none | Cells at different depths, blurred, count changes between images | silent | A second image 5 min later gives another count | Wait or spin the plate before imaging | estimate |
| 31 | `objective-mismatch` Objective list does not match the turret | An objective was changed but the settings in the reader were not | Reader reports the old list (o1-o6), all status 0000 | none | Wrong scale: the count per mL is wrong by the square of the zoom error (10x in place of 4x: 6.25 times) | silent | Measure the well edge or a ruler slide; compare µm per pixel | Correct the list in the maker's software, or give CytationImagingConfig; verify with a scale | code |
| 32 | `objective-not-listed` Requested objective or cube not in the list | Wrong name in the program, or firmware 1.x read with the old code | nothing is sent for it | ValueError, microscope.py:399 (objective) or :392 (cube) | capture() fails before moving the turret | loud | The message prints the list | Use one from the list, or set CytationImagingConfig | measured |

**Faults the driver cannot see at all:** all the silent ones. For a teaching tool they are the best ones. The program needs its own checks: a marker well, count of `None`, grey-value limits, sharpness, a control well with known density.

**First thing to do after any reader error:** look at the machine, then `setup()`, then `open()`. If the tray does not come out, do not send the arm.

## 9. Simulating it

### What exists

`PlateReaderChatterboxBackend` (installed, legacy). We ran it: it prints "Reading absorbance at wavelength 600." and returns 0.0 for every well.
No protocol, no imaging, no state, no faults. **It is not enough.** There is no Cytation simulator in main or in the pull requests.

### What to build: one program, two doors

```
PyLabRobot (real driver) --serial or socket--> [ mock Cytation 5 ] <--shared state: plate, cells, LED, focus, objective
fake Aravis in the control program --TCP-----> [ frame door      ]
```

**Door 1, serial.** Parse with the lengths of section 6. Keep the state below. Our 100-line throwaway version answered setup, tray, three read types, shaking, heating and imaging.

**Door 2, camera.** The picture must depend on the serial state (LED, objective, focus), so the same program must make it.

| Camera seam | Keeps real | Verdict |
|---|---|---|
| A. Set `Aravis` and `HAS_ARAVIS` in `aravis_camera.py` to a small fake module that asks door 2 for a frame | All of `AravisCamera` and `CytationMicroscope`: setup, trigger, timeouts, pixel decoding | **Use this.** Tested, about 60 lines. PyLabRobot's own tests replace the same name |
| B. Give `reader.microscope.camera` another object | Only `CytationMicroscope` | Simpler, but camera errors must be invented |
| C. Aravis's own fake network camera ([source](https://github.com/AravisProject/aravis)) | Everything, a truly separate process | Needs Aravis installed (MSYS2 on Windows) and changes in its C code to show our cells. Not tested |

The fake Aravis must give: device list, `Camera.new`, region 0,0,1384,1036, payload, exposure and gain limits, `software_trigger`, a stream whose `timeout_pop_buffer` returns a buffer or None, and buffers with status, pixel format `0x01100007` (Mono16), width, height, padding, data.
Watch the byte order: the driver treats the model name `GS3-U3-14S5M` as big-endian.

### State the mock must hold

| State | Changed by | Effect |
|---|---|---|
| tray in/out | `J`, `A`, front button | Arm may only place when out |
| plate object, turned or not, lid | arm, person | What is really there. **The reader must not tell the program** |
| plate size | `y` | Refuse with `5B00` |
| temperature now, target | `g`, time | `h` |
| loaded measurement | `D` | Used by `O` |
| objective, cube, LED, focus counts, well, offset | `Y`, `i` | The picture |
| firmware, abilities, slot list | start settings | `e`, `z`, `i o/h/q` |
| exposure, gain | camera door | Brightness |
| dirt, dead LED, blocked axis | fault injector | Silent or loud faults |

### Making the picture

1. Cells per picture = cells in the well x picture area / well area. Random places, but none twice in the same spot.
2. Each cell: 14 µm wide with some spread (`estimate`), darker rim, brighter middle. Dead cells: smaller, darker, grainy.
3. Blur by the distance between focus and the bottom, compared with the depth of field (4x: 34.7 µm).
4. Brightness = LED x exposure x 10^(gain/20). Add noise and a dark level. Cut at 65535.
5. LED off or dead: only dark level. Wrong objective: other scale.
6. The focus height that is sharp depends on the plate bottom. Give each plate a small random shift, so a fixed height sometimes fails.

### Faults and sealed answers

Give a fault as: id, when (which command, which count), and size. Seed the random generator and write the chosen fault to a sealed file with its hash.
Loud faults change the status digits; no-answer faults drop bytes; silent faults change only the physical state. Never print the fault name on the operator's screen.

Report firmware `2.07`? **We do not know a real 2.x number for this model**; the 2.x is only there to open six slots in main. Mark it as a workaround, and report `1.12` as soon as PR 1752 is merged.

### Compared with the BMG CLARIOstar Plus

| | Cytation 5 | CLARIOstar Plus |
|---|---|---|
| Pictures of cells | **Yes** | **No.** It measures only light per well |
| OD600 | Yes | Yes |
| Simulator | None | In main: `CLARIOstarPlus(simulation=True)`. We ran it: drawer, state, random but valid values |
| Max plate height | 25.4 mm, driver does **not** check | 20 mm, driver refuses: "dw is 44.24 mm high; the drawer takes at most 20 mm" |
| Size, weight | 416 x 514 x 445 mm, 36.3 kg | 450 x 510 x 400 mm, 32 kg (`published`, [maker](https://www.bmglabtech.com/en/clariostar-plus/)) |
| 3D | Open PR 1484, drawer not separate | In main, plate holder is a separate file and moves |

**What it could do sooner:** tray, robot hand-over and an OD600 workflow, today, without writing a mock. Its simulator works above the message layer, so it does not train message faults. It has no camera, so it cannot replace the Cytation 5 for the chosen method. It is also not in the installed version in this form (only the old driver).

## 10. 3D model

File: `pylabrobot/agilent/biotek/cytation/resource_model/biotek_cytation_5.glb` in open [PR 1484](https://github.com/PyLabRobot/pylabrobot/pull/1484). Licence: MIT (repository). 35,820 bytes.

- Measured: 416 x 514.5 x 445 mm, matches the data sheet. In metres, Z up, origin at the front left bottom corner, front at y = 0.
- Compressed with Draco: the web viewer needs a Draco loader.
- Two moving points exist by name, `JOINT_Plate drawer` (along y, 0 to -155 mm) and `JOINT_Upper front service hatch`, but **both are empty**. The drawer metal is a separate loose mesh, not below the joint.
- The author says it is a drawing for the eye, not a construction file.
- The CLARIOstar and a "microscope module" (180 x 160 x 160 mm, estimated inside) are also there.

**Do this** (since 2026-12-27 we use our own model, `src/plr_models/cytation5`): use the file as the housing. Draw the tray as an own box, 100 wide x 140 deep x 8 mm, with a pocket of 86.2 x 128.5 mm (H1 size). Put its middle at x = 236 mm.
Pocket middle: 59 mm in front of the housing when out, seat at z = 189 mm (`measured`, corrected 2026-12-27; the first version had 208, 67 and 116). Tray outer size is an `estimate`.
If the file cannot be used: box 416 x 514 x 445 mm, white; dark slot 110 x 35 mm in the front at the tray height; power switch at the lower right, eject button above it (`published`, IFU).

## 11. Open questions and what was not found

1. **Tray height and travel** of a real Cytation 5. Since 2026-12-27 measured in pictures (section 5), height ±6 mm. Ask the maker for the robot drawing, or measure. The arm needs this.
2. What the reader answers to a plate height above 25.4 mm. We send it only to a mock.
3. What it answers to `J` when the tray is out, and to a read with the tray out.
4. An official error list for the Cytation 5. We use the Synergy H1 list.
5. Tray, objective and self-test times.
6. Which camera and which firmware a given unit has. It changes the picture size.
7. Whether a plate sensor exists. We found none in the code or in the pages we read.
8. Settling time and best focus height for CHO cells in the chosen sample plate; a CHO curve for OD600.
9. A virtual COM pair was not tested. The TCP way was.

**What this changes in the project documents:**
- `docs/plans/13-cell-workcell-brief.md`, decisions 2 and 3 together (24 deep-well plate, measured by imaging on the Cytation 5) cannot work without a sample plate.
- `docs/equipment/README.md` and `equipment.json` say there is no 3D model. One waits in PR 1484.
- `equipment.json` marks the size as "from a search extract only". We have now read it in the data sheet; it is right.
- "No hardware run reported": PRs 1750 and 1752 contain replies recorded from a real Cytation 5, firmware 1.12.

## 12. Sources

- [Cytation 5 Instructions for Use, PN 1321022 Rev A, 2015](https://biomedcorefacilities.brown.edu/sites/g/files/dprerj1291/files/biotekcytation5usermanual.pdf) (university copy)
- [Data sheet 5994-3580EN, 2024](https://pbcf.chem.columbia.edu/sites/default/files/content/Instruments/Instrument_Documents/Agilent_BioTek_Cytation_5_Specifications.pdf) (university copy; the maker's own page refused the download)
- [Synergy H1 User Manual 8041000N, 2021](https://cqls.oregonstate.edu/sites/cqls.oregonstate.edu/files/synergy_h1_user_manual_sd-xb000426.pdf): robot drawing and error codes of the sister machine
- [Cytation imaging primer](https://www.fishersci.co.uk/webfiles/uk/web-docs/11445_Cytation%20Imaging%20Primer_FS.pdf); [Grasshopper3 camera manual](https://www.physics.utoronto.ca/~phy326/gran/GS3-U3-Technical-Reference.pdf); [Blackfly camera page](https://www.teledynevisionsolutions.com/products/blackfly-usb3/?model=BFLY-U3-23S6M-C)
- [Core facility page, objectives and pixel size](https://koki.hun-ren.hu/central-units/cell-biology-unit/article/cytation_5); [CLARIOstar Plus page](https://www.bmglabtech.com/en/clariostar-plus/); [Aravis source](https://github.com/AravisProject/aravis)
- Application notes: linked in section 3
- PyLabRobot main d176232: `pylabrobot/agilent/biotek/` (`_reader.py`, `plate_reader_base.py`, `plate_reader_protocol.py`, `cytation/`), `pylabrobot/io/serial.py`, `pylabrobot/bmg_labtech/clariostar/`; branches `pr-1484`, `pr-1750` to `pr-1754`
- Not opened (refused): maker's PDF pages, the Revvity Celigo note, the press text on the wide-field camera
