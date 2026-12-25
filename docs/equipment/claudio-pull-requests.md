# Claudio's PyLabRobot pull requests

All 35 pull requests that [c-reiter](https://github.com/c-reiter) opened on
[PyLabRobot](https://github.com/PyLabRobot/pylabrobot), as of 2026-12-25, with what they say about each
machine. "Merged" means the code is in PyLabRobot; "open" and "closed" mean it is not, at least not from
that pull request.

## What we can use, by machine

### Bio-Rad CFX Opus 96 (qPCR)

- Talks over USB, without Bio-Rad's CFX Maestro software. Class: `pylabrobot.biorad.CFXOpus`.
- Commands: open and close the lid, start, pause, resume and cancel a protocol, read the status, download
  plate reads.
- Run on a real CFX Opus 96: setup, lid, protocols with plate reads, pause, cancel, and a 30 s cable
  unplug in the middle of a run. Not proven: clearing a real fault.
- No melt curves yet. Open, waiting for review. ([#1731](https://github.com/PyLabRobot/pylabrobot/pull/1731))

### HighRes MicroSpin (centrifuge)

- Talks plain text over the network (TCP port 1000). Class: `pylabrobot.legacy.centrifuge.MicroSpin`.
- Comes with `MicroSpinMockServer`, which acts like the machine, including its habit of hanging at very
  low speed. Good for practising error recovery.
- The description says the spin had not been run by this code. A later comment reports a full run on the
  real unit: 300 g for 5 s. ([#1047](https://github.com/PyLabRobot/pylabrobot/pull/1047))

### Agilent BenchCel 4R (plate stacker)

- Four stacks of plates; only the end plate of a stack can be reached (last in, first out).
- Talks binary messages over the network (TCP port 7612), worked out from recorded traffic and live tests.
- "Downstack" takes a plate out of a stack, "upstack" puts one back. The hand-over point must be taught on
  the machine first.
- Current class: `pylabrobot.agilent.benchcel.BenchCel4R` ([#1143](https://github.com/PyLabRobot/pylabrobot/pull/1143)). The first version, with a mock
  server, was closed in its favour ([#1109](https://github.com/PyLabRobot/pylabrobot/pull/1109)).

### Labcyte Echo 525 (acoustic dispenser)

- Moves liquid in steps of 25 nL, without tips. Uses SOAP messages over HTTP.
- Not one of the 35 below: it was merged into another contributor's fork
  ([alexjamesgodfrey/pylabrobot#5](https://github.com/alexjamesgodfrey/pylabrobot/pull/5)), on top of the open
  Echo pull request [#1001](https://github.com/PyLabRobot/pylabrobot/pull/1001).
- `EchoMockServer` replays answers recorded from a physical Echo 525.

### BMG CLARIOstar Plus (plate reader)

- Adds the newer 2.x firmware, with a simulator and a notebook. Readers on firmware 1.x are already
  supported in PyLabRobot.
- Fluorescence, luminescence, spectra and gain adjustment have never been run on a real reader. Open draft.
  ([#1743](https://github.com/PyLabRobot/pylabrobot/pull/1743))

### BioTek Cytation 5 (plate reader and microscope)

- Merged: connection through a COM port, clearer errors, shaking fixes, heater settings, more optical
  options, camera fixes.
- Open: tray tracking, microscope setup, image and laser autofocus, time-resolved fluorescence.
- Tested with mocks and recorded replies only. A larger draft sits in his
  [own fork](https://github.com/c-reiter/pylabrobot/pull/2).

### Thermo Cytomat 10 and Cytomat 2 LiN (incubators)

- Adds both models and corrects how the C425 finds a shelf. The C425-LiN still needs a hardware check.
  No hardware was operated. ([#1739](https://github.com/PyLabRobot/pylabrobot/pull/1739))

### Inheco ODTC (thermocycler)

- A rework that shares its SiLA communication code with the Inheco SCILA incubator and adds a mock
  server. Closed without merging. ([#1144](https://github.com/PyLabRobot/pylabrobot/pull/1144))

### Hamilton STAR and HEPA fan

- STAR, all still open: safer parking of the plate gripper, matching replies to commands, remembering where
  a tip came from, and drawing the small arm.
- HEPA fan, merged: checks that the fan really answered.

### Shared parts

- **Stacks of plates:** plates can now sit inside each other by their true stacking height.
- **USB and serial:** lossless recordings, detecting short writes (merged); reopening a lost port (open).

## All 35 pull requests

| Number | State | Opened | Machine | Title |
|---|---|---|---|---|
| [#1756](https://github.com/PyLabRobot/pylabrobot/pull/1756) | open | 2026-12-12 | STAR | STAR: restore a known pick-up spot for a mounted tip after a restart |
| [#1755](https://github.com/PyLabRobot/pylabrobot/pull/1755) | merged | 2026-12-12 | SiLA communication (Inheco) | Record when the SiLA HTTP worker finishes receiving a callback |
| [#1754](https://github.com/PyLabRobot/pylabrobot/pull/1754) | open (draft) | 2026-12-12 | Cytation 5 | Add explicit, calibrated laser autofocus for Cytation 5 |
| [#1753](https://github.com/PyLabRobot/pylabrobot/pull/1753) | open (draft) | 2026-12-12 | Cytation 5 | Add bounded Cytation image autofocus, auto-exposure and overlapping tiles |
| [#1752](https://github.com/PyLabRobot/pylabrobot/pull/1752) | open (draft) | 2026-12-12 | Cytation 5 | Use the Cytation model and reported capabilities for microscope configuration |
| [#1751](https://github.com/PyLabRobot/pylabrobot/pull/1751) | open | 2026-12-12 | Cytation 5 | Track Cytation 5 tray state and handle plate geometry error 0x5B00 |
| [#1750](https://github.com/PyLabRobot/pylabrobot/pull/1750) | open (draft) | 2026-12-12 | Cytation 5 | Add capability-gated time-resolved fluorescence to Cytation 5 |
| [#1749](https://github.com/PyLabRobot/pylabrobot/pull/1749) | merged | 2026-12-12 | Cytation 5 | Read Cytation 5 heater resolution and gradient support from firmware |
| [#1748](https://github.com/PyLabRobot/pylabrobot/pull/1748) | merged | 2026-12-12 | Cytation 5 | Expose BioTek detector, read direction and monochromator options |
| [#1747](https://github.com/PyLabRobot/pylabrobot/pull/1747) | merged | 2026-12-12 | Cytation 5 | Report BioTek shaking startup failures and consume abort replies |
| [#1746](https://github.com/PyLabRobot/pylabrobot/pull/1746) | merged | 2026-12-12 | Cytation 5 | Allow Cytation 5 connections through an OS serial port |
| [#1745](https://github.com/PyLabRobot/pylabrobot/pull/1745) | merged | 2026-12-12 | Cytation 5 | Distinguish BioTek firmware errors from missing acknowledgements |
| [#1744](https://github.com/PyLabRobot/pylabrobot/pull/1744) | closed | 2026-12-12 | Cytation 5 | Use the RDOP22 frame and check replies for BioTek fluorescence |
| [#1743](https://github.com/PyLabRobot/pylabrobot/pull/1743) | open (draft) | 2026-12-12 | CLARIOstar Plus | Support CLARIOstar Plus firmware 2.x and share BMG protocol code |
| [#1742](https://github.com/PyLabRobot/pylabrobot/pull/1742) | merged | 2026-12-12 | Cytation 5 | Decode high-bit-depth Aravis frames and return camera buffers on failure |
| [#1741](https://github.com/PyLabRobot/pylabrobot/pull/1741) | open (draft) | 2026-12-12 | STAR | Model the small STAR X-arm using its reported width |
| [#1740](https://github.com/PyLabRobot/pylabrobot/pull/1740) | merged | 2026-12-12 | HEPA Fan | Check Hamilton HEPA fan acknowledgements and expose motor status |
| [#1739](https://github.com/PyLabRobot/pylabrobot/pull/1739) | merged | 2026-12-12 | Cytomat | Add Cytomat 10 and 2 LiN support and correct C425 addressing |
| [#1737](https://github.com/PyLabRobot/pylabrobot/pull/1737) | closed | 2026-12-12 | Cytation 5 | Encode BioTek luminescence integration time as one tick count |
| [#1736](https://github.com/PyLabRobot/pylabrobot/pull/1736) | open | 2026-12-12 | STAR | Fail pending Hamilton commands on read errors and route replies by ID |
| [#1735](https://github.com/PyLabRobot/pylabrobot/pull/1735) | open | 2026-12-12 | STAR | Check iSWAP jaw counters and close open jaws before parking |
| [#1734](https://github.com/PyLabRobot/pylabrobot/pull/1734) | open | 2026-12-12 | USB / serial communication | Reopen a lost serial port on the next operation |
| [#1733](https://github.com/PyLabRobot/pylabrobot/pull/1733) | merged | 2026-12-12 | USB / serial communication | Preserve binary frames in Serial captures and reject short writes |
| [#1732](https://github.com/PyLabRobot/pylabrobot/pull/1732) | closed | 2026-12-12 | USB / serial communication | USB reads should surface disconnects and recover from endpoint stalls |
| [#1731](https://github.com/PyLabRobot/pylabrobot/pull/1731) | open | 2026-12-12 | CFX Opus 96 | Add a Bio-Rad CFX Opus qPCR driver |
| [#1144](https://github.com/PyLabRobot/pylabrobot/pull/1144) | closed | 2026-07-02 | ODTC | Rework Inheco ODTC driver (builds on #1026): share SiLA-1 with SCILA, mock server + e2e tests |
| [#1143](https://github.com/PyLabRobot/pylabrobot/pull/1143) | merged | 2026-07-01 | BenchCel 4R | `BenchCel4R`: v1 Agilent BenchCel device on the `Stacker` capability |
| [#1142](https://github.com/PyLabRobot/pylabrobot/pull/1142) | merged | 2026-07-01 | BenchCel 4R | `StackerRetrieval`: v1 sequential-storage capability (shares `AutomatedRetrieval ` with `RandomAccessRetrieval `) |
| [#1120](https://github.com/PyLabRobot/pylabrobot/pull/1120) | merged | 2026-06-25 | Plates and stacks | docs: CHANGELOG entries for `Plate.stacking_z_height` (#1110) and `ResourceStack` nesting (#1112) |
| [#1119](https://github.com/PyLabRobot/pylabrobot/pull/1119) | closed | 2026-06-25 | BenchCel 4R | `Stacker`: sequential ("stacking access") storage capability |
| [#1112](https://github.com/PyLabRobot/pylabrobot/pull/1112) | merged | 2026-06-24 | Plates and stacks | `ResourceStack`: nest stacked plates by `Plate.stacking_z_height` |
| [#1110](https://github.com/PyLabRobot/pylabrobot/pull/1110) | merged | 2026-06-24 | Plates and stacks | `Plate`: add optional `stacking_z_height` parameter |
| [#1109](https://github.com/PyLabRobot/pylabrobot/pull/1109) | closed | 2026-06-23 | BenchCel 4R | Add Agilent BenchCel 4R storage backend |
| [#1103](https://github.com/PyLabRobot/pylabrobot/pull/1103) | merged | 2026-06-23 | MicroSpin | Add MicroSpin centrifuge docs |
| [#1047](https://github.com/PyLabRobot/pylabrobot/pull/1047) | merged | 2026-05-19 | MicroSpin | Add HighRes Biosolutions MicroSpin centrifuge backend |
