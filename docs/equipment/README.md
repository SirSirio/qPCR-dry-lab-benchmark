# Equipment library

Machines we could place in the virtual workcell. Snapshot of 2026-12-25, taken from PyLabRobot's own
[device registry](https://github.com/PyLabRobot/pylabrobot/blob/main/docs/_static/devices.json)
(commit `d176232`) and from the pull requests of [c-reiter](https://github.com/c-reiter) (Claudio).

- **First choice:** 10 machines from Claudio's pull requests.
- **Second choice:** 48 more machines that PyLabRobot supports today.
- **Later:** 33 machines whose support is basic or unfinished.

The same list, for code to read, is in [equipment.json](equipment.json). What each pull request does is in
[claudio-pull-requests.md](claudio-pull-requests.md).

## How to read the tables

**Support** is PyLabRobot's own rating of its driver for the real machine:

| Rating | Meaning |
|---|---|
| full | At least 90 % of the machine's functions, with documentation |
| mostly | Most functions; some known commands are missing |
| basic | Core functions only |
| wip | Unfinished, or never checked on a real machine |

**Without hardware** says what we can run on a laptop:

| Label | Meaning |
|---|---|
| simulator | Built into the driver; it keeps track of the machine's state |
| mock server | A small program that answers in the machine's own protocol, so the real driver code runs |
| print-only | A generic stand-in for that kind of machine: it prints the calls or returns dummy values |
| none | Nothing found; we would write a small stand-in ourselves |

**v1** is PyLabRobot's current design. **v0** machines still work but live under `pylabrobot.legacy`.

## 1. From Claudio's pull requests

| Machine | What it does | Evidence of a real machine | In PyLabRobot | Without hardware | 3D model |
|---|---|---|---|---|---|
| Bio-Rad CFX Opus 96 | qPCR | **Ran on it** ([#1731](https://github.com/PyLabRobot/pylabrobot/pull/1731)) | open pull request | print-only | no |
| HighRes MicroSpin | Plate centrifuge | **Ran on it**, including a 5 s spin at 300 g ([#1047](https://github.com/PyLabRobot/pylabrobot/pull/1047)) | yes, mostly, v0 | mock server | no |
| Agilent BenchCel 4R | Holds and feeds four stacks of plates | **Developed against one** ([#1109](https://github.com/PyLabRobot/pylabrobot/pull/1109)) | yes, mostly, v1 | print-only | no |
| Labcyte Echo 525 | Moves nanolitre drops with sound | **Data recorded from one** ([fork #5](https://github.com/alexjamesgodfrey/pylabrobot/pull/5)) | no; builds on open [#1001](https://github.com/PyLabRobot/pylabrobot/pull/1001) | mock server, in the fork | no |
| BMG CLARIOstar Plus | Plate reader: absorbance, fluorescence, luminescence | A recorded configuration; fluorescence and luminescence never run on a real reader ([#1743](https://github.com/PyLabRobot/pylabrobot/pull/1743)) | yes; firmware 2.x in an open pull request | simulator | **yes** |
| BioTek Cytation 5 | Plate reader and microscope | No hardware run reported (13 pull requests) | yes, full, v1 | print-only | no |
| Thermo Cytomat 10 and 2 LiN | Incubator with a plate shuttle | No hardware run reported ([#1739](https://github.com/PyLabRobot/pylabrobot/pull/1739)) | yes, mostly, v0 | print-only | no |
| Inheco ODTC | Thermocycler a robot can load | None reported by him ([#1144](https://github.com/PyLabRobot/pylabrobot/pull/1144), closed) | yes, wip, v1 | print-only | no |
| Hamilton STAR / STARlet | Liquid handler | No hardware run reported (4 pull requests) | yes, full | simulator | **yes** |
| Hamilton HEPA fan | Clean air over the deck | No hardware run reported ([#1740](https://github.com/PyLabRobot/pylabrobot/pull/1740)) | yes, full, v0 | print-only | no |

A pull request shows that he worked on a machine's code. It does not show that he owns the machine:
only the first four rows mention a real one. Ask him before relying on the list as his inventory.

**Worth knowing before choosing**

- **CFX Opus 96:** the new driver has no melt curves yet, and our qPCR experiment depends on them. Our
  hidden-physics model supplies them in the simulation, so this only matters for the real machine.
- **BenchCel 4R:** a full mock server exists in the closed #1109; it was not found in the main version.
- **Cytation 5:** its simulator is only the generic plate-reader stand-in. The CLARIOstar is the better
  reader to simulate.

## 2. Ready in PyLabRobot today

Rated full or mostly, with no request for hardware testing. Machines from section 1 are not repeated.

| Kind | Machine | Support | Without hardware | 3D model | Version |
|---|---|---|---|---|---|
| arm | [Brooks PreciseFlex](https://www.preciseflexrobots.com/lab-automation-applicable-products) | full | simulator | yes | v1 |
| arm | PAA KX2 | mostly | none | no | v1 |
| barcode scanner | [Keyence Barcode Scanner](https://www.keyence.com/products/barcode/) | full | none | no | v1 |
| barcode scanner | [Micronic RD235](https://www.micronic.com/products/code-reader/) | full | none | no | v1 |
| bulk dispenser | Fritz Gyger CERTUS FLEX | mostly | none | no | v1 |
| bulk dispenser | [Thermo Fisher Multidrop Combi](https://www.thermofisher.com/us/en/home/life-science/lab-equipment/multidrop-dispensers/models/multidrop-combi.html) | mostly | none | no | v0 |
| centrifuge | [Agilent VSpin](https://www.agilent.com/en/product/automated-liquid-handling/automated-microplate-management/microplate-centrifuge) | full | print-only | no | v1 |
| centrifuge loader | [Agilent VSpin Access2 Loader](https://www.agilent.com/en/product/automated-liquid-handling/automated-microplate-management/microplate-centrifuge) | full | print-only | no | v1 |
| decapper | [Azenta FluidX IntelliXcap 96](https://www.azenta.com/products/intellixcap-automated-screw-cap-decapper-recapper-96-format) | mostly | none | no | v1 |
| delidder | [HighRes Biosolutions LidValet](https://www.highres.com/lab-instruments/lid-management) | mostly | none | no | v1 |
| electroporator | [BTX Gemini X2](https://support.btxonline.com/hc/en-us/articles/6215664757907-Gemini-Twin-Wave-Electroporators-Manual-and-Quick-Start-guide) | mostly | none | no | v1 |
| heater shaker | [Hamilton Heater Shaker](https://www.hamiltoncompany.com/temperature-control/hamilton-heater-shaker) | full | print-only | no | v0 |
| heater shaker | [Opentrons Heater-Shaker Module](https://opentrons.com/products/heater-shaker-module) | full | print-only | no | v0 |
| heater shaker | [QInstruments BioShake](https://www.qinstruments.com/) | full | print-only | no | v1 |
| liquid handler | [Hamilton Nimbus](https://www.hamiltoncompany.com/microlab-nimbus) | mostly | print-only | no | v0 |
| liquid handler | [Hamilton Vantage](https://www.hamiltoncompany.com/microlab-vantage) | mostly | print-only | no | v0 |
| liquid handler | [Opentrons OT-2](https://opentrons.com/products/ot-2-robot) | mostly | simulator | no | v1 |
| peeler | [Azenta XPeel](https://www.azenta.com/products/automated-plate-seal-remover-formerly-xpeel) | full | none | no | v1 |
| plate reader | [Agilent (BioTek) Cytation 1](https://www.agilent.com/en/product/cell-analysis/cell-imaging-microscopy/cell-imaging-multimode-readers/biotek-cytation-1-cell-imaging-multimode-reader-1623200) | full | print-only | no | v1 |
| plate reader | [Agilent (BioTek) Synergy H1](https://www.agilent.com/en/product/microplate-instrumentation/microplate-readers/multimode-microplate-readers/biotek-synergy-h1-multimode-reader-1623193) | full | print-only | no | v1 |
| plate reader | [Agilent (BioTek) Synergy HT](https://www.agilent.com/en/product/microplate-instrumentation/microplate-readers/multimode-microplate-readers/biotek-synergy-ht-multi-mode-reader-1623194) | mostly | print-only | no | v1 |
| plate reader | [Byonoy Absorbance 96 Automate](https://byonoy.com/absorbance-automate/) | full | print-only | yes | v1 |
| plate reader | [Byonoy Luminescence 96](https://byonoy.com/luminescence-96/) | full | print-only | no | v1 |
| plate reader | [Byonoy Luminescence 96 Automate](https://byonoy.com/luminescence-96-automate/) | full | print-only | no | v1 |
| plate reader | [Molecular Devices SpectraMax 384 Plus](https://www.moleculardevices.com/products/microplate-readers/absorbance-readers) | full | print-only | no | v1 |
| plate reader | [Molecular Devices SpectraMax Gemini EM](https://www.moleculardevices.com/products/microplate-readers/fluorescence-readers/gemini-em-xps-readers) | mostly | print-only | no | v0 |
| plate reader | [Molecular Devices SpectraMax M5e](https://www.moleculardevices.com/products/microplate-readers/multi-mode-readers/spectramax-m-series-readers) | full | print-only | no | v1 |
| plate reader | [Tecan Infinite 200 PRO](https://lifesciences.tecan.com/plate_readers/infinite_200_pro) | mostly | print-only | no | v0 |
| plate reader | [Tecan Spark 20M](https://lifesciences.tecan.com/multimode-plate-reader) | mostly | print-only | no | v0 |
| plate washer | [Agilent (BioTek) EL405](https://www.agilent.com/en/product/microplate-instrumentation/automated-liquid-dispensing-handling/automated-microplate-washers-dispensers/biotek-elx405-select-deep-well-washer-1623269) | mostly | none | no | v0 |
| plate washer | [Agilent (BioTek) EL406](https://www.agilent.com/en/product/cell-analysis/microplate-automation-detection/microplate-washers-dispensers/biotek-el406-washer-dispenser-1623255) | mostly | none | no | v1 |
| pump | [Agrowtek Pump Array](https://www.agrowtek.com/index.php/products/dosing_systems/dosing-pumps/agrowdose-adi-digital-persitaltic-dosing-pumps-detail) | full | print-only | no | v1 |
| pump | [Cole Parmer Masterflex L/S](https://corporate.avantorsciences.com/us/en/bioprocess-solutions/fluid-management/masterflex-peristaltic-pumps/ls-series) | full | print-only | no | v1 |
| sealer | Agilent PlateLoc | mostly | none | no | v1 |
| sealer | [Azenta a4S](https://www.azenta.com/products/automated-roll-heat-sealer-formerly-a4s) | full | none | no | v1 |
| sealer | [KBiosystems Ultraseal](https://kbiosystems.com/) | mostly | none | no | v1 |
| storage | [HighRes Biosolutions SteriStore](https://www.highres.com/lab-instruments/sample-storage) | full | print-only | no | v1 |
| storage | [Inheco Incubator Shaker (MTP/DWP)](https://www.inheco.com/single-plate-incubator-shaker.html) | mostly | print-only | no | v0 |
| storage | [Inheco SCILA](https://www.inheco.com/scila-co2-4-position-cell-incubator.html) | mostly | print-only | no | v1 |
| storage | [Liconic STX series](https://liconic.com/products/stx.php) | mostly | print-only | no | v0 |
| storage | Thermo Fisher Heraeus Cytomat | full | print-only | no | v0 |
| temperature controller | [Hamilton Heater/Cooler](https://www.hamiltoncompany.com/temperature-control/hamilton-heater-cooler) | full | print-only | no | v0 |
| temperature controller | [Inheco CPAC](https://www.inheco.com/cpac.html) | full | print-only | no | v1 |
| temperature controller | [Opentrons Temperature Module](https://opentrons.com/products/temperature-module-gen2) | mostly | print-only | no | v0 |
| thermocycler | [Opentrons Thermocycler Module](https://opentrons.com/products/thermocycler-module-1) | full | print-only | no | v0 |
| thermocycler | [Thermo Fisher ATC](https://www.thermofisher.com/us/en/home/life-science/pcr/thermal-cyclers-realtime-instruments/thermal-cyclers/automated-thermal-cycler-atc.html) | full | print-only | no | v0 |
| thermocycler | [Thermo Fisher ProFlex](https://www.thermofisher.com/us/en/home/life-science/pcr/thermal-cyclers-realtime-instruments/thermal-cyclers/proflex-pcr-system.html) | full | print-only | no | v0 |
| tilter | [Hamilton Tilt Module](https://www.hamiltoncompany.com/other-robotics/188061) | full | print-only | no | v0 |

- **Robotic arm:** the Brooks PreciseFlex PF400 is the clear choice: simulator, 3D model and full support.
  The registry also lists the PF3400 as full, but the driver's own notes say it is still to be added.
- **Sealers and the peeler:** none has a simulator. The Hamilton sealer in our current twin is not in the
  registry; it runs on our own stand-in (`src/lab/instruments.py`).

## 3. Later: basic or unfinished

**Basic support:** UFACTORY xArm 6 (arm), Zebra DS2208 (barcode scanner), Opentrons Flex (liquid handler), Thermo Fisher KingFisher Flex (magnetic particle processor), Molecular Devices ImageXpress Pico (microscope), Revvity Celigo (microscope), Thermo Fisher NanoDrop 1000 (plate reader)

**Unfinished or untested:** Ziath DataPaq 2D rack scanners (Express, Mirage, Cube) (barcode scanner), Ziath Express rack scanner (direct) (barcode scanner), Formulatrix Mantis (bulk dispenser), Hettich ROTANTA 460 Robotic (centrifuge), Hettich SBS 300 R (centrifuge), Beckman Coulter CytoFLEX S (flow cytometer), Inheco Thermoshake (heater shaker), LI-COR Odyssey Classic (imager), Hamilton Prep (liquid handler), Tecan EVO (liquid handler), Thermo Fisher KingFisher Presto (magnetic particle processor), Molecular Devices ImageXpress Micro (microscope), Molecular Devices ImageXpress Nano (microscope), BMG Labtech VANTAstar (plate reader), Curiox HT2000 (plate washer), Thermo Fisher QuantStudio 5 (qPCR machine), Mettler Toledo MT-SICS scales and weigh modules (scale), Sartorius Entris II (scale), KBioscience KUBE (sealer), Thermo Fisher ALPS (sealer), BigBear Orbital Shaker (shaker), Cole Parmer GenoGrinder (shaker), HighRes Biosolutions AmbiStore (storage), HighRes Biosolutions TundraStore (storage), QInstruments ColdPlate (temperature controller), QInstruments Heatplate (temperature controller)

## Still missing

- **Sizes.** `size_mm` in `equipment.json` is filled for twelve machines, each with its source. Any
  other machine needs a manufacturer's figure before it goes into a container layout.
- **Where a robot hands over a plate** on each machine, needed to check that the arm can reach it.
  Corrected 2026-12-27. Published: Cytomat 2 LiN, bench version, 105 mm behind the rear, **214 mm** up, 252.5 mm from the left
  (654 mm is the under-bench version), Cytomat 5 and 10, freezer STX44, IntelliXcap 96. Measured in public pictures: MicroSpin,
  Cytation 5, Tecan Infinite, a4S sealer, BenchCel. All of them: `deep-dive/integration-3d.md` §4 and `deep-dive/layout-rules.md`.
- **Reach beats floor space.** The PF400 arm cannot use its linear rail in simulation, so every
  machine must stand within about 730 mm of it. That, not the container, sets the layout.
