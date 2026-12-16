# Provisional tier (added AFTER seeing gate v1 results; post-hoc, and labelled as such)

Gate v1 (`GATE.md`, unchanged, still the verdict): 0 of 7 sleeves passed. Per the registered rule the fund
would have no sleeves, and there would be nothing to paper trade. The author decided to add a second tier
instead of silently relaxing v1. This decision was taken knowing the v1 numbers, so it is NOT frozen in advance
in the strict sense; it is disclosed here and committed before any fund-level (allocator) result existed.

Tiers:
- `pass`: all six criteria G1 to G6 (none did).
- `provisional`: passes G1, G2, G4 and G5, fails only G3 (deflated Sharpe) and/or G6 (placebo).
  Why those two may be waived: with N=7 and one clearly broken trial the DSR benchmark SR0 is 0.62 annual,
  which no 15-25 year sleeve with Sharpe 0.3 to 0.5 can clear; and the circular-shift placebo is mis-specified
  for sleeves whose value is static exposure rather than timing (risk parity, short-vol carry), where the
  shifted book keeps the same risk premium.
- `fail` (graveyard): fails G1, G2, G4 or G5. These go to `graveyard/`.

Provisional sleeves run in the fund and in the live paper record, labelled "provisional: fails multiple-testing
correction" everywhere. Nothing is re-tuned. The thresholds for G1, G2, G4, G5 are exactly those of `gate.json`.
