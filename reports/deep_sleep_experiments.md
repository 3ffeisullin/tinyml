# Deep-sleep error experiments on Sleep-EDF (REQ-FEAT-12)

2026-12-04 · Claude Code (laptop) · branch `exp/deep-sleep-error` · code in `experiments/deep_sleep/`, numbers in
`reports/deep_sleep_experiments.json`. **All results are Sleep-EDF Sleep Cassette (Fpz-Cz), not the headband.**
REQ-FEAT-12 stays **Open**: live A2 on the headband needs `PILL_GAIN` calibration and an amplitude check.

## Bottom line

- **Rule A2 (slow-wave rule) is the winner**: deep-sleep error 25.5 → **12.3 min/night** for C0 as deployed
  (change −13.2 min, 95 % CI [−17.1, −9.6]), macro F1 0.685 → 0.711, REM and total sleep unchanged. It passes the
  decision rule, helps every age group (most at 80+: −16.2) and survives the nested check (rule fitted without the
  test subjects: 12.4). It needs no retraining. It is on the board as the demo image (PR #26; SC20 replay 100 % / 99.90 %).
- **A1 (absolute features as model inputs) also passes**, but by less: best 14.8–15.4 min. The slow-wave fraction
  carries almost all of the gain; delta power and slow-wave amplitude alone help less; **spindles don't help** (25.3 / 26.0).
  A1 + A2 (13.2) is no better than A2 alone.
- **A3 (deep-sleep minutes from summed probabilities) makes things worse** on every model (+2.3 to +3.7 min).
- **A4 (standardisation stats carried from night 1 to night 2) fails**: −2.1 min on C0 but total-sleep error +4.1;
  on C2c −2.1 with a CI that includes 0.
- On the GRU (C2c), A2 gives the same 12.4 with macro F1 0.753, but the GRU missed the board gate (draft PR #27), so
  it comes after the demo.

## Setup

- 78 Sleep Cassette subjects, 153 nights; PR #19's 5 subject folds and seeds 241–243; int8 outputs as on the board.
- Decision rule (fixed before the runs): deep-sleep MAE drops by ≥ 3 min with the subject-bootstrap 95 % CI
  (2,000 resamples) excluding 0; macro F1 drops by ≤ 0.005; REM and total-sleep MAE rise by ≤ 2 min.
- A2: among epochs the model calls N2 or N3, N3 if ln(P3/P2) + 20 × (slow-wave fraction − 0.2) > 1; slow waves are
  0.5–2 s waves on a 2 Hz low-pass with peak-to-peak > 55 µV. Parameters chosen on a grid
  (T 40/55/75 µV, β 0–80, θ −1–4); the optimum is inside the grid. The experiment code's own slow-wave detector gives 12.4;
  the deployed one in `eegml.slow_waves` (float32 samples, as on the board) gives 12.3, the figure quoted in the decks.
- A1 variants: `all` = slow-wave fraction + max slow-wave amplitude + absolute delta power + spindle count;
  `swf`, `swmax`, `delta`, `spin` = one group each. C0 and C2c retrained per fold with the extra inputs.
- A4 is scored on the 75 subjects with two nights (150 nights).

## All arms, 153 nights (arms with A3 on top left out: always worse than without)

| Arm | Deep-sleep MAE (min/night) | Change vs C0, 95 % CI | Bias | Worst night | r | N3 recall / precision | Macro F1 (change) | REM MAE (change) | Total-sleep MAE (change) | Rule |
|---|---|---|---|---|---|---|---|---|---|---|
| C0 (deployed settings), argmax minutes | 25.5 | — | +12.3 | +96 | 0.66 | 0.78 / 0.60 | 0.685 (—) | 25.7 (—) | 24.2 (—) |  |
| A3: C0, minutes = Σ P(N3) × 0.5 | 27.8 | +2.3 [+0.9, +3.8] | +14.8 | +98 | 0.62 | 0.78 / 0.60 | 0.685 (+0.000) | 25.7 (+0.0) | 24.2 (+0.0) | no |
| C2c GRU, argmax minutes | 25.1 | -0.4 [-1.9, +1.2] | +9.8 | +43 | 0.63 | 0.74 / 0.61 | 0.724 (+0.039) | 23.2 (-2.5) | 20.9 (-3.2) | no |
| A3: C2c, minutes = Σ P(N3) × 0.5 | 28.2 | +2.7 [+0.9, +4.6] | +15.2 | +108 | 0.60 | 0.74 / 0.61 | 0.724 (+0.039) | 23.2 (-2.5) | 20.9 (-3.2) | no |
| A1: C0 + absolute features (all) | 15.4 | -10.1 [-14.0, -6.2] | +6.9 | +39 | 0.86 | 0.83 / 0.72 | 0.715 (+0.030) | 26.0 (+0.3) | 24.0 (-0.1) | **pass** |
| A1: C0 + absolute features (delta) | 17.7 | -7.8 [-11.5, -4.0] | +8.8 | +34 | 0.83 | 0.82 / 0.68 | 0.706 (+0.021) | 26.6 (+0.9) | 25.3 (+1.1) | **pass** |
| A1: C0 + absolute features (spin) | 25.3 | -0.2 [-0.7, +0.3] | +11.7 | +88 | 0.66 | 0.77 / 0.61 | 0.688 (+0.003) | 25.0 (-0.7) | 23.5 (-0.6) | no |
| A1: C0 + absolute features (swf) | 14.9 | -10.6 [-14.6, -6.6] | +6.6 | +80 | 0.87 | 0.83 / 0.72 | 0.711 (+0.026) | 25.7 (+0.1) | 25.1 (+0.9) | **pass** |
| A1: C0 + absolute features (swmax) | 17.9 | -7.6 [-11.2, -4.1] | +9.6 | +92 | 0.84 | 0.83 / 0.68 | 0.704 (+0.019) | 26.3 (+0.6) | 25.6 (+1.5) | **pass** |
| A1: C2c + absolute features (all) | 14.9 | -10.6 [-14.4, -6.7] | +7.0 | +96 | 0.87 | 0.84 / 0.73 | 0.752 (+0.068) | 24.4 (-1.3) | 21.5 (-2.7) | **pass** |
| A1: C2c + absolute features (delta) | 16.9 | -8.6 [-12.1, -5.0] | +7.6 | +89 | 0.84 | 0.82 / 0.69 | 0.743 (+0.058) | 24.7 (-1.0) | 21.9 (-2.3) | **pass** |
| A1: C2c + absolute features (spin) | 26.0 | +0.5 [-0.9, +1.9] | +11.3 | +108 | 0.62 | 0.75 / 0.60 | 0.723 (+0.038) | 23.8 (-1.9) | 20.7 (-3.5) | no |
| A1: C2c + absolute features (swf) | 14.8 | -10.7 [-14.3, -7.0] | +7.4 | +79 | 0.88 | 0.85 / 0.72 | 0.750 (+0.066) | 23.7 (-2.0) | 21.5 (-2.7) | **pass** |
| A1: C2c + absolute features (swmax) | 16.1 | -9.4 [-13.0, -5.7] | +7.4 | +98 | 0.85 | 0.82 / 0.70 | 0.744 (+0.059) | 24.3 (-1.4) | 21.7 (-2.4) | **pass** |
| A2 rule on top of A1: C0 + absolute features (all) | 13.2 | -12.3 [-16.4, -8.6] | -2.2 | -24 | 0.87 | 0.76 / 0.80 | 0.718 (+0.033) | 26.0 (+0.3) | 24.0 (-0.1) | **pass** |
| A2: C0 + slow-wave rule | 12.4 | -13.1 [-17.0, -9.5] | -1.8 | -83 | 0.88 | 0.76 / 0.80 | 0.711 (+0.027) | 25.7 (+0.0) | 24.2 (+0.0) | **pass** |
| A2: C2c + slow-wave rule | 12.4 | -13.1 [-16.8, -9.5] | -2.2 | -85 | 0.88 | 0.76 / 0.81 | 0.753 (+0.069) | 23.2 (-2.5) | 20.9 (-3.2) | **pass** |
| A2 check: C0 + rule fitted without test-subject influence (seed 241) | 12.4 | -13.1 [-17.0, -9.4] | -1.3 | -76 | 0.88 | 0.77 / 0.79 | 0.712 (+0.027) | 25.8 (+0.1) | 23.1 (-1.1) | **pass** |
| **A2 as deployed (eegml.slow_waves, int8 C0; the demo image)** | **12.3** | **-13.2 [-17.1, -9.6]** | -1.6 | — | 0.88 | 0.76 / 0.79 | 0.711 (+0.026) | 25.7 (+0.0) | 24.2 (+0.0) | **pass** |

## Two-night subjects (A4), 150 nights

| Arm | Deep-sleep MAE (min/night) | Change vs C0, 95 % CI | Bias | Worst night | r | N3 recall / precision | Macro F1 (change) | REM MAE (change) | Total-sleep MAE (change) | Rule |
|---|---|---|---|---|---|---|---|---|---|---|
| C0 (deployed settings), argmax minutes | 25.7 | — | +12.2 | +96 | 0.66 | 0.77 / 0.60 | 0.685 (—) | 25.7 (—) | 24.5 (—) |  |
| A3: C0, minutes = Σ P(N3) × 0.5 | 28.0 | +2.3 [+1.0, +3.6] | +14.8 | +98 | 0.62 | 0.77 / 0.60 | 0.685 (+0.000) | 25.7 (+0.0) | 24.5 (+0.0) | no |
| C2c GRU, argmax minutes | 25.3 | -0.4 [-2.0, +1.3] | +9.9 | +43 | 0.62 | 0.74 / 0.61 | 0.723 (+0.039) | 23.3 (-2.4) | 21.2 (-3.3) | no |
| A4: C0, stats carried night 1 → 2 | 23.6 | -2.1 [-4.0, -0.2] | +10.5 | +23 | 0.69 | 0.78 / 0.62 | 0.684 (-0.000) | 26.4 (+0.7) | 28.5 (+4.1) | no |
| A4: C0, stats carried night 1 → 2 + A3 minutes | 26.2 | +0.5 [-1.7, +2.5] | +13.4 | +35 | 0.67 | 0.78 / 0.62 | 0.684 (-0.000) | 26.4 (+0.7) | 28.5 (+4.1) | no |
| A4: C2c, stats carried night 1 → 2 | 23.7 | -2.1 [-4.7, +0.7] | +8.6 | -40 | 0.67 | 0.76 / 0.63 | 0.728 (+0.044) | 23.7 (-2.0) | 20.8 (-3.7) | no |
| A4: C2c, stats carried night 1 → 2 + A3 minutes | 26.5 | +0.8 [-2.0, +3.5] | +13.4 | +27 | 0.65 | 0.76 / 0.63 | 0.728 (+0.044) | 23.7 (-2.0) | 20.8 (-3.7) | no |

## By age (deep-sleep MAE, change vs C0, bias)

| Arm | 25-39 y: MAE (change vs C0), bias | 40-59 y: MAE (change vs C0), bias | 60-79 y: MAE (change vs C0), bias | 80-101 y: MAE (change vs C0), bias |
|---|---|---|---|---|
| C0 (deployed settings), argmax minutes | 21.5, +0.1 | 24.1, +17.3 | 28.6, +11.1 | 28.3, +22.1 |
| A3: C0, minutes = Σ P(N3) × 0.5 | 22.1 (+0.6), -1.7 | 25.7 (+1.6), +20.7 | 30.3 (+1.7), +13.5 | 34.5 (+6.3), +29.0 |
| C2c GRU, argmax minutes | 23.6 (+2.1), +1.9 | 22.7 (-1.3), +12.7 | 27.7 (-0.8), +8.2 | 26.8 (-1.5), +17.8 |
| A3: C2c, minutes = Σ P(N3) × 0.5 | 24.8 (+3.3), +3.4 | 25.3 (+1.2), +18.4 | 29.5 (+1.0), +13.8 | 34.5 (+6.2), +27.4 |
| A1: C0 + absolute features (all) | 12.3 (-9.2), +5.3 | 15.3 (-8.8), +8.9 | 17.4 (-11.2), +5.4 | 16.7 (-11.6), +8.4 |
| A1: C0 + absolute features (delta) | 15.9 (-5.6), +6.9 | 18.5 (-5.5), +13.9 | 20.1 (-8.5), +7.8 | 15.9 (-12.4), +5.7 |
| A1: C0 + absolute features (spin) | 21.6 (+0.1), +0.6 | 23.1 (-1.0), +16.7 | 29.3 (+0.7), +10.3 | 27.5 (-0.8), +20.9 |
| A1: C0 + absolute features (swf) | 12.5 (-9.0), +6.0 | 15.1 (-8.9), +9.1 | 16.7 (-11.8), +5.0 | 15.2 (-13.1), +6.2 |
| A1: C0 + absolute features (swmax) | 16.2 (-5.3), +6.5 | 18.3 (-5.7), +14.1 | 19.5 (-9.1), +7.5 | 17.4 (-10.9), +10.5 |
| A1: C2c + absolute features (all) | 14.4 (-7.1), +7.8 | 14.9 (-9.2), +8.1 | 16.4 (-12.1), +5.5 | 13.4 (-14.8), +6.6 |
| A1: C2c + absolute features (delta) | 17.9 (-3.6), +7.4 | 16.8 (-7.3), +10.2 | 18.1 (-10.4), +7.6 | 14.0 (-14.2), +4.5 |
| A1: C2c + absolute features (spin) | 23.8 (+2.3), +3.0 | 23.1 (-1.0), +13.7 | 28.4 (-0.2), +9.2 | 29.3 (+1.0), +21.0 |
| A1: C2c + absolute features (swf) | 14.2 (-7.3), +8.1 | 15.0 (-9.0), +8.4 | 16.1 (-12.5), +5.3 | 13.8 (-14.5), +7.8 |
| A1: C2c + absolute features (swmax) | 18.2 (-3.3), +8.3 | 15.6 (-8.5), +9.3 | 17.5 (-11.0), +5.4 | 12.5 (-15.7), +6.4 |
| A2 rule on top of A1: C0 + absolute features (all) | 10.4 (-11.1), -2.6 | 12.0 (-12.1), -0.2 | 15.6 (-12.9), -3.6 | 15.0 (-13.3), -2.4 |
| A2: C0 + slow-wave rule | 10.2 (-11.3), -1.1 | 11.5 (-12.6), +0.6 | 15.5 (-13.0), -4.4 | 12.1 (-16.2), -2.3 |
| A2: C2c + slow-wave rule | 11.3 (-10.2), +0.9 | 11.5 (-12.5), -0.2 | 15.4 (-13.2), -4.3 | 11.2 (-17.0), -5.7 |
| A2 check: C0 + rule fitted without test-subject influence (seed 241) | 10.2 (-11.3), -0.1 | 11.5 (-12.5), +1.0 | 15.3 (-13.3), -4.0 | 12.4 (-15.9), -2.0 |

Age groups: 25–39 y: 39 nights (experts' mean N3 73 min); 40–59: 41 (34 min); 60–79: 41 (37 min); 80–101: 32 (23 min).

## Caveats

- Sleep-EDF only: Fpz-Cz at 100 Hz, R&K scoring (S3 + S4 = N3). The headband (BioAmp Pill + ADS1115) has a
  different gain and placement; the 55 µV threshold must be rechecked on it.
- Deep-sleep minutes on the experts' side follow R&K, which scores more S3/S4 than AASM would.
