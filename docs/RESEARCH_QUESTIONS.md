# Research questions: what is answered, what is open

Four questions the arena is meant to answer. Each has a method that was fixed before its result, the file that holds the
answer, and what is still missing. "Open" means no data, not a favourable guess.

## RQ1. Does a committee of model families reduce false positives, compared with one model?

* **Method.** On every locked benchmark, a threshold splits the reference values into good and bad rows. One model "selects" a
  row when its own prediction passes; a committee selects it only when every family passes. False-positive rate, precision and
  recall are compared, next to the rate that truly independent models would reach.
* **Answer.** [COMMITTEE.md](COMMITTEE.md), with the error correlation that limits it in [INDEPENDENCE.md](INDEPENDENCE.md).
* **Limit.** Unanimity buys precision by giving up recall. Errors shared by all families (the same PBE training data) cannot be
  caught by any committee of them. The references are mostly DFT, so this is about agreement with DFT, not with nature.
* **Open.** The same comparison against measured values; a committee scored on the Matbench Discovery test set.

## RQ2. Does the audit trail detect changes made after registration?

* **Method.** A tamper campaign edits real committed files (values, rows, targets, inputs, checkpoints, salts, certificates, ledger
  records) and records which layer notices. Cases that *cannot* be detected are part of the campaign.
* **Answer.** [TAMPER.md](TAMPER.md).
* **Limit.** A hash proves *when* a number was fixed, not that it is true. Numbers fabricated before registration are only exposed
  by a re-run. The campaign was written by the maintainers.
* **Open.** An attack by someone who did not write the code.

## RQ3. Can outsiders reproduce the results?

* **Method.** [REPRODUCE.md](REPRODUCE.md): one command, from the committed `inputs.json.gz`, in an empty cache, with tolerances
  fixed in the domain.
* **Answer.** **Open: no outside reproduction exists.** The maintainers re-ran the top candidates of every v0.4.0 run on the same
  machine. Those records say `independent: false` and count for nothing here.
* **Needed.** Three reproductions by people who are not maintainers, preferably on other hardware.

## RQ4. Does the arena shorten the time, or lower the cost, to a validated property?

* **Method.** [TTP.md](TTP.md): timestamps from commitments and ledger records, kept apart for computation, DFT and laboratory.
* **Answer.** **Open.** Wall time and GPU energy of our own side are measured ([TTP_REPORT.md](TTP_REPORT.md)). There is no baseline and
  no validated candidate, so there is no acceleration factor and no cost per validated candidate.
* **Needed.** A paired study with a validation protocol fixed in advance.

## How robust are the verdicts?

* [SENSITIVITY.md](SENSITIVITY.md): how the number of survivors changes when each gate moves.
* [OVERLAP.md](OVERLAP.md): how many candidates and benchmark rows the models may have seen in training.

## Evidence classes are never merged

| Class | Meaning | Held by this repository today |
|---|---|---|
| A | computational agreement: several models, certificates, re-runs | yes |
| B | independent computational validation (DFT) | **none** |
| C | experimental validation of a registered prediction | **none** |

Benchmarks with measured reference values test a *model* against past experiments. They are not class C evidence for a candidate.

## Help wanted

| Task | Who | Start here |
|---|---|---|
| Re-run one committed candidate | anyone with a GPU | [REPRODUCE.md](REPRODUCE.md) |
| DFT on a committed candidate | DFT groups | `ttp-arena actuate` |
| Review the sodium-cell protocol and its two thresholds | an electrochemist | [LAB_PROTOCOL.md](LAB_PROTOCOL.md) |
| Attack the audit trail | security-minded readers | [TAMPER.md](TAMPER.md) |
| Synthesize and cycle a registered candidate | a battery laboratory | [LAB_PROTOCOL.md](LAB_PROTOCOL.md) |
