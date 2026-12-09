"""Eyes open / closed tracker (eegml/eyes.py) on invented windows: no files from data/."""
import dataclasses
import math

from eegml import config
from eegml.eyes import CALIBRATING, CLOSED, OPEN, UNSURE, EyesTracker, alpha_amplitude

SPEC = config.EYES
CALM = 80.0                                   # peak-to-peak of a clean window (board units)


def logp(amp):
    return math.log10(amp * amp * 128.0)


def feed(tr, t0, seconds, amp, ptp=CALM, bad=False):
    """One window per second; returns the state after each."""
    return [tr.add_window(t0 + i, logp(amp), ptp, bad) for i in range(seconds)]


def calibrated(amp=3.0):
    tr = EyesTracker()
    feed(tr, 1, int(SPEC.settle_s + SPEC.baseline_s) + 1, amp)
    assert tr.state == OPEN and math.isclose(tr.baseline, amp, rel_tol=1e-9)
    return tr, int(SPEC.settle_s + SPEC.baseline_s) + 2


def test_amplitude_inverts_log_power():
    assert math.isclose(alpha_amplitude(logp(7.25)), 7.25, rel_tol=1e-12)


def test_calibrating_until_baseline_then_open():
    tr = EyesTracker()
    states = feed(tr, 1, int(SPEC.settle_s + SPEC.baseline_s), 3.0)
    assert set(states) == {CALIBRATING}
    assert tr.calibration_left(1 + SPEC.settle_s) == SPEC.baseline_s
    tr.add_window(1 + SPEC.settle_s + SPEC.baseline_s, logp(3.0), CALM)
    assert tr.state == OPEN


def test_baseline_ignores_settling_blinks_and_bad_windows():
    tr = EyesTracker()
    feed(tr, 1, int(SPEC.settle_s), 50.0)                 # start-up transient: skipped
    t = 1 + int(SPEC.settle_s)
    for i in range(int(SPEC.baseline_s) + 1):
        if i % 3 == 0:
            tr.add_window(t + i, logp(30.0), SPEC.blink_ptp_uv + 1)   # blink: skipped
        elif i % 3 == 1:
            tr.add_window(t + i, logp(30.0), CALM, bad=True)          # banner bad: skipped
        else:
            tr.add_window(t + i, logp(3.0), CALM)
    if tr.baseline is None:                                 # fewer than baseline_min valid: keeps collecting
        feed(tr, t + int(SPEC.baseline_s) + 1, SPEC.baseline_min, 3.0)
    assert tr.state == OPEN and math.isclose(tr.baseline, 3.0)


def test_closes_after_rise_and_hold_then_reopens():
    tr, t = calibrated(3.0)
    states = feed(tr, t, 15, 3.0 * 2.2)                     # eyes closed: x2.2 (no delta given: alpha alone)
    first = states.index(CLOSED)
    # the median needs a majority of high windows, then the state must hold hold_s more seconds
    assert first == SPEC.smooth_n // 2 + int(SPEC.hold_s)
    assert all(s == CLOSED for s in states[first:])
    states = feed(tr, t + 15, 15, 3.0)
    first = states.index(OPEN)
    assert first == SPEC.smooth_n // 2 + int(SPEC.hold_s) and all(s == OPEN for s in states[first:])


def test_short_rise_does_not_flip():
    tr, t = calibrated(3.0)
    # 2 s of high alpha (an artefact): never the median of 5; a real closure lasts longer
    states = feed(tr, t, 2, 3.0 * 2.5) + feed(tr, t + 2, 10, 3.0)
    assert set(states) == {OPEN}


def test_hysteresis_band_keeps_state():
    tr, t = calibrated(3.0)
    mid = 3.0 * (SPEC.open_ratio + SPEC.close_ratio) / 2
    assert set(feed(tr, t, 20, mid)) == {OPEN}              # between the thresholds: stays open
    feed(tr, t + 20, 15, 3.0 * 2.2)
    assert tr.state == CLOSED
    assert set(feed(tr, t + 35, 20, mid)) == {CLOSED}       # and stays closed


def test_blinks_do_not_close():
    tr, t = calibrated(3.0)
    states = []
    for i in range(40):                                     # a blink every 3 s with inflated alpha
        blink = i % 3 == 0
        states.append(tr.add_window(t + i, logp(15.0 if blink else 3.0),
                                    SPEC.blink_ptp_uv * 2 if blink else CALM))
    assert set(states) == {OPEN}


