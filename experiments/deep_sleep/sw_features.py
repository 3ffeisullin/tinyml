"""Absolute slow-wave and spindle features per 30 s epoch (REQ-FEAT-12 experiments, not deployed).

Everything here is causal and cheap enough for the XIAO: two extra filters on the already
filtered signal (device chain: notch, 0.5 Hz high-pass, 45 Hz low-pass), zero-crossing logic
and a few counters. A wave or burst is credited to the epoch in which it *ends*, so an epoch's
values are known when the epoch closes (no look-ahead).

Slow waves: the filtered signal is low-passed below SW_LP_HZ; a wave is the stretch between two
consecutive downward zero crossings (negative half-wave, then positive half-wave) lasting
SW_MIN_S..SW_MAX_S (0.5-2 Hz). Its peak-to-peak is max - min over the stretch.
Per epoch and threshold T: the fraction of the 30 s covered by waves with peak-to-peak > T
(the R&K/AASM quantity; >= 0.2 is the N3 rule), and the largest wave's peak-to-peak.

Spindles: band-pass SP_BAND, RMS envelope over SP_RMS_S (causal moving mean of the square), and a
causal threshold of mean + SP_K * SD of the envelope so far in the night; a spindle is a run above
threshold lasting SP_MIN_S..SP_MAX_S. Per epoch: the number of spindles that end in it.
"""
import numpy as np
from scipy import signal

FS = 250.0
EPOCH_S = 30.0
SW_LP_HZ, SW_LP_ORDER = 2.0, 2
SW_MIN_S, SW_MAX_S = 0.5, 2.0
SW_THRESHOLDS_UV = (40.0, 55.0, 75.0)
SP_BAND, SP_ORDER = (11.0, 16.0), 2
SP_RMS_S = 0.3
SP_MIN_S, SP_MAX_S = 0.5, 2.0
SP_K = 1.5
SP_WARMUP_S = 60.0   # no spindles are counted before the threshold has a minute of history

FEATURE_NAMES = [f"sw_frac_{int(t)}" for t in SW_THRESHOLDS_UV] + ["sw_max_ptp_uv", "sp_count"]


def slow_wave_sos(fs: float = FS):
    return signal.butter(SW_LP_ORDER, SW_LP_HZ, "lowpass", fs=fs, output="sos")


def spindle_sos(fs: float = FS):
    return signal.butter(SP_ORDER, SP_BAND, "bandpass", fs=fs, output="sos")


def slow_waves(x_sw: np.ndarray, fs: float = FS):
    """Waves in a low-passed signal. Returns (end_sample, duration_s, ptp_uv) arrays.

    end_sample is the index of the closing downward zero crossing (first negative sample)."""
    x = np.asarray(x_sw, float)
    neg = x < 0
    down = np.flatnonzero(~neg[:-1] & neg[1:]) + 1      # x[i-1] >= 0 and x[i] < 0
    if len(down) < 2:
        return np.empty(0, int), np.empty(0), np.empty(0)
    a, b = down[:-1], down[1:]
    dur = (b - a) / fs
    # peak-to-peak per stretch with reduceat (each stretch is [a, b))
    # reduceat over the crossings gives [down_i, down_{i+1}) = [a_i, b_i) for every wave
    mx = np.maximum.reduceat(x, down)[: len(a)]
    mn = np.minimum.reduceat(x, down)[: len(a)]
    ok = (dur >= SW_MIN_S) & (dur <= SW_MAX_S)
    return b[ok], dur[ok], (mx - mn)[ok]


def spindles(x_sp: np.ndarray, fs: float = FS):
    """Spindle bursts in a band-passed signal. Returns (end_sample, duration_s) arrays."""
    x = np.asarray(x_sp, float)
    w = max(1, int(round(SP_RMS_S * fs)))
    c = np.cumsum(np.r_[0.0, x ** 2])
    n = np.arange(1, len(x) + 1)
    env = np.sqrt((c[1:] - c[np.maximum(n - w, 0)]) / np.minimum(n, w))
    # causal running mean and SD of the envelope (population), threshold per sample
    s1, s2 = np.cumsum(env), np.cumsum(env ** 2)
    mean = s1 / n
    sd = np.sqrt(np.maximum(s2 / n - mean ** 2, 0.0))
    above = (env > mean + SP_K * sd) & (n > SP_WARMUP_S * fs)
    d = np.diff(np.r_[0, above.astype(np.int8), 0])
    starts, ends = np.flatnonzero(d == 1), np.flatnonzero(d == -1)   # run = [start, end)
    dur = (ends - starts) / fs
    ok = (dur >= SP_MIN_S) & (dur <= SP_MAX_S)
    return ends[ok], dur[ok]


def epoch_index(end_samples: np.ndarray, offsets: np.ndarray, fs: float = FS, epoch_s: float = EPOCH_S):
    """Epoch each event ends in (-1 when it ends outside every epoch). offsets: epoch starts, sorted."""
    ep = int(round(epoch_s * fs))
    i = np.searchsorted(offsets, end_samples, side="right") - 1
    inside = (i >= 0) & (end_samples < offsets[np.maximum(i, 0)] + ep)
    return np.where(inside, i, -1)


def epoch_features(filt: np.ndarray, offsets: np.ndarray, fs: float = FS, thresholds=SW_THRESHOLDS_UV):
    """[n_epochs, len(thresholds) + 2] = slow-wave fraction per threshold, largest slow-wave peak-to-peak,
    spindle count. filt: the device-filtered signal in uV; offsets: epoch starts in samples."""
    offsets = np.asarray(offsets, int)
    n = len(offsets)
    out = np.zeros((n, len(thresholds) + 2))
    end, dur, ptp = slow_waves(signal.sosfilt(slow_wave_sos(fs), filt), fs)
    e = epoch_index(end, offsets, fs)
    k = e >= 0
    for j, t in enumerate(thresholds):
        m = k & (ptp > t)
        out[:, j] = np.minimum(np.bincount(e[m], weights=dur[m], minlength=n) / EPOCH_S, 1.0)
    if k.any():
        np.maximum.at(out[:, len(thresholds)], e[k], ptp[k])
    s_end, _ = spindles(signal.sosfilt(spindle_sos(fs), filt), fs)
    se = epoch_index(s_end, offsets, fs)
    out[:, -1] = np.bincount(se[se >= 0], minlength=n)
    return out
