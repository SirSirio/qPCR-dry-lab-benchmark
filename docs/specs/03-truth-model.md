# Spec — The hidden truth model (Phase 2)

Written 2026-12-19 with Sirio. Implements Phase 2 of `docs/DECISIONS.md` ("`truth.py`,
deterministic physics — yield vs temperature and Mg²⁺ plotted; optimum where the literature
says"). It replaces the design of `docs/PLAN.md` Task 3 where the two disagree; §8 lists every
change and why. Noise (Phase 3), the layout validator and the experiment API (Phase 4) are out
of scope.

## 1. Purpose — the experiment being simulated

**The story, in one sentence (the one to defend):** an agent develops a SYBR Green qPCR assay
that counts pUC19 plasmid copies through the plasmid's ampicillin-resistance gene (*bla*). It
starts from two candidate primer pairs and must find the conditions that give the strongest
clean signal, as a scientist does before an assay can be used. One candidate hides a
primer-dimer trap that only the melt curve and the no-template control reveal.

Why this is a real job:

- **Counting a plasmid by qPCR through its backbone** is routine (plasmid copy number, residual
  plasmid DNA in a product). The backbone is the same in every pUC-based construct, whatever
  was cloned into it, so one backbone assay serves them all. *bla* is pUC19's backbone marker
  gene.
- **Assay development** before use is standard practice and what the MIQE guidelines (the
  qPCR reporting standard) expect: order two or three candidate primer pairs, run an
  annealing-temperature gradient and a Mg²⁺ series, check that the no-template control (NTC)
  stays dark and the melt curve shows one peak, then pick the pair and conditions.
- **Ordering more than one candidate pair** is normal because some fail; choosing between
  them is part of the job, and `primer_pair` is one of the agent's six knobs.

Not simulated: cloning, colony screening, sequencing a clone. (Considered with Sirio
2026-12-19: checking a clone is colony PCR + gel + Sanger sequencing, a different game with
different knobs and scoring.)

## 2. Template and primer pairs

**Template:** pUC19, 2686 bp, NEB's sequence, stored in `data/pUC19.fasta` (provenance in
`data/README.md`). Never downloaded at run time.

**The two candidates**, both inside *bla* (NEB: `complement(1626..2486)`), both meeting
ordinary qPCR design rules (18–24 nt, GC 40–60 %, Tm within 1 °C of each other, a 70–150 bp
product, one perfect binding site each). `bla-1673` also has a G or C in its last two bases
(a "GC clamp"); `bla-1778`'s reverse primer ends in `…AAA`, a second, minor flaw a primer
designer would flag:

| Name | Forward 5′→3′ | Reverse 5′→3′ | Product | How it was found |
|---|---|---|---|---|
| `bla-1673` | `TTCGTTCATCCATAGTTGCC` (20 nt, GC 45 %) | `TTGCTGATAAATCTGGAGCC` (20 nt, GC 45 %) | 129 bp, 1673..1801 | Primer3's top-ranked pair in *bla* with qPCR settings (penalty 0.30) |
| `bla-1778` | `CACCGGCTCCAGATTTATC` (19 nt, GC 52.6 %) | `TGGATGGAGGCGGATAAA` (18 nt, GC 50 %) | 88 bp, 1778..1865 | Search of pUC19 for matched-Tm pairs whose 3′ ends pair with each other |

Measured with primer3-py 2.4.0, standard buffer (§3.1), 1.5 mM Mg²⁺, 250 nM primer:

| | Limiting Tm | 3′-end dimer ΔG (more stable orientation) | Any-position heterodimer ΔG |
|---|---|---|---|
| `bla-1673` | 57.35 °C | −1.91 kcal/mol | −2.16 kcal/mol |
| `bla-1778` | 57.31 °C | −8.27 kcal/mol | −11.01 kcal/mol |

`bla-1778`'s 3′-end ΔG sits near the −9 kcal/mol where design guides start warning: a real,
plausible "bad candidate", not a cartoon. Names are by product start position, as labs often
name assays, so **the names do not say which pair is the trap.** The label "clean"/"dimer"
lives only inside the hidden `truth.py`. An agent that computes the 3′ dimer itself from the
sequences (which a real scientist has; they ordered them) is showing expert skill, and that is
allowed.

Off-target binding, checked by scanning both strands of pUC19 (excluding each primer's own
site): every primer's strongest off-target site holds only below ~31 °C. That alone does not
rule mispriming out (§3.5 argues dimers form above their Tm too). **Numbers do:** a misprime
needs a template molecule, and a well holds ~100 of them; a dimer needs a partner primer, and
a well holds ~3.8 × 10¹² of them. At the same binding strength mispriming is ~10¹⁰ times
rarer, so on pure plasmid it is negligible and the model has no mispriming term (§8, D4).

