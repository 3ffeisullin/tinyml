# Demo runbook: Wednesday 2026-12-09

What to run, in what order, what to say, and what to do when something fails. Rehearsed on the laptop
on 2026-11-23 from `master` (`c970443`) and again, timed, on 2026-11-30 from `master` (`1da730d`), Plan B end to end; results in [Rehearsal log](#rehearsal-log).

- **Plan B is the default.** Plan A only if the parts arrive and are brought up by Tuesday 12-08.
- **Plan A** (parts brought up and dry-run by Tuesday 12-08): replayed night on the board → **live EEG from the
  headband** → Oura screen.
- **Plan B** (default; parts not here or not brought up by Tuesday 12-08): the same, with the live view on the board's fake
  source instead of the headband.

Total about 12–15 min plus questions. One board, one COM port: the replay and the live view run **one
after the other**, never at the same time (switching between them needs nothing; rehearsed).

## Schedule

The demo moved from Friday 11-27 to Friday 12-04 (Farid, 2026-11-26), then to **Wednesday 12-09**: the BioAmp EXG
Pill and ADS1115 did not arrive on 12-01 (new date unknown). The project readout on Wednesday 12-03 was accepted,
with one request: reduce the per-night deep-sleep error (experiments on Sleep-EDF, `docs/deep-sleep.md` §6).

| Day | What |
|---|---|
| Wed 12-03 | Readout accepted; deep-sleep experiments start (Sleep-EDF only, no firmware or model change) |
| Thu 12-04 – Sun 12-06 | Deep-sleep experiments; **Sun 12-06 evening:** results and decision rule; Farid decides whether a winner goes on the board |
| Mon 12-07 | Bring-up per [`docs/bringup.md`](bringup.md) if the parts have arrived. **Freeze 18:00:** no firmware or model change after this; any run still going is stopped |
| Tue 12-08 | Day-before checklist below, one full timed dry run. **Plan A only if the parts are brought up by Tuesday**; otherwise Plan B |
| Wed 12-09 | Morning checklist, demo |

Plan B is rehearsed (2026-11-23) and needs nothing new, so it stays the fallback at every step.

## Firmware images (decided at the Mon 12-07 18:00 freeze)

Both images are kept built and verified; the freeze decides which one is flashed for the demo (Stage 2 rule:
GRU + A2 if every stretch gate passes, else C0 + A2, else C0 as deployed). No code changes after the Tue 12-08 dry
run. Build folders are under git-ignored `data/fw_build/`; each image can be rebuilt from its commit.

| Image | Source | Size | Board checks | Flash |
|---|---|---|---|---|
| **C0 + A2** (current candidate) | `feature/a2-slow-wave-rule` `03dd8ef` | 463,493 B flash (13 %), 95,064 B RAM (29 %) | Self-test PASS (`reports/xiao_a2_selftest_2026-12-03.txt`); SC20 replay final-stage agreement night 1 100 %, night 2 99.90 % (`reports/replay_sc20.md`, `reports/replay_sc20_n2.md`) | `& $cli upload --fqbn esp32:esp32:XIAO_ESP32S3 -p COM5 --input-dir data\fw_build\c0_a2 firmware\eeg_node` |
| C0 as deployed (fallback) | `master` `e2dff2d` (same firmware as rehearsed 11-30) | 400,893 B flash (11 %), 94,904 B RAM (28 %) | Rehearsal log below (2026-11-30): self-test PASS, SC20 360-epoch replay board = PC 100 % | `& $cli upload --fqbn esp32:esp32:XIAO_ESP32S3 -p COM5 --input-dir data\fw_build\c0_deployed firmware\eeg_node` |
| GRU + A2 (stretch) | not built yet | — | gates in STATUS §5 task 7f | — |

Rebuild an image: check out its commit, then `& $cli compile --fqbn esp32:esp32:XIAO_ESP32S3 --output-dir data\fw_build\<name> firmware\eeg_node`.
With A2 the board prints `SW t covered model_stage` before each `OUT` line; `OUT` (8 fields) carries the final stage,
so the display needs no change. Deep-sleep figures from A2 are on Sleep-EDF (Fpz-Cz, true µV), not the headband.

## Safety first (REQ-SAFE-01..03), Plan A only

Electrodes on a person only when nothing connected to the person's circuit touches mains:

- **A projector or external monitor on the laptop counts as mains** (its HDMI/USB-C cable carries
  ground). With a projector connected, the XIAO goes through the **USB isolator**; no exceptions.
- Without a projector: laptop on battery, charger unplugged, nothing else plugged in; or the isolator.
- Electrodes off before plugging or unplugging anything.

Plan B has no electrodes and no restrictions.

## The day before (Tuesday 12-08)

- [ ] `git checkout master && git pull`; `.\venv\Scripts\python.exe -m pytest` passes.
- [ ] Flash the image chosen at the freeze (see Firmware images; `$cli` as in README), then check its boot
      self-test (`FEATURE SUMMARY PASS`, with A2 also `SW SUMMARY PASS`, `MODEL SUMMARY parity 5/5`).
- [ ] Laptop charged to 100 % (Plan A on battery: the live part runs on battery).
- [ ] Data cable (not a charge-only cable), USB isolator, headband, gel, wipes packed.
- [ ] One full dry run of this runbook, timed.
- [x] Oura segment shows Farid's nights (decided 2026-11-24); `--demo` is the fallback (segment 3).

## On the morning

1. Open the Oura phone app so the ring syncs last night (the scheduled pull runs at 09:30; or pull by hand):
   `.\venv\Scripts\python.exe -m hub.oura_app pull` → expect "1 new" for `sleep`.
   `.\venv\Scripts\python.exe -m hub.oura_app status` → "Signed in; access token valid for … h".
2. Close other apps, turn on Windows "Do not disturb", set display scaling so the window fits the projector.
3. Plug in the XIAO (data cable; isolator if Plan A with a projector). Check the port:
   `& $cli board list` → "COM5 … ESP32 Family Device". If it shows another COMx, use that below.
4. Board self-test (optional, 1 s): send `TEST` over the serial port (e.g. with `scripts/live_log.py`-style pyserial, or Arduino IDE Serial Monitor) → "FEATURE SUMMARY PASS" and "MODEL SUMMARY parity 5/5". After bring-up the boot log must say "ADC found at 0x48".
5. Warm-up run (also warms Python/TensorFlow start-up): `demo_display.py replay --port COM5 --max-epochs 20`,
   close it.

All commands below run from `C:\Users\ffeis\tinyml` with `.\venv\Scripts\python.exe scripts\demo_display.py …`.

## Running order

### 0. Opening (1 min)

A forehead EEG headband (BioAmp EXG Pill → ADS1115 → Seeed XIAO ESP32-S3) that stages sleep **on the
board**: a 6.3 KB int8 neural network running TensorFlow Lite Micro, 224 µs per inference. The laptop only
displays. Oura ring alongside for context. Hobby/research project, no medical claims (REQ-SAFE-04).

### 1. The board stages a night it has never seen (3–4 min)

```
demo_display.py replay --port COM5 --max-epochs 360        # 3 h of the night in ~3 min
```
(Full night: drop `--max-epochs`; 1,023 epochs take ~7.5 min, too long unless it runs while you talk.)

Say:
- This is a real night from Sleep-EDF (PhysioNet), subject 20, **held out**: not in the model's training set.
  The raw EEG streams to the XIAO over USB; the board filters it, computes 30 features, standardises them
  on the fly and runs the model; the laptop just draws what the board sends back.
- Top: the sleep experts' hypnogram, scored by hand. Middle: the board's stages as they arrive.
- **"XIAO = PC reference 100 %"**: the board's stages are identical to the Python reference, epoch for epoch.
  That's the engineering claim: the firmware is a faithful port.
- **Agreement with the experts ~67 % on this night**; cross-validated over 20 people the model scores
  76.8 % (macro F1 0.707, vs 0.680 for a random-forest baseline). One forehead channel; REM vs wake is the
  main confusion. ~286 ms of board time per 30 s epoch, so a whole night's staging is cheap.
- Bottom: relative band power per epoch, also from the board.

If asked about deep sleep: experts themselves agree on only ~67 % of deep-sleep epochs; per epoch our deep
sleep is near expert level (recall 0.80), per night it's off by ~25 min on average (`docs/deep-sleep.md`);
calibrated slow-wave features are the next step (REQ-FEAT-12).

### 2. Live signal (3–5 min)

Close the replay window first (same COM port).

**Plan A** (headband on, battery/isolator per Safety). Electrodes: **blue (LA) on Fp1** (above the *left*
eyebrow), black (RA) right mastoid, red (RL) left mastoid. On Fp2 (blue above the right eyebrow) the
eyes-closed alpha rise was about half (12-09: 1.2-1.6x vs 2.3-3.1x on Fp1).
- **Gel at least 10 min before** showing the Eyes field. 12-09 guided run (20 cycles, right after re-gelling): first
  ~16 min the signal kept dropping out and the field was right ~50 % closed / ~25 % open; last ~10 min ~88 % closed /
  ~65 % open, switching in 0-4 s.
```
demo_display.py live --source adc --port COM5 --save data\demo_live.png
```
- **First ~35 s: eyes open and still**, fixed point, blink normally: the eyes-open alpha level is set (countdown in
  the panel), then the dashed line appears. If the panel says **"Eyes-open level unsure"** (mostly blinks / movement
  while it was taken) or **"Waiting for a calm signal: n of 15"**, sit still and press **Reset eyes level** (top left;
  takes a new level over ~35 s). A level taken while moving is too high and the field then stays *open*.
- Optional **`--guide`**: the laptop speaks the cues (keep still; then close / open every 40 s, high / low beep) and
  shows "Guide: CLOSE your eyes · 25 s" in the panel; with `--log` the cues go to `LOG.marks` for scoring
  (`scripts/eyes_tune.py`). Without it, the partner gives the cues.
- **Eyes closed 30-60 s:** the green alpha line (µV, 5 s smoothing) rises above the dashed line, typically
  2-3x ("Alpha now ... (2.5×)"); the purple **Eyes** trace and the panel's **Eyes** field switch to *closed*
  about 15 s after closing (worst ~30 s) and back to *open* about 15 s after opening. "–" = movement / talking
  / bad signal (no decision). Narrate the line first; the field is the slower, automatic read-out of it.
- **♪ Tone button** (top): a soft tone while the field shows closed; off at start, stays as set. Optional:
  on 12-09 the closed-eye alpha was weaker in the run with the tone (listening keeps attention up).
- `--no-eyes` hides the field, trace and button (emergency off).
- Blink or move: the peak-to-peak jumps and the banner turns **⚠ Check signal** with the reason; lift an
  electrode: **✕ Bad signal** within ~3 s. That's the signal-quality check the staging relies on.
- Stages start after a 5-minute warm-up (10 epochs for the running standardisation); start this view early
  if you want to show a stage.

**Plan B** (no sensor):
```
demo_display.py live --source fake --port COM5
```
- Same firmware path, fed by a 250 Hz timer replaying a test signal: the board's live windows match the
  PC reference ("Fake-source check PASS"), 250 Hz, 0 missed samples / I2C errors / overflows.
- The banner shows **⚠ Check signal: mains hum**. Say it before anyone asks: *the test signal carries
  60 Hz hum on purpose, and the quality check catches it* (the banner says so too).

### 3. Oura ring (2 min)

```
demo_display.py oura            # the ring's nights (Farid's data): the default
demo_display.py oura --demo     # fallback: 14 sample nights, Sleep-EDF expert stages, simulated heart rate/HRV
```
- Oura stages sleep from heart rate, HRV, movement and temperature, not EEG; light = N1 + N2. It's
  context and a weak reference (REQ-OURA-08: comparing it with the headband overnight is the next phase).
- Pulled automatically twice a day through the Oura API v2 (OAuth, tokens in Windows Credential Manager).
- **Farid's data may be shown** (his decision, 2026-11-24), so the plain `oura` view is the default. Use
  `--demo` (it says "Sample nights" in the subtitle) if the ring hasn't synced or the sign-in fails.
  For a slide: `demo_display.py oura --headless --save reports/oura_live_<day>.png` (may be committed).

### 4. Close (1 min)

Numbers: 6.3 KB model, 224 µs per inference, 956-byte arena; board = PC on 100 % of 1,023 epochs;
macro F1 0.707. Next: overnight recordings next to the ring (phase D), deep-sleep features, the hub
(InfluxDB/Grafana) after the demo.

## Likely questions

- **"Is this the best model?"** Not quite, and we know by how much. A comparison on all 78 Sleep-EDF
  subjects (153 nights, same causal protocol for every candidate, `reports/model_comparison.md`) found a
  small GRU that scores macro F1 **0.724** against **0.685** for today's model on that harder set, and it
  runs on this board (2.8 KB arena, ~2 ms per epoch, the board's stage equals the laptop's on 99.9 % of a
  held-out night). It goes in **after** the demo: changing the firmware three days before isn't worth the risk.
- **"Why is deep sleep still ~25 min off per night?"** No model fixed it: across every candidate the best
  is ~23 min per night. The error comes from the features and from scaling each night on its own
  (`reports/deep_sleep_scale_ablation.md`), not from the model, so calibrated slow-wave features
  (REQ-FEAT-12) are next.

## When something goes wrong

| Symptom | Do this |
|---|---|
| `could not open port COM5` / board not found | Close any other window using it (only one view at a time). Unplug/replug; `& $cli board list`; use the COMx it shows. Still nothing: data cable? |
| Replay window freezes or stops mid-night | Close it; rerun. Fallback: `replay --port none` plays the PC reference (same display, says so; starts in ~11 s) |
| Live view: "✕ No data from the board" | USB cable/isolator; close and restart the view; still nothing: unplug/replug the XIAO |
| Plan A: banner stays ✕ / mains hum high | Re-gel, press electrodes, shorten leads, move away from power cables; if it won't settle, switch to Plan B (`--source fake`) and say why |
| Plan A: no alpha rise | Check blue is on **Fp1** (left); longer eyes-closed (60 s), relax, no talking; or move on, the quality banner is the point |
| Plan A: Eyes field wrong or stuck | Point at the green line instead (the field lags ~15 s); sit still and press **Reset eyes level**; `--no-eyes` if it distracts |
| Oura: no new night | Ring didn't sync: open the Oura app and `hub.oura_app pull`; or show `--demo` |
| Oura: "not signed in" / AuthError | Don't log in live on the projector (browser sign-in). Show `--demo` |
| Window too big for the projector | Windows display scaling 100 %, or maximise the window (it re-flows) |
| Python start-up slow (first run ~10 s, TensorFlow) | Normal; the morning warm-up run avoids it |

## Rehearsal log

| Date | Build | What | Result |
|---|---|---|---|
| 2026-11-23 | `master` `c970443`, eeg_node flashed to the XIAO on COM5 | Replay, full night on the board | 1,023 epochs, board = PC 100.0 %, experts 67.0 %, 286 ms/epoch, **7 min 39 s** incl. start-up |
| 2026-11-23 | same | Replay, `--max-epochs 360` (3 h), right after a live session | board = PC 100.0 %, experts 66.9 %, **2 min 50 s**; switching live → replay needs nothing |
| 2026-11-23 | same | Live, fake source, 75 s | 249.99 Hz, 0/0/0, fake-source check PASS, banner ⚠ mains hum with the "expected" note |
| 2026-11-23 | same | Replay fallback `--port none`, 120 epochs | starts and finishes in ~11 s |
| 2026-11-23 | same | Oura screen, own data and `--demo` | ~2.5 s each; `--save` into `reports/` correctly refused for own data; token valid ~30 days |
| 2026-11-23 | same | On-board self-tests (`TEST` command over USB) | filters within 6.5e-08 of full scale, 0/20 features out of tolerance (worst 0.004 of tolerance), 17 µs/sample, 5.2 ms/window; model parity 5/5, 224 µs/inference, arena 956 bytes; boot reports "ADC NOT found at 0x48" (expected: no ADS1115 yet) |
| 2026-11-30 | `master` `1da730d` (107 tests pass, 29 s), eeg_node on the XIAO (COM5) as flashed 2026-11-28 | On-board self-tests (`TEST`) | identical to 11-23: filters 6.5e-08 of full scale, 0/20 features out of tolerance (worst 0.004), 17 µs/sample, 5.2 ms/window; model parity 5/5, 224 µs/inference, arena 956 bytes; answers in 0.4 s |
| 2026-11-30 | same | Replay, `--max-epochs 360`, timed twice | board = PC 100.0 %, experts 66.9 %, 286 ms/epoch both times; last epoch at **2 min 52 s** both times (172.5 s, 172.0 s) incl. ~10 s Python/TensorFlow start-up |
| 2026-11-30 | same | Live, fake source, `--seconds 75` | 249.99 Hz, 0/0/0, fake-source check PASS, banner ⚠ mains hum (1.35×) with the "expected" note, relative alpha 0.78, clipped 0.0 %; first window ~6 s after start, stops and saves at 77 s |
| 2026-11-30 | same | Oura screen, own data (latest night 11-30) and `--demo`, `--headless --save` | **1.3 s** each |
| 2026-12-03 | `feature/a2-slow-wave-rule` `03dd8ef` (C0 + A2), flashed on the XIAO (COM5) | Boot self-test; SC20 full-night replay, nights 1 and 2 | self-test PASS: filters 6.5e-08, 0/20 features out of tolerance, slow-wave counts 2170/2910 = Python, rule 40/40, slow-wave tracker 3.91 µs/sample (29.3 ms/epoch), rule 15.4 µs/epoch, model 5/5, 225 µs, arena 956 B; replay night 1: 1,023 epochs, final stage = Python 100 %, slow-wave counts identical, N3 11.0 min (experts 2.0; C0 alone 45.0), 316 ms/epoch median, 472 s; night 2: 1,021 epochs, 99.90 % (1 epoch: model W/N1 near-tie, not the rule), N3 0.0 min (experts 0.0; C0 alone 21.5), 316 ms/epoch |
| | | Plan A (headband) | not run: parts not arrived (12-03); only if brought up by Tue 12-08 |
