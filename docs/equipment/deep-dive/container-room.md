# Container room

Research report, 2026-12-26. The shipping container that serves as the room for the simulated lab.
Numbers for code are in [container-room.json](container-room.json).

Labels: `published` = read in a manufacturer's, standard's or authority's document; `reseller` = read on a third-party page;
`code` = read in PyLabRobot; `measured` = result of the layout script; `estimate` = our reasoning; `not found`.

## 1. In short

- **Recommendation: a 20 ft high-cube container.** "High cube" means about 300 mm taller. The STARlet, Cytomat, Cytation 5,
  MicroSpin, a sink and a manual corner all fit, together with an arm on a 2.0 m rail (layout D, the main layout).
- **Layout D in one line:** racks on one wall, a PreciseFlex 400 on a rail in the middle, STARlet on the other wall, Cytomat at the end of the rail.
  The arm must reach from 630 to 1138 mm height, so take the column with 1160 mm of travel.
- **Nobody may be inside while the arm moves.** The rail fills the only walkway: 711 mm at the narrowest point. Use an interlocked door.
- **Use 5718 x 2192 x 2498 mm** (length, width, height) as the inside of the model room, after insulation. Keep the top 150 mm for ducts.
- **The brief mixes two kinds of figure.** 5.87 m and 2.33 m are ISO minimums; 2.35 m is what builders really deliver.
  All are bare steel sizes. Insulation takes another 160 mm of width.
- **A 20 ft standard-height container is not good enough.** Only about 2043 mm would remain under the ducts.
- **Biggest catch: CO2.** One 34 kg bottle emptying into this room gives roughly 44-59 % CO2. More than 10 % can kill in minutes.
  Put the bottle outside, pipe the gas in, and fit a CO2 alarm.
- **Width decides everything.** Either people get the aisle (layout A), or the arm gets it (layout D). Not both at the same time.
- Take a 40 ft high cube if you want the larger STAR, or a separate room for people during runs.

## 2. Containers

Sizes in mm. "Inside" is what the builder delivers. The ISO minimum is the smallest size a container may have.

| Type | Outside L x W x H | Inside L x W x H | ISO minimum inside | Door opening W x H | Empty weight |
|---|---|---|---|---|---|
| 20 ft standard | 6058 x 2438 x 2591 | 5898 x 2352 x 2393 | 5867 x 2330 x 2350 | 2340 x 2280 | 2100 kg |
| 20 ft high cube | 6058 x 2438 x 2896 | 5898 x 2350 x 2698 | 5867 x 2330 x 2655 | 2340 x 2585 | about 2300 kg |
| 40 ft standard | 12192 x 2438 x 2591 | 12032 x 2352 x 2393 | 11998 x 2330 x 2350 | 2340 x 2280 | 3540 kg |
| 40 ft high cube | 12192 x 2438 x 2896 | 12032 x 2352 x 2698 | 11998 x 2330 x 2655 | 2340 x 2585 | 3700 kg |