## 3. The physics

Everything below is deterministic: same input, same output (`docs/DECISIONS.md`, "Why 2 is
split from 3").

### 3.1 Buffer

Every primer3 call passes exactly `mv_conc=50.0` (mM K⁺/Na⁺), `dv_conc=` the well's Mg²⁺ (mM),
`dntp_conc=0.8` (mM, **the sum of all four dNTPs**: 0.2 mM each), `dna_conc=` the well's primer
concentration (nM). Nothing else (no DMSO, no formamide); primer3's default Tm and salt methods.

### 3.2 Primer melting temperature

`Tm = min(Tm_forward, Tm_reverse)` from `primer3.calc_tm`: the limiting primer. It rises with
Mg²⁺ (clean pair: 51.91 °C at 0.5 mM → 57.35 at 1.5 → 60.22 at 4.0) and with primer
concentration (56.05 °C at 100 nM, 57.35 at 250, 58.34 at 500, at 1.5 mM Mg²⁺). That is where
the temperature × magnesium × primer-amount interaction comes from.

### 3.3 Polymerase activity (magnesium)

dNTPs bind Mg²⁺ one-to-one, so the polymerase sees **free** Mg²⁺:
`free = max(mg_mM − 0.8, 0)`. Activity rises with free Mg²⁺ and is mildly inhibited by excess,
normalised to 1 at its peak:

```
g(f) = f / (f + MG_HALF_FREE_MM) * exp(-f / MG_INHIBIT_MM)
polymerase_activity(mg) = g(free) / g(f_peak),   f_peak = (-K + sqrt(K² + 4·K·I)) / 2
```

### 3.4 Priming efficiency per cycle

```
efficiency = sigmoid(-(Ta - Tm - TA_OFFSET_C) / TA_WIDTH_C) * polymerase_activity(mg)
```

In [0, 1]: near 1 below Tm, falling off a few degrees above it. 0 when `primer_nM == 0`.

### 3.5 Primer dimers: a rate, not a melting point

A primer dimer starts when the two primers' 3′ ends touch briefly and the polymerase extends
them. The resulting short product contains both primer sites and then multiplies like any
product. So the model uses the **3′-end** duplex (`primer3.calc_end_stability`, both
orientations, the more stable one), not the strongest pairing anywhere, and a **rate**:

```
occupancy(Ta) = K·c / (1 + K·c),  K = exp(-(dH - T·dS) / (R·T)),  T = Ta + 273.15 K,  c = primer_nM·1e-9 M
seeds_per_cycle = DIMER_RATE * primer_molecules * occupancy(Ta)
primer_molecules = primer_nM·1e-9 · REACTION_UL·1e-6 · 6.02214076e23
```

`dH`, `dS` from the end-stability result (cal/mol, cal/(mol·K)); R = 1.98720425864083
cal/(mol·K). Dimers therefore rise as Ta falls, as Mg²⁺ rises (stabler duplex) and roughly with
the **square** of primer concentration — the real levers. The dimer product amplifies with the
same `efficiency` as the true product (same primer sites).

### 3.6 Cq and the melt curve

True product: `N_t(c) = N0·(1+E)^c`. Dimer product, seeded every cycle:
`N_d(c) = (s/E)·((1+E)^c − 1)`. Fluorescence (SYBR Green) sees both. Cq is where the total
crosses `THRESHOLD_COPIES`:

```
a  = s / E
Cq = ln((THRESHOLD_COPIES + a) / (N0 + a)) / ln(1 + E)
dimer_share = (THRESHOLD_COPIES - N0·(1+E)^Cq) / THRESHOLD_COPIES
```

If `E == 0`, or `N0 + a == 0`, or `Cq > cycles`: the well never crosses. It reports
`cq = cycles` and `melt = "none"` ("undetermined"). Otherwise the melt curve shows what
dominated the product: `"clean"` if `dimer_share < 0.10`, `"dimer"` if `> 0.90`, else `"mixed"`.

This one mechanism gives: a NTC that lights up within 40 cycles only for the dimer-prone pair
(any pair's NTC can show a very late dimer signal if run longer, or with much more primer: the
clean pair's lights at ~41.7 cycles at its optimum, as in real labs); dimers that win
at low template and hide at high template; a melt curve that turns "mixed" as Ta drops.

## 4. Constants

**Five hand-tuned constants** (Sirio, 2026-12-19: "about four" plus one, accepted), at the top
of `truth.py`, a comment each; nothing else in the file is tunable:

| Constant | Value | Meaning |
|---|---|---|
| `TA_OFFSET_C` | 4.5 | Ta − Tm at which priming efficiency is half |
| `TA_WIDTH_C` | 1.5 | how sharply efficiency falls as Ta rises past that |
| `MG_HALF_FREE_MM` | 0.1 | free Mg²⁺ at which the polymerase reaches half activity |
| `MG_INHIBIT_MM` | 9.0 | how gently excess free Mg²⁺ slows the polymerase |
| `DIMER_RATE` | 1e-8 | chance a 3′-paired primer duplex is extended into a dimer, per cycle |

**Fixed by definition, not tuned:** `MV_MM = 50.0`, `DNTP_TOTAL_MM = 0.8`,
`REACTION_UL = 25.0` (as `docs/PLAN.md` Task 6 pipettes), `THRESHOLD_COPIES = 1e11` (100
copies at E = 1 cross at ~30 cycles, a typical SYBR assay), `CLEAN_MAX_DIMER_SHARE = 0.10`,
`DIMER_MIN_SHARE = 0.90`.

## 5. What "the best conditions" means

A scientist's rule after a gradient: **the warmest annealing temperature that still gives the
lowest Cq with one melt peak and a dark NTC** (warmer = more specific). `true_optimum(pair)`
applies it at `template_copies = 100`, `cycles = 40`, over the grid Ta 48.0–72.0 step 0.5,
Mg²⁺ 0.5–6.0 step 0.05, and primer amount 50, 100, 150, 200, 250, 300, 400, 500, 600, 800,
1000 nM (the answer names all three, Sirio's decision 2026-12-19, D11):

1. Keep grid points where the 100-copy well's melt is `"clean"` **and** the NTC at the same
   (Ta, Mg²⁺) reports `"none"`, both judged at `REFERENCE_CYCLES = 40` ("dark" means no signal
   within 40 cycles).
2. Among them find the minimum Cq.
3. Of the points within `ROBUST_CQ_TOL = 0.25` cycles of it, take the highest Ta; ties → the
   least primer, then the lowest Mg²⁺.

Computed by `true_optimum` (2026-12-19):

| Pair | Optimum Ta | Mg²⁺ | Primer | Cq | Limiting Tm there |
|---|---|---|---|---|---|
| `bla-1673` (clean) | 56.0 °C | 1.65 mM | 400 nM | 30.13 | 58.36 °C (2.4 °C above Ta) |
| `bla-1778` (dimer) | 55.5 °C | 1.70 mM | 50 nM | 31.24 | 55.16 °C |

**Less primer rescues the dimer pair**: dimer formation grows roughly with the square of the
primer amount, so at 50 nM its no-template control stays dark at ordinary temperatures. That is
the textbook fix for primer dimers. It still trails the clean pair by ~1.1 cycles. With primer
fixed at 250 nM it would have to run at 60.0 °C (Cq 33.47). The clean pair remains the right
call.

## 6. Calibration targets (they become tests)

From `docs/DECISIONS.md` ("Calibration targets from the literature") and ordinary qPCR
practice:

1. Clean pair optimum: Mg²⁺ in 1.5–2.0 mM; Ta 1–5 °C below the limiting Tm at that Mg²⁺.
2. Clean pair NTC undetermined at every Ta in the block (Mg²⁺ 1.0, 1.75, 3.0, 6.0).
3. Dimer pair NTC lights up below 35 cycles at Ta 52 °C (Mg²⁺ 1.75, 250 nM).
4. Dimer pair, 100 copies: melt `"mixed"` or `"dimer"` at 50 °C, `"clean"` at 58 °C;
   10 000 copies: `"clean"` at 50 °C (high template hides the trap).
5. Standard curve: a tenfold template step shifts Cq by 3.2–3.5 cycles at the clean optimum
   (90–110 % efficiency is MIQE's acceptance band).
6. Mg²⁺ at the clean optimum's Ta: 0.5 mM undetermined; 1.0 mM ≥ 3 cycles later than the
   optimum; 3.0 mM within 3 cycles of it.
7. Too warm: clean pair, 100 copies, Ta 66 °C undetermined.
8. Less primer, fewer dimers: dimer pair NTC Cq at Ta 54 °C rises as primer goes 500 → 250 →
   100 nM.
9. Dimer pair: rescued by the least primer (50 nM); its optimum still ≥ 0.5 cycles later than
   the clean pair's; at its optimum but 250 nM primer it fails.

## 7. What Sirio sees at the end

`.venv\Scripts\python.exe -m src.lab.truth_plot` writes to `out/truth/`:

- `cq_map_bla-1673.png`, `cq_map_bla-1778.png`: Cq over annealing temperature × Mg²⁺ at that
  pair's best primer amount, 100 copies, 40 cycles; points that fail (melt not clean, or NTC lit) hatched; the optimum
  starred.
- `ta_curves.png`: Cq against Ta at 1.75 mM Mg²⁺ for both pairs: 100 copies, 10 000 copies and
  the NTC.

Looked at together with Sirio; this is the phase's success criterion.

## 8. Decisions and changes from `docs/PLAN.md` Task 3

Taken on 2026-12-19; those marked "while building" were settled during implementation.

| # | Decision | Alternatives rejected, and why |
|---|---|---|
| D1 | Story: qPCR assay development counting pUC19 through *bla* | Counting an inserted gene (an insert sequence to choose and defend, nothing gained); a clone-checking game (different benchmark) |
| D2 | Clean pair from Primer3 with qPCR settings inside *bla*, replacing the M13 primers | M13 (sequencing primers, Tm 5.6 °C apart, 17 nt, Tm 52 °C: not a qPCR assay). Sirio first chose "keep M13", then reversed after the expert review |
| D3 | Dimer-prone pair found in the real template, replacing the 3′-tailed M13 pair | The tailed pair's 3′ tails do not match pUC19 (template reads GAATTC… there), so a real lab would get no product; a longer tail (still unmatched) |
| D4 | No mispriming term | A hand-made low-Ta penalty (chosen first). Measured instead: a misprime needs one of ~100 template molecules, a dimer one of ~3.8 × 10¹² partner primers, so at equal binding strength mispriming is ~10¹⁰ times rarer (§2); a penalty would be invented, not physics |
| D5 | Dimers from 3′-end stability as a rate (§3.5) | `PLAN.md`'s sigmoid on the heterodimer Tm: dimer Tm 40 °C is below the 48 °C block floor, so dimers would vanish; real dimers form above their Tm by extension of brief contacts |
| D6 | `dntp_conc = 0.8` | `PLAN.md`'s 0.2: primer3 reads it as the *total* of four dNTPs, so 0.2 means 50 µM each, not a standard mix |
| D7 | Free-Mg²⁺ polymerase term (§3.3) | `PLAN.md`'s Gaussian: with any width that keeps 3 mM working it leaves 0.5 mM working too; free Mg²⁺ explains why low Mg²⁺ kills a PCR |
| D8 | "Best" = warmest Ta within 0.25 cycles of the lowest clean Cq with a dark NTC | Plain minimum Cq: on the clean pair's flat plateau it is the block floor, not what a scientist would pick |
| D9 | Neutral pair names `bla-1673`, `bla-1778`; sequences in a public module | `PLAN.md`'s `"clean"`/`"dimer"` names, visible to the agent, give the answer away; sequences hidden would stop the textbook strategy from predicting Tm (`docs/OVERVIEW.md`) — while building |
| D10 | `true_optimum` returns an `Optimum(annealing_temp_c, mg_mM, primer_nM, cq)` | `PLAN.md`'s bare tuple: Phase 5 needs the Cq to score regret in cycles (§10) — while building |
| D11 | The answer includes the primer amount; the optimum searches it | Primer fixed at 250 nM: a scientist who lowers the primer to beat dimers would earn nothing for it |

## 9. Known limits (say these out loud)

- Efficiency vs temperature is an empirical curve with tuned constants, not kinetics.
- One dimer species; no hairpins, no non-specific products, no primer depletion, no plateau
  phase beyond the threshold.
- The template is pure plasmid. A real sample (bacterial DNA, a product) would add background
  DNA and with it real mispriming sites.
- Tm uses primer3's defaults (SantaLucia 1998 nearest-neighbour; its default salt correction).
  Owczarzy 2008 is often preferred for Mg²⁺; kept default for consistency with how Primer3
  designed the clean pair.
- No wet-lab validation; the calibration targets are literature and lab rules of thumb.

## 10. What this changes for later phases

- **Phase 4 (recipe):** valid `primer_pair` values are `tuple(PRIMER_PAIRS)` from
  `src/lab/primers.py` (public), not the literal `("clean", "dimer")`.
- **Phase 4 (`submit_answer`):** the answer names the primer pair, Ta, Mg²⁺ **and primer
  amount**; choosing the pair is part of the job.
- **Phase 5 (scoring):** score regret in **cycles** (true Cq at the agent's answer minus the
  best clean Cq, with a failed NTC or unclean melt scored as undetermined, both judged at 40
  cycles as in §5), not as distance in
  (Ta, Mg²⁺): the clean pair's optimum sits on a plateau where distance punishes equally good
  answers.
- **Phase 3 (noise):** consumes `WellTruth.cq` and `.melt`; `WellTruth.dimer_fraction` is now
  `dimer_share`.
