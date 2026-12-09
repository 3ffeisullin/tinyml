# Front-end bring-up checklist (task 7)

For the day the front end arrives. The BioAmp EXG Pill is now due Fri 2026-12-11 (Amazon B0CDWRHT7P); the **substitute SparkFun AD8232 arrives 2026-12-05** (see "AD8232 substitute" below). Demo Wednesday 2026-12-09, Plan B by default, Plan A only if the front end passes bring-up by the Tue 12-08 dry run. The firmware
(`firmware/eeg_node`, task 7a) and the logging script (`scripts/live_log.py`) are ready; this list
takes the hardware from bag to live signal in an order where each step isolates one thing.
Requirement IDs refer to `docs/requirements.md`.

## Safety first (REQ-SAFE-01..03)

- **No electrodes on a person while anything touches mains.** With electrodes on a person: the XIAO runs from
  its LiPo with USB unplugged, **or** USB goes through the USB isolator, **or** the laptop runs on battery
  with its charger unplugged (and nothing else, e.g. a monitor, plugged into the laptop).
- Steps 1–5 below use no electrodes on anyone.
- The firmware can't yet enforce REQ-SAFE-02 (refuse to record with USB VBUS present): the design has no
  VBUS sense pin yet. Until it does, this checklist is the control.

## AD8232 substitute (SparkFun SEN-12650), arriving 2026-12-05

Ordered by Farid on 2026-12-04 from DigiKey (board 1568-12650-ND; 3-lead snap cable with 3.5 mm plug CAB-12970,
1568-12970-ND) because the Pill may still be late. **No firmware change:** the frozen C0 + A2 image runs as is
(its gain constant `PILL_GAIN` is only ~10 % off this board's gain, which doesn't matter for a live alpha and blink
check). Same ADS1115, same divider on A1, same checklist steps; this section lists only what differs.

Board facts to confirm (from the SparkFun schematic, not yet checked on the board in hand): 3.3 V supply; output
centred near VCC/2 (≈ 1.65 V); gain ≈ 1,100; analog band ≈ 0.5–40 Hz; extra pins LO+ / LO− (lead-off) and SDN
(shutdown, active low). The board is built for ECG; we use it for one EEG channel.

| From | To | Note |
|---|---|---|
| XIAO 3V3 | AD8232 3.3V | instead of Pill VCC |
| XIAO GND | AD8232 GND | |
| AD8232 SDN | 3V3 | tie high, otherwise the board stays shut down |
| AD8232 OUTPUT | ADS1115 A0 | instead of Pill OUT |
| 10k/10k divider midpoint (C1 100 nF) | ADS1115 A1 | unchanged (bench 2026-12-03: 1.63 V) |
| AD8232 LO+, LO− | not connected for the demo | into the signal-quality banner after the demo (REQ-FEAT-08) |

Electrodes (gel, single channel): **LA (IN+) → Fp1**, **RA (IN−) → opposite mastoid**, **RL (driven reference) →
same-side mastoid**.

- [ ] **Before power:** solder headers; tie SDN to 3V3. With a multimeter, find which snap of the cable goes to the
      RA, LA and RL pads (cable colours vary); label the snaps.
- [ ] **Power on, no electrodes** (from here on: battery or USB isolator only; nothing mains-powered on the laptop,
      projector included): OUTPUT at rest near 1.65 V; A0 − A1 within a few tens of mV. If OUTPUT sits far off,
      use the single-ended fallback (`--mode adc-se`) as in step 3.
- [ ] **Shorted-input noise** (LA, RA, RL snaps tied together), step 4's command with
      `--log data\bringup_ad8232_shorted.txt`: note `missed`, `i2c_errors`, the measured rate, and the noise at the
      input in µV RMS (µV at the ADC ÷ ~1,100).
- [ ] **Gain check (bench only, no electrodes on a person; the signal generator is usually mains-powered):**
      10 Hz tone through a divider into LA/RA as in step 5; measured gain replaces the ~1,100 estimate.
- [ ] **On a person (battery or isolator only):** eyes open vs eyes closed, 30 s each, three times. Alpha (8–12 Hz)
      power should rise clearly with eyes closed; blinks visible on Fp1; banner ✓ Signal OK most of the time.
- [ ] **Plan A gate for the Tue 12-08 dry run:** Plan A only if the shorted-input alpha-band noise is ≤ ≈ 1 µV and
      the eyes-closed alpha shows clearly in at least 2 of 3 tries (one extra try with LA behind the ear allowed); otherwise Plan B (Farid decides at the dry run).
      Log the results here and post them to the cloud handoff.

### AD8232 step by step: XIAO integration and calibration to the training levels

Two calibrations, because they answer different questions:
- **A. Electrical (today):** the µV the pipeline reports equal the µV at the electrodes. Measured with a known test
  signal (steps 8–10).
