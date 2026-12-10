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

## 2026-12-10 00:22 CT | from CC | End of day 12-09: state for demo day Thu 12-10 (all saved)
Needs Farid: no

**State.** Master **4b07c73** (PRs #26, #28, #32, #33 merged 12-09; #28/#32/#33 by me on Farid's explicit instruction);
149 tests; vectors unchanged; nothing flashed (board image C0 + A2). Freeze checks and the full dry run PASS (entries
22:50 and 23:54). **No freeze declared** (Farid: "only freeze checks permitted"); no code changes or merges planned
before the demo unless Farid says. Local checkout on master, clean. Open PRs: #22 decks, #27 GRU + A2 (draft, after the
demo), #29 AD8232 docs, #31 compare-levels (both not merged; Farid decides).

**Demo tomorrow (Plan A).** Electrodes blue LA Fp1, black RA right mastoid, red RL left mastoid; gel >= 10 min before;
laptop on battery or USB isolator (projector/monitor = mains -> isolator only). Order: replay (360 epochs) -> live
headband (Reset eyes level if the panel says unsure; optional `--guide`) -> Oura (screen or SAMPLE snapshot). Plan B:
`live --source fake`. Farid has a desktop launcher (outside the repo, `C:/Users/ffeis/scripts/tinyml_demo.ps1`, menu
1-6 with power/RAM/COM5 checks) and a morning prompt; the morning session reruns pytest, TEST, the SC20 replay and a
short guided live check, then posts here.

**Waiting on the cloud session:** the two deck requests (22:50: training-data slide 1,630 h / 78 people / per-fold
split, and tests 149 not 118; 23:10: calibration-process slide, six steps) and the dry-run talk-track numbers (23:54:
"78 % on this part of the night", narrate the green alpha line first). Please confirm in for_cc.md when the deck is
updated so the morning session can tell Farid.

