# Sodium-cathode experimental confirmation protocol

**Purpose.** To decide whether one registered prediction (average voltage and reversible capacity) is confirmed. This is an
*experimental confirmation protocol*. Passing it says nothing about commercial readiness: rate, calendar life, full cells, cost
and safety are outside it.

**Status.** Written by the maintainers from common practice. **It has not been reviewed by an electrochemist and has not been used.**
Values marked † are the maintainers' choices and the first thing a reviewer should challenge. Anything you change must be written
down before the first cell is cycled.

## 1. Synthesis and phase purity

| Item | Requirement |
|---|---|
| Route | solid-state or sol-gel; precursors, ratios, Na excess, temperatures, dwell times and atmosphere reported |
| Diffraction | powder XRD, 10–80° 2θ (Cu Kα) or equivalent, with Rietveld refinement; R_wp and the CIF deposited |
| Phase purity | target phase ≥ 95 wt%†; every impurity named |
| Composition | ICP-OES: Na and metal ratios within ±3 %† of nominal |
| Structure | space group and lattice parameters compared with the registered input in `inputs.json.gz` |

## 2. Cell

| Item | Requirement |
|---|---|
| Electrode | active : conductive carbon : binder = 80 : 10 : 10 by mass†, on Al foil; loading 2–4 mg/cm²†, reported per cell |
| Cell | CR2032 half cell, Na metal counter electrode, glass-fibre separator |
| Electrolyte | 1 M NaPF₆ in EC:DEC (1:1 vol) with 5 % FEC†; volume and water content reported |
| Temperature | 25 ± 2 °C |
| Cells | ≥ 3 cells from each of ≥ 2 independent syntheses; **all** of them reported, with exclusions explained |

## 3. Cycling and evaluation

1. Rest for 12 h, then record the open-circuit voltage.
2. Cycle galvanostatically at **C/20** for 3 cycles, then at C/10 for ≥ 10 cycles. C is the theoretical capacity in the
   certificate. The upper cut-off is 0.2 V above the highest registered voltage and at most 4.5 V†.
3. **Average voltage** = ∫V dQ / ∫dQ, as the mean of the charge and the discharge value of cycle 2 at C/20. Report both, because
   their difference is the polarization the prediction does not contain. A GITT measurement is preferred where available.
4. **Reversible capacity** = discharge capacity of C/10 cycle 10.
5. Also report first-cycle efficiency, mean coulombic efficiency of cycles 2–10 and capacity retention at cycle 10.
6. **Uncertainty**: standard deviation over cells plus the instrument's calibration error, stated as a 95 % interval.

## 4. Acceptance: `labPolicyV1`, fixed in Lean before any result

| Gate | Rule |
|---|---|
| Phase | phase-pure by section 1 |
| Voltage | measured average inside [lowest model − 0.15 V, highest model + 0.15 V] |
| Capacity | ≥ 60 % of theoretical |
| Cycles | ≥ 10 |

The verdict is **confirmed**, **refuted**, or **inconclusive** when the 95 % interval crosses a limit. All three are published.

**Why 0.15 V?** It is a convention, not a derived constant. It is about the size of the best families' mean error against
Materials Project DFT, and larger than the polarization expected at C/20. It is *strict*, because DFT itself can miss measured sodium
voltages by about 0.5 V (NaCoPO₄ in [arXiv:2606.23725](https://arxiv.org/abs/2606.23725)). Most failures at this gate may therefore be
failures of the theory, which is what the test is for. The measured offset of our models is in `na-voltage-exp-v1`.

**Why 60 %?** Also a convention. It is low enough to allow for kinetics, which are not modelled, and high enough that the predicted
redox couple must actually be active. It does not indicate a good battery.

**Both thresholds need review by a materials scientist.** A change becomes `labPolicyV2`; version 1 is never edited.

## 5. Report

`lab/<candidate>.json` (see [VERIFY.md](VERIFY.md)) with a DOI or public notebook, raw cycler files, XRD data and CIF. Failed
syntheses count too: record them with `ttp-arena ledger add --kind lab_record`.

## Other domains

Each target has its own lab gates ([TARGETS.md](TARGETS.md)), and `ttp-arena actuate` prints the matching protocol. They are shorter
than this one and equally unreviewed.
