# Glossary

Terms used in this project, defined once. Lab terms first, then software.

## PCR and qPCR

**PCR** — Polymerase chain reaction. Repeated heating and cooling cycles that copy a
chosen stretch of DNA exponentially. Each cycle: melt the DNA apart, let short
synthetic primers bind to the edges of the target, let the polymerase extend them.

**Primer** — A short synthetic single strand of DNA (~20 bases) that marks where
copying starts. A pair of them brackets the target.

**Annealing temperature (Ta)** — The temperature at the step where primers bind. The
single most important setting. Too high, the primers do not bind and nothing amplifies.
Too low, they bind in the wrong places and to each other.

**Tm** — The melting temperature of a primer: where half of it is bound to its target.
Annealing temperature is normally set a few degrees below it.

**Nearest-neighbour thermodynamics** — The standard way to calculate Tm from a sequence.
Each adjacent base pair step contributes a measured enthalpy and entropy; you add them
along the sequence. The constants come from DNA melting experiments, not from a fitted
model.

**Mg²⁺ (magnesium)** — A required cofactor for the polymerase, and the second thing you
optimise. It also **stabilises DNA duplexes, which raises Tm** — hence the interaction
between magnesium and annealing temperature. Typical working range 1.5–4 mM.

**Primer dimer** — Two primers binding each other instead of the template, and being
copied. Produces signal that looks like success but contains no target. Shows up in the
no-template control and as an extra melt peak.

**Specificity** — Whether what you amplified is the thing you wanted. Distinct from
yield, and frequently in tension with it.

**qPCR** — Quantitative, or real-time, PCR. A fluorescent dye or probe makes the
reaction glow as product accumulates, and the machine reads every cycle. One machine is
both thermocycler and reader.

**Cq** (also Ct) — The cycle number at which fluorescence crosses a detection threshold.
**Lower Cq = more product earlier = better.** It is a logarithmic measure: one cycle of
difference is roughly a doubling.

**Melt curve** — After cycling, the machine slowly heats the plate and watches
fluorescence fall as products come apart. A single sharp peak means a single product;
extra peaks mean dimers or non-specific product. This is how specificity is measured
without running a gel.

**NTC** — No-template control. A well with everything except the DNA you are trying to
copy. If it lights up, you have contamination or primer dimers. Non-negotiable in a
real run.

**Amplification efficiency** — How close each cycle comes to a true doubling,
calculated from a dilution series. Acceptable is roughly 90–110 % with R² ≥ 0.99. The
real quality metric, as opposed to raw yield.

**Standard curve** — A serial dilution of known template, used to get efficiency.

**Technical vs independent replicate** — Same tube read twice is a technical replicate;
fresh dilutions, ideally another day, is independent. Only the latter is real
confirmation.

**Gradient block** — A thermocycler whose temperature varies across the block, so one
plate can test eight annealing temperatures at once. It varies **by row**, which is why
the agent's layout sets temperature per row.

**MIQE** — Published minimum-information guidelines for reporting qPCR experiments. The
reference for what rigour looks like here.

## Experimental design

**DoE** — Design of experiments. Choosing which combinations to run, rather than varying
one thing at a time (which misses interactions).

**Factorial / response-surface design** — Varying several factors together, and fitting
a surface to the result. Box-Behnken and central composite are two standard layouts.

**Winner's curse / regression to the mean** — With noise, the best-looking results in a
screen are partly lucky, so their measured value overstates the truth. The reason you
reserve budget for confirmation, and the central trap of this project.

**Regret** — In optimisation, the gap between the answer you gave and the true best
answer. The headline score here.

**Bayesian optimisation** — Fit a model (usually a Gaussian process) to the measurements
so far, then test wherever improvement is most likely. The strong non-LLM baseline.

## Lab automation

**Liquid handler** — The pipetting robot. Moves liquid between troughs, tubes, plates.

**Deck** — Its working surface. On a Tecan it is a grid of **rails** carrying
**carriers**; on an Opentrons it is numbered slots.

**Labware** — Anything that holds liquid or tips: plates, tip racks, troughs, tubes.

**Carrier** — A holder that sits on the deck and takes labware.

**Internal gripper** — A plate-moving arm inside the liquid handler (Hamilton's
**iSWAP**, Tecan's **RoMa**). Reaches the deck and whatever is docked at its edge. What
this project uses.

**Workcell** — A set of instruments integrated so plates move between them without a
human.

**Scheduler / orchestrator** — Software deciding which machine does what, when, and
handling contention and recovery. Separate from drivers. **Orca** is the open-source
Python one; it sits on top of PyLabRobot.

**Driver** — Code that speaks a specific instrument's language.

**Chatterbox backend** — A PyLabRobot backend that prints commands instead of sending
them. Useful for simulation; produces no measurement results.

**PyLabRobot resource** — Its model of a physical object (deck, plate, tip rack, well)
with a position and a size. State like "how much liquid is in this well" is tracked
here.

**LiHa / RoMa / MCA** — Tecan's pipetting arm, gripper arm and multi-channel head.

**iSWAP** — Hamilton's internal plate gripper.

## This project's own terms

**truth.py** — The hidden physics module. Computes what a reaction would really do.
Never imported by the agent.

**Layout** — A full 96-well specification: one recipe per well, passed to `run_plate`.

**Recipe** — One well's settings: annealing temperature, Mg²⁺, primer pair, primer
concentration, template copies, cycles.

**Arm** (in scoring) — One contestant: an agent version, or a baseline. Borrowed from
clinical-trial usage, nothing to do with robot arms.

**Level** — How hard a run is, chosen when it starts (plan 12). 1: develop the assay. 2: develop,
validate with a standard curve, measure six unknown samples. 3: as 2, with one sample carrying a
PCR inhibitor. The agent is told the task, never whether it plays 2 or 3.

**Lock** — At levels 2–3, `submit-answer` fixes the assay condition (pair, Ta, Mg²⁺, primer
amount); every later plate must use it, and the samples are released.

## Measuring samples (plan 12)

**Standard curve** — Cq plotted against log10 of known copy numbers (a dilution series of the
plasmid). A straight line; its slope says how efficient the PCR is (−3.32 cycles per tenfold step
is 100 %). Unknown samples are read off it.

**Efficiency (from the slope)** — 10^(−1/slope) − 1. 90–110 % is the usual acceptance range.

**Limit of detection (LOD)** — The fewest copies a well can hold and still be detected reliably
(95 % of wells). Near one copy the limit is set by chance: a well asked for 3 copies gets none 5 %
of the time (Poisson sampling).

**Poisson sampling** — Molecules land in a well by chance: asked for λ copies, a well gets k with
probability λᵏe^(−λ)/k!. Negligible at thousands of copies, dominant below ~20.

**PCR inhibitor** — A substance left over from DNA extraction (humic acid, heparin, ethanol...)
that slows the polymerase, so the Cq comes late and the sample reads low. Diluting the sample
dilutes the inhibitor: a tenfold dilution that moves Cq by much less than the slope gives it away.

**Spike** — A known amount of plasmid added to a sample well; if it comes out late, the sample
inhibits the PCR.

**Interval score** — The scoring rule for a stated 95 % range (Gneiting & Raftery 2007): the
range's width plus 40× how far the truth falls outside it, on log10 copies. Lower is better; it
rewards a range that is as narrow as the data allow and no narrower.

**Copies per µL of sample** — The unit of a sample report: copies in the well × dilution ÷ 2 µL.
