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
      `--log dataringup_ad8232_shorted.txt`: note `missed`, `i2c_errors`, the measured rate, and the noise at the
      input in µV RMS (µV at the ADC ÷ ~1,100).
- [ ] **Gain check (bench only, no electrodes on a person; the signal generator is usually mains-powered):**
      10 Hz tone through a divider into LA/RA as in step 5; measured gain replaces the ~1,100 estimate.
- [ ] **On a person (battery or isolator only):** eyes open vs eyes closed, 30 s each, three times. Alpha (8–12 Hz)
      power should rise clearly with eyes closed; blinks visible on Fp1; banner ✓ Signal OK most of the time.
- [ ] **Plan A gate for the Tue 12-08 dry run:** Plan A only if the shorted-input noise is low enough and the
      eyes-closed alpha shows clearly in at least 2 of 3 tries; otherwise Plan B (Farid decides at the dry run).
      Log the results here and post them to the cloud handoff.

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