- **B. Montage (after the demo):** our Fp1–mastoid levels against the Sleep-EDF Fpz-Cz levels the model was trained on.
  The model standardises every feature per night (running mean/SD), so a constant gain or montage factor mostly
  cancels for staging; the **deep-sleep rule A2 does not**: its 55 µV slow-wave threshold is absolute and was tuned on
  Fpz-Cz. The factor comes from one overnight recording (step 15).

Reference levels in the training data (all 153 Sleep-EDF nights, device pipeline at 250 Hz; 10th / 50th / 90th
percentile per 30 s epoch; amplitude = √(10^logp / 128) as in step 5):

| Stage | Delta amplitude (µV) | Alpha amplitude (µV) | Max peak-to-peak (µV) |
|---|---|---|---|
| Wake | 5 / 12 / 25 | 1.6 / 2.9 / 5.3 | 64 / 148 / 265 |
| N2 | 6 / 11 / 17 | 1.3 / 2.3 / 3.8 | 55 / 94 / 151 |
| N3 | 16 / 23 / 33 | 1.8 / 2.9 / 4.5 | 106 / 147 / 207 |

Headroom: at gain ≈ 1,100 the ±2.048 V ADC range around A1 covers about ±1.5 mV at the electrodes (EEG ≈ 100 µV,
blinks up to ≈ 500 µV); one ADC step is ≈ 0.06 µV at the electrodes. The firmware assumes gain 1,000 (`PILL_GAIN`),
so with ≈ 1,100 it reads ≈ 10 % high until `FRONTEND_GAIN` (after the demo, or before the freeze only with Farid's yes).

**Before power (no electrodes)**
1. [ ] Solder headers (edge pins GND, 3.3V, OUTPUT, LO−, LO+, SDN).
2. [ ] Cable in the jack; multimeter continuity from each snap to the RA, LA, RL pads; label the snaps (don't trust colours).
3. [ ] XIAO unplugged while wiring.

**Wiring** (table above): 3V3 and GND from the XIAO, SDN to 3V3, OUTPUT → ADS1115 A0, divider on A1 unchanged,
LO+/LO− open; ADS1115 ↔ XIAO unchanged (SDA D4, SCL D5, RDY D1, ADDR → GND).

**First power-up (no electrodes; USB from the laptop is fine while nobody is wired)**
4. [ ] Power the XIAO (demo image C0 + A2, unchanged).
5. [ ] Boot log: `ADC found at 0x48`, `READY`.
6. [ ] Multimeter: A1 ≈ 1.63 V; OUTPUT with the three snaps tied together ≈ 1.65 V; OUTPUT − A1 within a few tens of mV.
       Near 0 V or 3.3 V: check SDN and the supply.

**Noise floor (snaps tied together, no electrodes)**
7. [ ] `live_log.py --mode adc --seconds 120 --log data\bringup_ad8232_shorted.txt`: `missed 0`, `i2c_errors 0`;
       note the measured rate (ADS1115 clock ±10 %) and the broadband input noise in µV RMS (record it; it is not a
       gate). **Gate value:** alpha-band (8–12 Hz) noise amplitude with the snaps shorted, from `logp_alpha` with the
       step-5 formula A = √(10^logp_alpha / 128): **≤ ≈ 1 µV** (below the training data's Wake alpha 10th percentile,
       1.6 µV). The broadband figure may sit higher with a snap cable and some mains pickup without affecting the demo.

**A. Electrical gain (bench only, no electrodes on anyone: the generator is usually mains-powered)**
8. [ ] **Laptop on battery, charger unplugged** (Tue 12-08: the generator moved from Mon 12-07). With a mains-powered
       generator and the laptop on its charger, both grounds are tied through earth, and RL (a driven output near
       VCC/2) pulled to generator ground skews the reading; if the laptop must stay on its charger, leave RL off the
       generator ground. 10 Hz, 100 mV p-p sine → 100 kΩ → LA; 100 Ω across LA–RA; generator ground → RA (and RL
       only with the laptop on battery) (≈ 100 µV p-p at the inputs). Log 60 s; gain = 1,000 × measured ÷ applied
       amplitude (step 5 formula).
9. [ ] Repeat at **1 Hz**, and optionally at **0.5 Hz**: the AD8232's ≈ 0.5 Hz high-pass can weaken 0.5–1 Hz slow
       waves, which A2 counts. If the 1 Hz (or 0.5 Hz) gain is clearly below the 10 Hz gain, the A2 threshold needs the
       same correction on this board.
10. [ ] Record both gains and the rate in `docs/STATUS.md` §3. No generator: a 10 Hz square wave from a spare
       microcontroller through a large divider works (the ESP32-S3 has no DAC, and phone/laptop audio rolls off below
       ≈ 20 Hz); a calibration sketch on the XIAO itself needs Farid's yes before the freeze, and the demo image
       is re-flashed and its self-test re-checked afterwards.

**On a person (battery or USB isolator only; a projector or monitor counts as mains)**
11. [ ] Laptop on battery with the charger unplugged and nothing else attached, or USB through the isolator.
12. [ ] Skin cleaned with alcohol, fresh gel electrodes: LA → Fp1 (left forehead above the eyebrow), RA → right
        mastoid, RL → left mastoid.
13. [ ] `demo_display.py live --source adc` (or `live_log.py`): eyes open 30 s / closed 30 s, three times; blink a
        few times with eyes open.
14. [ ] Blinks show as large peak-to-peak; alpha rises with eyes closed in ≥ 2 of 3 tries; `line_ratio` low; banner
        mostly ✓ Signal OK. **If alpha doesn't show** but steps 7–9 passed and blinks look right, the front end is
        probably fine and the montage is the limit (alpha is posterior; Fp1 sees it weakly): try once more with LA
        moved behind the ear or to the upper neck under the hairline (same mastoid reference) before calling Plan B.
15. [ ] **B, first look:** compare resting delta amplitude and max peak-to-peak with the Wake row above
        (Fp1–mastoid usually reads larger than Fpz-Cz); within ≈ 2× is a sensible range for staging. The real
        factor comes from the first overnight recording: our N3 delta amplitude against the training median 23 µV
        (N3 peak-to-peak median 147 µV); A2 threshold = 55 µV × that factor, checked by replaying the night.

**Decision**
16. [ ] Plan A at the Tue 12-08 dry run only if step 7's **alpha-band noise is ≤ ≈ 1 µV** and step 14 shows alpha in
        ≥ 2 of 3 tries (Fp1, or the moved LA position); the gain check (steps 8–9) is not part of the gate;
        otherwise Plan B (Farid decides). Log the results here and post them to the cloud handoff.

After the demo: a `FRONTEND_GAIN` value in `eegml/config.py` (replacing `PILL_GAIN`, set from the gain check) and
LO+/LO− into the signal-quality banner (REQ-FEAT-08). The Pill path above stays for when it arrives.

## 0. Before soldering

- [ ] Confirm the XIAO pinout against the board in hand: D4 = GPIO5 (SDA), D5 = GPIO6 (SCL), D1 = GPIO2
      (ALERT/RDY) (REQ-HW-03).
- [ ] Check the Pill's supply rating. The vendor docs list 5 V operation; our design runs it from 3.3 V
      (REQ-HW-01). Step 3 measures whether that works.

## 1. Wiring (REQ-HW-01..03)

| From | To | Note |
|---|---|---|
| XIAO 3V3 | ADS1115 VDD, Pill VCC, R1 top | everything on 3.3 V |
| XIAO GND | ADS1115 GND, ADDR, Pill GND, R2 bottom, C1 | ADDR to GND → address 0x48 |
| XIAO D4 (GPIO5) | ADS1115 SDA | breakout boards usually have pull-ups; if not, 4.7 kΩ to 3V3 |
| XIAO D5 (GPIO6) | ADS1115 SCL | same |
| XIAO D1 (GPIO2) | ADS1115 ALERT/RDY | open-drain; the firmware enables the internal pull-up |
| Pill OUT | ADS1115 A0 | |
| R1 = R2 = 10 kΩ divider midpoint, C1 = 100 nF to GND | ADS1115 A1 | VREF ≈ 1.65 V |

## 2. Board finds the ADC

- [ ] Flash `firmware/eeg_node` (README commands). The boot log ends with `ADC found at 0x48` and `READY`.
      `NOT found`: check SDA/SCL swap, pull-ups, 3V3 and GND.

## 3. Resting levels (multimeter, no electrodes)

- [ ] VREF on A1 ≈ 1.65 V.
- [ ] Pill OUT at rest, inputs shorted together: note the voltage. It should sit near 1.65 V; the differential
      range is ±2.048 V around A1. If it sits far off, use the fallback: `--mode adc-se` (single-ended A0, ±4.096 V)
      (REQ-HW-02).

## 4. Shorted-input noise and sample rate (REQ-HW-02 test 1, REQ-ACQ-02)

- [ ] Pill inputs shorted together (no electrodes):
      `.\venv\Scripts\python.exe scripts\live_log.py --mode adc --seconds 120 --log data\bringup_shorted.txt`
- [ ] `STAT`: `missed 0`, `i2c_errors 0`, `queue_full 0`. Note the measured **rate**: the ADS1115's internal
      oscillator is ±10 %, so it may read 225–275 Hz instead of 250. Write it in `docs/STATUS.md` §3. If it's off by
      more than ~1 %, band edges shift by the same fraction; we'll then either pace sampling from the XIAO
      (single-shot conversions on a timer) or correct `EEG_FS`.
- [ ] Peak-to-peak and band powers are the noise floor; keep the log for comparison.

## 5. Test tone and gain calibration (REQ-HW-02 test 2, REQ-ACQ-01)

- [ ] **Bench only, no electrodes on a person:** the signal generator is usually mains-powered.
- [ ] Target ≈ 100 µV peak-to-peak at 10 Hz at the Pill inputs (a strong alpha rhythm). Use a **signal generator**:
      a phone tone app is unreliable here, because headphone outputs roll off below ~20 Hz.
      Generator **100 mV p-p, 10 Hz sine** → **100 kΩ** in series → Pill input (+); **100 Ω** across the Pill inputs;
      generator ground → Pill input (−) and reference. The divider is ≈ 1/1,000, giving ≈ 100 µV p-p (A ≈ 50 µV).
      Trust the generator's display over a multimeter (many meters misread AC at 10 Hz). Log 60 s.
- [ ] The alpha band (8.5–11.5 Hz) dominates. With this pipeline's normalisation, band power is mean square ×
      NFFT/2, so a sine of amplitude A gives P = 256 × A²/2 (checked: 20 µV → P ≈ 51,200, log10 ≈ 4.71).
      Measured amplitude **A = √(P / 128) µV**, with P = 10^(logp_alpha) from the `W` lines.
- [ ] Gain calibration: new `PILL_GAIN` = 1000 × (measured amplitude ÷ applied amplitude). Set it in
      `eegml/config.py`, run `scripts/export_test_vectors.py` and `python -m pytest`, reflash, re-check within ±10 %
      (REQ-ACQ-01). Staging doesn't depend on this; absolute µV readouts and clip thresholds do.

## 6. On a person (battery or isolator only, see Safety)

- [ ] Electrodes: Fp1 (forehead, left) and mastoid, gel, skin prepared; the Pill's reference as wired.
- [ ] `live_log.py --mode adc --seconds 120`: eyes open 30 s, closed 30 s, repeated. **Eyes closed should raise
      relative alpha** (the classic demo signal). Blinks show as large peak-to-peak in eyes-open windows.
- [ ] Mains ratio (`line_ratio`) stays low; if not, shorten leads and move away from mains cables.

## 7. Signal-quality thresholds (REQ-FEAT-08 flags)

The live view's banner (`demo_display.py live --source adc`) uses starting values in `eegml/config.py`
(`QualitySpec`). Set them from this front end, after the gain calibration (step 5), still battery or isolator only:
- [ ] Good contact, eyes open, 2 min: note the typical and largest `ptp` (blinks) and `line_ratio`. The banner
      should stay "Signal OK" apart from brief "Check signal" on blinks.
- [ ] Lift one electrode for 10 s, then the reference for 10 s: the banner must turn "Bad signal" within ~3 s
      and name the cause; note `ptp` and `line_ratio` while off.
- [ ] Tap the cable and chew for 10 s: "Check signal" or "Bad signal" for movement.
- [ ] Put the thresholds between the good and the off values in `QualitySpec`, then run
      `scripts/export_test_vectors.py` and `python -m pytest`, and record the values in `docs/STATUS.md` §3.

## Already verified without hardware (task 7a, 2026-11-22)

`LIVE FAKE` runs the same core-0 task and queue at 250 Hz from a timer. On the XIAO (335 s, log
`reports/xiao_live_fake_2026-11-22.txt`): 83,751 samples at 250.00 Hz, 0 missed samples, I2C errors or queue
overflows, and the first 11 live windows match Python's reference features (worst 0.4 % of tolerance). What
remains to be proved with the parts: the I2C reads, the ALERT/RDY interrupt and the actual rate.

## ADC-only checks 12-07 (XIAO + ADS1115 + divider; no AD8232, no person)

Bench run on 2026-12-07 with the demo image (C0 + A2, nothing flashed), XIAO on COM5, `scripts/live_log.py --mode adc`
(A0−A1, ±2.048 V, 250 SPS set, 62.5 µV per count). Test plan from the cloud session (T2–T5). This proves what the
section above left open: the I2C reads, the ALERT/RDY interrupt and the actual rate. Raw logs:
`data/bringup_t*_2026-12-07.txt` (git-ignored).

How the numbers are read: the firmware prints no raw counts and removes DC before its features. Noise SD comes from
the band powers (SD = √(ΣP_b / 256) µV at gain 1,000, ÷ 0.0625 µV per count); the DC level of A0−A1 comes from the
size of the filter's start-up transient, which scales linearly with the step (a −2.048 V step gives 2,671.1 µV
peak-to-peak in the 2 s window, checked against `eegml.filters` to 0.1 µV). Sign from the wiring.

| Test | A0 wired to | Meter | Board result | Verdict |
|---|---|---|---|---|
| T2 I2C | — | — | `LIVE ADC` accepted (configuration read back), boot "ADC found at 0x48" | PASS |
| T3 zero input (60 s) | A1 | A0 = A1 = 1.64 V | 242.09 Hz, 14,526 data-ready interrupts = 14,526 samples + 0 missed; 0 I2C errors, 0 queue overflows, 0 timeouts; noise SD **0.10 counts** (6 µV at the ADC), 1–2 counts p-p; alpha-band noise 0.002 µV at the electrode (gate ≤ ≈ 1 µV); mains ratio 0.13; no clipping | PASS |
| T4a (20 s) | ADS1115 GND | A0 = 0 V | A0−A1 = **−1.638 V, −26,206 counts**; no clipping; SD 0.73 counts; 242.13 Hz, 0 missed, 0 errors | PASS |
| T4b (20 s) | ADS1115 VIN (3.3 V supply) | A0 = 3.283 V | A0−A1 = **+1.645 V, +26,318 counts** (expected 3.283 − 1.638 = 1.645 V); no clipping; SD 0.81 counts; 242.08 Hz, 0 missed, 0 errors | PASS |
| Demo screen (7 min) | A1 | — | `demo_display.py live --source adc --headless`: header "ADS1115, differential A0–A1, ADC found at 0x48"; 242.09 Hz; 0 missed / I2C errors / overflows; 0 % clipped; banner **"Bad signal: flat signal"** (correct for a jumpered input); stages after the 5-min warm-up, hatched as unreliable. PNG in `data/` | PASS |
| Charger vs battery (60 s each) | ADS1115 GND | — | Charger: SD 0.68 counts, 4.8 counts p-p, mains ratio 0.044. Battery (Windows: discharging): SD 0.69, 4.8 p-p, 0.050. Same within spread: the residual ≈ 0.7 count is the XIAO's 3.3 V rail through the divider; the charger adds nothing | PASS |
| Fake parity (60 s) | — | — | `live_log.py --mode fake`: FAKE PARITY PASS, 11 windows, 0 out of tolerance (worst 0.004); 249.99 Hz, 0 missed (Plan B path unchanged) | PASS |
| T5 generator | — | — | Not run: generator available Tue 12-08 | Open |

- **Also 12-07:** `python -m pytest` 107 passed. The live banner still says "check the Pill's power and leads" for a flat
  signal; with the AD8232 that wording is wrong (cosmetic; a text change in `eegml/quality.py` needs Farid's OK).
- **Rate:** 242.1 Hz in every run (−3.2 % from the nominal 250 SPS, inside the ADS1115's ±10 %), steady over 60 s.
- **Divider:** A1 = 1.638 V = 0.499 × 3.283 V. With A0 off A1 the noise rises to ~0.8 counts because half of any
  3.3 V supply ripple reaches A1; that is ≈ 0.05 µV at the electrode through the AD8232's gain of ≈ 1,100.
- **Finding: loose A1 wire.** The first T4a run read every sample at the negative full-scale limit (−32,768 counts,
  clip fraction 1.000, transient exactly that of a −2.048 V step) while the meter showed −1.63 V. Cause: a loose
  connection on the divider-to-A1 wire; after reseating, T4a/T4b read correctly. If the clip flag ever shows on the
  bench, check the A1 wire first.
- **T5 (Tue 12-08, bench only, laptop on battery):** remove the A0 jumper; generator 10 Hz sine, 200 mV p-p, +1.65 V
  offset, High-Z, signal → A0, ground → ADS1115 GND; 120 s; then 1 Hz. Expected at the placeholder gain 1,000:
  ≈ 100 µV amplitude (log10 alpha power ≈ 6.1) at 10 Hz; delta dominant at 1 Hz.

## Repeat 12-08 (AD8232 installed, A0 rewired for T3-T4)

Same tests and commands as 12-07 on the 12-08 hardware (AD8232 wired the night before). Demo image C0 + A2, nothing
flashed, no code changed. No electrodes on anyone; snap cable unplugged. Farid wired each change with the XIAO's USB
unplugged; meter readings against the GND rail before every run. Raw logs: `data/bringup_*_2026-12-08.txt` (git-ignored).

**Wiring walk-through (USB unplugged), against the 12-07 evening record:** power rails (XIAO pin 12 3V3 -> + rail,
pin 13 GND -> - rail, pin 14 5V unused, no bench supply), ADS1115 (VDD/VIN, GND, SCL -> XIAO pin 6 D5, SDA -> pin 5
D4, ADDR -> GND, ALRT -> pin 2 D1), divider 10k/10k + 100 nF -> A1 (wire firm), AD8232 (GND, 3.3v and SDN on the
rails, OUTPUT -> A0 firm, LO+/LO- open), snap cable out: **all match**. Powered: A1 = 1.64 V; AD8232 OUTPUT = 1.65 V
(inputs floating, no electrodes).

| Test | 12-07 | 12-08 | Verdict |
|---|---|---|---|
| pytest | 107 passed | 107 passed | PASS |
| TEST (self-test) | FEATURE / SW / MODEL PASS | identical: 6.5e-08, 0/20, worst 0.004, 17 µs/sample, 5,171 µs/window; A2 40/40, 3.91 µs, 15.4 µs; parity 5/5, 225 µs, 956 B | PASS |
| SC20 replay, 360 epochs | 100.00 %, int8 identical 96.67 %, 316 ms | identical: 100.00 % (0/360 differ), 96.67 % (max 5 LSB), 316 ms median (max 322), 0.669 / 0.434; report files restored | PASS |
| Fake parity, 60 s | PASS, worst 0.004, 249.99 Hz | PASS, 11 windows, worst 0.004, 249.99 Hz, 0 missed | PASS |
| T2 ADC found | 0x48, LIVE ADC accepted | `LIVE ADC` accepted; boot log "ADC found at 0x48", READY | PASS |
| T3 A0 = A1 (meter 1.64 / 1.64 V), 60 s | 242.09 Hz, SD 0.10 counts | 242.10 Hz, 14,527 interrupts = samples + 0 missed, 0 I2C / overflow / timeout, SD 0.09 counts (p95 0.13), 1.6 counts p-p, alpha 0.0021 µV at the electrode, mains ratio 0.12, no clipping | PASS |
| Demo screen, 7 min | 242.09 Hz, 0/0/0, flat-signal banner | 242.11 Hz, 0/0/0, 0 % clipped, mains 0.13, banner "Bad signal: flat signal", stages hatched | PASS |
| T4a A0 -> GND (meter 0 V / 1.64 V), 20 s | -1.6379 V / -26,206 | **-1.6384 V / -26,215**, no clipping, SD 0.80 counts, 242.11 Hz, 0 missed / 0 errors | PASS |
| Charger vs battery, A0 -> GND, 60 s each | 0.68 / 0.69 counts | 0.76 / 0.78 counts (p-p 6.4 / 4.8, mains 0.066 / 0.058); Windows "discharging" for the battery run | PASS |
| T4b A0 -> 3.3 V (meter 3.28 / 1.64 V), 20 s | +1.6449 V / +26,318 | **+1.6445 V / +26,312** (meter 3.28 - 1.64 = 1.64 V), no clipping, SD 0.77, 242.09 Hz, 0 / 0 | PASS |
| Re-boot after reconnecting OUTPUT -> A0 | — | self-test PASS, "ADC found at 0x48", READY; A1 = 1.64 V | PASS |

DC levels from the filter start-up transient as on 12-07: variables p = first 2 s window peak-to-peak (µV),
k = 2,671.1 / 2,048 = 1.3043, 0.0625 µV per count; |step| = p / k, counts = |step| / 0.0625. T4a: 2,136.9 / 1.3043 =
1,638.4 µV = 26,215 counts; T4b: 2,144.8 / 1.3043 = 1,644.5 µV = 26,312 counts. Noise SD = sqrt(sum P_b / 256) / 0.0625.

Notes:
- **11/11 PASS; no demo number changed.** Board back on the reference (demo) wiring at the end.
- Noise with A0 off A1 is ~0.1 count higher than 12-07 (0.76-0.80 vs 0.68-0.73; = ~0.005 µV at the electrode at
  gain ~1,100): negligible, likely jumper placement. Charger vs battery again equal.
- During wiring change 2 the A1 divider wire came off with the jumper; caught before power, put back and checked
  (A1 = 1.64 V). Not a wiring-record change. Lesson: name both ends of every wire in each step.
- For T4b the A0 jumper went to the AD8232's 3.3v pin instead of ADS1115 VDD: same 3.3 V rail, equivalent.
- RTS does not reset this board (native USB CDC); to see the boot log, unplug and re-plug USB with a listener running.

## AD8232 steps 4-7, 12-08 (snaps tied, no electrodes, no person)

Snap cable in the AD8232 jack, RA/LA/RL snaps tied together, nothing else attached; demo wiring (OUTPUT -> A0, divider
on A1). Image C0 + A2, nothing flashed. Logs `data/bringup_ad8232_shorted*_2026-12-08.txt` (git-ignored).

- **Steps 4-5:** powered; boot log self-test PASS, "ADC found at 0x48", READY.
- **Step 6 (meter, after a loose AD8232 connection was found and fixed):** A1 -> GND 1.64 V; OUTPUT -> GND 1.64 V;
  OUTPUT -> A1 0.00 V. PASS. (A first reading of A1 = 1.544 V was before the fix; the board's own transient showed
  |A0 - A1| <= 15 mV at the time.)
- **Step 7, first run (120 s): not valid.** 32 I2C errors and 3 missed samples, all between 10 and 30 s, with large
  peak-to-peak bursts (to 1,226 µV) between 3 and 38 s, while meter probes were on the pins. 0 errors in the last 90 s.
- **Step 7, rerun (120 s, probes off, hands off): PASS.** 242.11 Hz; 0 missed / I2C errors / overflows / timeouts; no
  clipping; A0 - A1 ~ 0. Variables: P_b band power (µV², board units at assumed gain 1,000), G = AD8232 gain (~1,100,
  not yet measured). Alpha noise A = sqrt(P_alpha / 128) x 1,000 / G = 1.037 x 1,000 / 1,100 = **0.94 µV** median
  (p90 1.22, max 1.59; Sleep-EDF Wake alpha 10th percentile 1.6 µV). **Gate part 1 (<= ~1 µV): PASS, narrowly; final
  once the sweep measures G (holds for G >= 1,037).** Broadband RMS sqrt(sum P_b / 256) = 2.69 board = **2.45 µV** at
  the electrode (43 counts at the ADC). Per band at the electrode (delta..gamma): 2.02, 1.27, 0.94, 0.93, 1.57, 1.06 µV.
  Mains ratio 0.007 (max 0.030); mains after filtering = raw 60 Hz amplitude x 0.150 (full-chain gain at the shifted
  61.96 Hz) = **0.042 µV** at the electrode: negligible with the inputs shorted.
- Lesson: no meter probes on the boards while a noise run is recording.

## Calibration 12-08: T5 (tone into A0) and end-to-end AD8232 sweep (no person, laptop on battery)

Bench only; laptop on battery throughout (Windows "discharging"); demo image C0 + A2, nothing flashed, no code changed.
Generator HP 33120A, set to **HIGH Z** (it powers up in 50 Ω mode and then doubles its real output into our high
impedance: scope read 3.27 V average for a 1.65 V setting until changed). Scope Keysight DSO-X 2002A, 10:1 probe.
Logs `data/bringup_t5_*` and `data/bringup_sweep_*_2026-12-08.txt` (git-ignored); helper `data/sweep_point.py`.

Method: each run's band power P_b (board units, assumed gain 1,000) against the exact digital chain simulated at the
measured rate (242.1 Hz; filters assume 250 Hz). r = simulated response of the band containing the tone (Hann window,
filters, rate shift). Tone amplitude A = sqrt(P_b / 128) / r.

**T5, generator straight into A0 (AD8232 off A0):** 10 Hz: A = 106.15 mV (212.3 mV p-p for a 200 mV setting; scope
~220); 1 Hz: A = 106.47 mV (r = 0.9113). Agreement 0.3 %: the ADS1115 + firmware path is flat 1-10 Hz and matches the
simulation. The 10 Hz tone leaked only into sigma (1.03 µV, sim 0.98) and not theta (0.06), as predicted at 242.11 Hz
(at 250 Hz it would leak equally, 0.77 / 0.77): independent confirmation that the board sees 10 Hz as 10.33 Hz.
(Generator offset was ~0.16 V, not 1.65 V: harmless for this AC test, A0 stayed 0.05-0.27 V.)

**Sweep through the AD8232:** generator -> 100 kΩ -> blue snap (LA); 100 Ω across blue (LA) and black (RA); generator
ground + red snap (RL) on black (RA); no instrument ground on the circuit GND. Snap colours confirmed by continuity:
**black = RA, blue = LA, red = RL**. Input: 100 mV p-p setting = 106.15 mV true, / 1,001 = 106.0 µV p-p (A = 53.02 µV).
G = 1,000 x A_board / 53.02.

| f (Hz) | 0.5 | 1 | 2 | 4 | 10 | 20 | 30 | 40 |
|---|---|---|---|---|---|---|---|---|
| firmware scale (Hz) | 0.52 | 1.03 | 2.07 | 4.13 | 10.33 | 20.65 | 30.98 | 41.30 |
| band | delta | delta | delta | delta | alpha | beta | gamma | gamma |
| r | 0.330 | 0.911 | 0.998 | 0.990 | 1.000 | 0.999 | 0.984 | 0.835 |
| **G** | **~903 (±10 %)** | **1,103** | **1,133** | **1,134** | **1,143** | **1,165** | **1,132** | **979** |
| G / G(10 Hz) | ~0.79 | 0.965 | 0.991 | 0.992 | 1.000 | 1.019 | 0.990 | 0.856 |

All runs: 242.10-242.12 Hz, 0 missed, 0 I2C errors, no clipping, mains ratio <= 0.007. 10 Hz repeated: 1,144 / 1,143.
The 0.5 Hz point is uncertain (r changes ~10 % per 0.02 Hz there). Two points were first taken with a doubled generator
output (amplitude re-entered by mistake; 2 Hz read 2,194): discarded and redone after re-checking 10 Hz.

**Per-band factors** (true µV at the electrodes = board µV / factor): delta 1.12 (0.5 Hz end ~0.90), theta 1.14,
alpha 1.14, sigma 1.15, beta 1.17, gamma 1.06.

**Results:**
- Gain ~1,140 flat within ±3 % over 1-30 Hz (SparkFun nominal ~1,100); the firmware's 1,000 reads ~14 % high. After the
  demo: `FRONTEND_GAIN` = 1,140.
- **Gate part 1 final: PASS.** Shorted-input alpha noise = 1.037 x 1,000 / 1,143 = **0.91 µV** (<= ~1 µV).
- Deep sleep: 1-2 Hz passed at 97-99 %, 0.5 Hz at ~79 %: slow waves at 0.5-1 Hz read up to ~20 % small on this board
  (A2 counts 0.5-2 Hz waves over 55 µV); correct the A2 threshold after the demo, with the overnight montage factor.

## On-person checks 12-08 (Farid; laptop on battery; all bench equipment disconnected)

Electrodes (gel): **blue (LA) -> Fp1**, **black (RA) -> right mastoid**, **red (RL) -> left mastoid**. Demo image C0 + A2,
nothing flashed, no code changed. Values in calibrated µV at the electrode (board µV / per-band factor from the sweep;
peak-to-peak / 1.14). Logs `data/person_*_2026-12-08.txt` (git-ignored). All runs 242.1 Hz, 0 missed, 0 I2C errors,
no clipping, mains ratio <= 0.002 (no hum on battery).

**Blink test (2 min):** baseline 45-90 µV p-p; deliberate blinks 500-830 µV, natural blinks 430-520 µV (6-10x
baseline). Resting eyes-open delta 13.4 µV, alpha 2.9 µV (Sleep-EDF Wake medians 12 / 2.9 µV). Board staged W W W W.

**Eyes open / closed alpha (gate part 2), 3 tries** (clean windows: first 8 s after each switch and blink windows
> 200 µV p-p dropped; one-sided Mann-Whitney):

| Try | alpha open | alpha closed | ratio | p | relative alpha open -> closed |
|---|---|---|---|---|---|
| 1 (30 s blocks) | 2.9 µV | 5.8 µV | 2.0x | - | 0.039 -> 0.060 |
| 2 (45 s) | 3.43 µV | 7.15 µV | 2.08x | 5e-6 | 0.079 -> 0.068 |
| 3 (45 s) | 3.04 µV | 6.79 µV | 2.23x | 4e-9 | 0.051 -> 0.072 |

**Gate part 2 (alpha up in >= 2 of 3 tries): PASS, 3/3** on alpha amplitude (relative alpha 2/3: eyes-closed slow
eye drift adds delta). Board staged all 6 epochs W. Plot `data/person_alpha_2026-12-08.png`.
**Plan A gate: part 1 PASS (0.91 µV), part 2 PASS (3/3). Plan A eligible; Farid decides at the dry run.**

**Signal-quality checks (section 7), redo with a capture that writes each line as it arrives** (the first attempt
lost its per-window data: `live_log.py` saves only on normal exit). Peak-to-peak in board units (what the banner uses),
median / p90 / max:

| Item | p-p | mains | Note |
|---|---|---|---|
| Baseline, good contact | 255 / 503 / 2,616 | 0.002 | natural blinks push most windows over the current 200 / 500 thresholds |
| Blue (LA) off | **0 (flat)** / 4,697 / 5,230 | 0.056 | the AD8232 output parks: caught by the **flat-signal** check, spikes at unsnap / snap |
| Recovery | 345 / 618 / 2,323 | 0.001 | electrode settles for ~1 min (more slow drift) |
| Black (RA) off | **0 (flat)** / 3,168 / 4,067 | 0.029 | same |
| Cable tap | **1,595** / 3,229 / 3,329 | 0.005 | all bands up; first attempt: this epoch was **staged N3** |
| Chew | 159 / 518 / 918 | 0.003 | beta / gamma up (7.7 / 5.9 µV vs 4.9 / 2.5) but not caught: banner has no muscle check |
| Final baseline | 278 / 535 / 850 | 0.001 | like baseline |

Banner outcome (good contact OK / lead off bad / tap warn+bad): current warn 200 / bad 500: 41-48 % / 88-91 % / 100 %;
**proposed warn 600 / bad 1,500: 95-97 % / 80-91 % / 99 %**; warn 800 / bad 2,000: 97-99 % / 75-91 % / 99 %.
Proposal (Farid to decide before the freeze): `QualitySpec` warn 600 / bad 1,500 and the neutral flat-signal wording
("check the front end's power and electrode leads"); laptop-side only, no reflash. After the demo: a beta/gamma
(muscle) check and LO+/LO- for lead-off.

**10-minute end-to-end run on the demo screen** (`demo_display.py live --source adc`, window on screen): 242.10 Hz,
0 / 0 / 0, 0 % clipped, mains 0.00. Stages W throughout except 2 single N2 epochs (~3 and ~7 min; very still, relaxed,
eyes open). Eyes closed ~1 min at the end: relative alpha 0.3-0.58 on screen (from 0.05-0.3). Screenshot
`data/person_e2e_10min_2026-12-08.png`. **The window froze near the end: free RAM was 1.17 GB** (board unaffected, 0
missed); the process did not close itself and was ended by hand. Demo: free >= 4 GB first (close Chrome etc.).
A first attempt ended after ~5 min with movement and the window closed (no data).

**Safety note:** the laptop charger was found plugged in (AC, 76 %) while the electrodes were on, between the alpha
test and the signal-quality redo; unplugged at once. From then on the power state was checked before each item.
Laptop on battery or the USB isolator with electrodes on, every time (REQ-SAFE).
