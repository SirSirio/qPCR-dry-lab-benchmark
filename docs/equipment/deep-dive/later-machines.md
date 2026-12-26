# Machines added after the deep dives: short notes

2026-12-26. BenchCel, Tecan reader, freezer, cold Cytomat. Enough for a stand-in, **not** for a mock server: each needs a short research
step first. "main" is PyLabRobot commit d176232. Labels as in the other reports.

## Agilent BenchCel 4R (plate stacker)

- Four stacks, one taught hand-over place. Driver `pylabrobot.agilent.benchcel.BenchCel4R`, v1, TCP port 7612, binary frames, taken from
  recordings and tests on a real machine, firmware 3.2.20.0 (`code`). Good base for a mock: the file header lists the commands.
- Accepts only `Plate` in its stacks, no tip boxes (`benchcel.py:1272`, `code`).
- 864 x 203 mm; 608 mm high with 146 mm risers, 828 mm with 250 mm racks, 1260 mm with 660 mm racks; 39.5 kg without racks (`published`,
  [user guide](https://automation.help.agilent.com/AutomationSolutionsKB14/BenchCel%20User%20Guide/Install.05.03.html)).
- Compressed air 0.65 to 0.69 MPa, 34 L/min (`published`, same page). Devices stand on its left or right side ([same guide](https://automation.help.agilent.com/AutomationSolutionsKB14/BenchCel%20User%20Guide/Install.05.06.html)).
- `not found`: distance and height of the hand-over place, plates per rack. Opening the clamps can drop a whole stack: a good fault.

## Tecan Infinite M Plex (second reader)

- Absorbance, fluorescence, luminescence, no pictures. Driver `legacy/plate_reading/tecan/infinite_backend.py`, v0, for the Infinite "M"
  series over USB (0C47:8007). The M Plex is not named in it. No simulator. It can ask for tray position and plate sensor (`code`).
- 425 x 457 x 253 mm, plate up to 23 mm with lid, load on the plate transport 100 g at most, 100 mm free behind, A1 upper left (`published`,
  [manual](https://biomimetic-lab.vscht.cz/wp-content/uploads/2017/04/Infinite-200-PRO.pdf)). `not found`: tray height and reach.
- Silent faults seen in the driver code: it measures an empty tray without complaint; the plate sensor can give an old answer while
  the tray is out.

## Liconic STX44-DF (freezer) 

- -20 to 0 °C, 44 plates of 17 mm, 485 x 541 x 1203 mm plus 20 mm feet, hand-over 1000 ± 10 mm above the floor, plate centre 240 mm from the
  side and 101 mm behind the upper body (`published`, [flyer](https://www.liconic.com/files_flyer/STX44_Flyer_2026.pdf)). RS-232.
- Main's driver (`legacy/storage/liconic`) moves plates but reads temperatures below zero wrongly. Open PR
  [#1513](https://github.com/PyLabRobot/pylabrobot/pull/1513) handles them; not tested on hardware. How the machine sends negative numbers: `not found`.
- Frost and defrosting need our own assumptions. -80 °C units are far too big for the room.

## Cytomat 2 C425-LiN (cold store)

- 4 to 25 °C, same body and commands as the incubator (`cytomat.md` §2), type `C2C_425_LIN` on main ("wip, needs hardware testing").
- Needs a water chiller, 200 x 430 x 581 mm, 2 m hoses.

## Hamilton's gripper and pipetting

- The iSWAP sits on the pipetting arm, so the STARlet cannot pipette while it carries a plate (`published`, [operator's manual](https://www.gmc.vu.lt/images/GMKC/Bioinzinerijos_lab/Microlab_STAR_Line_Operators_Manual_.pdf)
  p. 58; reach outside: p. 227). It has its own sensor for "plate gripped".
