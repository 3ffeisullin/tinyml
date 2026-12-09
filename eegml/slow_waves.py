"""Slow-wave fraction per 30 s epoch and the deep-sleep rule A2 (REQ-FEAT-12 partial, Stage 2).

Parameters in eegml/config.py (SW_*, DEEP_RULE_*); the firmware mirrors this exactly
(firmware/eeg_node/eeg_pipeline.h: SlowWaveTracker, deep_rule). Two implementations of the
fraction are kept and tested against each other: a vectorised one for whole nights and a
sample-by-sample one written the way the board runs it.
"""
import math

import numpy as np
from scipy import signal

from .config import (DEEP_RULE_BETA, DEEP_RULE_COVERAGE, DEEP_RULE_EPS_P, DEEP_RULE_N2, DEEP_RULE_N3,
                     DEEP_RULE_THETA, EPOCH_S, FS, SW_LP_HZ, SW_LP_ORDER, SW_MAX_S, SW_MIN_S, SW_THRESHOLD_UV)

EPOCH_N = int(round(EPOCH_S * FS))
SW_MIN_N, SW_MAX_N = int(round(SW_MIN_S * FS)), int(round(SW_MAX_S * FS))   # 125, 500 samples


def slow_wave_sos(fs: float = FS) -> np.ndarray:
    return signal.butter(SW_LP_ORDER, SW_LP_HZ, "lowpass", fs=fs, output="sos")


def as_board_float(filt: np.ndarray) -> np.ndarray:
    """The board keeps device-filtered samples as float32; the slow-wave filter then runs in double."""
    return np.asarray(filt, dtype=np.float32).astype(np.float64)


def covered_samples(filt: np.ndarray, n_epochs: int, threshold_uv: float = SW_THRESHOLD_UV) -> np.ndarray:
    """Samples per epoch covered by qualifying slow waves (epochs = consecutive EPOCH_N blocks from sample 0)."""
    x = signal.sosfilt(slow_wave_sos(), as_board_float(filt))
    neg = x < 0
    down = np.flatnonzero(~neg[:-1] & neg[1:]) + 1          # x[i-1] >= 0 and x[i] < 0
    out = np.zeros(n_epochs, np.int64)
    if len(down) < 2:
        return out
    a, b = down[:-1], down[1:]
    length = b - a
    ptp = (np.maximum.reduceat(x, down) - np.minimum.reduceat(x, down))[: len(a)]
    ok = (length >= SW_MIN_N) & (length <= SW_MAX_N) & (ptp > threshold_uv)
    e = b[ok] // EPOCH_N
    keep = e < n_epochs
    np.add.at(out, e[keep], length[ok][keep])
    return out


def covered_samples_stream(filt: np.ndarray, n_epochs: int, threshold_uv: float = SW_THRESHOLD_UV) -> np.ndarray:
    """Same as covered_samples, one sample at a time with the state the firmware keeps."""
    b0, b1, b2, a0, a1, a2 = slow_wave_sos()[0]
    b0, b1, b2, a1, a2 = b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0
    z1 = z2 = 0.0
    prev_nonneg, start, hi, lo = False, -1, 0.0, 0.0
    out = np.zeros(n_epochs, np.int64)
    for n, v in enumerate(as_board_float(filt)):
        y = b0 * v + z1                       # transposed direct form II, as BiquadCascade
        z1 = b1 * v - a1 * y + z2
        z2 = b2 * v - a2 * y
        if prev_nonneg and y < 0:             # downward zero crossing at n closes the open wave
            if start >= 0:
                length = n - start
                if SW_MIN_N <= length <= SW_MAX_N and hi - lo > threshold_uv and n // EPOCH_N < n_epochs:
                    out[n // EPOCH_N] += length
            start, hi, lo = n, y, y
        elif start >= 0:
            hi, lo = max(hi, y), min(lo, y)
        prev_nonneg = y >= 0
    return out


def fraction(covered: np.ndarray) -> np.ndarray:
    return np.minimum(np.asarray(covered, np.float64) / EPOCH_N, 1.0)


def deep_rule(q: np.ndarray, out_scale: float, out_zero: int, covered: np.ndarray) -> np.ndarray:
    """Final stages from int8 model outputs q[n, 5] and covered samples per epoch (rule A2)."""
    q = np.atleast_2d(np.asarray(q))
    stage = q.argmax(1)
    p = (q.astype(np.float64) - out_zero) * float(out_scale)
    frac = fraction(covered)
    out = stage.copy()
    for i in np.flatnonzero(np.isin(stage, [DEEP_RULE_N2, DEEP_RULE_N3])):
        score = (math.log(max(p[i, DEEP_RULE_N3], DEEP_RULE_EPS_P) / max(p[i, DEEP_RULE_N2], DEEP_RULE_EPS_P))
                 + DEEP_RULE_BETA * (frac[i] - DEEP_RULE_COVERAGE))
        out[i] = DEEP_RULE_N3 if score > DEEP_RULE_THETA else DEEP_RULE_N2
    return out
