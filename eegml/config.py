"""Single source of truth for the signal-processing parameters.

The firmware (firmware/eeg_node, to come) must use these exact values; tests/
and scripts/export_test_vectors.py check that it does. Requirement IDs refer to
docs/requirements.md.
"""
from dataclasses import dataclass, field

# REQ-ACQ-02: sampling rate on the device.
FS = 250.0

# REQ-FEAT-01: analysis windows.
WIN_S = 2.0            # 500 samples
HOP_S = 1.0            # 250 samples
NFFT = 512             # zero-padded real FFT -> 0.488 Hz bins
EPOCH_S = 30.0         # REQ-FEAT-06: sleep-scoring epoch

# REQ-FEAT-02: frequency bands, Hz, half-open [lo, hi).
# Delta..beta follow the MNE sleep tutorial (and Sleep-EDF practice) so results
# compare directly with its published baseline; sigma covers sleep spindles;
# gamma is kept for awake/artifact work.
BANDS = {
    "delta": (0.5, 4.5),
    "theta": (4.5, 8.5),
    "alpha": (8.5, 11.5),
    "sigma": (11.5, 15.5),
    "beta": (15.5, 30.0),
    "gamma": (30.0, 45.0),
}
TOTAL_BAND = (0.5, 30.0)   # REQ-FEAT-03: denominator for relative power
LINE_BAND_HALF_WIDTH = 2.0  # Hz either side of mains for the line-noise metric
EPS = 1e-6                  # added before log10, power in uV^2


@dataclass(frozen=True)
class FilterSpec:
    """REQ-FEAT-04: causal IIR chain, applied sample by sample in this order."""
    fs: float = FS
    line_freq: float = 60.0          # 50.0 for European recordings (Sleep-EDF)
    notch_q: float = 30.0
    notch_harmonics: tuple = (1, 2)  # 60 and 120 Hz; skipped if >= Nyquist
    hp_hz: float = 0.5
    hp_order: int = 2
    lp_hz: float = 45.0
    lp_order: int = 4
    extra: dict = field(default_factory=dict)

# REQ-FEAT-10, REQ-ML-03: sleep-model input. Each epoch's features are z-scored
# with the session's calibration mean/SD, clipped, then the previous epochs are
# appended: input = [t, t-1, ..., t-SLEEP_NEIGHBOURS].
SLEEP_NEIGHBOURS = 2
SLEEP_INPUT_CLIP = 6.0      # standardised units
SLEEP_SD_FLOOR = 1e-6
# REQ-FEAT-10 (changed 2026-11-21): running per-session standardisation. The
# first SLEEP_WARMUP_EPOCHS epochs (5 min) are buffered and scored together with
# their own mean/SD once the warm-up completes; after that each epoch updates the
# running mean/SD (Welford, population SD) and is then standardised with it.
SLEEP_STANDARDISE = "running"   # or "whole-night" (offline reference only)
SLEEP_WARMUP_EPOCHS = 10

# REQ-HW-02/03, REQ-ACQ-01/02: ADS1115 front end. Differential A0 (Pill OUT)
# against the 1.65 V divider on A1 at +-2.048 V; fallback single-ended A0 at
# +-4.096 V. 250 SPS continuous, paced by ALERT/RDY.
ADC_I2C_ADDR = 0x48
ADC_I2C_HZ = 400_000
ADC_SPS = 250
ADC_PGA_FS_V = 2.048
ADC_FALLBACK_PGA_FS_V = 4.096
# Pill gain (electrode uV -> Pill output uV). PLACEHOLDER: the vendor value was not
# confirmed (2026-11-22); set it from the bench calibration with a known 10 Hz test
# signal (REQ-ACQ-01). Staging is insensitive to it (running standardisation removes a
# constant log-power offset); absolute uV readouts and clip thresholds are not.
PILL_GAIN = 1000.0


# REQ-FEAT-08 (flags), groundwork for REQ-ML-05: signal-quality thresholds on the per-window
# metrics (filtered peak-to-peak, mains ratio on the unfiltered window, clip fraction).
# STARTING VALUES, not yet measured on this front end: set them at bring-up from a good-contact
# recording and an electrode-off recording (docs/bringup.md). The uV limits scale with PILL_GAIN,
# which is itself a placeholder; the mains ratio and clip fraction don't depend on it.
# Note: in differential mode the Pill output saturates (~+-1.65 V) before the ADC's +-2.048 V, so
# an off electrode usually shows as huge peak-to-peak and mains hum rather than as ADC clipping.
@dataclass(frozen=True)
class QualitySpec:
    flat_ptp_uv: float = 2.0          # below: flat line (Pill unpowered, inputs shorted, lead cut)
    high_ptp_warn_uv: float = 600.0   # above: blink or movement. Headband 12-08 (board units): good contact
                                      # 255-280 median, p90 500-620 with natural blinks; 200 flagged half of it
    high_ptp_bad_uv: float = 1500.0   # above: electrode off, cable tug or front end saturating (tap 1,600-3,300)
    line_warn: float = 0.5            # mains power / 0.5-30 Hz power
    line_bad: float = 2.0             # mains dominates: electrode loose or not on skin
    clip_warn: float = 0.0            # any sample within 2 % of ADC full scale
    clip_bad: float = 0.01
    persist_windows: int = 5          # judge the last 5 one-second windows...
    bad_min: int = 3                  # ...3 bad ones make the status bad (one blink never does)
    stale_s: float = 3.0              # no window for this long: "no data"
    epoch_bad_frac: float = 0.5       # an epoch with more bad windows than this is marked unreliable


