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
