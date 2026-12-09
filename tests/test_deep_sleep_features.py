"""Slow-wave and spindle feature functions of the deep-sleep experiments (experiments/deep_sleep)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from experiments.deep_sleep import sw_features as swf  # noqa: E402

FS = swf.FS


def sine(f, amp_ptp, seconds, phase=0.0):
    t = np.arange(int(seconds * FS)) / FS
    return amp_ptp / 2 * np.sin(2 * np.pi * f * t + phase)


def test_slow_waves_duration_and_ptp():
    x = np.r_[sine(1.0, 100, 5.0, phase=0.3), np.zeros(10)]   # 1 Hz, 100 uV p-p
    end, dur, ptp = swf.slow_waves(x)
    assert len(end) == 4                    # 5 cycles but the first downward crossing opens the first wave
    np.testing.assert_allclose(dur, 1.0, atol=2 / FS)
    np.testing.assert_allclose(ptp, 100, rtol=1e-3)


def test_slow_waves_rejects_out_of_band():
    for f in (0.3, 4.0):                    # 3.3 s and 0.25 s cycles
        _, dur, _ = swf.slow_waves(sine(f, 200, 20.0, phase=0.3))
        assert len(dur) == 0


def test_last_wave_ptp_stops_at_its_crossing():
    # a small wave followed by a big tail after the final crossing: the tail must not count
    x = np.r_[sine(1.0, 50, 3.0, phase=0.3), -np.ones(100) * 500]
    _, _, ptp = swf.slow_waves(x)
    assert ptp.max() < 60


def test_epoch_index_credits_the_ending_epoch():
    ep = int(30 * FS)
    offsets = np.array([0, ep, 2 * ep])
    ends = np.array([10, ep - 1, ep, 3 * ep + 5])
    np.testing.assert_array_equal(swf.epoch_index(ends, offsets), [0, 0, 1, -1])


def test_epoch_fraction_follows_the_20_percent_rule():
    # epoch 0: 6 s of 1 Hz waves at 100 uV p-p (20 % of the epoch); epoch 1: same waves at 50 uV
    quiet = np.zeros(int(12 * FS))
    e0 = np.r_[quiet, sine(1.0, 100, 6.0), np.zeros(int(12 * FS))]
    e1 = np.r_[quiet, sine(1.0, 50, 6.0), np.zeros(int(12 * FS))]
    x = np.r_[e0, e1]
    f = swf.epoch_features(x, np.array([0, len(e0)]))
    names = swf.FEATURE_NAMES
    i40, i75 = names.index("sw_frac_40"), names.index("sw_frac_75")
    assert 0.15 <= f[0, i75] <= 0.22          # ~6 waves of 1 s, a little lost to the 2 Hz low-pass edges
    assert f[1, i75] == 0 and f[1, i40] > 0.15
    assert 90 < f[0, names.index("sw_max_ptp_uv")] < 101
    assert 40 < f[1, names.index("sw_max_ptp_uv")] < 51


def test_spindle_count():
    rng = np.random.default_rng(0)
    n = int(150 * FS)
    x = rng.normal(0, 2.0, n)
    starts = [70, 85, 100, 115]                     # after the 60 s warm-up
    for s in starts:                                # 1 s bursts at 13 Hz, 20 uV p-p
        i = int(s * FS)
        x[i:i + int(FS)] += sine(13.0, 20, 1.0) * np.hanning(int(FS)) ** 0.25
    x[int(140 * FS):int(144 * FS)] += sine(13.0, 20, 4.0)   # 4 s: too long to be a spindle
    xf = swf.signal.sosfilt(swf.spindle_sos(), x)
    end, dur = swf.spindles(xf)
    assert len(end) == len(starts)
    assert np.all((dur >= 0.5) & (dur <= 2.0))
    f = swf.epoch_features(x, np.arange(0, n - int(30 * FS) + 1, int(30 * FS)))
    np.testing.assert_array_equal(f[:, -1], [0, 0, 2, 2, 0])


def test_nothing_before_spindle_warmup():
    x = sine(13.0, 40, 1.0)
    x = np.r_[np.zeros(int(10 * FS)), x * np.hanning(len(x)), np.zeros(int(10 * FS))]
    end, _ = swf.spindles(swf.signal.sosfilt(swf.spindle_sos(), x))
    assert len(end) == 0
