"""Eyes open / closed from the live 1 s windows (demo screen field; laptop-side only).

Eyes closed raises the alpha rhythm and, on a frontal lead, delta (slow drift of the closed eyes). The
tracker turns each window's log powers into an amplitude, sqrt(10^logp / 128) with logp the mean of the
alpha and delta log powers (alpha alone if `use_delta` is off), and compares the median of the last few
valid windows with an eyes-open baseline taken from the session's own first windows; the ratio does not
depend on the front-end gain.

- Calibrating: after `settle_s`, valid windows for `baseline_s` (at least `baseline_min`) form the
  baseline. The person keeps eyes open meanwhile.
- Valid window: peak-to-peak at or below `blink_ptp_uv` (a blink or movement inflates the alpha band),
  not within `blink_guard_s` after such a window, and not flagged bad by the caller (signal-quality banner).
- Decision with hysteresis: ratio >= `close_ratio` -> closed, <= `open_ratio` -> open, between: keep.
- A new state must hold for `hold_s` (board seconds) before the reported state changes.
- Unsure: fewer than `smooth_n` valid windows in the last `smooth_max_age_s` (talking, head movement,
  bad signal): no decision is shown rather than an old one. Back from unsure, the first decision is
  immediate (nearer threshold side), then hysteresis and hold apply again.

Settings live in eegml/config.py (EyesSpec).
"""
import math
import statistics
from collections import deque

from . import config

CALIBRATING, OPEN, CLOSED, UNSURE = "calibrating", "open", "closed", "unsure"


def alpha_amplitude(logp_alpha: float) -> float:
    """Alpha-band amplitude (board units) from the window's log10 alpha power (docs/bringup.md, step 5)."""
    return math.sqrt(10.0 ** logp_alpha / 128.0)


class EyesTracker:
    """Feed every window with `add_window`; read `state` (calibrating / open / closed)."""

    def __init__(self, spec: config.EyesSpec = config.EYES):
        self.s = spec
        self.reset()

    def reset(self):
        """Start over: take a new eyes-open level from the next windows (the screen's Reset eyes level button)."""
        self.t0 = None                       # board time of the first window
        self.base_vals = []
        self.baseline = None
        self.recent = deque(maxlen=self.s.smooth_n)   # (t_end, amplitude) of valid windows
        self.state = CALIBRATING
        self.pending = None                  # candidate state and the time it first appeared
        self.pending_since = None
        self.ratio = None                    # last smoothed ratio to baseline (for display/logging)
        self.last_blink = None               # board time of the last blink-sized window
        self.calib_seen = 0                  # windows after settle_s while the level was being taken...
        self.calib_clean = 0                 # ...and how many of them were clean (start check)

    @property
    def level_unsure(self) -> bool:
        """Start check: the eyes-open level came mostly from a blink- or movement-heavy stretch."""
        return (self.baseline is not None and self.calib_seen > 0
                and self.calib_clean / self.calib_seen < self.s.unsure_clean_frac)

    def calibration_left(self, t_end: float) -> float:
        """Seconds of baseline still to collect (an estimate while calibrating)."""
        if self.baseline is not None or self.t0 is None:
            return 0.0 if self.baseline is not None else self.s.settle_s + self.s.baseline_s
        return max(0.0, self.t0 + self.s.settle_s + self.s.baseline_s - t_end)

    def add_window(self, t_end: float, logp_alpha: float, ptp_uv: float, bad: bool = False,
                   logp_delta: float = None) -> str:
        if self.s.use_delta and logp_delta is not None:
            logp_alpha = (logp_alpha + logp_delta) / 2.0     # geometric mean of the two amplitudes
        if self.t0 is None:
            self.t0 = t_end
        if ptp_uv > self.s.blink_ptp_uv:
            self.last_blink = t_end
        near_blink = self.last_blink is not None and t_end - self.last_blink <= self.s.blink_guard_s
        valid = (not bad) and not near_blink and math.isfinite(logp_alpha)
        if self.baseline is None:
            if t_end - self.t0 >= self.s.settle_s:
                self.calib_seen += 1
                self.calib_clean += valid
            if valid and t_end - self.t0 >= self.s.settle_s:
                self.base_vals.append(alpha_amplitude(logp_alpha))
                self.recent.append((t_end, self.base_vals[-1]))    # so the first decision needs no refill
            if (t_end - self.t0 >= self.s.settle_s + self.s.baseline_s
                    and len(self.base_vals) >= self.s.baseline_min):
                self.baseline = statistics.median(self.base_vals)
                self.state = OPEN
            return self.state
        if valid:
            self.recent.append((t_end, alpha_amplitude(logp_alpha)))
        fresh = [a for t, a in self.recent if t_end - t <= self.s.smooth_max_age_s]
        if len(fresh) < self.s.smooth_n:
            self.state, self.pending, self.pending_since = UNSURE, None, None
            return self.state
        self.ratio = statistics.median(fresh) / self.baseline
        if self.state == UNSURE:
            mid = (self.s.close_ratio + self.s.open_ratio) / 2
            self.state = CLOSED if self.ratio >= mid else OPEN
            return self.state
        if self.ratio >= self.s.close_ratio:
            want = CLOSED
        elif self.ratio <= self.s.open_ratio:
            want = OPEN
        else:
            want = self.state
        if want == self.state:
            self.pending = self.pending_since = None
        elif want != self.pending:
            self.pending, self.pending_since = want, t_end
        if self.pending is not None and t_end - self.pending_since >= self.s.hold_s:
            self.state, self.pending, self.pending_since = self.pending, None, None
        return self.state
