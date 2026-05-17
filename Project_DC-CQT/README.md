# Project_DC-CQT

Independent simulation framework for the DC-CQT-Safe RFID anti-collision protocol and its recent-SOTA comparison experiments.

## What is implemented

- Two-reader overlap-region scenario generation with random, sequential, prefixed, batch/common-prefix, and Zipf-like EPC distributions.
- Physical capture model with backscatter received power, residual reader-to-reader interference, SINR capture, and mutually exclusive `DC/R/SC/NC` events.
- Protocols:
  - `DC-CQT-Safe`
  - `DC-CQT-NoDoubleCapture`
  - `DC-CQT-NoRollback`
  - `TDMA-DC-CQT`
  - `TDMA-QT`
  - `Single-Reader CQT`
  - `Oracle-TDMA`
  - `Graph-Coloring TDMA`
  - `CA-QT`
  - `Colorwave-DCS`, `DCS`, `Pulse`, `BLSync-style`
  - SOTA-style control baselines: `SD-CGQT-style`, `LAPCT-style`, `EAQ-CBB-style`, `SUBF-CGDFSA-style`, `NLHQT-style`
  - Ported TDMA wrappers around the BGCT project implementations: `SD-CGQT-TDMA`, `LAPCT-TDMA`, `NLHQT-TDMA`
- CSV outputs compatible with the BGCT project style: raw records, summary with mean/std/95% CI, and per-KPI pivot tables.
- Transaction-level safety metrics: `rn16_captures`, `ack_count`, `micro_offset_ack_count`, `epc_attempts`, `epc_crc_failures`, `false_removed_tags`, and `unresolved_tags`.

## Run

```powershell
python run_tests.py
python run_all_quick.py
python Exp3_main_sota_comparison.py --quick
python Exp3_main_sota_comparison.py --runs 30
```

Use `--no-plots` when only CSV files are needed.

## Experiment map

- `Exp1_capture_probability.py`: estimates `q_DC/q_R/q_SC/q_NC` over `D/R`.
- `Exp2_theory_vs_simulation.py`: compares DC-CQT-Safe with TDMA-QT under different tag counts.
- `Exp2_theory_vs_simulation.py`: also writes `theory_vs_des.csv` with `theory_Ln`, `des_slots_mean`, and `relative_error`.
- `Exp3_main_sota_comparison.py`: main SOTA comparison.
- `Exp4_robustness.py`: robustness over EPC commit probability, R2R leakage `xi`, capture threshold `z0_db`, and noise power `N0`.
- `Exp5_id_distribution.py`: random, sequential, prefixed, batch, and Zipf-like EPC distributions.
- `Exp6_fairness_and_tail_latency.py`: p95/p99 delay, fairness, and `tag_delay_cdf.csv` over reader distance.
- `Exp7_ablation.py`: Safe, NoDoubleCapture, NoRollback, and TDMA-DC-CQT.
- `Exp8_baseline_fairness.py`: separates multi-reader scheduling baselines, SOTA-style controls, and ported TDMA wrappers.
- `Exp9_oracle_tdma_bound.py`: compares DC-CQT-Safe against the ideal avoidance bound.
- `Exp10_capture_region_heatmap.py`: scans `D/R`, R2R leakage `xi`, and capture threshold `z0_db`, writing `capture_region_heatmap.csv`.

## Paper-use note

The `*-style` algorithms are controlled mechanism baselines, not exact reproductions of every cited paper. The `*-TDMA` wrappers call the original `Project_BGCT-main` implementations where available, but their timing model originates from that project, so final manuscript figures should either normalize timing assumptions or clearly report them as ported-reference baselines.

Use `false_removed_tags == 0` as the simulation counterpart of the safety claim. Do not use finite-run `unresolved_tags` as a contradiction of the zero-false-removal argument; it can reflect bounded simulation slots or repeated EPC CRC failures.

The main paper figure should use the final four clean baselines: `Single-Reader CQT`, `Graph-Coloring TDMA`, `CA-QT`, and `DC-CQT-Safe`. `Oracle-TDMA` is a defensive upper-bound experiment rather than a real deployed protocol.