QUALITY = QualitySpec()


# Live "Eyes: open / closed" field on the demo screen (laptop-side only; Farid 2026-12-09). Measure: alpha
# amplitude sqrt(10^logp_alpha / 128) against an eyes-open baseline taken from the session's own first
# windows, so the front-end gain cancels; it is the same quantity as the screen's alpha line. Blue electrode
# on Fp1 (on Fp2 the eyes-closed rise was 1.2-1.6x; on Fp1 2.3-3.1x). Tuned with scripts/eyes_tune.py on the
# four Fp1 recordings (12-08 capture, three 12-09 cued runs): 75-92 % of seconds right, at most 1 false flip
# per ~7 min run, flips about 15 s after a switch (worst ~33 s). Alpha x delta (use_delta) helped on Fp2 and
# in one Fp1 run (closed-eye drift raised delta 3-4x) but not in the next two (delta ~1x): off. Relative
# alpha is not used. Windows with blink-sized peak-to-peak are skipped: a blink inflates the alpha band.
# For this headband (Fp1 - mastoid, AD8232), one person; settings chosen on the runs they are scored on.
@dataclass(frozen=True)
class EyesSpec:
    settle_s: float = 5.0           # skip the first windows (filter start-up transient)
    baseline_s: float = 30.0        # eyes-open baseline: valid windows in the next 30 s...
    baseline_min: int = 15          # ...at least this many, else keep collecting
    use_delta: bool = False         # measure alpha x delta instead of alpha (helped on Fp2 only)
    blink_ptp_uv: float = 250.0     # board units, like QualitySpec: above = blink or movement, window skipped
    blink_guard_s: float = 0.0      # ...and the windows ending this long after it (0: the median absorbs them)
    smooth_n: int = 5               # decide on the median of the last 5 valid windows...
    smooth_max_age_s: float = 10.0  # ...that are at most this old (else unsure, shown as "-")
    close_ratio: float = 1.8        # median / baseline at or above: eyes closed
    open_ratio: float = 1.2         # at or below: eyes open (between: keep the current state)
    hold_s: float = 3.0             # a new state must hold this long before the field changes
    unsure_clean_frac: float = 0.5  # start check: fewer clean windows than this share while the eyes-open level was
                                    # taken -> "level unsure" (12-09: 5 of 31 clean, level 4.6 uV vs 2.6 uV later)


EYES = EyesSpec()


# REQ-FEAT-12 (partial), deep-sleep rule A2 (Stage 2, approved by Farid 2026-12-03; experiments in
# reports/deep_sleep_experiments.md, Sleep-EDF Fpz-Cz only). Slow waves: the device-filtered signal (kept
# as float32, as on the board) is low-passed below SW_LP_HZ; a wave runs from one downward zero crossing
# to the next and counts if it lasts SW_MIN_S..SW_MAX_S (0.5-2 Hz) and its peak-to-peak exceeds
# SW_THRESHOLD_UV. A wave is credited to the epoch in which it ends; the epoch's slow-wave fraction is
# min(covered samples / epoch samples, 1). Rule, applied to the int8 model output: among epochs whose
# argmax is N2 or N3, N3 if ln(max(P3, eps) / max(P2, eps)) + beta * (fraction - coverage) > theta,
# else N2; P dequantised from the int8 output. 55 uV, not AASM's 75 uV: 75 uV is defined on
# frontal-mastoid leads and is too strict on Fpz-Cz. Live headband use needs PILL_GAIN calibration and
# an Fp1-M -> Fpz-Cz amplitude mapping first (post-demo).
SW_LP_HZ = 2.0
SW_LP_ORDER = 2                 # one biquad
SW_MIN_S, SW_MAX_S = 0.5, 2.0
SW_THRESHOLD_UV = 55.0
DEEP_RULE_COVERAGE = 0.2        # the R&K / AASM 20 % of the epoch
DEEP_RULE_BETA = 20.0
DEEP_RULE_THETA = 1.0
DEEP_RULE_EPS_P = 1e-4          # shared probability floor for ln(P3 / P2)
DEEP_RULE_N2, DEEP_RULE_N3 = 2, 3   # stage indices (W, N1, N2, N3, REM)