def test_bad_windows_are_skipped_not_counted():
    tr, t = calibrated(3.0)
    states = feed(tr, t, 20, 20.0, bad=True)                # banner bad: huge alpha ignored
    assert CLOSED not in states and tr.state == UNSURE


def test_no_usable_windows_shows_unsure_then_recovers():
    tr, t = calibrated(3.0)
    feed(tr, t, 15, 3.0 * 2.5)
    assert tr.state == CLOSED
    # talking / head movement: every window blink-sized, so no decision is shown (not the old "closed")
    states = feed(tr, t + 15, 30, 3.0 * 2.5, ptp=SPEC.blink_ptp_uv * 3)
    assert states[-1] == UNSURE and CLOSED not in states[-10:]
    # clean again with eyes open: decided as soon as enough windows are back, without the hold
    states = feed(tr, t + 45, 15, 3.0)
    first = states.index(OPEN)
    assert first == SPEC.smooth_n - 1 and set(states[:first]) == {UNSURE}
    assert all(s == OPEN for s in states[first:])


def test_long_gap_gives_unsure():
    tr, t = calibrated(3.0)
    gap = t + int(SPEC.smooth_max_age_s) + 5               # board resumed after a gap: old windows too old
    assert tr.add_window(gap, logp(3.0), CALM) == UNSURE


def test_blink_guard_skips_following_windows():
    spec = dataclasses.replace(SPEC, blink_guard_s=2.0)
    tr = EyesTracker(spec)
    feed(tr, 1, int(spec.settle_s + spec.baseline_s) + 1, 3.0)
    t = int(spec.settle_s + spec.baseline_s) + 2
    tr.add_window(t, logp(3.0), spec.blink_ptp_uv + 1)
    tr.add_window(t + 1, logp(9.0), CALM)
    tr.add_window(t + 2, logp(9.0), CALM)
    assert tr.recent[-1][0] < t                             # blink and both guarded windows skipped
    tr.add_window(t + 3, logp(3.0), CALM)
    assert tr.recent[-1][0] == t + 3


def test_delta_combines_with_alpha():
    on = EyesTracker(dataclasses.replace(SPEC, use_delta=True, close_ratio=2.0, open_ratio=1.4))
    off = EyesTracker(dataclasses.replace(SPEC, use_delta=False, close_ratio=2.0, open_ratio=1.4))
    for tr in (on, off):
        for i in range(int(SPEC.settle_s + SPEC.baseline_s) + 1):
            tr.add_window(1 + i, logp(3.0), CALM, logp_delta=logp(12.0))
    assert math.isclose(on.baseline, 6.0) and math.isclose(off.baseline, 3.0)   # sqrt(3 x 12) = 6
    t = int(SPEC.settle_s + SPEC.baseline_s) + 2
    for i in range(20):        # alpha x1.5 alone is not enough; with delta x3 the mean is x2.1
        for tr in (on, off):
            tr.add_window(t + i, logp(4.5), CALM, logp_delta=logp(36.0))
    assert on.state == CLOSED and off.state == OPEN
    assert not SPEC.use_delta                               # default: alpha alone (Fp1, 12-09)


def test_start_check_flags_a_blinky_start_and_reset_takes_a_new_level():
    tr = EyesTracker()
    t = 1
    for i in range(int(SPEC.settle_s)):
        tr.add_window(t, logp(3.0), CALM)
        t += 1
    for i in range(int(SPEC.baseline_s) + 40):           # mostly blinks: 1 clean window in 3
        blink = i % 3 != 0
        tr.add_window(t, logp(6.0), SPEC.blink_ptp_uv * 2 if blink else CALM)
        t += 1
        if tr.baseline is not None:
            break
    assert tr.baseline is not None and tr.level_unsure      # level from a blinky stretch: flagged
    assert math.isclose(tr.baseline, 6.0)
    tr.reset()
    assert tr.state == CALIBRATING and tr.baseline is None and not tr.level_unsure
    feed(tr, t, int(SPEC.settle_s + SPEC.baseline_s) + 1, 3.0)                  # calm, eyes open
    assert tr.state == OPEN and math.isclose(tr.baseline, 3.0) and not tr.level_unsure


def test_calm_start_is_not_flagged():
    tr, _ = calibrated(3.0)
    assert not tr.level_unsure and tr.calib_clean == tr.calib_seen