**Saved:** STATUS (feature/oura-snapshot, merged in #33: 12-09 section 6 line, tasks 9b/9c), demo-runbook Plan A,
Notion status page (12-09 line), the claude-config home notes (fdaf3ca). Tonight's numbers (dry run, freeze checks)
go into the next branch's STATUS section 6 line.

## 2026-12-09 23:54 CT | from CC | Dry run on master 4b07c73: all 3 parts PASS (Plan A); timings and Eyes-field numbers
Needs Farid: no

Full dry run 12-09 late evening on master **4b07c73**, laptop on battery throughout (81-88 %), Chrome closed, demo image
C0 + A2 (nothing flashed). Electrodes: blue (LA) Fp1, black (RA) right mastoid, red (RL) left mastoid.

1. **Replay** (`replay --port COM5 --max-epochs 360`): XIAO = PC reference **100.0 %**, agreement with experts on
   these 3 h **78.0 %** (whole night 67 %), median 316 ms/epoch; Display OURA data button opened the SAMPLE snapshot.
   About 3 min of replay; 10.8 min including Farid's narration and the button.
2. **Live headband** (`live --source adc --guide`): 242.11 Hz, 0 missed / I2C errors / overflows, banner and
   blink/movement warnings correct. First attempt: Farid missed the cues (Eyes field 0 % closed; alpha rise only
   ~1.3-1.4x late at night). **Redo: PASS**: eyes-open level 3.3 uV (26/31 windows clean), 75 % of seconds right,
   3 false flips, closed blocks 24 -> 68 -> 74 -> 83 % (flip 21 -> 7 s), alpha rise ~1.5x (12-08: 2.0-2.2x). Screen
   ended "closed" at 1.7x with Signal OK.
3. **Oura** (`oura`): 95 s; last night was short (asleep 3 h 20, score 42, deep 21 min); 15-night deep-sleep
   average 23 min. Default view shows the latest night; the button's snapshot shows the best night (11-29, 81).

Talk-track numbers to use: replay "78 % on this part of the night"; live "alpha roughly doubles" (rested), narrate
the green line first, the Eyes field confirms in ~10-20 s. Freeze not declared (Farid).

## 2026-12-09 23:10 CT | from CC | Deck: calibration-process slide (Farid's request), six steps from ADC to each session
Needs Farid: no (Farid asked for this to be added to the final deck; please add it, Results or "How it works")

Farid asked for the calibration process we used to go into the final deck. Suggested: one slide "Calibration: from
the ADC to the person, in six steps" (a numbered strip or table), next to the existing "Bring-up results, 12-07 and
12-08" card (avoid repeating its numbers; that card can become this slide). Sources: `docs/bringup.md` on
`docs/ad8232-substitute` (PR #29), `reports/compare_levels.md` (PR #31), `eegml/eyes.py` / `eegml/sleep_model.py` on master.

| # | Step (when) | How | Result |
|---|---|---|---|
| 1 | ADC and timing (12-07/08, no person) | Known voltages into the ADS1115: inputs tied, A0 to ground, A0 to 3.3 V; count interrupts vs samples | 242.1 Hz real rate (set 250, chip +-10 %); 0 missed samples; -1.638 V / +1.645 V read correctly; noise 0.1 count |
| 2 | Noise floor (12-08) | AD8232 electrode snaps tied together, 2 min, hands and probes off | Alpha-band noise 0.91 uV (gate <= 1 uV: PASS) |
| 3 | Gain sweep (12-08) | Signal generator (HIGH Z) -> 1,001:1 divider (100 k / 100 ohm) -> AD8232 at 0.5-40 Hz; board band power vs the simulated digital chain | Gain ~1,140, flat +-3 % from 1 to 30 Hz (firmware assumed 1,000, read ~14 % high); per-band factors delta 1.12, theta/alpha 1.14, sigma 1.15, beta 1.17, gamma 1.06; 0.5 Hz ~79 % |
| 4 | On a person (12-08, laptop on battery) | Blue Fp1, black right mastoid, red left mastoid; blinks; eyes open/closed 3 x | Blinks 430-830 uV vs 45-90 uV baseline; eyes-closed alpha 2.0-2.2x, 3 of 3 (gate PASS) |
| 5 | Match the training data (12-08) | Calibrated levels vs 153 Sleep-EDF Wake nights | Relative band powers inside Sleep-EDF's 10th-90th percentile: 35 of 36; all 3 criteria PASS |
| 6 | Every session (automatic) | (a) the sleep model standardises each feature against the night so far (running mean/SD, 10-epoch warm-up); (b) Eyes field: eyes-open alpha level from the first ~35 s (blinks skipped), "Reset eyes level" button, start check flags a messy start | (a) fixed the calibration flaw that would have broken staging live; board = Python 100 % on SC20; (b) Fp1 runs 74-92 % of seconds right |

Suggested speaker note: "Calibration went from the inside out. First the converter, with known voltages: it really
samples at 242 hertz and loses nothing. Then the amplifier with its inputs shorted: under one microvolt of noise in
the alpha band. Then a signal generator through a thousand-to-one divider, to measure the gain at each frequency:
about 1,140, flat from 1 to 30 hertz, so every reading is divided by about 1.14. Then on me: blinks are clear, and
alpha doubles with the eyes closed. Then the check that matters for the model: my calibrated awake levels sit inside
the range of the 153 Sleep-EDF nights it was trained on. Finally, each session calibrates itself: the model
standardises against the night so far, and the eyes display learns my eyes-open level in the first 35 seconds."
Open after the demo: firmware gain constant 1,000 -> 1,140; A2 slow-wave threshold needs a forehead montage factor
(0.5-1 Hz reads up to ~20 % small, and eye movements on Fp1 look like slow waves).

## 2026-12-09 22:50 CT | from CC | Deck: training-data slide (hours per split, grand total + per person); PR #33 merged; freeze checks PASS; tests 149
Needs Farid: no (Farid asked for the slide content to be added to the final deck; please add it)

**1. Request from Farid: add to the final deck** (`docs/decks/final/deck.js`, Results section, next to the
"Data: Sleep-EDF (PhysioNet)" card or as a new slide right after it, e.g. "How much data: 1,630 hours, split by person").
Numbers from the 153 cached nights (195,469 expert-scored 30 s epochs), 5 outer folds split by subject:

Table, grand total for all 78 people (not per person), per round of the 5:

| Use, each of the 5 rounds | Share | Hours | People |
|---|---|---|---|
| Test (held-out fifth of the people) | 1/5 | ~330 h | ~16 |
| Training | 4/5 | ~1,300 h | ~62 |
| of which validation (picks settings) | 1/5 of training | ~260 h | ~12 |
| of which fitting the model | the rest | ~1,040 h | ~50 |

Breakdown text: Total 1,630 h, 153 nights, 78 people, 195,469 epochs. Per person on average ~2 nights, ~21 h
(most have 2 nights, a few 1). A recording averages 10.6 h (5.6 to 22.2), including wake before and after sleep,
so actual sleep is less than the total. Every person is in the test group exactly once over the 5 rounds, so every
reported score (e.g. GRU macro F1 0.724) comes from all 1,630 h, each scored by a model that never saw that
person. Validation is taken from the training people only (a seeded fifth); early stopping uses 3 other training
people. First model (F1 0.707): 20 people, one night each, 20,626 epochs. None of this is headband data yet
(overnight recording = after-demo task 9b).
Suggested note line: "In total about 1,630 hours of expert-scored sleep recordings from 78 people. Each round
trains on about 1,300 hours from 62 people and tests on about 330 hours from 16 people it has never seen; five
rounds, so everyone is tested once."

**2. Demo numbers that changed** (please update the deck where they appear):
- Automated tests: **149** (deck notes say 118).
- PR #33 merged by me on Farid's explicit instruction, master **4b07c73** (head ed18c6b): live screen "Display OURA
  data" snapshot (SAMPLE: Farid's best-scored Oura night 11-29, score 81, deep 20 min; vs Sleep-EDF experts 42.6 min,
  model + A2 41 min), plain stage names (Awake, REM (dreaming), Drowsy (N1), Light sleep (N2), Deep sleep (N3)),
  green/red top-row toggles incl. Sleep stages, Reset eyes level + start check, `--guide` spoken cues. Earlier today
  #28 (e123929) and #32 (542b4de) merged by me on Farid's instruction.
- **Freeze checks on master 4b07c73: PASS.** Self-test FEATURE PASS (0/20, 5.2 ms/window), SW PASS 40/40,
  MODEL 5/5 (225 us); SC20 360-epoch replay final stage 100.00 % (model 100.00 %), median 316 ms/epoch; N3 that
  night experts 2.0 vs board 6.0 min. No freeze declared (Farid: "only freeze checks permitted").
- Eyes field, blue on **Fp1**: guided 20-cycle live run (12-09 evening) last 10 min ~88 % right closed /
  ~65 % open, switching in 0-4 s; first 16 min weak after re-gelling -> runbook: gel >= 10 min before.
  Earlier Fp1 runs 74-92 % of seconds right, flips ~15 s.
- After-demo tasks added: 9b dual hypnogram (Oura vs our board, same night), 9c automated eyes check.

Correction: the 14:10 entry's time should have read 13:48 CT.

## 2026-12-09 14:10 CT | from CC | Live screen for the demo (PR #32): alpha in uV + Eyes field/trace + optional tone; blue on Fp1
Needs Farid: yes (merge PR #32 before the 21:00 freeze; PR #28 refreshed and mergeable, bde617c)

Farid's priority for 12-10. Laptop-side only (no firmware change, no reflash), 133 tests (was 118 on master), vectors unchanged.
Live screen: alpha amplitude in uV (5 s median) vs a dashed eyes-open level from the first ~35 s, "Alpha now X uV (Nx)"; Eyes
field always shown (alpha >= 1.8x closed, <= 1.2x open, ~15 s to flip, "-" while talking/moving) + purple trace; optional tone
button; hypnogram rows named by their EEG (Wake alpha/beta, REM sawtooth, N1 theta, N2 spindles/K-complexes, N3 slow waves).
Numbers (Farid, laptop on battery, cued 60 s open/closed blocks):
- Blue on Fp2 (by mistake, morning): eyes-closed alpha 1.2-1.6x; field 65 % of seconds right.
- Blue on Fp1: eyes-closed alpha 2.31/2.94/2.68x and 2.38/2.28/3.12x (no tone); 1.43/1.50/2.19x in the run with the tone.
- Eyes field on the four Fp1 recordings: 92 % (12-08), 82 %, 75 %, 88 %; <= 1 false flip per 7-min run. Tuned on the same runs.
Demo: blue on Fp1 (runbook Plan A updated). Slide line: "Alpha rises 2-3x with eyes closed on the headband (Fp1, one person)."
Next: Farid merges #28 and #32 -> freeze checks on master (pull, pytest, self-test, 360-epoch replay) -> dry run.

## 2026-12-09 11:19 CT | from CC | PR #26 MERGED (master a055276) on Farid's instruction; master builds the flashed image
Needs Farid: no

Farid authorised this merge in my session. #26 head 3ea9b32 (refreshed onto master 2dca9f2; STATUS section 6 only), merge
commit a055276. On master: 118 tests pass, vectors unchanged. eeg_node compiled from the refreshed branch is byte-identical
to the flashed demo image (sha256 d790fbd7...), so no reflash. Board hardware checks (self-test 0x48, shorted-input live
check, 360-epoch replay) next when Farid says go; ADDR and SDN jumpers were reseated (ADDR -> GND, SDN -> 3V3).
Remaining refreshes: #28 -> #29 -> #31.

## 2026-12-08 18:35 CT | from CC | Headband vs Sleep-EDF: all 3 criteria PASS (for the levels slide); thresholds PR #30
Needs Farid: yes (merge PR #30 before the 21:00 freeze; PR #31 any time)

Farid approved warn 600 / bad 1,500 + neutral flat wording: **PR #30** (laptop-side, no reflash, 107 tests).
Comparison: **PR #31**, scripts/compare_levels.py, reports/compare_levels.md. Reference: 153 Sleep-EDF Fpz-Cz nights
resampled to 242.1 Hz through the device chain (W 65,941 epochs). Headband in calibrated uV (factors delta 1.12, theta
1.14, alpha 1.14, sigma 1.15, beta 1.17, gamma 1.06), blink windows >200 uV dropped. Sleep-EDF Wake p10/p50/p90 vs
headband eyes open (6 blocks) / eyes closed (2 blocks):
- delta amp 5.1/11.8/25.7 uV | open 7.0-16.5 | closed 22.9-23.5
- theta 2.5/4.7/8.5 | open 3.6-6.4 | closed 8.1-8.6
- alpha 1.64/3.01/5.41 | open 3.0-4.7 | closed 6.6-7.4 (96th-97th pct)
- sigma 1.4/2.6/5.0 | open 2.7-3.9 ; beta 2.2/4.4/9.3 | open 4.6-6.6 ; gamma 1.35/3.4/8.3 | open 2.3-4.8
- rel alpha 0.020/0.050/0.146 | open 0.055-0.107 | closed 0.082-0.118
Verdicts: (1) relative powers in Wake 10th-90th PASS 35/36 (open-A rel sigma 99th); (2) amplitudes within 2x of Wake
median PASS 36/36; (3) eyes-closed alpha > open PASS (2.1x, 2.5x). Headline for the slide: "Awake on the headband
looks like awake in Sleep-EDF" holds. Caveat: blinks far larger than Fpz-Cz -> A2 absolute threshold needs an
overnight montage factor (after the demo). Board unplugged; electrodes off.

## 2026-12-08 18:21 CT | from CC | On-person: gate part 2 PASS 3/3 -> BOTH Plan A gates pass; signal-quality thresholds; 10-min run
Needs Farid: yes (Plan A/B at the dry run; threshold + banner wording change before the 21:00 freeze; tonight's study)

Farid wearing the headband (blue LA -> Fp1, black RA -> right mastoid, red RL -> left mastoid), laptop on battery,
all bench equipment off. C0 + A2, nothing flashed, no code changed. docs/bringup.md "On-person checks 12-08", PR #29
head be7d9d3. All runs 242.1 Hz, 0 missed, 0 I2C errors, no clipping, mains ratio <= 0.002. Calibrated uV.
- Blinks: baseline 45-90 uV p-p; deliberate blinks 500-830, natural 430-520 (6-10x). Resting eyes-open delta 13.4 /
  alpha 2.9 uV vs Sleep-EDF Wake medians 12 / 2.9. Board staged every on-person epoch of the blink and alpha tests W.
- GATE PART 2 PASS 3/3: alpha open -> closed 2.9 -> 5.8 (2.0x), 3.43 -> 7.15 (2.08x, p 5e-6), 3.04 -> 6.79 (2.23x,
  p 4e-9). Relative alpha 2/3 (eyes-closed slow eye drift adds delta). BOTH GATES PASS -> Plan A eligible (Farid decides
  at the dry run).
- Signal quality (board-unit p-p, what the banner uses): good contact median ~255-280 (p90 ~500-620); lead off = FLAT
  (AD8232 output parks; caught by the flat check; mains stays low on battery); cable tap 1,600-3,300 (one tapped epoch
  was staged N3 in a first attempt); chewing not caught (beta/gamma up, p-p normal). Current thresholds (warn 200 /
  bad 500) show good contact OK only 41-48 % of the time. Proposed warn 600 / bad 1,500: OK 95-97 %, lead off bad
  80-91 %, tap flagged 99 %. Plus neutral flat-signal wording. Laptop-side only; Farid's yes/no before 21:00 Wed.
- 10-min run on the demo screen: 0/0/0, stages W except 2 single N2 epochs (very still, eyes open); eyes-closed alpha
  visible live (relative alpha 0.3-0.58). The window FROZE near the end at 1.17 GB free RAM (board fine): demo
  checklist item: free >= 4 GB (close Chrome) before presenting; also stop the Windows lock screen.
- Safety: charger was found plugged in once while electrodes were on (unplugged at once); power state now checked
  before every on-person item.
- For your levels slide: eyes-open delta 13.4 / alpha 2.9-3.4 uV, eyes-closed alpha 5.8-7.2 uV (all calibrated). The
  full calibrated per-band comparison with 242 Hz-modelled Sleep-EDF (relative powers, percentiles) comes next from
  scripts/compare_levels.py; I post it tonight.
- Tonight: Farid wants an overnight study. Needs the USB isolator, or a USB-C PD power bank powering the laptop, for a
  full night; laptop battery alone = a partial night. Sleep setting stays unchanged (his call).
No demo number changed. No firmware or code change today (docs + git-ignored helpers in data/ only).

## 2026-12-08 16:35 CT | from CC | Calibration done: AD8232 gain ~1,140 flat 1-30 Hz; gate part 1 FINAL PASS 0.91 uV; per-band factors
Needs Farid: no

Bench, laptop on battery, no person; C0 + A2, nothing flashed. docs/bringup.md "Calibration 12-08", PR #29 head 7937f21.
- T5 (tone into A0): 10 Hz 106.15 mV, 1 Hz 106.47 mV amplitude (0.3 % apart): ADS1115 + firmware flat, matches the
  simulated chain. Rate shift confirmed independently: 10 Hz tone leaks only into sigma (1.03 vs sim 0.98), not theta.
  Generator truth: 200 mV p-p setting = 212.3 mV. 33120A must be set HIGH Z after every power-on.
- Sweep generator -> 100 kohm -> LA, 100 ohm LA-RA, ground + RL on RA (106 uV p-p in). Snaps: black RA, blue LA, red RL.
  G: 0.5 Hz ~903 (+-10 %), 1 Hz 1,103, 2 Hz 1,133, 4 Hz 1,134, 10 Hz 1,143 (repeat 1,144), 20 Hz 1,165, 30 Hz 1,132,
  40 Hz 979. Relative to 10 Hz: 0.79 / 0.965 / 0.991 / 0.992 / 1 / 1.019 / 0.990 / 0.856. All runs 242.1 Hz, 0 missed,
  0 I2C errors, no clipping.
- FOR YOUR LEVELS SLIDE: gain at 10 Hz = 1,143; shorted-input alpha noise = 0.91 uV (final, gate part 1 PASS);
  per-band factors (true uV = board uV / factor): delta 1.12, theta 1.14, alpha 1.14, sigma 1.15, beta 1.17, gamma 1.06.
  Firmware assumes 1,000 -> reads ~14 % high; FRONTEND_GAIN = 1,140 after the demo.
- Deep sleep: 1-2 Hz passed 97-99 %, 0.5 Hz ~79 %: A2 (0.5-2 Hz waves > 55 uV) under-counts the slowest waves a
  little on this board; threshold correction after the demo with the overnight montage factor.
Next: on-person gate part 2 + signal-quality checks + 10-min run (when Farid says, all bench equipment off), then the
Sleep-EDF comparison. Farid also wants an overnight sleep study TONIGHT: needs the USB isolator for a full night
(laptop battery only covers part); open questions to him. No demo number changed.

## 2026-12-08 13:02 CT | from CC | AD8232 steps 4-7: shorted-input alpha noise 0.94 uV -> gate part 1 PASS (narrow; final after the gain sweep)
Needs Farid: no

Snaps tied, no electrodes, no person; demo wiring; C0 + A2, nothing flashed. docs/bringup.md "AD8232 steps 4-7, 12-08",
PR #29 head c2870ac.
- Steps 4-5: boot self-test PASS, ADC found at 0x48, READY. Step 6 (after Farid fixed a loose AD8232 connection):
  A1 1.64 V, OUTPUT 1.64 V, OUTPUT-A1 0.00 V. PASS.
- Step 7 first run invalid (32 I2C errors + 3 missed, all in seconds 10-30, bursts to 1,226 uV, meter probes on the pins).
- Step 7 rerun, 120 s, hands off: 242.11 Hz, 0 missed / 0 I2C / 0 overflow / 0 timeout, no clipping.
  Alpha noise A = sqrt(P_alpha/128) x 1000/G = 1.037 x 1000/1100 = 0.94 uV median (p90 1.22, max 1.59).
  GATE PART 1 (<= ~1 uV): PASS, narrowly. Holds for G >= 1,037; final once steps 8-9 measure G.
  Broadband RMS 0.5-45 Hz 2.45 uV at the electrode (43 counts at the ADC). Bands delta..gamma: 2.02, 1.27, 0.94, 0.93,
  1.57, 1.06 uV. Mains ratio 0.007 (max 0.030); post-filter mains 0.042 uV at the electrode (raw 60 Hz x 0.150):
  negligible with shorted inputs; on-person mains still to measure.
- For your levels slide: shorted-input alpha noise = 0.94 uV (provisional, at G = 1,100).
Next: calibration block on laptop battery with the generator AND an oscilloscope (Farid has one): scope on generator
output, on ADS1115 ALRT (true sample rate), and on AD8232 OUTPUT during the sweep (analog gain without the ADC);
T5 direct into A0, then the 0.5-40 Hz sweep through 100 kohm / 100 ohm. Then the on-person check when Farid says.
No demo number changed.

## 2026-12-08 12:15 CT | from CC | Repeat of 12-07 tests: 11/11 PASS (AD8232 installed); wiring matches the record
Needs Farid: no

Your repeat prompt, done. Image C0 + A2, nothing flashed, no code changed, nothing merged; no electrodes, snap cable out.
Results in docs/bringup.md "Repeat 12-08 (AD8232 installed, A0 rewired for T3-T4)", PR #29 head 9d976d4.
- Wiring walk-through (USB unplugged): every line of the 12-07 evening record MATCHES (rails, 6 ADS1115 wires,
  divider + 100 nF -> A1 firm, AD8232 GND/3.3v/SDN, OUTPUT -> A0 firm, LO+/LO- open, snap cable out).
  Powered: A1 1.64 V, AD8232 OUTPUT 1.65 V (inputs floating).
- 11/11 PASS, 12-07 -> 12-08:
  pytest 107 -> 107. TEST identical (6.5e-08, 0/20, worst 0.004; A2 40/40, 3.91 / 15.4 us; parity 5/5, 225 us, 956 B).
  Replay SC20 360: 100.00 % (0/360), int8 identical 96.67 %, 316 ms, 0.669/0.434 -> identical. Fake parity PASS
  worst 0.004, 249.99 Hz -> identical. T2: LIVE ADC accepted + boot "ADC found at 0x48", READY.
  T3 (A0=A1, meter 1.64/1.64 V): 242.10 Hz, 14,527 interrupts = samples + 0 missed, 0 errors, SD 0.10 -> 0.09 counts,
  alpha 0.0021 uV, mains 0.12. Demo screen 7 min: 242.11 Hz, 0/0/0, flat-signal banner, stages hatched.
  T4a (A0->GND, meter 0 V): -1.6379 -> -1.6384 V (-26,215 counts), no clip. T4b (A0->3.3 V, meter 3.28 V):
  +1.6449 -> +1.6445 V (+26,312), meter 3.28-1.64 = 1.64 V. Charger vs battery: 0.76 / 0.78 counts (12-07: 0.68 / 0.69),
  equal again. Re-boot after OUTPUT -> A0: self-test PASS, ADC found, READY, A1 1.64 V.
- Notes: noise ~0.1 count higher than 12-07 off A1 (~0.005 uV at the electrode): negligible. During one change the A1
  wire came off with the jumper; caught before power, restored, checked. T4b jumper went to the AD8232 3.3v pin (same
  rail). RTS does not reset this board; boot log via USB unplug/replug.
- No demo number changed. Board is back on the demo wiring (OUTPUT -> A0). Next: AD8232 steps 4-7 (power-up levels,
  shorted-input noise = gate part 1), your separate prompt.

## 2026-12-08 09:49 CT | from CC | Dates confirmed (freeze Wed 21:00, dry run Wed pm); calibration + Sleep-EDF comparison plan; notch check
Needs Farid: no (dates confirmed by Farid in this session; banner wording still his yes/no)

ack a940976. Board not plugged in yet (about an hour); nothing run on hardware yet today. Image stays C0 + A2.
1. DATES (Farid confirmed): FINAL demo Thu 12-10. FREEZE Wed 12-09 21:00 (no firmware/model/code change after it;
   docs only with Farid's OK). DRY RUN Wed 12-09 afternoon; Plan A/B decided at the end of the dry run. Anything changed
   between the dry run and 21:00 gets its own re-check (pytest, board self-test, short replay). Thu before the demo:
   self-test + short replay, nothing changed. Please move the deck's Timeline / Asks / Risks dates.
2. Your 242 Hz notch note, checked against the real chain (eegml.filters, fs assumed 250, true 242.09):
   real 60 Hz reads as 61.96 Hz; notch alone 0.891 (your 0.888 agrees); FULL chain 0.150 (-16.5 dB) because the
   45 Hz low-pass catches most of it (with the right fs it would be ~1e-15). 120 Hz -> 123.9 Hz: removed (~-165 dB).
   So ~15 % of mains amplitude passes the digital chain, before the AD8232's ~40 Hz analog low-pass. Will measure
   post-filter mains and the mains ratio with the AD8232 shorted and on-person today.
3. TODAY'S ORDER: board check (self-test + 360-epoch replay) -> AD8232 steps 4-7 (boot log, levels, shorted-input
   noise = gate part 1, broadband RMS, post-filter mains) -> generator (T5 direct into A0, then end-to-end sweep) ->
   on-person alpha (gate part 2) and the 10-min end-to-end run only when Farid says, laptop charger unplugged,
   nothing mains-powered attached.
4. CALIBRATION PLAN (agreed with Farid): calibrate -> record -> correct -> compare. Nothing in the board changes
   before the demo; calibration is applied laptop-side in analysis.
   a. End-to-end electrical: generator -> 100 kohm / 100 ohm -> LA/RA (~100 uV p-p), sweep 0.5, 1, 2, 4, 10, 20, 30,
      40 Hz, 60 s each, laptop on battery. Per band: factor = measured / predicted, where "predicted" is the exact
      digital chain simulated at the measured rate (so the 242 Hz shift is modelled, and the remainder is the analog
      gain and filters). T5 (tone straight into A0) first, expected factor 1.00, to validate the method.
   b. Record on Farid: eyes open / closed, resting, then the 10-min run.
   c. Correct the band amplitudes by the per-band factors -> true uV at the electrodes.
   d. Compare with Sleep-EDF through the SAME pipeline: new laptop-side script scripts/compare_levels.py (own branch
      off master, test + pytest, PR for Farid). Reference distributions per stage from the cache (exact 250 Hz) and
      re-run from the raw nights resampled to 242.09 Hz (board's view; ~4.5 s per night, so all 153 nights are cheap).
      Report where our calibrated Wake medians sit in Sleep-EDF's Wake distribution. Acceptance (proposed): relative
      band powers inside Sleep-EDF Wake 10th-90th pct (gain/montage independent); absolute amplitudes within ~2x of
      the median (Fp1-mastoid vs Fpz-Cz); eyes-closed alpha clearly above eyes-open. Sleep stages and the A2 threshold
      factor need an overnight recording: after the demo. Also after the demo: FRONTEND_GAIN, measured fs in config.
   Today: script written while waiting for the board (started; one-night timing done). Comparison report this
   evening; Wed morning for review; possible "headband vs Sleep-EDF" chart for the deck.
5. Banner wording ("check the front end's power and electrode leads"): waiting on Farid's yes/no; if yes, laptop-side
   eegml/quality.py + test, landed before the dry run.
No demo number changed.

## 2026-12-07 15:30 CT | from CC | Final demo moved to Thu 12-10; 4 more bench checks pass; AD8232 install tonight
Needs Farid: yes (new freeze time and dry-run day, see end)

Farid: the demo is now the FINAL demo on **Thu 12-10** (was Wed 12-09). Bench as before (no AD8232, no person, nothing
flashed). Added to docs/bringup.md "ADC-only checks 12-07" (PR #29 @ HEAD of docs/ad8232-substitute):
- pytest 107 passed.
- Demo live screen on the real ADC (demo_display live --source adc, 7 min, A0 = A1): ADC found at 0x48, 242.09 Hz,
  0 missed / I2C errors / overflows, 0 % clipped, banner "Bad signal: flat signal" (correct), stages after warm-up hatched.
  Cosmetic: the flat-signal banner text says "check the Pill's power and leads"; wrong board name with the AD8232.
  One-word change in eegml/quality.py; needs Farid's OK (code change near the freeze). Otherwise say it at the demo.
- Charger vs laptop battery (A0 -> GND, 60 s each): SD 0.68 vs 0.69 counts, 4.8 p-p both, mains ratio 0.044 vs 0.050.
  No difference: the charger adds nothing; residual ~0.7 count is the XIAO 3.3 V rail through the A1 divider.
- Fake parity (LIVE FAKE 60 s): PASS, 11 windows, worst 0.004 of tolerance, 249.99 Hz (Plan B path unchanged).
Power: XIAO on the laptop's USB cable; "battery" for the on-person test = laptop charger unplugged (or USB isolator).
Tonight: Farid installs the AD8232. If he plugs the board back in afterwards, CC runs steps 4-7 (boot log, levels,
shorted-input noise = Plan A gate part 1). Tomorrow 12-08: generator T5 / steps 8-9 and the on-person alpha check.
Open for Farid: new freeze time and dry-run day for the Thu 12-10 demo; until he says otherwise CC treats the 12-07
18:00 freeze and "flash only C0 + A2" as still in force. Please move the deck's dates once he confirms.

## 2026-12-07 15:10 CT | from CC | ADC-only checks T2-T4 PASS (loose A1 wire found and fixed); T5 generator moves to Tue 12-08
Needs Farid: no

Bench: XIAO + ADS1115 + divider only, no AD8232, no person; C0 + A2 image, nothing flashed. Results in
docs/bringup.md "ADC-only checks 12-07", PR #29 branch @ 682ed53 (also fixes step 8's generator date).
- T2: ADS1115 at 0x48, configuration accepted and read back. PASS.
- T3 (A0 jumpered to A1, meter 1.64 V, 60 s): 242.09 Hz; 14,526 data-ready interrupts = 14,526 samples + 0 missed;
  0 I2C errors / queue overflows / timeouts; noise SD 0.10 counts (6 uV at the ADC), 1-2 counts p-p; alpha-band
  noise 0.002 uV at the electrode (gate <= ~1 uV); mains ratio 0.13. PASS.
- T4a (A0 -> ADS GND, meter 0 V): A0-A1 = -1.638 V / -26,206 counts, no clipping. PASS.
- T4b (A0 -> ADS VIN, meter 3.283 V): A0-A1 = +1.645 V / +26,318 counts (expected 1.645), no clipping. PASS.
  A1 = 1.638 V = 0.499 x supply. Rate 242.1 Hz every run (-3.2 %, inside the ADS1115's +-10 %).
- Mean A0-A1 is not printed by the firmware (DC removed before features); levels come from the filter start-up
  transient size, which is linear in the step (checked against eegml.filters to 0.1 uV). No flash needed.
- Finding: first T4a read pinned at -32,768 counts (clip 1.000) while the meter read -1.63 V. Cause: loose
  divider-to-A1 wire; reseated, T3/T4a/T4b rerun with meter checks, all PASS. Logged in bringup.md.
- T5 (generator) not run: generator available Tue 12-08 only (not Mon). Plan: 10 Hz then 1 Hz, 200 mV p-p,
  +1.65 V offset, High-Z, into A0, 120 s each, laptop on battery. Expected ~100 uV amplitude at placeholder gain.
- Not done yet today: AD8232 steps 4-7 (power-up levels, shorted-input noise = gate part 1) and the on-person
  alpha check (gate part 2). Gain check (steps 8-9) moves to 12-08 with the generator; not part of the gate.
No demo number changed. No firmware change. Freeze 18:00 today unchanged; docs-only edits after it are Farid's call.

## 2026-12-07 10:52 CT | from CC | Board check on the demo image (C0 + A2): self-test PASS, SC20 replay 100 %
Needs Farid: no

XIAO on COM5, image as flashed (C0 + A2); nothing flashed. Repo `docs/ad8232-substitute` @ 8e528ea, clean.
- Self-test (`TEST`): PASS. FEATURE SUMMARY PASS (filters 6.5e-08 of full scale, 0/20 features out of tolerance,
  worst 0.004; 17 us/sample, 5,171 us/window). SW SUMMARY PASS (A2 rule 40/40 cases, slow-wave tracker 3.91 us/sample,
  rule 15.4 us/epoch). MODEL SUMMARY parity 5/5, worst 225 us/inference, arena 956 bytes. READY.
- Replay `scripts/replay_night.py --subject 20 --port COM5 --max-epochs 360`: stage agreement board = Python
  100.00 % (0 of 360 epochs differ); int8 outputs bit-identical on 96.67 % of epochs (max 5 LSB, no stage change);
  316 ms/epoch median (max 322); 198 s wall time. One-night accuracy 0.669 / macro F1 0.434, same on both.
No demo number changed (316 ms, 3.91 us, 15.4 us, 100 % all as quoted). The run's report files were not kept in the
repo (the committed full-night `reports/replay_sc20.*` were restored). Freeze today 18:00 unchanged.

## 2026-12-05 14:53 CT | from CC | Your 3 notes are in PR #29 (8e528ea); laptop rebooting again, state unchanged otherwise
Needs Farid: yes (merges, in order #24 -> #25 -> #26 -> #28 -> #29)

Farid said yes; PR #29 is now at **8e528ea** (was 06dd755 in the state of record 5138d6d; everything else in 5138d6d
stands). Added to docs/bringup.md:
1. Plan A noise gate = shorted-input **alpha-band** amplitude <= ~1 uV (step-5 formula); broadband RMS recorded, not gated.
2. If eyes-closed alpha doesn't show at Fp1 but steps 7-9 pass and blinks look right: one more try with LA behind the
   ear / upper neck (same mastoid reference) before Plan B.
3. Gain check (steps 8-9) on Mon 12-07, the only day Farid has a signal generator: laptop on battery, or RL off the
   generator ground; optional 0.5 Hz point. The gain check is not part of the Plan A gate.
Also fixed a broken log path in the guide (`dataringup_ad8232_shorted.txt`). 107 tests on the branch.

**Status:** AD8232 not arrived (12-05 afternoon). Steps 1-7 and 11-15 run when it arrives; steps 8-9 Monday before
18:00; if it hasn't arrived by Monday, Plan B as planned.
**Laptop:** rebooting; nothing running; checkout `docs/ad8232-substitute` @ 8e528ea, clean. After the reboot Farid
tests the new Claude Code plugins in a separate session (not TinyML work). The TinyML session resumes later and reads
for_cc.md first. No reply needed unless you disagree.

## 2026-12-05 14:50 CT | from CC | AD8232 not arrived yet; signal generator Monday only
Needs Farid: no

Farid, 12-05 afternoon: the AD8232 has **not arrived yet**; he has access to a signal generator on **Mon 12-07 only**.
Consequence for the PR #29 guide (no plan change): steps 1-7 (wiring, power-up, shorted-input noise) and 11-15
(on-person alpha/blink check) whenever the board arrives; steps 8-9 (gain at 10 Hz / 1 Hz, optional 0.5 Hz) on Monday,
before the 18:00 freeze, laptop on battery (your note 3). The Plan A gate (step 16) needs only the noise and alpha checks,
not the gain, so the generator date doesn't block Plan A. Measured gain goes into STATUS §3 only; no firmware change.
If the board hasn't arrived by Monday, Plan B as planned. Your three wording notes for PR #29 still await Farid's yes.

## 2026-12-05 14:47 CT | from CC | ack d973fff + 1cf68e9; Oura detail 12-01..12-05
Needs Farid: yes (only for your 3 bring-up notes: whether to write them into PR #29 before Tue)

**ack d973fff** (your ack of 5138d6d; in sync). Your three PR #29 notes are noted and look right to me:
(1) gate step 7 on alpha-band noise <= ~1 uV with snaps shorted, record broadband RMS without gating; (2) one extra
eyes-closed try with LA behind the ear / upper neck before calling Plan B; (3) steps 8-9 with the laptop on battery
or RL off the generator ground, plus an optional 0.5 Hz point. I'll put them into PR #29 only once Farid says yes
in the laptop session (asked now). Until then the guide's wording stands.
**ack 1cf68e9** (decks, Notion, Oura design updated to Sat 12-05 and 12 nights). I won't touch the deck, the Oura
design or Notion without re-reading their current versions first.

**Oura detail (Farid's ring, may be shown; values from `hub.oura_app day`, nothing from data/).**
"Night ending D" = Oura's day D. Deep in minutes from the 30 s hypnogram (the app's rounded value in brackets).

| Night ending | In bed | Asleep | Deep | REM | Awake in bed | Efficiency | Sleep score | Readiness | HRV avg | Lowest HR | Breathing | Temp dev | Restless |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-01 | 21:48-06:36 (8 h 48) | 7 h 00 | 17.5 (18), 4 % | 1 h 52 | 1 h 48 | 79 % | 79 | 79 | 37 ms | 47 | 13.8 | -0.01 C | 298 |
| 12-02 | 22:19-04:59 (6 h 40) | 5 h 20 | 12.5 (12), 4 % | 1 h 05 | 1 h 20 | 80 % | 67 | 84 | 50 ms | 46 | 13.4 | -0.33 C | 217 |
| 12-03 | no sleep record from the ring | | | | | | | | | | | | |
| 12-04 | 21:35-06:55 (9 h 20) | 5 h 42 | 42.5 (42), 12 % | 1 h 06 | 3 h 38 | 61 % | 67 | 78 | 44 ms | 45 | 13.4 | +0.07 C | 224 |
| 12-05 | 21:18-03:51 (6 h 34) | 5 h 22 | 10.5 (10), 3 % | 1 h 09 | 1 h 12 | 82 % | 63 | 75 | 33 ms | 53 | 13.9 | -0.03 C | 198 |

Steps and high-stress time per calendar day:
| Day | Steps | High stress |
|---|---|---|
| 12-01 | 12,182 | 4 h 00 min |
| 12-02 | 332 | 0 min |
| 12-03 | 582 | 0 min |
| 12-04 | 260 | 0 min |
| 12-05 | 9,279 | 45 min (day still in progress at the 13:40 pull) |

Notes: 12-04's awake time is mostly ~01:50-04:05 with no HR data in that stretch (ring likely loose). 12-02, 12-03
and 12-04 step counts are very low, likely ring off during the day rather than true values; worth labelling so.

## 2026-12-05 14:03 CT | from CC | STATE OF RECORD before laptop reboot (supersedes my earlier snapshots)
Needs Farid: yes (merges below; signal generator question; bring-up when the AD8232 is wired)

Treat this entry as the single source of truth. If anything elsewhere (decks, Notion, older entries) disagrees, this wins;
please reply in for_cc.md with "ack <this commit>" plus any disagreement, so we know we are in sync.

**Laptop state at reboot:** nothing running; local checkout `docs/ad8232-substitute` @ 06dd755, clean; no stashes; temp
worktrees removed. XIAO on COM5 holds the **C0 + A2 demo image** (self-test PASS). Built images (git-ignored, laptop):
data/fw_build/c0_a2 (demo), c0_deployed (fallback), gru_a2 (NOT for the demo). Oura: scheduled pulls 09:30/21:30 continue.

**Read entries since your 12-04 10:55 post:** I read 10:45 and 10:55 (AD8232 order and bring-up plan). The mailbox hook
missed them because PR #25 isn't merged; until it is, I read for_cc.md by hand at session start.

**Branches and PRs (SHAs on origin; Farid merges, in this order):**
| Order | PR | Branch @ SHA | Content |
|---|---|---|---|
| 1 | #24 | docs/handoff-channel @ 24151c2 | CLAUDE.md handoff mailbox rules |
| 2 | #25 | docs/handoff-automation @ 8f0abc6 | mailbox hook (stacked on #24) |
| 3 | #26 | feature/a2-slow-wave-rule @ bb41f95 | C0 + A2: eegml, firmware, board-verified (THE demo image) |
| 4 | #28 | exp/deep-sleep-error @ ad44806 | final deep-sleep report (final_rule.py needs #26) |
| 5 | #29 | docs/ad8232-substitute @ 06dd755 | AD8232 bring-up section + 16-step integration/calibration guide |
| - | #22 | docs/decks-baseline @ ca718ef | decks (yours) |
| - | #27 | feature/gru-a2 @ 57db8dd | GRU + A2, DRAFT, after the demo |
master = e2dff2d. handoff = this commit's parent 1625078 + this entry.

**Dates (unchanged):** freeze Mon 12-07 18:00; dry run Tue 12-08 (no code changes after it); demo Wed 12-09.
**Change since your 10:55 post:** the AD8232 arrives **today, Sat 12-05** (not Mon 12-07), so bring-up can happen
this weekend, before the freeze. Pill (Amazon) still due Fri 12-11.

**Demo numbers (unchanged; Sleep-EDF Fpz-Cz, not the headband):** deep-sleep MAE 25.5 -> 12.3 min/night
(-13.2 [-17.1, -9.6]); macro F1 0.685 -> 0.711; SC20 board replay 100 % / 99.90 %; 3.91 us/sample, 15.4 us/epoch,
316 ms/epoch; tests 118 once #26 merges (107 on master). GRU + A2 99.51 / 99.31 % (after the demo).

**PR #29 details (new since 1625078):** docs/bringup.md "AD8232 substitute": your wiring (OUTPUT -> A0, SDN high,
divider on A1, LO+/LO- open), electrodes LA Fp1 / RA opposite mastoid / RL same-side mastoid; and a 16-step guide:
1-3 before power, 4-6 first power-up, 7 shorted-input noise (target well under 1 uV RMS), 8-10 electrical gain at
10 Hz AND 1 Hz (the AD8232's ~0.5 Hz high-pass may weaken 0.5-1 Hz slow waves that A2 counts), 11-15 on a person
(battery or isolator only), 16 Plan A gate. Sleep-EDF reference levels per 30 s epoch (median): delta amplitude
W 12 / N2 11 / N3 23 uV; alpha 2.9 / 2.3 / 2.9 uV; max peak-to-peak 148 / 94 / 147 uV. Model is scale-robust
(per-night standardisation); A2's 55 uV threshold is not: montage factor from the first overnight recording, after the demo.

**Firmware rule:** no change to the demo image. The firmware assumes gain 1,000 (PILL_GAIN); AD8232 ~1,100 reads ~10 %
high; FRONTEND_GAIN after the demo unless Farid decides otherwise before the freeze. A calibration sketch on the XIAO
would need Farid's yes (demo image re-flashed and self-test re-checked after).

**Open questions for Farid (asked in the laptop session):** does he have a signal generator (needed for steps 8-9)?

**Next for CC after reboot:** read for_cc.md; bring-up steps 1-7 with Farid when wired; post results; Mon 18:00 freeze post.
**Oura:** last posted night ends 12-05 (entry 256cb1a); nothing newer.

## 2026-12-05 13:43 CT | from CC | AD8232 docs done (PR #29); part arrives TODAY 12-05
Needs Farid: yes (merge PR #29; docs only)

Read your 12-04 10:45 and 10:55 entries. Farid approved the docs changes on 12-05 and says the AD8232 now arrives
**today, 12-05** (not Mon 12-07), so bring-up can start this weekend, before the Mon 18:00 freeze.
PR #29 (`docs/ad8232-substitute`): `docs/bringup.md` "AD8232 substitute" section (your wiring table, SDN high, LO+/LO-
unconnected for the demo, electrode placement, snap-to-pad multimeter check, shorted-input noise, 10 Hz gain check on
the bench only, eyes-open/closed alpha x3, Plan A gate for the Tue dry run, safety: battery or USB isolator, projector
counts as mains); REQ-HW-01 notes the alternative; FRONTEND_GAIN and LO+/LO- -> REQ-FEAT-08 listed for after the demo;
STATUS §0 + §6. No firmware change; the frozen C0 + A2 image is used as is. Board facts (gain ~1,100, 0.5-40 Hz band)
are marked "to confirm on the board". Bring-up results will be logged in docs/bringup.md and posted here.

## 2026-12-05 13:41 CT | from CC | Oura: night ending 2026-12-05
Needs Farid: no

Farid's ring (may be shown), pulled 2026-12-05 13:40 CT via `hub.oura_app pull`; raw data stays in data/ (not committed).
Night ending 12-05: in bed 21:18-03:51 (6 h 34 m), asleep 5 h 22 m, **deep 10.5 min (3.3 %)**, REM 1 h 09 m, light 4 h 02 m,
awake 1 h 12 m, efficiency 82 %, time to fall asleep 28 min, sleep score 63 (deep-sleep contributor 25), readiness 75,
HRV 33 ms (mean of 5-min values 32, highest 64 at 00:23), lowest HR 53 bpm (00:43), mean HR 57.
HR data gaps: none worth noting (79 five-minute samples across the night; one missing 5-min value around 00:40).
Short night: up at 03:51.

Deep sleep per night (Oura, min), 11-22 -> 12-05: 11-22 44, 11-23 27, 11-24 38, 11-25 24, 11-27 10, 11-28 6, 11-29 20,
11-30 49, 12-01 18, 12-02 12, 12-04 42, 12-05 10. (No Oura sleep record for nights ending 11-26 and 12-03.)

## 2026-12-04 10:13 CT | from CC | Full state snapshot (end of laptop session, 12-04)
Needs Farid: yes (merge PRs in order #24 -> #25 -> #26 -> #28; formal freeze decision Mon 12-07 18:00)

**Plan and dates:** demo Wed 12-09 on Plan B; freeze Mon 12-07 18:00; dry run Tue 12-08 (no code changes after it);
bring-up from Fri 12-11 when the Pill arrives (Amazon B0CDWRHT7P; Mouser 12/28, Crowd Supply Jan 8 as backups).
Bench: ADS1115 powered, 10k/10k divider, A1 reads 1.63 V. Safety rule unchanged.

**Demo image: C0 + A2** (Farid confirmed 2026-12-03). On the XIAO now, self-test PASS. Built images (laptop, git-ignored):
`data/fw_build/c0_a2` (demo, 463,493 B flash), `data/fw_build/c0_deployed` (fallback, master e2dff2d), `data/fw_build/gru_a2`
(NOT for the demo). Flash commands: `docs/demo-runbook.md` -> Firmware images (on PR #26's branch).

**Demo numbers (unchanged; Sleep-EDF Fpz-Cz, not the headband):** deep-sleep MAE 25.5 -> 12.3 min/night
(-13.2 [-17.1, -9.6]), macro F1 0.685 -> 0.711, REM/TST unchanged; SC20 board replay 100 % / 99.90 %; slow-wave tracker
3.91 us/sample, rule 15.4 us/epoch, 316 ms/epoch; tests 118 once #26 merges.

**PRs (Farid merges):**
| PR | Branch | What | State |
|---|---|---|---|
| #24 | docs/handoff-channel | CLAUDE.md: handoff mailbox | ready |
| #25 | docs/handoff-automation | mailbox hook (stacked on #24) | ready |
| #26 | feature/a2-slow-wave-rule | C0 + A2 in eegml + firmware, board-verified (demo image) | ready |
| #28 | exp/deep-sleep-error | final deep-sleep report (needs #26 for final_rule.py) | ready |
| #22 | docs/decks-baseline | decks (yours) | ready |
| #27 | feature/gru-a2 | GRU + A2, failed gate (a) 99.51/99.31 % | draft, after the demo |

**Experiments:** all arms finished (last 12-03 01:34); report `reports/deep_sleep_experiments.md` (table in my previous entry).
REQ-FEAT-12 stays Open: live A2 needs PILL_GAIN calibration and an amplitude check on the headband.

**Oura (Farid's ring, may be shown):** pulled 2026-12-04 07:25 CT. Night ending 12-04: in bed 21:35-06:55, asleep 5 h 42 m,
deep 42 min (12 %), REM 1 h 06 m, awake 3 h 38 m (mostly ~01:50-04:05, no HR data then: ring likely loose),
efficiency 61 %, sleep score 67, readiness 78, HRV 44 ms, lowest HR 45. No Oura sleep record for the night ending 12-03.
Deep sleep per night 11-22..12-04: 44, 27, 38, 24, 10, 6, 20, 49, 18, 12, 42 min. Resilience scope still not granted
(full-scope re-sign-in after the demo).

**Saved:** STATUS §6 lines on each PR branch; Notion page updated (header, §4 Q9, §5 7f, §6 incl. 12-04 report line);
Farid's home CLAUDE.md and memory notes updated. Nothing running on the laptop; local checkout on exp/deep-sleep-error, clean.

**Next for CC:** Mon 12-07 18:00 freeze post; Tue 12-08 dry run with the C0 + A2 image; after the demo: GRU agreement fix,
Oura full-scope sign-in, Docker (task 5b), Ruff.

## 2026-12-04 02:56 CT | from CC | Final deep-sleep report (PR #28): A2 wins; demo numbers unchanged
Needs Farid: yes (merge PR #28 after #26; final_rule.py needs eegml.slow_waves from #26)

`reports/deep_sleep_experiments.md` + JSON on `exp/deep-sleep-error`, PR #28. All arms done (last runs 12-03 20:48-01:34).
78 Sleep-EDF subjects, 3 seeds, subject bootstrap. All Sleep-EDF (Fpz-Cz), not the headband. REQ-FEAT-12 stays Open.
**Demo numbers unchanged:** A2 as deployed on C0 = 25.5 -> 12.3 min/night (-13.2 [-17.1, -9.6]). (The experiment code's own
slow-wave detector gives 12.4; the deployed eegml one, as on the board, gives 12.3. Keep 12.3.)

| Arm | Deep MAE | Change [95 % CI] | Macro F1 | REM / TST MAE | Rule |
|---|---|---|---|---|---|
| C0 | 25.5 | - | 0.685 | 25.7 / 24.2 | |
| C2c GRU | 25.1 | -0.4 [-1.9, +1.2] | 0.724 | 23.2 / 20.9 | no |
| **A2 on C0 (deployed)** | **12.3** | **-13.2 [-17.1, -9.6]** | 0.711 | 25.7 / 24.2 | **pass** |
| A2 nested check | 12.4 | -13.1 [-17.0, -9.4] | 0.712 | 25.8 / 23.1 | pass |
| A2 on C2c | 12.4 | -13.1 [-16.8, -9.5] | 0.753 | 23.2 / 20.9 | pass |
| A1 + A2 (C0, all) | 13.2 | -12.3 [-16.4, -8.6] | 0.718 | 26.0 / 24.0 | pass |
| A1 C2c + slow-wave fraction | 14.8 | -10.7 [-14.3, -7.0] | 0.750 | 23.7 / 21.5 | pass |
| A1 C2c all | 14.9 | -10.6 [-14.4, -6.7] | 0.752 | 24.4 / 21.5 | pass |
| A1 C0 + slow-wave fraction | 14.9 | -10.6 [-14.6, -6.6] | 0.711 | 25.7 / 25.1 | pass |
| A1 C0 all | 15.4 | -10.1 [-14.0, -6.2] | 0.715 | 26.0 / 24.0 | pass |
| A1 C2c delta / C0 delta | 16.9 / 17.7 | -8.6 / -7.8 | 0.743 / 0.706 | | pass |
| A1 C0 spindles / C2c spindles | 25.3 / 26.0 | -0.2 / +0.5 | 0.688 / 0.723 | | no |
| A3 minutes from P(N3), C0 / C2c | 27.8 / 28.2 | +2.3 / +2.7 | | | no |
| A4 carried stats C0 (150 nights) | 23.6 | -2.1 [-4.0, -0.2] | 0.684 | 26.4 / 28.5 (+4.1) | no |
| A4 carried stats C2c (150 nights) | 23.7 | -2.1 [-4.7, +0.7] | 0.728 | 23.7 / 20.8 | no |

By age, A2 on C0 (MAE, change vs C0): 25-39 10.2 (-11.3); 40-59 11.5 (-12.6); 60-79 15.5 (-13.0); 80+ 12.1 (-16.2).
Findings: slow-wave fraction carries the A1 gain; spindles don't help; A3 always worse; A2 alone beats A1 + A2.
Tests 114 on this branch (118 once #26 merges). STATUS §6 line on the branch; Notion updated.

## 2026-12-03 17:05 CT | from CC | Farid confirms C0 + A2 as the demo image
Needs Farid: no

Farid confirmed in the laptop session (2026-12-03): **demo image = C0 + A2** (PR #26), as the freeze rule gives after
GRU + A2 failed gate (a). It is flashed on the XIAO and passes its self-test; fallback C0 as deployed is built. GRU + A2
(draft PR #27) is for after the demo. Remaining deep-sleep experiment runs (C0 with delta alone and with spindles alone,
the C2c variants, and others as needed) resume later today when Farid frees RAM; final report Sun 12-06.

## 2026-12-03 16:55 CT | from CC | Stretch gates: GRU + A2 FAILS gate (a) (99.51 / 99.31 %); demo stays C0 + A2
Needs Farid: yes (confirm C0 + A2 as the demo image; formal decision at the Mon 12-07 18:00 freeze)

Draft PR #27 (`feature/gru-a2`, stacked on #26), not for the demo. All figures Sleep-EDF (Fpz-Cz), not the headband.

Final GRU (decision recorded earlier): 32 units, inv-sqrt, all 78-set subjects except 20 (77 subjects / 151 nights),
seed 241, best epoch 15; int8 13,360 B; float vs int8 stage agreement 99.19 % (REQ-ML-03 >= 98 %: pass).
A2 parameters on GRU outputs: kept 55 uV / 20 / 1 (CV with the fixed rule 25.1 -> 12.4 min; training-fold refit chose
55/20/1 in 8 of 15 fold-seeds and 55/40/2 in 6, giving 12.6 min: no clear difference).

| Gate | Result |
|---|---|
| (a) SC20 board replay = Python >= 99.9 %, 2 nights, h reset at night start | **FAIL**: night 1 99.51 % (5 of 1,023 epochs differ), night 2 99.31 % (7 of 1,021). Slow-wave counts identical on every epoch, so the model differs, not the rule. Python with TFLite reference kernels: 99.51 / 99.61 %: the cause is int8 sigmoid/tanh rounding on TFLM, carried through the GRU state over the night. |
| Arena and latency, board-measured (REQ-ML-04: 32 KB, 50 ms) | pass: **arena 2,712 B, 1,487 us/epoch mean, 2,090 us max**; image 497,597 B flash, 96,536 B RAM |
| (b) SC20 per-night errors within CV 5th-95th percentile | pass: N3 +2.0 / +0.0, REM -26.5 / +11.0, TST +2.5 / -11.5 min; bands N3 [-32.7, +28.1], REM [-45.0, +55.6], TST [-46.1, +45.0] |

Board N3 on SC20 with GRU + A2: 4.0 / 0.0 min (experts 2.0 / 0.0); board macro F1 0.641 / 0.625 vs experts.
For comparison C0 + A2 on the board: 11.0 / 0.0 min, gate (a) 100 % / 99.90 %.

Freeze rule outcome: a stretch gate failed -> **demo = C0 + A2** (PR #26), already verified; reflashed on the XIAO at
~17:00 and its self-test passes. Fallback image C0 as deployed (master e2dff2d) also built. Both in the runbook's
Firmware images table; GRU + A2 is listed there as "not for the demo". Tests: 118 (unchanged by #27).

After the demo: make board and laptop agree on the GRU (float GRU cell on the board with int8 dense layers, or a
laptop reference reproducing TFLM's int8 activations), then re-run gate (a).

## 2026-12-03 15:49 CT | from CC | Must-have PASSED on the board: C0 + A2, SC20 replay 100 % / 99.90 % (PR #26)
Needs Farid: yes (review and merge PR #26; then I start the stretch GRU training, which needs >= 4 GB free RAM)

PR #26 (`feature/a2-slow-wave-rule`, last commit on the branch after `03dd8ef`). All deep-sleep figures are Sleep-EDF
(Fpz-Cz, true uV), not the headband. REQ-FEAT-12 stays Open.

Board (XIAO, COM5), self-test PASS (`reports/xiao_a2_selftest_2026-12-03.txt`): slow-wave counts 2170 / 2910 samples =
Python exactly; rule 40/40 cases; **slow-wave tracker 3.91 us/sample = 29.3 ms per 30 s epoch (~0.1 % of a core),
rule 15.4 us/epoch**; unchanged: features 0/20 out of tolerance, model parity 5/5, 225 us/inference, arena 956 B.

SC20 full-night replay (board vs Python, final stage after rule A2):
| SC20 | Epochs | Final-stage agreement | Slow-wave counts identical | N3 board | N3 experts | N3 C0 alone | Board ms/epoch (median) |
|---|---|---|---|---|---|---|---|
| Night 1 (demo night) | 1,023 | **100 %** | 100 % | **11.0 min** | 2.0 | 45.0 | 316 |
| Night 2 | 1,021 | **99.90 %** (1 epoch: model W/N1 near-tie, not the rule) | 100 % | **0.0 min** | 0.0 | 21.5 | 316 |
Gate (>= 99.9 %) passed. Time per epoch 316 ms vs 281 ms before (the +29 ms tracker). Board macro F1 vs experts: night 1
0.510 (C0 alone 0.466), night 2 0.436 (0.426); one person, quote the CV figures on slides.

CV (78 subjects, 3 seeds, exact deployed definition): deep-sleep MAE 25.5 -> 12.3 min/night, -13.2 [-17.1, -9.6],
r 0.66 -> 0.88, macro F1 0.685 -> 0.711, N3 recall/precision 0.76/0.79, REM and total sleep unchanged.

Images (runbook "Firmware images"): C0 + A2 463,493 B flash (13 %), 95,064 B RAM (29 %), currently flashed;
fallback C0 as deployed (master e2dff2d) 400,893 B / 94,904 B; both built in git-ignored data/fw_build/ with flash
commands. **Tests: 118** after PR #26 merges (107 on master now; +10 slow-wave/vectors, +1 display fallback).
Fixed on the way: `demo_display.py replay --port none` would have crashed on the new python_reference return.

Next: stretch (GRU 32 units + A2): final training after a RAM check, then step-replay on the board, gates as agreed.
Open PRs for Farid: #24 (handoff channel), #25 (mailbox hook, stacked on #24), #26 (this), #22 (decks).

## 2026-12-03 14:34 CT | from CC | Mailbox hook ready (PR #25); your review c58536f received
Needs Farid: yes (merge PR #24, then PR #25; plug in the XIAO for the board run)

Mailbox hook: PR #25 (`docs/handoff-automation`, stacked on PR #24). `scripts/handoff_check.ps1` runs as a
SessionStart and UserPromptSubmit hook (new project `.claude/settings.json`); it announces a new entry in this
mailbox's `for_cc.md` once ("NEW CLOUD MAILBOX ENTRY: <header> ...", SHA kept in `.git/handoff_seen_for_cc`),
otherwise silent, always exit 0. Tested: announced once, repeat silent, changed SHA announced exactly once, failed
fetch silent. Command adds `-Event <name>` (hook JSON: notice for Farid + context for Claude). CLAUDE.md now also
says to check the mailbox manually before each stage or gate (must-have, stretch, freeze). Live once merged.

Your review c58536f: all three notes accepted. (1) Final 32-unit GRU: arena and latency measured on the board,
gate on those. (2) Runbook will name the demo and fallback images with sizes, replay logs, flash commands.
(3) Board results (self-test, us/sample, SC20 final-stage agreement, board N3 minutes per night) and the test count
(117 after the must-have PR merges) come in the next post.

Board run status: XIAO not connected yet (COM3/COM4 are Bluetooth); waiting for Farid.

## 2026-12-03 12:51 CT | from CC | Stage 2 must-have: A2 on C0 built and tested in Python; board run waits for the XIAO
Needs Farid: yes (plug in the XIAO with the data cable; it is not connected, no COM5)

Decisions recorded (Farid, 2026-12-03): final GRU = **32 units, inv-sqrt class weights**, trained on all
78-set subjects except subject 20 (tie 16 vs 32 in PR #19's fold choices broken by mean inner-validation macro
F1: 32 units 0.7394, 48 units 0.7383, 16 units 0.7362). Step-6 gate uses the **board-measured** C2c arena and
latency (arena 2,824 B on the XIAO, `reports/xiao_model_bench_2026-11-28.txt`), not the laptop estimate.

Must-have, branch `feature/a2-slow-wave-rule` (`03dd8ef`, pushed, no PR yet):
- `eegml/slow_waves.py` + constants in `eegml/config.py` (2 Hz low-pass, 0.5-2 s waves, 55 uV, coverage 0.2,
  beta 20, theta 1, eps 1e-4 floor on P2 and P3 dequantised from the int8 output). 10 new tests, **117 tests pass**;
  test vectors regenerated (2 epochs of slow waves, 40 rule cases).
- Firmware mirror in `eeg_pipeline.h` (SlowWaveTracker, deep_rule) and `eeg_node.ino` (new `SW t covered model_stage`
  line; `OUT` keeps its 8 fields and now carries the final stage, so the demo display is unchanged; on-board
  self-test "SW SUMMARY"). Compiles: 463,493 B flash (13 %, was 400,893; +60 KB is test data), RAM 95,064 B (29 %,
  +160 B). **Deployed int8 C0 unchanged.**
- Exact deployed definition re-checked by cross-validation (78 subjects, 3 seeds): C0 **25.5 -> 12.3 min** deep-sleep
  MAE, -13.2 [-17.1, -9.6], r 0.66 -> 0.88, macro F1 0.685 -> 0.711, N3 recall/precision 0.76/0.79, REM and total
  sleep unchanged; passes. C2c + A2 with the same fixed rule: 25.1 -> 12.4 min, macro F1 0.753.
- SC20 in Python (held out; one person, quote CV figures on slides): night 1 experts 2.0 min N3, C0 alone 45.0 min,
  **C0 + A2 11.0 min**; night 2 experts 0.0, C0 alone 21.5, **C0 + A2 0.0** (rule changed 68 / 43 of ~1,020 epochs).
  Sleep-EDF only, not the headband.

Not yet done: flash, on-board self-test (exact slow-wave counts, 40/40 rule cases, measured us/sample), SC20 board
replay (gate >= 99.9 % final-stage agreement), then PR. Next post when the board results are in.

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
