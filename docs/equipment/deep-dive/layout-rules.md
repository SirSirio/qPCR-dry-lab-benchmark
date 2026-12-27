# Placing machines in a robot lab: the rules we use

2026-12-26. Written for the layouts `layout_f.py` and `layout_g.py` in `prototypes/container-room/`. The column "In our room" describes F. "Source" says where a rule comes from; "ours" means our own
reasoning. Links marked * were read only as a search summary, not opened in full.

| # | Rule | Source | In our room |
|---|---|---|---|
| 1 | Start from the hand-over points, not from the machine boxes. Check the way in and out with gripper and plate, not only the reach | [guide*](https://www.oxfordindustrialautomation.co.uk/guides/robot-cell-layout-design/) | done: a checked path to every arm spot |
| 2 | Put machines that exchange plates often close together | ours; an [older patent on cell layout*](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/6470301) also puts the most used machines first | incubator, centrifuge and middle turning place lie together |
| 3 | Decide early which way round each machine wants the plate. Add a turning place only where two machines differ | [patent on plate workflows*](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11420327), [lab paper with a regrip station*](https://slas-technology.org/article/S2472-6303(24)00045-1/fulltext) | long sides: Cytomats, freezer. Short sides: all others. Three turning places |
| 4 | Keep the centrifuge away from the imaging reader, each on its own frame | reader manual: no vibration (`plate-reader.md` §4); [Lab Automation Wiki*](http://labautowiki.org/wiki/Centrifuges) | 1800 mm apart, opposite walls. Rule in software: no imaging while spinning |
| 5 | Heavy and shaking machines low, delicate ones at a height where a person can work | ours | centrifuge (43 kg) at 400 mm; sealer and STARlet at bench height. **Exception: the warm Cytomat (90 kg) stands at 1000 mm** |
| 6 | Leave the maker's free space around each machine | manuals: sealer 300 mm on all sides, picture reader 152 mm behind, Tecan 100 mm behind | kept, **except one rack post 193 mm in front of the sealer** |
| 7 | Leave space to repair. A lab planner warns of lines with under 1 m behind them | [Westlab*](https://spaces.westlab.com/designing-labs-for-automation-readiness-2) | **not met.** A container is too narrow. Machines must pull out to the front |
| 8 | People and arm never share the space while it moves. Locked door, reset from outside, emergency stops inside and outside | Door that stops the arm: [OSHA](https://www.osha.gov/otm/section-4-safety-hazards/chapter-4), [NIOSH*](https://archive.cdc.gov/www_cdc_gov/niosh/docs/85-103/default.html). Reset from outside: ours | to be designed. The door third of the room is free for this |
| 9 | People load supplies from the edge, not from inside the arm's space | ours | plate stacker, spare rack bay, waste bin and power are on the door side |
| 10 | One empty rescue place, always free, for a plate after a fault | `pf400.md` §8 | one at the front; "buffer 1" can serve as the second |
| 11 | Plan power, air, network, heat and water first, not last | [guide*](https://www.oxfordindustrialautomation.co.uk/guides/robot-cell-layout-design/); `container-room.md` §5 | open: air for stacker and centrifuge, cooling load with freezer and second Cytomat |
| 12 | Use the pipetting robot's own gripper for the neighbour it can reach | `hamilton-star.md` §5: 97 mm outside the left wall | it loads the reader. Price: no pictures while the pipetting robot is down. The second reader (Tecan) stands on a shelf and depends only on the arm |
| 13 | Keep cold machines away from warm, wet air: frost | ours | freezer gate beside the warm Cytomat: **watch this** |
| 14 | Leave room to grow | ours | door third of the room, spare rack bay |

## Layout F against layout E

Distance the arm travels, best rail positions, from `compare.py` (`measured` in the model; both ways where the job returns).

| Job | Rail before | Rail now | Up and down before | Now |
|---|---|---|---|---|
| Incubator, centrifuge, incubator | 2320 mm | 400 mm | 2118 mm | 1718 mm |
| Incubator, STARlet, incubator | 4160 mm | 1680 mm | 3004 mm | 2204 mm |
| STARlet, reader, STARlet | 6960 mm | none | 2608 mm | none |
| STARlet, sealer, freezer | 1600 mm | 1360 mm | 1388 mm | 368 mm, but one turn more |
| Empty tubes, capper, STARlet, capper | 760 mm | 760 mm | 745 mm | 805 mm |

Not checked: the STARlet gripper's own path to the reader (only its published reach and height band), and the reader's tray
height, which no maker's document gives (measured in pictures since: 189 mm, see below). The freezer gate's shape beyond the flyer drawing is also unknown.

## Hand-over places that were wrong (2026-12-27)

The 3D models in `src/plr_models` gave better places than the room files `src/cell/rooms/f.json` and `g.json` had. In the simulated lab the machines are moved, so that the arm's checked ways stay.

| Machine | Room file | Better | Source |
|---|---|---|---|
| MicroSpin | plate 95 mm behind the front, 245 high | 130 and 252 | `measured`, `microspin.md` §5 |
| Both Cytomats | station 66.5 mm to the side | 252.5 from the left, seen from the people's door | `published`, `cytomat.md` §5 |
| Cytation 5 | seat 116 above the shelf, middle of the machine | 189, and 28 mm right of the middle | `measured`, `plate-reader.md` §5 |
| Tecan | seat 100 above the shelf | 60.5 | `measured`, `later-machines.md` |
| BenchCel | line of plates 102 behind the front | 61.5 | `measured`, `later-machines.md` |
| Sealer | seat 80 | 78.3 bare, 109 on adapter B for a flat plate | `measured` / `estimate`, `plate-sealer.md` §5 |

Rule 6, people's doors: Cytomat and freezer doors need about 490 mm in front. The room gives 60 and 130 mm. Open.

## Layout G (main) against layout F (second)

F: picture reader beside the STARlet, loaded by its gripper. G: both readers on shelves, served by the arm, and two plate
spots at the STARlet. From `compare.py` (`measured` in the model). Distances and counts, not times.

| Job | Rail, G / F (mm) | Up and down, G / F (mm) | Arm moves, G / F | of these turns, G / F | STARlet moves the plate itself, G / F |
|---|---|---|---|---|---|
| new sample plate: picture, then waste | 1480 / 1720 | 1397 / 588 | 3 / 1 | 1 / 0 | 1 / 2 |
| plate from incubator: picture, and back | 0 / 1680 | 396 / 2204 | 2 / 4 | 0 / 2 | 0 / 2 |
| plate from robot: Tecan, then waste | 1480 / 1640 | 565 / 588 | 2 / 2 | 0 / 0 | 1 / 1 |
| incubator, robot, incubator | 1760 / 1680 | 2008 / 2204 | 4 / 4 | 2 / 2 | 2 / 2 |
| incubator, centrifuge, incubator | 400 / 400 | 1718 / 1718 | 4 / 4 | 2 / 2 | 0 / 0 |
| tips to the robot | 40 / 1120 | 675 / 508 | 1 / 1 | 0 / 0 | 1 / 1 |

G keeps the STARlet freer and is far shorter for plates that come straight from the incubator. F needs fewer arm moves for a
plate the STARlet has just filled. The first timed test must use both, with several plates at once.
