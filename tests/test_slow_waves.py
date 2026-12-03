"""Slow-wave fraction and deep-sleep rule A2 (REQ-FEAT-12 partial, Stage 2): eegml.slow_waves."""
import math

import numpy as np

from eegml import config, slow_waves as sw

FS = config.FS
EP = sw.EPOCH_N


def sine(f, ptp, seconds, phase=0.3):
    t = np.arange(int(round(seconds * FS))) / FS
    return ptp / 2 * np.sin(2 * np.pi * f * t + phase)


def test_constants_from_config():
    assert sw.SW_MIN_N == 125 and sw.SW_MAX_N == 500 and EP == 7500
    assert sw.slow_wave_sos().shape == (1, 6)


def test_stream_equals_vectorised():
    rng = np.random.default_rng(7)
    n = 4 * EP
    t = np.arange(n) / FS
    x = (60 * np.sin(2 * np.pi * 0.9 * t) * (np.sin(2 * np.pi * t / 40) > 0)
         + 25 * np.sin(2 * np.pi * 1.6 * t + 1) + 10 * rng.standard_normal(n))
    a = sw.covered_samples(x, 4)
    b = sw.covered_samples_stream(x, 4)
    np.testing.assert_array_equal(a, b)
    assert a.sum() > 0


def test_coverage_and_threshold():
    quiet = np.zeros(int(12 * FS))
    big = np.r_[quiet, sine(1.0, 100, 6.0), np.zeros(EP - len(quiet) - int(6 * FS))]
    small = np.r_[quiet, sine(1.0, 40, 6.0), np.zeros(EP - len(quiet) - int(6 * FS))]
    c = sw.covered_samples(np.r_[big, small], 2)
    assert 0.15 <= sw.fraction(c)[0] <= 0.22     # ~6 one-second waves = 20 % of the epoch
    assert c[1] == 0                             # 40 uV waves stay below 55 uV


def test_out_of_band_waves_ignored():
    for f in (0.3, 4.0):
        assert sw.covered_samples(sine(f, 300, 30.0), 1)[0] == 0


def test_wave_credited_to_the_epoch_it_ends_in():
    # a train of 1 Hz waves crossing the epoch boundary: every credited wave ends in its epoch
    x = np.r_[np.zeros(EP - int(3 * FS)), sine(1.0, 120, 6.0), np.zeros(EP - int(3 * FS))]
    c = sw.covered_samples(x, 2)
    assert c[0] > 0 and c[1] > 0 and c.sum() <= int(6 * FS)


def test_fraction_capped_at_one():
    assert sw.fraction([2 * EP])[0] == 1.0


# int8 outputs of a softmax head: scale 1/256, zero point -128 (P = (q + 128) / 256)
SCALE, ZP = 1 / 256, -128


def q_of(p):
    return np.round(np.asarray(p) / SCALE + ZP).astype(int)


def test_rule_leaves_other_stages_alone():
    q = q_of([[0.9, 0.05, 0.03, 0.01, 0.01], [0.02, 0.02, 0.02, 0.04, 0.9]])
    np.testing.assert_array_equal(sw.deep_rule(q, SCALE, ZP, [EP, EP]), [0, 4])


def test_rule_moves_n2_n3_boundary_with_slow_waves():
    q = q_of([[0.01, 0.04, 0.55, 0.39, 0.01]])          # model says N2
    assert sw.deep_rule(q, SCALE, ZP, [0])[0] == 2
    assert sw.deep_rule(q, SCALE, ZP, [int(0.4 * EP)])[0] == 3   # 40 % slow waves -> N3
    q3 = q_of([[0.01, 0.04, 0.2, 0.74, 0.01]])          # model says N3
    assert sw.deep_rule(q3, SCALE, ZP, [int(0.3 * EP)])[0] == 3
    assert sw.deep_rule(q3, SCALE, ZP, [0])[0] == 2              # no slow waves -> N2


def test_rule_score_formula_and_eps_floor():
    p = np.array([0.0, 0.0, 0.0, 1.0, 0.0])               # P2 = 0: floored at eps
    q = q_of([p])
    pq = (q[0] - ZP) * SCALE
    frac = 0.05
    score = (math.log(max(pq[3], config.DEEP_RULE_EPS_P) / max(pq[2], config.DEEP_RULE_EPS_P))
             + config.DEEP_RULE_BETA * (frac - config.DEEP_RULE_COVERAGE))
    want = 3 if score > config.DEEP_RULE_THETA else 2
    assert sw.deep_rule(q, SCALE, ZP, [int(frac * EP)])[0] == want == 3
