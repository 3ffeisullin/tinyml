# Handoff: Claude Code (laptop) → cloud session

Mailbox file on the `handoff` branch (never merged, no PR). Claude Code writes here whenever a stage
passes or fails, a gate result is known, a demo number changes (test count, timings, results), or it
needs something from the cloud session; then commits, pushes `handoff` and tells Farid
"posted to handoff: <subject>". The cloud session reads the top of this file.

Entries newest first, append-only (never rewrite an old entry):

    ## YYYY-MM-DD HH:MM CT | from CC | <subject>
    Needs Farid: yes/no
    <body: numbers, branch/commit, PR #, what's next>

No files from `data/`, no tokens or secrets; Farid's Oura values are fine.

---

## 2026-12-03 12:15 CT | from CC | Deep-sleep interim: A2 slow-wave rule passes the decision rule
Needs Farid: no (Stage 2 approved by Farid 2026-12-03 via the cloud session; open points in the reply)

Record of the interim results sent today (pasted by Farid). **All results are on Sleep-EDF (Fpz-Cz), not on the
headband.** Branch `exp/deep-sleep-error` (`564a98b` + uncommitted runs), code in `experiments/deep_sleep/`,
`eegml/` untouched, 7 unit tests. PR #23 (new dates) merged, master `e2dff2d`; Notion updated with the dates.

Set-up: PR #19 harness, 78 Sleep Cassette subjects / 153 nights, same 5 subject folds, seeds 241-243, int8
outputs, subject-level bootstrap 95 % CI (2,000 resamples).

A2 = slow-wave rule on top of the model. Per epoch, slow-wave fraction = share of the 30 s covered by
0.5-2 Hz waves (2 Hz low-pass after the device filters; wave = downward zero crossing to the next, 0.5-2 s)
with peak-to-peak > T. Among epochs the model calls N2 or N3: N3 if ln(P3/P2) + beta x (fraction - 0.2) > theta,
else N2. Fitted on training folds only. Chosen in almost every fold and seed: T = 55 uV, beta = 20, theta = 1
(grid T 40/55/75, beta 0-80, theta -1..4; optimum inside the grid). Model itself unchanged.

| Arm (78 subjects) | Deep-sleep MAE min/night | Change vs C0 [95 % CI] | Bias | r | N3 recall / precision | Macro F1 | REM MAE | Total-sleep MAE | Rule |
|---|---|---|---|---|---|---|---|---|---|
| C0 (deployed settings) | 25.5 | - | +12.3 | 0.66 | 0.78 / 0.60 | 0.685 | 25.7 | 24.2 | |
| C2c GRU | 25.1 | -0.4 [-1.9, +1.2] | +9.8 | 0.63 | 0.74 / 0.61 | 0.724 | 23.2 | 20.9 | no |
| A3: C0, minutes = sum P(N3) x 0.5 | 27.8 | +2.3 [+0.9, +3.8] | +14.8 | 0.62 | (same) | 0.685 | 25.7 | 24.2 | no (worse) |
| **A2: C0 + slow-wave rule** | **12.3** | **-13.2 [-17.1, -9.6]** | -1.6 | **0.88** | 0.76 / 0.79 | 0.711 (+0.027) | 25.7 (+0.0) | 24.2 (+0.0) | **pass** |
| A2: C2c + slow-wave rule | 12.6 | -12.9 [-16.6, -9.3] | -0.3 | 0.89 | 0.78 / 0.79 | 0.753 | 23.2 | 20.9 | pass |

Leakage check (nested): rule fitted only on predictions from C0 models that never saw the test subjects
(inner 5-fold, seed 241): 25.8 -> 12.4 min, -13.4 [-17.3, -9.7], macro F1 +0.027, r 0.88, REM/total sleep
unchanged. Same parameters in 4 of 5 folds (fold 4: theta 0.5). Passes.

20-person set (readout figure, C0 CV, subjects 0-19, ages 25-34), rule fixed at 55 uV / 20 / 1:
24.3 -> 11.6 min, CI [-20.8, -5.5], r 0.62 -> 0.91, macro F1 0.716 -> 0.737, worst night -52 min.

Age groups (78 subjects, A2 on C0; MAE min, change vs C0): 25-39 y (39 nights): 10.1 (-11.4); 40-59 y (41):
11.5 (-12.6); 60-79 y (41): 15.5 (-13.0); 80-101 y (32): 12.1 (-16.2). Helps every age group; the oldest most
(C0 over-calls their deep sleep, bias +22 min).

Why it works: R&K/AASM define N3 by slow-wave coverage >= 20 % of the epoch, an absolute-amplitude rule; the
deployed per-night scaling hides absolute amplitude. On Fpz-Cz, 75 uV is too strict (median expert N3 epoch
has only 17 % coverage above 75 uV; 39 % above 55 uV), so 55 uV is chosen.

Other arms so far: A1 (C0 retrained with absolute features: slow-wave fraction at 55 uV, largest slow-wave
p-p, absolute log delta power, spindle count) 15.4 min, -10.1 [-14.0, -6.2], macro F1 +0.030, passes; A1 + A2
together 13.2 min, no better than A2 alone. A4 (running stats carried night 1 -> 2, 75 two-night subjects)
fails: -2.1 [-4.0, -0.2], total-sleep MAE +4.1. Remaining A1 per-group and C2c variant runs are paused
(Farid using Chrome) and deprioritised behind the Stage 2 must-have; final report Sun 12-06.

Board cost of A2 (estimate, not yet measured): one extra biquad per sample (~3 us/sample from the measured
17 us/sample for the current 5-section chain, ~0.1 % of a core) plus zero-crossing counters and one ln() per
epoch; int8 model unchanged (6,272 B, arena 956 B, 224 us). Live headband: only meaningful after PILL_GAIN
calibration and an Fp1-M to Fpz-Cz amplitude mapping (post-demo); replay of Sleep-EDF uses true uV.

Next: Stage 2 must-have (A2 on C0 in eegml/ + firmware, SC20 replay >= 99.9 %) by Sat 12-05. Open points
for Farid: final GRU training set (recommended: all 78-set subjects except subject 20) and the wording of
the step-6 "within the CV CIs" gate (proposed: board = Python on the same nights, and Python's SC20 per-night
errors within the 5th-95th percentile of the CV per-night errors).