- Label `published`: 20 ft standard and both 40 ft types from [Triton](https://tools.tritoncontainer.com/tritoncontainer/unitSpecs/fleet); 20 ft high cube sizes from a
  [builder's specification](https://permitbulletin.mercerisland.gov/public/2307-086/SUB2/giants%20typical%20technical%20specifications%20for%20purpose-built%20containers.pdf). The layouts use Triton's inside width, 2352 mm; the builder's 2350 differs by 2 mm.
- Label `reseller`: the 20 ft high-cube door and weight. [One dealer](https://www.budgetshippingcontainers.co.uk/sales/20ft-high-cube-shipping-containers-new-one-trip/) gives 2335-2340 x 2580-2585 mm and 1800-2400 kg,
  [another](https://www.seacontainers.co.nz/shipping-container-dimensions/20ft-high-cube/) 2.34 x 2.59 m and 2300 kg. Triton's 40 ft high cube has the same door, 2340 x 2585 mm.
- Label `reseller`: ISO minimums from [Wikipedia's ISO 668 table](https://en.wikipedia.org/wiki/ISO_668). The [1990 text of ISO 1496-1](https://law.resource.org/pub/us/cfr/ibr/004/iso.1496-1.1990.pdf) confirms
  the lengths, the 2330 mm width, and height = outside height minus 241 mm (`published`). ISO 668:2020 itself is behind a paywall.
- Sources differ a little. [Textainer](https://textainer.com/download_file/view/95/229) gives 5900 / 12025 mm length, 2348 mm width, 2385 / 2690 mm height and
  2200 / 3700 / 3890 kg. [Algeco](https://www.algeco.co.uk/sites/default/files/2026-01/Algeco-20ft-High-Cube-Container-Specification-Sheet_V3.1.pdf)
  gives a 2347 x 2591 mm door and 2527 kg for a 20 ft high cube, but also 2198 mm inside width, far from all others; we did not use it.
- ISO minimum door for standard height: 2286 x 2261 mm (`published`, ISO 1496-1:1990). For high cubes: `not found` in the free text.

**Walls.** The steel is folded into waves (corrugation) for stiffness. Side walls: 36 mm deep, 1.6 mm steel (`reseller`, a dealer's
[typical specification](https://modpools.zendesk.com/hc/en-us/article_attachments/360018441293) for a 40 ft container, section 6.5.2). Depth at the closed end: `not found` in an open source.
Floor: 28 mm plywood (`published`, [builder's specification](https://permitbulletin.mercerisland.gov/public/2307-086/SUB2/giants%20typical%20technical%20specifications%20for%20purpose-built%20containers.pdf)). The inside width is measured between the inner faces of the waves
(outside minus inside is 86 mm, about 43 mm per side). So **do not subtract the 36 mm again**.

**Floor strength.** Payload is about 28 t, so total weight is no issue.

| Load | Value | Label |
|---|---|---|
| ISO test | an axle of 5460 kg on two wheels, each wheel on at most 142 cm² | `published`, ISO 1496-1:1990, 6.9 |
| Builder's test | an axle of 7260 kg | `published`, Triton, Textainer; for a 20 ft high cube `not found` |
| Pressure in the ISO test | about 1.9 MPa | `estimate`: 2730 kg on 142 cm² |
| STARlet and table, about 230 kg on four 25 cm² feet | about 0.23 MPa | `estimate` |

The bare floor is about eight times stronger than needed. Foam under a new floor is softer: put load-spreading plates under the table feet.

## 3. What is left after fitting out

Thicknesses from real lab containers:

| Builder | Build-up | Label |
|---|---|---|
| [Uniteam, 40 ft lab](https://uniteam.com/wp-content/uploads/2025/07/Lab-container-Uniteam-02.pdf) | 80 mm sandwich panels; 100 mm foam under the floor with a steel cover | `published` |
| [Uniteam, customised lab](https://uniteam.com/wp-content/uploads/2025/10/Customized-lab-Data-sheet-1.pdf) | 25 mm fire panel + 50 mm rockwool | `published` |
| [Germfree bioGO, 40 ft high cube](https://www.labrepco.com/wp-content/uploads/2020/03/bioGO-BSL-3-Laboratory-Buildings-Specifications-v1.0.pdf) | finished inside 2308 mm wide, 2435 mm high | `published` |
| [CONTAIN, 40 ft](https://www.biorxiv.org/content/10.1101/2020.05.20.106625v1.full) | closed PVC foam in the waves, then cladding; thickness `not found` | `published` |

Arithmetic (`estimate`, from the Uniteam panels):

| Step | 20 ft standard | 20 ft high cube | 40 ft standard | 40 ft high cube |
|---|---|---|---|---|
| Length: inside, minus 80 (closed end), minus 100 (new wall behind the cargo doors) | 5898 - 180 = **5718** | **5718** | 12032 - 180 = **11852** | **11852** |
| Width: 2352, minus 2 x 80 | **2192** | **2192** | **2192** | **2192** |
| Height: minus 100 (floor foam), 20 (cover, vinyl), 80 (ceiling) | 2393 - 200 = **2193** | 2698 - 200 = **2498** | **2193** | **2498** |
| Under a 150 mm duct and light zone | 2043 | 2348 | 2043 | 2348 |

The 20 mm cover, 100 mm door wall, ceiling panel and 150 mm duct zone are our estimates.
Check against reality: Germfree reaches 2308 mm width, 116 mm more than we do, so our width is on the safe side. Its 2435 mm height is close to ours.

## 4. Real examples

| Example | What it is | Layout and sizes |
|---|---|---|
| [CONTAIN](https://www.biorxiv.org/content/10.1101/2020.05.20.106625v1.full) (OpenCell, 2020) | 40 ft high cube, COVID testing, five Opentrons OT-2 robots, biosafety level 2+ | All benches on one long wall, aisle on the other side, a self-closing door at each short end behind the cargo doors. Three stations in a line. Two 12000 BTU/h air conditioners, 16 A supply. Drawing without dimensions |
| [Germfree bioGO 40 ft](https://www.labrepco.com/wp-content/uploads/2020/03/bioGO-BSL-3-Laboratory-Buildings-Specifications-v1.0.pdf) | High cube, biosafety level 3 | Entry 1.88 m, changing room 1.78 m, lab 8.01 m; all 2.31 m wide and 2.44 m high |
| [Germfree bioGO 24 ft](https://www.labrepco.com/wp-content/uploads/2020/03/bioGO-24%E2%80%99-BSL-2-Mobile-Biocontainment-Laboratory-Specifications-v1.0.pdf) | Trailer, not a container; level 2 | Changing room 1.53 m, lab 4.6 m; 2.36 m wide, 2.29 m high |
| [Uniteam](https://uniteam.com/wp-content/uploads/2025/07/Lab-container-Uniteam-02.pdf) | 40 ft high cube lab | Technical room, entry lock, work zone; oxygen alarm; door for people built into the end wall |
| [BioNTainer](https://www.biontech.com/content/dam/corporate/pdf/220214_Factsheet_BioNTainer.pdf) | mRNA production | Six containers per module, each 2.6 x 2.4 x 12 m |
| [Patent application US20160363605A1](https://patents.google.com/patent/US20160363605A1/en) | Self-operating lab in a container | An idea on paper, no dimensions |

We found no published container lab with a Hamilton STAR and a cell incubator. CONTAIN is the closest, and layouts A to C copy its one-wall plan.

## 5. Utilities

**Power**

| Machine | Value | Label |
|---|---|---|
| STARlet / STAR | 600 VA; 1000 VA in another configuration | `published`, [Hamilton](https://info.hamiltoncompany.com/view/449349329/36-37/) |
| Cytomat 2 C450 | 0.25 kW + 2.3 kW for its external thermostat | `published`, [Thermo](http://web.archive.org/web/2015if_/http://htbc.stanford.edu/equipment/Cytomat.pdf) |
| Cytation 5 | 250 W ([data sheet](https://pbcf.chem.columbia.edu/sites/default/files/content/Instruments/Instrument_Documents/Agilent_BioTek_Cytation_5_Specifications.pdf)) or 130 W ([2015 manual](https://biomedcorefacilities.brown.edu/sites/g/files/dprerj1291/files/biotekcytation5usermanual.pdf)) | `published`, they disagree |
| MicroSpin | `not found`; 120/240 VAC only | [HighRes](https://www.highres.com/lab-instruments/microspin-centrifuge) |
| PF400 arm; its rail | 100-250 W typical; 200 W typical, 400 W maximum | `published`, [arm](https://manuals.brooks.com/getmedia/968fcb26-d347-4404-b9ab-bbd910447975/PreciseFlex_400.pdf) p. 78, [rail](https://manuals.brooks.com/getmedia/6cb6ffa0-e5d5-47db-b603-c1c499015203/PreciseFlex_LinearRail.pdf) p. 63 |

Plan several circuits: incubator, robot, centrifuge, PC with network, air conditioning, lights. Hamilton highly recommends a UPS
(a battery that bridges power cuts) for the STAR ([service manual](https://ia601901.us.archive.org/22/items/manual_Hamilton_Microlab_STAR_Service_Manual/Hamilton_Microlab_STAR_Service_Manual.pdf), 4.2.3.2). Put the PC and network switch on it too (`estimate`).

**Heat and air conditioning** (all `estimate` except the Cytomat)

| Source | 20 ft | 40 ft |
|---|---|---|
| Machines, PC, lights, one person (Cytomat 400 W is `published`) | 2100 W | 2100 W |
| Through the walls at 40 °C outside, 22 °C inside, 0.5 W/m²K | 580 W | 1100 W |
| Fresh air, 4 changes per hour | 760 W | 1570 W |
| **Cooling needed** | **about 3.4 kW** | **about 4.8 kW** |

One 12000 BTU/h unit gives about 3.5 kW, just enough for the 20 ft room. Fit two, so one can fail. CONTAIN also has two.
The arm of layout D is not included; add about 0.2-0.4 kW. MicroSpin, PC, lights and person are guesses (300, 300, 150, 100 W). Sun on the roof is not included.

Room temperature limits: STARlet 15-35 °C, Cytation 5 18-30 °C (`published`). Cytomat: `not found`; a similar Thermo incubator
needs [18-34 °C](https://assets.thermofisher.com/TFS-Assets/LED/manuals/50163129_B_250621_en_Heracell%20Vios%20160i%20250i%20CR.pdf). **The Cytation is the first machine to leave its range.**

**CO2 safety.** CO2 is heavier than air, has no smell, and is itself poisonous.

| Fact | Value | Label |
|---|---|---|
| Limit for 8 hours / 15 minutes | 5000 / 15000 ppm | `published`, [HSE](https://www.hse.gov.uk/coshh/basics/carbondioxide.htm) |
| Danger of death in minutes | above 10 % | `published`, [Cambridge](https://www.safety.admin.cam.ac.uk/files/hsd053c.pdf) |
| 1 kg of CO2 gives | 540 litres of gas | `published`, Cambridge (written for dry ice) |
| Common large bottle | 34 kg, 230 x 1460 mm | `published`, [BOC](https://hertstools.co.uk/wp-content/uploads/2020/10/Carbon_Dioxide_factsheet_uk.pdf) |
| Fitted 20 ft high cube | 31.3 m³ | `estimate` |
| Leak that reaches 15000 ppm there | 0.87 kg | `estimate` |
| 34 kg bottle empties | 18.4 m³ of gas: 44 % CO2 if it mixes while air leaves, 59 % if it only pushes air out | `estimate` |
| Small 6.35 kg bottle empties | about 10-11 % CO2, still deadly | `estimate` |

- Keep the bottle **outside** in a ventilated cage, with a shut-off valve near the exit.
  [Edinburgh](https://www.docs.csg.ed.ac.uk/Safety/Policy/Chem/CSCoP005PressurisedGasCylindersV1.0Final.pdf) asks for this design and
  [UCL](https://www.ucl.ac.uk/safety-services/policies/2023/jul/gases-compressed) prefers outside storage.
- [EPFL](https://www.epfl.ch/campus/security-safety/wp-content/uploads/2026/08/LEX_1.5.1_DTC_Gaz_EN_11072024_2.2.pdf) does not apply its rules for bottles standing free in a lab to rooms under 50 m³. Our 20 ft room has 31 m³.
- Use a **CO2 monitor**, not only an oxygen monitor: CO2 is toxic before oxygen runs low. Mount it 30 cm above the floor, with an alarm
  inside and outside (`published`, Cambridge). Alarm steps at 5000 and 15000 ppm are our choice (`estimate`).
- The incubator needs a pressure regulator. A similar Thermo incubator wants [0.8-1.0 bar](https://assets.thermofisher.com/TFS-Assets/LED/manuals/50163129_B_250621_en_Heracell%20Vios%20160i%20250i%20CR.pdf); Cytomat value `not found`.

**Compressed air.** The MicroSpin needs it: 70-135 psi, about 4.8-9.3 bar (`code`, see [microspin.md](microspin.md)). We found no such need for the other machines. Put a small compressor outside the lab or in the technical room; it is noisy and it shakes.

**Water and waste.** A sink is needed. CONTAIN uses a washing-machine type water connection and a waste-water tank. Culture waste must be made harmless
before it leaves; no autoclave is placed in our layouts.

**Network.** By the drivers, only the MicroSpin uses the network. STARlet and Cytation use USB, the Cytomat a serial cable (`code`, section 9).
So the PC must stand near them. Common USB cable limits apply; the exact length per machine is `not found`.

**Biosafety level 1** ([CDC BMBL, 6th edition, page 36](https://www.cdc.gov/labs/pdf/SF__19_308133-A_BMBL6_00-BOOK-WEB-final-3.pdf), `published`):
doors, a sink for hand washing, an eyewash station, easy cleaning without carpets, space to clean between machines, benches that carry the load and
resist water and chemicals, wipeable chairs, good light. Whether level 1 is right for the chosen CHO line is the biosafety officer's decision.

**Vibration.** The Cytation manual asks for a vibration-free place, away from devices that shake during a read (`published`).
A common criterion for microscopes up to 400x is VC-A, [2000 µin/s](https://www.newport.com/t/environmental-vibration-criteria), about 50 µm/s (`published`). A container floor is a light plywood deck and can carry
vibration from end to end; we found no measurement (`not found`). Hence: separate stands, long distance, and the software rule **never image while the centrifuge spins**.
The STAR's moving arm shakes its table too; its manual asks for a table that absorbs this.

## 6. People

| Need | Value | Source (all `published`) |
|---|---|---|
| Escape route, up to 5 people | 900 mm wide | [ASR A2.3](https://vorschriften.bgn-branchenwissen.de/daten/tr/asr_a2_3/5.htm), Germany |
| Door on that route | 800 mm; 900 mm advised for new buildings | ASR A2.3 |
| Height of that route | 2100 mm, never below 2000 mm | ASR A2.3 |
| Gap for maintenance only | 600 mm | [ASR A1.8](https://vorschriften.bgn-branchenwissen.de/daten/tr/asr_a1_8/4.htm) |
| Space in front of a work place | 1000 mm deep | [ASR A1.2](https://vorschriften.bgn-branchenwissen.de/daten/tr/asr_a1_2/5.htm) |
| Bench to wall, nobody passes / one person passes | 1000 / 1200 mm | [HKUST](https://hseo.hkust.edu.hk/sm_23) |
| Two to four people working | 1450 mm | [BG RCI](https://www.bgrci.de/fachwissen-portal/topic-list/laboratories/guidelines-for-laboratories/changes-in-the-guidelines/aenderungen-fassung-maerz-2015/2015-kapitel-621) |
| Work room height, up to 50 m² | 2500 mm; building law may allow less for light work | [ASR A1.2](https://vorschriften.bgn-branchenwissen.de/daten/tr/asr_a1_2/6.htm) |
| Exit route, USA | 711 mm wide, 2300 mm high | [OSHA 1910.36](https://www.law.cornell.edu/cfr/text/29/1910.36) |

- Our 2498 mm misses the German 2500 mm by 2 mm. A slightly thinner floor solves it. The standard-height container fails clearly.
- **The cargo doors close from outside.** Lock them open whenever someone is inside, and keep the area in front free.
  The personnel door behind them opens outward without a key. Both points follow the idea of ASR A2.3; the detail is our `estimate`.
- CONTAIN has a door at each end. Our 20 ft layouts have one. Ask the local authority if a second exit is required.

Machine access: STAR 50 mm to the wall, mains switch on its left side reachable ([service manual](https://ia601901.us.archive.org/22/items/manual_Hamilton_Microlab_STAR_Service_Manual/Hamilton_Microlab_STAR_Service_Manual.pdf)); Cytation 152 mm behind it ([manual](https://biomedcorefacilities.brown.edu/sites/g/files/dprerj1291/files/biotekcytation5usermanual.pdf)).
Cytomat door: 550 mm in layouts A to C, 600 mm in layout D; both `estimate`. MicroSpin: `not found`.

**Moving in.** A STARlet is 781 mm deep, so it passes a 900 mm door without its crate and loading trays. The fit is tight. Better: bring machines in before the end wall is closed, or make that wall removable.

## 7. Layouts

**Frame.** Origin: inside front-left floor corner of the fitted room. x along the length, y from the front long wall to the back long wall, z up.
"Front" is the long wall at y = 0, on the aisle side. This matches PyLabRobot, where a deck also starts at its front-left corner. The door is in the right end wall.
Boxes are given by their low corner; w runs along x, d along y, h along z. A `solid` blocks space. A `zone` must stay free.

**Machine sizes used (provisional; the machine reports decide)**

| Machine | w x d x h (mm) | Label |
|---|---|---|
| STARlet | 1124 x 781 x 903; 1011 deep with autoload; **1387 wide with a multi-probe head**; 135 kg (150 with head) | `published`, [Hamilton](https://info.hamiltoncompany.com/view/449349329/36-37/) |
| STAR | 1664 x 781 x 903; 1011 deep with autoload; **1927 wide with a multi-probe head**; 145 kg (160 with head) | `published`, same |
| Cytomat | box 570 x 592 x 1101, plus 170 behind for the plate station | `estimate`: the larger of two Thermo figures. Used in A to C |
| Cytomat 2 C450-LiN | 572 x 511 x 905, plus 176 behind for the plate station; 90 kg | `published`, see [cytomat.md](cytomat.md). Used in D |
| Cytation 5 | 416 x 514 x 445 | `published`, [data sheet](https://pbcf.chem.columbia.edu/sites/default/files/content/Instruments/Instrument_Documents/Agilent_BioTek_Cytation_5_Specifications.pdf) |
| MicroSpin | 406 x 406 x 381, 43 kg | `published`, [HighRes](https://www.highres.com/lab-instruments/microspin-centrifuge) |

The brief's guess of about 1.1-1.2 m and 1.7 m holds **without** the multi-probe head (the 96-channel pipetting head). Hamilton's
[2023 flyer](https://www.trillium.de/fileadmin/user_upload/F-2306-02_Aliquot_STARlet_Flyer.pdf) gives heavier weights for another configuration: about 170 and 210 kg.

The Cytomat hands plates over at its **rear**. To face an arm it stands turned by 90°, rear to the left, door to the right. Its plate centre is 105 mm behind
the body ([Thermo drawing](https://assets.thermofisher.com/TFS-Assets/CMD/Specification-Sheets/PS-50118298-Cytomat-2-C4xx-LIN-UB-Dimensions-PS50118298-EN.pdf), `published`). The machine report came later and gives a smaller body, so layouts A to C are on the safe side.

The script checks overlaps in 3D, room limits, the duct zone, and the free aisle every 10 mm. The results are `measured`; the positions are our proposal (`estimate`).
Table and stand heights (750 and 600 mm) are estimates. Layout D uses 823 mm for the STARlet's table, the height of Hamilton's own bench (`published`, see [hamilton-star.md](hamilton-star.md)).

### Layout A: 20 ft high cube, one line (best when people carry the plates)

```text
#MMMMMM.sSSSSSSSSSSS.+++++++++ttCCCCCCddddddYYYYYYYY.WWWWW.#
#MMMMMM.sSSSSSSSSSSS.+++++++++ttCCCCCCddddddYYYYYYYY.WWWWW.#
#MMMMMM.sSSSSSSSSSSS.+++++++++ttCCCCCCddddddYYYYYYYY.WWWWW.#
#.......sSSSSSSSSSSS.+++++++++..............YYYYYYYY.......#
#.......saaaaaaaaaaa.+++++++++.............................#
#..........................................................#
#................................................xxxxxxxxx.#
#................................................xxxxxxxxx.#
#................................................xxxxxxxxx.#
#................................................xxxxxxxxx.#
#................................................xxxxxxxxx.#
```
Back wall at the top, door at the lower right. One character = 100 mm along x, 200 mm along y.
S STARlet, a autoload trays, s table, M MicroSpin, + free for an arm, t plate station, C Cytomat, d door space, Y Cytation and PC, W sink, P PC bench, x keep clear at the exit.

| Box | x | y | z | w | d | h | Kind | Note |
|---|---|---|---|---|---|---|---|---|
| microspin_stand | 50 | 1592 | 710 | 600 | 600 | 40 | solid | own floor stand |
| microspin | 147 | 1612 | 750 | 406 | 406 | 381 | solid |  |
| starlet_table | 700 | 1292 | 710 | 1250 | 900 | 40 | solid | height is an estimate |
| starlet | 763 | 1361 | 750 | 1124 | 781 | 903 | solid | 50 mm to the wall behind |
| starlet_autoload | 763 | 1131 | 750 | 1124 | 230 | 200 | solid | loading trays; box height is an estimate |
| arm_zone | 2000 | 1131 | 0 | 900 | 1061 | 2348 | zone | free floor for an arm |
| cytomat_stand | 3120 | 1572 | 560 | 592 | 570 | 40 | solid | stand height is an estimate |
| cytomat | 3120 | 1572 | 600 | 592 | 570 | 1101 | solid | rotated: its rear points to -x |
| cytomat_transfer | 2950 | 1572 | 0 | 170 | 570 | 2101 | zone | plate lift and hand-over |
| cytomat_door | 3712 | 1572 | 0 | 550 | 570 | 1701 | zone | front door swing and loading |
| cytation_bench | 4300 | 1492 | 710 | 800 | 700 | 40 | solid | own stiff bench |
| cytation5 | 4492 | 1526 | 750 | 416 | 514 | 445 | solid | 152 mm free behind |
| controller_pc | 4320 | 1700 | 0 | 200 | 400 | 450 | solid | under the bench |
| sink | 5168 | 1692 | 0 | 500 | 500 | 900 | solid | hand wash and eyewash (estimate) |
| door_zone | 4818 | 0 | 0 | 900 | 1000 | 2100 | zone | keep clear inside the exit |

| Check | Result |
|---|---|
| Overlaps, outside room, inside duct zone | none |
| Narrowest aisle | 1131 mm (at x = 770) |
| Tallest machine or cupboard | 1701 mm; limit 2348 mm |
| Floor / floor not under anything | 12.53 / 9.72 m² |
| Free floor for an arm | 900 x 1061 mm, centre x 2450, y 1662 |
| From that centre to the nearest edge | microspin 1897 mm, starlet 563 mm, cytomat_transfer 500 mm, cytation5 2042 mm |
| From that centre to the Cytomat plate centre | 619 mm |
| MicroSpin to Cytation, centre to centre | 4350 mm |

Good: widest aisle, and 4.35 m between centrifuge and microscope. Bad: a fixed arm in the free zone cannot reach the MicroSpin or the Cytation. It needs a rail or a second arm.

With a multi-probe head on the STARlet, about 790 mm stays for the arm, if all other gaps shrink to the minimum. A STAR instead leaves about 520 mm, and a STAR with that head about 250 mm. **So a STAR in 20 ft leaves no useful arm space.**

### Layout B: 20 ft high cube, machines around one arm position

```text
#.sSSSSSSSSSSSsYYYYYY.MMMMMMOOOOOOO....PPPPPPPPPPPP..WWWWW.#
#.sSSSSSSSSSSSsYYYYYY.MMMMMMOOOOOOO....PPPPPPPPPPPP..WWWWW.#
#.sSSSSSSSSSSSsYYYYYY.MMMMMMOOOOOOO....PPPPPPPPPPPP..WWWWW.#
#.sSSSSSSSSSSSsYYYYYY......................................#
#.saaaaaaaaaaas++++++++++ttCCCCCCdddddd....................#
#..............++++++++++ttCCCCCCdddddd....................#
#................................................xxxxxxxxx.#
#................................................xxxxxxxxx.#
#................................................xxxxxxxxx.#
#................................................xxxxxxxxx.#
#................................................xxxxxxxxx.#
```
O is a cupboard.

| Box | x | y | z | w | d | h | Kind | Note |
|---|---|---|---|---|---|---|---|---|
| starlet_table | 150 | 1292 | 710 | 1250 | 900 | 40 | solid | height is an estimate |
| starlet | 213 | 1361 | 750 | 1124 | 781 | 903 | solid | 50 mm to the wall behind |
| starlet_autoload | 213 | 1131 | 750 | 1124 | 230 | 200 | solid | loading trays; box height is an estimate |
| arm_zone | 1450 | 930 | 0 | 950 | 550 | 2348 | zone | free floor for an arm |
| cytation_bench | 1450 | 1492 | 710 | 560 | 700 | 40 | solid | own stiff bench |
| cytation5 | 1522 | 1526 | 750 | 416 | 514 | 445 | solid | 152 mm free behind |
| microspin_stand | 2080 | 1592 | 710 | 600 | 600 | 40 | solid | own floor stand |
| microspin | 2177 | 1612 | 750 | 406 | 406 | 381 | solid |  |
| cytomat_stand | 2620 | 930 | 560 | 592 | 570 | 40 | solid | stand height is an estimate |
| cytomat | 2620 | 930 | 600 | 592 | 570 | 1101 | solid | rotated: its rear points to -x |
| cytomat_transfer | 2450 | 930 | 0 | 170 | 570 | 2101 | zone | plate lift and hand-over |
| cytomat_door | 3212 | 930 | 0 | 550 | 570 | 1701 | zone | front door swing and loading |
| storage | 2700 | 1692 | 0 | 700 | 500 | 1800 | solid | consumables, UPS |
| pc_bench | 3850 | 1592 | 710 | 1200 | 600 | 40 | solid | controller PC and manual work |
| pc | 4350 | 1750 | 750 | 600 | 300 | 500 | solid | screen |
| sink | 5168 | 1692 | 0 | 500 | 500 | 900 | solid | hand wash and eyewash (estimate) |
| door_zone | 4818 | 0 | 0 | 900 | 1000 | 2100 | zone | keep clear inside the exit |

| Check | Result |
|---|---|
| Overlaps, outside room, inside duct zone | none |
| Narrowest aisle | 930 mm (at x = 2620) |
| Tallest machine or cupboard | 1800 mm; limit 2348 mm |
| Floor / floor not under anything | 12.53 / 8.82 m² |
| Free floor for an arm | 950 x 550 mm, centre x 1925, y 1205 |
| From that centre to the nearest edge | starlet 608 mm, cytation5 321 mm, microspin 479 mm, cytomat_transfer 525 mm |
| From that centre to the Cytomat plate centre | 594 mm |
| MicroSpin to Cytation, centre to centre | 651 mm |

Good: the near edge of every machine lies within 608 mm of one point, inside the 734 mm the project notes give for the longer PF400. The near edge is not the plate position:
STARlet deck positions lie further in. Bad: centrifuge and microscope are only 651 mm apart, so the "never image while spinning" rule is essential. The aisle falls to 930 mm beside
the Cytomat, and the MicroSpin is hard to service: the plate station stands only 92 mm in front of its table.

### Layout C: 40 ft high cube, larger STAR and separate rooms

```text
#UUUUUUUUUUU.|.MMMMMM....sSSSSSSSSSSSSSSSSs++++++++++.ttCCCCCCddddd...YYYYYYYY.PPPPPPPPPPPPPP.FFFFFF...|OOOOOOO...WWWWW.#
#UUUUUUUUUUU.|.MMMMMM....sSSSSSSSSSSSSSSSSs++++++++++.ttCCCCCCddddd...YYYYYYYY.PPPPPPPPPPPPPP.FFFFFF...|OOOOOOO...WWWWW.#
#UUUUUUUUUUU.|.MMMMMM....sSSSSSSSSSSSSSSSSs++++++++++.ttCCCCCCddddd...YYYYYYYY.PPPPPPPPPPPPPP.FFFFFF...|OOOOOOO...WWWWW.#
#UUUUUUUUUUU.|...........sSSSSSSSSSSSSSSSSs++++++++++.................YYYYYYYY.PPPPPPPPPPPPPP..........|................#
#UUUUUUUUUUU.|...........saaaaaaaaaaaaaaaas++++++++++..................................................|................#
#............|.........................................................................................|................#
#............|.........................................................................................|.......xxxxxxxxx#
#..............................................................................................................xxxxxxxxx#
#..............................................................................................................xxxxxxxxx#
#..............................................................................................................xxxxxxxxx#
#..............................................................................................................xxxxxxxxx#
```
U technical room, | partition with a door opening in the aisle, F fridge.

| Box | x | y | z | w | d | h | Kind | Note |
|---|---|---|---|---|---|---|---|---|
| tech_partition_a | 1200 | 900 | 0 | 80 | 1292 | 2498 | solid |  |
| tech_partition_lintel | 1200 | 0 | 2100 | 80 | 900 | 398 | solid |  |
| tech_room_kit | 50 | 1192 | 0 | 1100 | 950 | 2000 | solid | power board, UPS, air handling, compressor |
| microspin_stand | 1450 | 1592 | 710 | 600 | 600 | 40 | solid | own floor stand |
| microspin | 1547 | 1612 | 750 | 406 | 406 | 381 | solid |  |
| star_table | 2400 | 1292 | 710 | 1800 | 900 | 40 | solid | height is an estimate |
| star | 2468 | 1361 | 750 | 1664 | 781 | 903 | solid | 50 mm to the wall behind |
| star_autoload | 2468 | 1131 | 750 | 1664 | 230 | 200 | solid | loading trays; box height is an estimate |
| arm_zone | 4250 | 1131 | 0 | 1000 | 1061 | 2348 | zone | free floor for an arm |
| cytomat_stand | 5470 | 1572 | 560 | 592 | 570 | 40 | solid | stand height is an estimate |
| cytomat | 5470 | 1572 | 600 | 592 | 570 | 1101 | solid | rotated: its rear points to -x |
| cytomat_transfer | 5300 | 1572 | 0 | 170 | 570 | 2101 | zone | plate lift and hand-over |
| cytomat_door | 6062 | 1572 | 0 | 550 | 570 | 1701 | zone | front door swing and loading |
| cytation_bench | 6900 | 1492 | 710 | 800 | 700 | 40 | solid | own stiff bench |
| cytation5 | 7092 | 1526 | 750 | 416 | 514 | 445 | solid | 152 mm free behind |
| pc_bench | 7850 | 1492 | 710 | 1400 | 700 | 40 | solid | controller PC and manual work |
| pc | 8250 | 1700 | 750 | 600 | 300 | 500 | solid | screen |
| fridge | 9300 | 1542 | 0 | 600 | 650 | 1850 | solid | 2-8 C medium (estimate) |
| entry_partition_a | 10220 | 900 | 0 | 80 | 1292 | 2498 | solid |  |
| entry_partition_lintel | 10220 | 0 | 2100 | 80 | 900 | 398 | solid |  |
| coat_bench | 10350 | 1692 | 0 | 700 | 500 | 1800 | solid | lab coats |
| sink | 11252 | 1692 | 0 | 500 | 500 | 900 | solid | hand wash and eyewash (estimate) |
| door_zone | 10952 | 0 | 0 | 900 | 1000 | 2100 | zone | keep clear inside the exit |

| Check | Result |
|---|---|
| Overlaps, outside room, inside duct zone | none |
| Narrowest aisle | 900 mm (at x = 1200) |
| Tallest machine or cupboard | 2000 mm; limit 2348 mm |
| Floor / floor not under anything | 25.98 / 19.62 m² |
| Free floor for an arm | 1000 x 1061 mm, centre x 4750, y 1662 |
| From that centre to the nearest edge | microspin 2797 mm, star 618 mm, cytomat_transfer 550 mm, cytation5 2342 mm |
| From that centre to the Cytomat plate centre | 665 mm |
| MicroSpin to Cytation, centre to centre | 5550 mm |

Good: room for a STAR, also with a multi-probe head after small shifts, plus entry room and technical room. The spare aisle could take a rail. The CO2 bottle stays outside here too: 34 kg in 65 m³ still gives about 25 % CO2.
The only exit is at the right end, so the technical room is reached through the lab. A second door in its end wall is advisable.

### Layout D: 20 ft high cube, arm on a rail in the middle (main layout)

This is a common arrangement: racks on one wall, the arm in the centre, large machines on the other wall. We found no published plan of it with sizes, so all positions are ours.
The arm is a Brooks PreciseFlex 400
(PF400): a column with a two-part arm that moves up and down. The column rides on a floor rail along the room.
**Working assumption: nobody is in the room while the arm moves.** An interlocked door (a door whose switch stops the arm) guards it. A manual corner is at the door end.

**Top view.** Same scale and frame as above.

```text
#UUUUUU....SSSSSSSSSSS......................PPPPPPPP.WWWWW.#
#UUUUUU....SSSSSSSSSSS......................PPPPPPPP.WWWWW.#
#..........SSSSSSSSSSS......................PPPPPPPP.WWWWW.#
#........nnSSSSSSSSSSS........ttCCCCCdddddd................#
#.............................ttCCCCCdddddd................#
#..========================...ttCCCCCdddddd................#
#................................................xxxxxxxxx.#
#................................................xxxxxxxxx.#
#..rrYYYYrr........MMMMM.........................xxxxxxxxx.#
#..rrYYYYrr.rrrrrr.MMMMM.........................xxxxxxxxx.#
#..rrrrrrrr.rrrrrr.rrrrr.........................xxxxxxxxx.#
```
r racks, Y Cytation 5, M MicroSpin, = rail, S STARlet, n plate nest, t plate station, C Cytomat, d space for its door, P bench with hand pipettes, U cupboard, W sink, x keep clear at the exit.

**Back wall, seen from the middle.** One character = 100 mm along x, one row = 200 mm in height. The number is the top edge of the row, in mm.

```text
 2600 ..........................................................
 2400 ..........................................................
 2200 ..........................................................
 2000 UUUUUU....................................................
 1800 UUUUUU....SSSSSSSSSSS.....................................
 1600 UUUUUU....SSSSSSSSSSS..........CCCCC......................
 1400 UUUUUU....SSSSSSSSSSS..........CCCCC......................
 1200 UUUUUU..nnSSSSSSSSSSS..........CCCCC......................
 1000 UUUUUU....SSSSSSSSSSS..........CCCCC......................
  800 UUUUUU.........................CCCCC.......--------.WWWWW.
  600 UUUUUU.........................-----................WWWWW.
  400 UUUUUU..............................................WWWWW.
  200 UUUUUU..............................................WWWWW.
```

**Front wall.** Drawn with x also running left to right, as if you looked in from outside through the wall. I rack posts, - shelves.

```text
 2600 ..........................................................
 2400 ..........................................................
 2200 ..I......II......I.....I..................................
 2000 ..I......II......I.....I..................................
 1800 ..I......II......I.....I..................................
 1600 ..--------I------I-----I..................................
 1400 ..I.YYYY.II......I.....I..................................
 1200 ..I.YYYY.II------I-----I..................................
 1000 ..--YYYY--I......I.....I..................................
  800 ..I......II------IMMMMMI..................................
  600 ..I......II......IMMMMMI..................................
  400 ..--------I------I-----I..................................
  200 ..I......II......I.....I..................................
```

| Box | x | y | z | w | d | h | Kind | Note |
|---|---|---|---|---|---|---|---|---|
| rack1_shelf1 | 245 | 0 | 360 | 710 | 700 | 40 | solid | UPS, PC, network |
| rack1_shelf2 | 245 | 0 | 860 | 710 | 700 | 40 | solid | Cytation shelf |
| rack1_shelf3 | 245 | 0 | 1460 | 710 | 700 | 40 | solid | light storage |
| cytation5 | 392 | 152 | 900 | 416 | 514 | 445 | solid | front faces the arm; 152 mm behind |
| rack2_shelf1 | 1095 | 0 | 260 | 610 | 400 | 40 | solid | bottles, spares |
| rack2_shelf2 | 1095 | 0 | 660 | 610 | 400 | 40 | solid | plates, tips |
| rack2_shelf3 | 1095 | 0 | 1060 | 610 | 400 | 40 | solid | plates, tips |
| rack2_shelf4 | 1095 | 0 | 1460 | 610 | 400 | 40 | solid | light storage |
| rack3_shelf1 | 1795 | 0 | 1060 | 510 | 650 | 40 | solid | place for one more bench machine |
| rack3_shelf2 | 1795 | 0 | 1560 | 510 | 650 | 40 | solid | light storage |
| microspin_frame | 1825 | 150 | 360 | 450 | 450 | 40 | solid | own heavy frame, touches no rack |
| microspin | 1847 | 194 | 400 | 406 | 406 | 381 | solid | front faces the arm |
| utility_cabinet | 0 | 1792 | 0 | 650 | 400 | 2000 | solid | power board, controls |
| starlet_table | 1000 | 1361 | 783 | 1124 | 831 | 40 | solid | table top height from Hamilton's bench |
| starlet | 1000 | 1361 | 823 | 1124 | 781 | 903 | solid | no autoload; 50 mm to the wall behind |
| nest | 839 | 1517 | 1048 | 128 | 86 | 40 | solid | plate nest for the iSWAP, left side |
| cytomat_stand | 3126 | 1000 | 560 | 511 | 572 | 40 | solid | stand height is an estimate |
| cytomat | 3126 | 1000 | 600 | 511 | 572 | 905 | solid | turned: rear to the arm, door to the manual corner |
| cytomat_transfer | 2950 | 1000 | 700 | 176 | 572 | 300 | zone | plate station |
| cytomat_door | 3637 | 1000 | 0 | 600 | 572 | 1505 | zone | front door, loading by a person |
| rail | 250 | 942 | 0 | 2379 | 206 | 97 | solid | 2000 mm of travel |
| arm_path | 327 | 928 | 0 | 2234 | 234 | 1552 | zone | carriage and column, all positions |
| manual_bench | 4300 | 1592 | 710 | 800 | 600 | 40 | solid | hand pipettes, screen, small work |
| sink | 5168 | 1692 | 0 | 500 | 500 | 900 | solid | hand wash and eyewash (estimate) |
| door_zone | 4818 | 0 | 0 | 900 | 1000 | 2100 | zone | keep clear inside the exit |

The 12 rack posts (45 x 45 x 2200 mm, `estimate`) are only in the JSON file. Rack, shelf and frame sizes are our proposal (`estimate`).
Hamilton's own bench is 1007 mm deep; our table is only 831 mm deep, so that the arm can turn.

**Arm and rail figures**

| Item | Value | Label |
|---|---|---|
| Rail travel; rail length | 1000, 1500 or 2000 mm; travel + 379 mm | `published`, [PF400 manual](https://manuals.brooks.com/getmedia/968fcb26-d347-4404-b9ab-bbd910447975/PreciseFlex_400.pdf) p. 25, 45 |
| Rail; carriage | 206 wide, 97 high; 234 wide, top at 113 mm | `published`, same, p. 45 |
| Rail speed | up to 750 mm/s | `published`, [rail manual](https://manuals.brooks.com/getmedia/6cb6ffa0-e5d5-47db-b603-c1c499015203/PreciseFlex_LinearRail.pdf) p. 63 |
| Links; reach to the plate | 225 + 210 mm; 575 mm. Extended arm 302 + 289; 731 mm | `published`, p. 40 |
| Wrist axis to plate centre | 140 mm | `estimate`: 575 - 225 - 210. PyLabRobot main uses 162 mm (`code`, `kinematics.py:114`) |
| Joint limits | shoulder ±93°, elbow 10° to 168° | `published`, p. 22, 78 |
| Column height for 400 / 750 / 1160 mm of travel | 679 / 1029 / 1439 mm | `published`, p. 40 |
| Lowest grip height above its base | 30 mm | `published`, p. 40 |

No separate PF400 report existed when we wrote this. We read the numbers in the manuals ourselves.

**Dead zone and swing.** Three limits matter more than the longest reach:

1. *Inner dead zone.* With the elbow fully folded (168°), the wrist stays 48 mm from the shoulder axis. The wrist can never be closer.
2. *Nothing behind the column.* The shoulder turns only 93° to each side. **So mount the arm facing along the rail**, towards the Cytomat. Then both walls are at its sides,
   and it reaches them equally. Brooks allows this position (p. 64). Facing one wall, it would hardly reach the other.
3. *Swing.* To turn from one wall to the other, the folded elbow sweeps a circle of 282 mm radius (225 + 57 mm). With 20 mm of air on each side this needs **604 mm** of free width.
   The extended arm needs **758 mm**.

**Free width between facing machines** (room 2192 mm minus both depths, `measured`)

| Back wall | Front wall | Free (mm) | Column passes | Arm can turn |
|---|---|---|---|---|
| STARlet with autoload (1061) | Cytation rack (700) | 431 | yes | no |
| STARlet with autoload (1061) | MicroSpin bay (650) | 481 | yes | no |
| STARlet with autoload (1061) | storage rack (400) | 731 | yes | yes |
| STARlet without autoload (831) | Cytation rack (700) | 661 | yes | yes |
| STARlet without autoload (831) | MicroSpin bay (650) | 711 | yes | yes |
| STARlet without autoload (831) | storage rack (400) | 961 | yes | yes |
| Cytomat, rear to the centre (1287) | Cytation rack (700) | 205 | no | no |
| Cytomat, rear to the centre (1287) | MicroSpin bay (650) | 255 | no | no |
| Cytomat, rear to the centre (1287) | storage rack (400) | 505 | yes | no |
| Cytomat sideways, against the wall (572) | Cytation rack (700) | 920 | yes | yes |
| Cytomat sideways, against the wall (572) | MicroSpin bay (650) | 970 | yes | yes |
| Cytomat sideways, against the wall (572) | storage rack (400) | 1220 | yes | yes |
| cupboard (400) | Cytation rack (700) | 1092 | yes | yes |
| cupboard (400) | MicroSpin bay (650) | 1142 | yes | yes |
| cupboard (400) | storage rack (400) | 1392 | yes | yes |

"Column passes" needs 284 mm: the 234 mm carriage and 25 mm on each side. "Arm can turn" needs 604 mm.

- The rough figures were right for STARlet with autoload against the Cytation (431 mm): the column passes, the arm cannot turn.
- Without autoload it is 661 mm, and the arm can turn. **Layout D therefore uses a STARlet without autoload.** Adding it back puts its box 31 mm into the arm's path, and the arm could turn only at the two ends of the rail.
- Staggering helps people more than the arm. Only the 400 mm storage rack and part of the MicroSpin bay stand opposite the STARlet.

**Cytomat.** With its rear to the arm and its door to a wall, it takes 1287 mm of the 2192 mm: 511 body, 176 plate station, 600 door space. Opposite a rack only 205-255 mm would remain,
so the column does not pass. **It works sideways at the right end of the rail:** the rear faces the arm along x, and the door opens to the manual corner. A person can load it without stepping into the arm's space.
It stands off the wall, because at the wall its plate would be beyond the arm.

**Can the arm reach every hand-over point?** The script tries shoulder positions every 10 mm. It keeps those within the joint limits and with at least 20 mm between arm, plate and machines (`measured`).

| Station | Plate centre x, y | Shoulder positions that work, x | Best gap |
|---|---|---|---|
| Cytation 5, tray out | 600, 733 | 546-806 | 137 mm |
| MicroSpin | 2050, 505 | 1886-2176 | 198 mm |
| STARlet, nest on its left | 903, 1560 | 686-816 | 33 mm |
| Cytomat station | 3021, 1252 | 2506-2546 | 62 mm |

The rail gives shoulder positions from x = 546 to 2546 mm. The arm can turn from wall to wall at every position of the rail; the extended arm only at x = 2146-2546. **So take the standard arm.**
We checked the end positions and the turn, not every path between them.

Correction 2026-12-27: this check used older hand-over places. Measured since then: Cytation 5 8 mm nearer to the housing and 28 mm to the side, MicroSpin 35 mm deeper. The table was not calculated again;
the later rooms F and G are checked with every way of the arm (`src/cell/rooms`).

**Which rail?** (`measured`)

| Rail | Result |
|---|---|
| 2.0 m | works; 1700 mm of travel is used; 600 mm between MicroSpin bay and Cytomat for a person |
| 1.5 m | works if racks and Cytomat move closer; 1400 mm used; that gap falls to 500 mm |
| 1.0 m | only on paper: exactly 1000 mm needed, no reserve; the gap falls to 250 mm |

**Heights** (floor = 0)

| Station | Plate height | From |
|---|---|---|
| MicroSpin | 652 mm | frame 400 + 252 (`measured`, corrected 2026-12-27, see [microspin.md](microspin.md)) |
| Cytomat station | 814 mm | stand 600 + 214 (`published`) |
| Cytation 5, tray out | 1089 mm | shelf 900 + 189 (`measured`, corrected 2026-12-27, see [plate-reader.md](plate-reader.md)) |
| STARlet, nest on its left | 1088 mm | table 823 + 265 (`estimate`, normal plate height on the deck) |

With 15 mm below and 50 mm above for the lifting move (`estimate`), the fingers must cover **637 to 1139 mm**, a range of 502 mm (corrected 2026-12-27).

| Arm travel | Rail on | Fingers reach | Column top | Covers the range |
|---|---|---|---|---|
| 400 mm | floor | 143-543 mm | 792 mm | no |
| 400 mm | 300 mm beam | 443-843 mm | 1092 mm | no |
| 750 mm | floor | 143-893 mm | 1142 mm | no |
| 750 mm | 300 mm beam | 443-1193 mm | 1442 mm | yes |
| 1160 mm | floor | 143-1303 mm | 1552 mm | yes |
| 1160 mm | 300 mm beam | 443-1603 mm | 1852 mm | yes |

- **Choose 1160 mm of travel, with the rail on the floor.** It reaches 143 to 1303 mm, and the column top is at 1552 mm.
- 750 mm works only if the rail stands on a beam 245 to 502 mm high. People cannot step over that easily.
- 400 mm is shorter than the range itself, so it never works.
- A machine on a shelf at 1100 mm (the free place above the MicroSpin) is still reachable. The Cytation shelf can go up to 1064 mm (corrected 2026-12-27). A tray at 1500 mm needs a beam of about 250 mm under the 1160 mm arm.
- That explains why such a column often ends close to the ceiling. Ours could rise by 796 mm before it meets the duct zone.

**Centrifuge and microscope.** Do not put them in the same rack. A tall aluminium frame bends and passes shaking on (`estimate`); the Cytation manual asks for a place without vibration (`published`).
In layout D the MicroSpin stands low, at 400 mm, on its own heavy frame that touches no rack. The Cytation is 1450 mm away in another rack. Both still share the plywood floor, so the rule "never image while spinning" stays.
We found no published distance between a centrifuge and an imaging reader (`not found`).

**Checks**

| Check | Result |
|---|---|
| Overlaps, outside room, inside duct zone | none |
| Rail travel needed | 1700 of 2000 mm |
| Tallest machine or rack | 2200 mm; limit 2348 mm |
| Narrowest place, wall to wall | 711 mm (at x = 1750) |
| Aisle past the Cytomat | 1000 mm |
| MicroSpin to Cytation, centre to centre | 1450 mm |


**People**

The free floor is not a normal walkway:

| Place | Free width (`measured`) | Compare |
|---|---|---|
| Narrowest point wall to wall, stepping over the rail | 711 mm, between STARlet and MicroSpin bay | 900 mm escape route, 600 mm maintenance gap |
| Beside the rail, best side at each place | 644 mm at the Cytation, 542 mm at the storage rack, 292 mm at the MicroSpin | same |
| Past the Cytomat to the door | 1000 mm in front, 620 mm behind | meets both |

| Question | Nobody inside while the arm moves | People may enter while it moves |
|---|---|---|
| Arm | Normal speed. Opening the door stops it | Needs a risk assessment, lower speed or person sensors |
| Crushing | Not possible if nobody is inside | A hand or body can be trapped between arm and machine. The manual gives 80 N as the highest force for its example and calls the arm "hand-safe", but says to keep hands and **especially the head** out |
| Escape | The arm stands still, but the route is 711 mm with a 113 mm step. Below 900 mm | The arm can also block the route. **We advise against it** |
| Loading plates, tips, medium | In a pause: stop, enter, load, leave, reset outside | Possible at any time, but in the arm's path |
| Service | Lock the power off first. Front and back of each machine: see below | The same |

- [OSHA's robot chapter](https://www.osha.gov/otm/section-4-safety-hazards/chapter-4) (`published`) names interlocked guards as a normal safeguard. It lists as a hazard that a worker enters without causing a protective stop,
  and says that service in automatic mode needs a safeguard that stops the arm and does **not allow a restart**. So closing the door must not start the arm: a person looks inside, then presses reset **outside**.
- The door must always open from the inside, without a key. Put an emergency stop inside and one outside. The PF400 has inputs for both (`published`, p. 39, 46).
- After a stop at 500 mm/s the arm still moves about 100 mm in 0.4 s (`published`, p. 33).
- The 711 mm place misses the German 900 mm for escape routes. It meets the 600 mm for maintenance only. Whether that is enough for a room entered only in pauses is a question for the local authority.
- *Loading.* Hamilton's carriers slide in from the front. A person stands at the STARlet over the rail, with 961 mm to the storage rack (1000 mm is the German advice). Park the arm at the Cytomat end first.
- *Medium and new plates* for the incubator go in from the manual corner through its own door. This needs no visit to the arm's area. The Cytomat refuses moves while its door is open (see its report).
- *Service.* The Cytation's rear is closed in by the wall: pull it forward on its shelf. The STARlet's plugs are on its left, reachable between cupboard and nest. The MicroSpin has 194 mm behind it for air and power.
- An inner gate beside the Cytomat would let people use the manual corner while the arm works. This is a good second step. It needs fences, because the space behind the Cytomat (620 mm) is open too.

**Weak points**

- *MicroSpin.* Its plate seat lies 130 mm behind the front (`measured`, corrected 2026-12-27; the check above used 95). The gripper is short, so the wrist stops only 10 mm before the front, while the arm is 57 mm wide on each side of it.
  Arm and housing could touch. With PyLabRobot's 162 mm it would just pass. Longer fingers may be needed. Measure this first.
- *STARlet.* The iSWAP (its own plate gripper) puts the plate on a nest 97 mm outside its left wall. The 24 deep-well plate is 44 mm high, above Hamilton's 43 mm limit (see the STAR report).
- *Software.* In PyLabRobot main, picking from a taught station on an arm with a rail raises `NotImplementedError` (`code`, `precise_flex/driver/features/arm.py:439-442`), and by our project README the rail does not work in its simulator.
  In our own viewer we can move the arm ourselves.

**Variants of D**

*Rail off-centre, racks on both walls.* The aisle does not appear. Pushed towards the STARlet, the rail leaves 416 mm at the Cytation, and the arm no longer reaches the MicroSpin.
Pushed towards the racks, it leaves 416 mm, and it no longer reaches the STARlet nest.

*D2: rail off-centre, front wall empty.* The MicroSpin stands under the Cytation shelf, on its own frame. All points are reachable with 1670 mm of travel.

```text
#.rrrrrrrr....SSSSSSSSSSS...................PPPPPPPP.WWWWW.#
#.rrMMMMrr....SSSSSSSSSSS...................PPPPPPPP.WWWWW.#
#.rrMMMMrr....SSSSSSSSSSS...................PPPPPPPP.WWWWW.#
#.rrrrrrrr..nnSSSSSSSSSSS....ttCCCCCdddddd.................#
#.========================...ttCCCCCdddddd.................#
#............................ttCCCCCdddddd.................#
#................................................xxxxxxxxx.#
#................................................xxxxxxxxx.#
#................................................xxxxxxxxx.#
#................................................xxxxxxxxx.#
#................................................xxxxxxxxx.#
```
The Cytation stands above the M, hidden here. A free aisle of 1116 mm runs along the front wall, 1000 mm at the Cytomat. That meets the 900 mm escape width with the rail in place. The price: the centrifuge is directly below the microscope, the worst place for vibration, and there is less storage.
Only 39 mm separate rail and STARlet. **Take D2 if the escape width decides.**

*D40: the same in 40 ft.* It fits a STAR (without autoload), a separate technical room, and a wall with an interlocked door between arm and people. 1750 mm of travel is used.

```text
#UUUUUUUUUUU.|..........SSSSSSSSSSSSSSSSS.................|.....PPPPPPPPPPPPPPPPPPPPPPPP......FFFFFF...|OOOOOOO...WWWWW.#
#UUUUUUUUUUU.|..........SSSSSSSSSSSSSSSSS.................|.....PPPPPPPPPPPPPPPPPPPPPPPP......FFFFFF...|OOOOOOO...WWWWW.#
#UUUUUUUUUUU.|..........SSSSSSSSSSSSSSSSS.................|.....PPPPPPPPPPPPPPPPPPPPPPPP......FFFFFF...|OOOOOOO...WWWWW.#
#UUUUUUUUUUU.|........nnSSSSSSSSSSSSSSSSS...ttCCCCCdddddd.|.....PPPPPPPPPPPPPPPPPPPPPPPP...............|................#
#UUUUUUUUUUU.|..............................ttCCCCCdddddd.|............................................|................#
#............|...========================...ttCCCCCdddddd.|............................................|................#
#............|............................................|............................................|.......xxxxxxxxx#
#..............................................................................................................xxxxxxxxx#
#...............rrYYYYrr..........MMMMM........................................................................xxxxxxxxx#
#...............rrYYYYrr.rrrrrrrr.MMMMM........................................................................xxxxxxxxx#
#...............rrrrrrrr.rrrrrrrr.rrrrr........................................................................xxxxxxxxx#
```
The width is the same, so the 711 mm place stays. The gain is length: people, controls and bench get their own room and can stay there while the arm works. This is the safer building, at twice the size.
The technical room is reached through the arm's area, so it needs its own outside door.

### Which one

| | A: one line | B: around one arm position | D: arm on a rail |
|---|---|---|---|
| Arm reaches all machines | no | near edges yes, plates not proven | **yes, tested to the plate centre** |
| Arm needed | second arm or a rail | one fixed arm | PF400 with 1160 mm of vertical travel, 2.0 m rail |
| Narrowest way for people | **1131 mm** | 930 mm | 711 mm over a rail; arm must be stopped |
| People beside running machines | **yes, the arm is not there** | only with a safety study | no |
| MicroSpin to Cytation | **4350 mm** | 651 mm | 1450 mm, separate frames |
| Storage the arm can use | little | one cupboard | **rack with four levels** |
| STARlet autoload | yes | yes | no |

**Build D as the main model.** With its variant D2, it is the only tested 20 ft layout where one arm serves every machine, and it follows the common arrangement. The price is that people and arm take turns.
Keep A for a lab where a person carries the plates. Keep B only as the smallest test with a fixed arm. For a real building with people present during runs, take D40.

## 8. The room in the 3D view

Draw simple boxes for the fitted 20 ft high cube, in the same frame. Hide the front wall and ceiling by default, so the camera can look in.
Low corner first, in mm. For 40 ft, use length 11852 and outer length 12192. Benches and tables are in the layout tables: a 40 mm top on open legs.

| Box | What | x | y | z | w | d | h | Note |
|---|---|---|---|---|---|---|---|---|
| floor | floor slab | 0 | 0 | -120 | 5718 | 2192 | 120 | insulation and cover; top at z = 0 |
| wall_back | back wall | 0 | 2192 | 0 | 5718 | 80 | 2498 |  |
| wall_front | front wall, hide or make see-through | 0 | -80 | 0 | 5718 | 80 | 2498 |  |
| wall_left | closed end | -80 | -80 | 0 | 80 | 2352 | 2498 |  |
| wall_right_a | right wall, before the door | 5718 | -80 | 0 | 100 | 130 | 2498 |  |
| wall_right_b | right wall, after the door | 5718 | 950 | 0 | 100 | 1322 | 2498 |  |
| wall_right_c | right wall, above the door | 5718 | 50 | 2100 | 100 | 900 | 398 |  |
| door_opening | door opening, no solid | 5718 | 50 | 0 | 100 | 900 | 2100 | personnel door, opens outward |
| ceiling | ceiling, hide by default | -80 | -80 | 2498 | 5898 | 2352 | 80 |  |
| duct | flat duct and lights | 0 | 1692 | 2348 | 5718 | 400 | 150 | estimate |
| shell | outer steel container, wire frame | -160 | -123 | -290 | 6058 | 2438 | 2896 | z start is an estimate |

Colours: walls and ceiling near white (Uniteam uses RAL 9010), light grey floor. Draw `zone` boxes as flat floor markings. The outer shell is only for looks: use a wire frame.
A door that can swing and a CO2 bottle outside the wall make faults 04, 07 and 09 visible.

## 9. Room-level faults

One room fault hits several machines at once. The lesson is to see the pattern, not to repair each machine alone.
"Silent" means that no driver reports an error. Machine-level faults are in the machine reports.

| Id | Fault | Machines send | PyLabRobot raises | Kind | Recovery |
|---|---|---|---|---|---|
| 01 | Power cut, whole room. Mains or main breaker lost. | nothing from any machine | STARlet TimeoutError (pylabrobot (installed) io/usb.py:287); Cytomat RuntimeError 'did not respond' (pylabrobot (installed) legacy/storage/cytomat/cytomat.py:118); Cytation TimeoutError (pylabrobot (installed) agilent/biotek/plate_reader_base.py:199); MicroSpin TimeoutError (io/socket.py:211) | no answer | Do not resend the last command. Restore power. Look at every plate and tip by eye. Initialise STARlet, home MicroSpin, check Cytomat temperature and CO2, then decide per plate by time out of the incubator. |
| 02 | Short power dip. Supply drops for less than a second. | first commands after the dip fail; MicroSpin reports 'not homed' (docstring); other exact replies: not found | MicroSpinError on the next motion (pylabrobot (installed) legacy/centrifuge/highres/microspin_backend.py:61, 533-545); others depend on how long each machine holds up: not found | loud | Check each machine's state, not only the one that complained. Re-home MicroSpin, re-initialise STARlet if it says it is not initialised. Repeat a step only after seeing where the plate is. |
| 03 | Air conditioning fails, room warms. Compressor, filter or breaker. | normal replies | none until a machine passes its own limit; Cytomat error register 0A 'stepper motor controller temperature too high' could follow | silent | Read a room sensor. Stop imaging above 30 degC and pipetting above 35 degC. Keep plates in the incubator. Open the door, cut heat sources, repair, let the room settle, repeat a control read. |
| 04 | CO2 bottle empty. No gas left, or valve shut. | 'ch ic' still answers; the actual value falls below the set value | none: get_co2() only returns both numbers | silent | Poll get_co2(). Compare with the set value and its trend. Change the bottle, wait for the set value, note how long the plates were low, check medium colour or pH. |
| 05 | Network switch down. Switch loses power or fails. | MicroSpin only: no answer. Cytomat (RS232), STARlet (USB) and Cytation (USB) go on | TimeoutError (io/socket.py:211) or ConnectionError (pylabrobot (installed) legacy/centrifuge/highres/microspin_backend.py:200) | no answer | If only the network machines are lost, suspect the switch first. The rotor may still be spinning: wait, reconnect, read the status, never assume it stopped. |
| 06 | Incubator door left open. Operator did not latch it. | overview register bit 1 (device door open); warning register 09 possible | none raised for a warning: the driver never calls get_warning_register() itself | silent | Read the overview register before each step. Close the door, let the machine initialise, wait for temperature and CO2, log the time. |
| 07 | Room door left open. Person or door closer. | nothing | none | silent | A door switch and a room sensor are the only witnesses. Close the door, wait for a stable temperature, treat plates that stood on the deck as exposed. |
| 08 | Centrifuge shakes the reader. Spin and image at the same time, or an unbalanced rotor. | Cytation: normal reply, blurred image. MicroSpin: ERROR! only if its own imbalance trip fires | none on the reader; MicroSpinError on a trip (pylabrobot (installed) legacy/centrifuge/highres/microspin_backend.py:440-441) | silent | Compare image time with spin time. Repeat the image with the rotor stopped. After an imbalance trip: balance the plates, then home. Add a rule: no imaging while spinning. |
| 09 | CO2 leak into the room. Loose hose or failed regulator. | incubator CO2 may stay normal at first; room alarm sounds | none | silent | People first: leave, close the gas valve from outside, ventilate, do not go back until the monitor is clear. Software: stop starting new steps and raise an alarm outside. |
| 10 | One circuit trips. Overload on one breaker. | one machine silent, the rest normal | same as room-01, for that machine only | no answer | Tell it from room-05 by the kind of link: a dead USB or serial machine is not the switch. Check its lamp and breaker, find the overload, then reset. |

**How to tell them apart**

| You see | Most likely |
|---|---|
| All machines stop answering together | Power cut (01) |
| Machines answer, but say "not initialised" or "not homed" | Power dip (02) |
| Only the MicroSpin is gone | Network switch (05), or its own circuit (10) |
| Only a USB or serial machine is gone | Its circuit or cable (10) |
| CO2 falls, temperature stays right | Gas supply (04) |
| CO2 and temperature both fall | Incubator door (06) |
| Room and all machines get warmer | Air conditioning (03), or the room door (07) |
| Some images are blurred, only at spin times | Vibration (08) |

**For the simulation**

- The room needs its own small server with room temperature, CO2 in the air, door switch, mains state and switch state. The real machines do not report these.
  In hidden-fault mode, this room panel is what the operator would see on the wall.
- Room temperature after the air conditioning stops (`estimate`): `dT/dt = (Q + 32 x (T_outside - T)) / 238000`, T in °C, Q in W, time in s. With Q = 2100 W and 20 °C outside, the room
  passes 25 °C after about 6 minutes, 30 °C after 17, 35 °C after 28. The model ignores the heat stored in walls and the real, lower load of idle machines, so reality is slower. Use it for the first hour only.
- For a power cut, close or freeze the connections of the affected mock servers. For a switch failure, freeze only the MicroSpin's.
- Fault 04: let the `ch ic` reply drift down slowly. The driver call is `get_co2()`.

**Code facts.** Line numbers are from the installed version. The MicroSpin driver and the shared Hamilton base file (`legacy/liquid_handling/backends/hamilton/base.py`) are identical in main d176232.
The Cytomat and Cytation drivers differ in main: "did not respond" is now at `cytomat.py:289`, and an incomplete reply gives `TimeoutError` at line 234. `get_co2()` and `get_temperature()` still exist there.
We read the code; we did not run any driver against a simulated room fault, because no mock servers exist yet.

## 10. Open questions and sources

1. Which Cytomat exactly? Layout D assumes the C450-LiN, bench version, 905 mm high. Another version changes the hand-over height.
2. PF400 at the MicroSpin: does the wrist touch the housing? The distance from wrist to plate is 140 mm in the manual and 162 mm in PyLabRobot; the seat depth is 130 mm (measured in pictures, 2026-12-27).
3. How much space behind it and how much power does the MicroSpin need?
4. PF400: width of the gripper (100 mm used) and height of the arm above the fingers (215 mm used, read off a drawing) are estimates. Paths between stations are not checked.
5. Is 711 mm over a rail accepted for a room that people enter only while the arm is stopped?
6. How much does the floor pass shaking from the MicroSpin to the Cytation? Measure it.
7. Can the STARlet's own gripper, or an arm in the free zone, really reach each hand-over point in layouts A to C? Only edges and the Cytomat plate centre were measured there.
8. How high is the STAR with its front cover open?
9. Which country's rules apply? They decide escape routes, a second exit, gas and pressure rules.
10. How long do the machines run through a power dip, and what do they report afterwards?
11. Allowed room temperature and clearances for the Cytomat.
12. Real wall, floor and duct thickness from the chosen container builder.

**Differences from the project documents**

- Brief, open decision 3: "20 ft (5.87 x 2.35 m)" and "40 ft (12.0 x 2.33 m)" mix ISO minimums with built sizes. Built sizes: 5.898 x 2.352 and 12.032 x 2.352 m.
- Cytomat height: 905 mm is right for the recommended C450-LiN, bench version. The 1101 mm in an old Thermo table belongs to an older C450.
- The bench version hands plates over 214 mm above its base. The 654 mm in our README belongs to the under-bench version. Layout D uses 214 mm on a 600 mm stand.
- `equipment.json` has no size for the STAR and STARlet. Hamilton's are in section 7.
- The Cytomat C4xx has a separate thermostat box, 200 x 460 x 559 mm, that no project document mentions. It can stand under the incubator's table.

**Could not be opened:** Hamilton's product pages, Hapag-Lloyd's container brochure and pages, Agilent's Cytation 1 and centrifuge site-preparation lists (all refused or failed), ISO 668:2020 and ISO 10218-2:2025, robot cells (paywall), HighRes MicroSpin User Manual (document 1058675, named in the driver).

**Main sources**

- Containers: [Triton](https://tools.tritoncontainer.com/tritoncontainer/unitSpecs/fleet), [Textainer](https://textainer.com/download_file/view/95/229), [purpose-built container specification](https://permitbulletin.mercerisland.gov/public/2307-086/SUB2/giants%20typical%20technical%20specifications%20for%20purpose-built%20containers.pdf), [dealer's typical specification](https://modpools.zendesk.com/hc/en-us/article_attachments/360018441293), [20 ft high cube, dealer 1](https://www.budgetshippingcontainers.co.uk/sales/20ft-high-cube-shipping-containers-new-one-trip/), [dealer 2](https://www.seacontainers.co.nz/shipping-container-dimensions/20ft-high-cube/), [ISO 1496-1:1990](https://law.resource.org/pub/us/cfr/ibr/004/iso.1496-1.1990.pdf), [ISO 668 on Wikipedia](https://en.wikipedia.org/wiki/ISO_668)
- Lab containers: [CONTAIN](https://www.biorxiv.org/content/10.1101/2020.05.20.106625v1.full), [Germfree 40 ft](https://www.labrepco.com/wp-content/uploads/2020/03/bioGO-BSL-3-Laboratory-Buildings-Specifications-v1.0.pdf), [Uniteam lab](https://uniteam.com/wp-content/uploads/2025/07/Lab-container-Uniteam-02.pdf), [Uniteam customised](https://uniteam.com/wp-content/uploads/2025/10/Customized-lab-Data-sheet-1.pdf)
- Machines: [Hamilton brochure](https://info.hamiltoncompany.com/view/449349329/36-37/), [STAR service manual](https://ia601901.us.archive.org/22/items/manual_Hamilton_Microlab_STAR_Service_Manual/Hamilton_Microlab_STAR_Service_Manual.pdf), [Cytation 5 manual](https://biomedcorefacilities.brown.edu/sites/g/files/dprerj1291/files/biotekcytation5usermanual.pdf), [Cytation 5 data sheet](https://pbcf.chem.columbia.edu/sites/default/files/content/Instruments/Instrument_Documents/Agilent_BioTek_Cytation_5_Specifications.pdf), [Cytomat brochure](http://web.archive.org/web/2015if_/http://htbc.stanford.edu/equipment/Cytomat.pdf), [Cytomat C4xx LiN drawing](https://assets.thermofisher.com/TFS-Assets/CMD/Specification-Sheets/PS-50118298-Cytomat-2-C4xx-LIN-UB-Dimensions-PS50118298-EN.pdf), [MicroSpin](https://www.highres.com/lab-instruments/microspin-centrifuge), [Heracell manual](https://assets.thermofisher.com/TFS-Assets/LED/manuals/50163129_B_250621_en_Heracell%20Vios%20160i%20250i%20CR.pdf)
- Arm: [PreciseFlex 400 manual](https://manuals.brooks.com/getmedia/968fcb26-d347-4404-b9ab-bbd910447975/PreciseFlex_400.pdf), [PreciseFlex linear rail manual](https://manuals.brooks.com/getmedia/6cb6ffa0-e5d5-47db-b603-c1c499015203/PreciseFlex_LinearRail.pdf)
- Safety: [OSHA robot chapter](https://www.osha.gov/otm/section-4-safety-hazards/chapter-4), [HSE on CO2](https://www.hse.gov.uk/coshh/basics/carbondioxide.htm), [Cambridge on oxygen depletion](https://www.safety.admin.cam.ac.uk/files/hsd053c.pdf), [EPFL gas rules](https://www.epfl.ch/campus/security-safety/wp-content/uploads/2026/08/LEX_1.5.1_DTC_Gaz_EN_11072024_2.2.pdf), [BOC CO2 factsheet](https://hertstools.co.uk/wp-content/uploads/2020/10/Carbon_Dioxide_factsheet_uk.pdf), [ASR A2.3](https://vorschriften.bgn-branchenwissen.de/daten/tr/asr_a2_3/5.htm), [ASR A1.8](https://vorschriften.bgn-branchenwissen.de/daten/tr/asr_a1_8/4.htm), [ASR A1.2](https://vorschriften.bgn-branchenwissen.de/daten/tr/asr_a1_2/5.htm), [OSHA 1910.36](https://www.law.cornell.edu/cfr/text/29/1910.36), [HKUST](https://hseo.hkust.edu.hk/sm_23), [BG RCI](https://www.bgrci.de/fachwissen-portal/topic-list/laboratories/guidelines-for-laboratories/changes-in-the-guidelines/aenderungen-fassung-maerz-2015/2015-kapitel-621)
