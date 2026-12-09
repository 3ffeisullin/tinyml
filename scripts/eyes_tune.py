"""Tune and score the eyes open / closed tracker (eegml/eyes.py) on headband captures.

Reads board logs ("W" lines, optionally prefixed by a wall-clock time, as data/capture.py writes them) and
a protocol: a list of (start_s, state) in board seconds; the state holds until the next entry. Reports, per
setting: time to flip after each switch, false flips per minute (a change of the reported state away from
the true one once the true one was reached in that block, or ever in an eyes-open-only log), and the
fraction of decided seconds that are right. Captures stay in data/ (git-ignored); nothing is written there.

    .\\venv\\Scripts\\python.exe scripts\\eyes_tune.py               # 12-08 captures, grid + chosen setting
    .\\venv\\Scripts\\python.exe scripts\\eyes_tune.py --log data\\eyes_live_2026-12-09.txt --protocol 0:open,60:closed,...
"""
import argparse
import dataclasses
import itertools
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eegml import config  # noqa: E402
from eegml.eyes import CALIBRATING, CLOSED, OPEN, EyesTracker  # noqa: E402
from eegml.quality import BAD, QualityTracker  # noqa: E402


def load(path: Path):
    """Board windows: (t_end, logp_alpha, ptp, line_ratio, clip, logp_delta)."""
    out = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        f = line.split()
        if len(f) > 1 and f[0] != "W" and f[1] == "W":
            f = f[1:]
        if len(f) == 12 and f[0] == "W":
            try:
                v = [float(x) for x in f[1:]]
            except ValueError:
                continue
            out.append((v[0], v[3], v[8], v[9], v[10], v[1]))
    return out


def run(wins, spec):
    """Reported state per window: list of (t_end, state or '-' when the banner says bad)."""
    eyes, qual, out = EyesTracker(spec), QualityTracker(), []
    for t, la, ptp, line, clip, ld in wins:
        qual.add_window(t, ptp, line, clip, t)
        bad = qual.status(t)[0] == BAD
        st = eyes.add_window(t, la, ptp, bad, logp_delta=ld)
        out.append((t, "-" if bad and st != CALIBRATING else st))
    return out


def truth_at(protocol, t):
    cur = None
    for start, st in protocol:
        if t >= start:
            cur = st
    return cur


def score(states, protocol, end_s=None):
    """Flip times after each switch, false flips, correct fraction, evaluated minutes."""
    flips, false, right, decided = [], 0, 0, 0
    calib_end = next((t for t, s in states if s != CALIBRATING), None)
    if calib_end is None:
        return dict(flips=[], false=0, per_min=float("nan"), correct=float("nan"), minutes=0.0)
    blocks = [(s, st, (protocol[i + 1][0] if i + 1 < len(protocol) else end_s or states[-1][0] + 1))
              for i, (s, st) in enumerate(protocol)]
    minutes = 0.0
    for start, st, stop in blocks:
        b = [(t, s) for t, s in states if max(start, calib_end) <= t < stop]
        if not b:
            continue
        minutes += (b[-1][0] - b[0][0] + 1) / 60
        reached = start < calib_end and st == OPEN      # baseline block: open by definition
        if start >= calib_end:
            hit = next((t for t, s in b if s == st), None)
            flips.append((st, None if hit is None else hit - start))
        prev = None
        for t, s in b:
            if s in (OPEN, CLOSED):
                decided += 1
                right += s == st
            if s == st:
                reached = True
            elif reached and s in (OPEN, CLOSED) and prev == st:
                false += 1
            if s in (OPEN, CLOSED):
                prev = s
    return dict(flips=flips, false=false, per_min=false / minutes if minutes else float("nan"),
                correct=right / decided if decided else float("nan"), minutes=minutes)


# Headband captures (Farid, Fp1 - right mastoid, AD8232, laptop on battery). Switch times of person_alpha
# (tries 2 and 3, 45 s blocks) read from the protocol and the alpha trace, +- 2 s; the log ends at 182 s
# (electrodes moved). person_blink2 and person_sq2 are eyes open throughout (sq2 includes lead-off, tap,
# chew items: those windows are bad or blink-sized and show "-").
DEFAULT = [
    ("person_alpha_2026-12-08.txt", [(0, OPEN), (45, CLOSED), (90, OPEN), (136, CLOSED)], 182),
    ("person_blink2_2026-12-08.txt", [(0, OPEN)], None),
    ("person_sq2_2026-12-08.txt", [(0, OPEN)], None),
    # 12-09 live on Farid: 3 x 60/60 after the baseline; switch times from the spoken-cue marks + 0.8 s; the
    # 7 s toggles after 393 s are not scored (too fast for the field by design).
    ("eyes_live_2026-12-09.txt", [(0, OPEN), (93, CLOSED), (153, OPEN), (213, CLOSED), (273, OPEN), (333, CLOSED)], 393),
]
# Later 12-09 runs used the display's --log and a cue file (LOG.marks: "<wall time> <state>"); see marks_protocol.
MARKED = ["alpha_fp1_2026-12-09.log", "tone_fp1_2026-12-09.log", "trace_fp1_2026-12-09.log"]


def marks_protocol(log: Path, cue_delay_s: float = 0.8):
    """Protocol in board seconds from LOG.marks (wall time of each spoken cue) and the log's wall times."""
    import statistics
    offs = []
    for line in log.read_text(encoding="utf-8").splitlines():
        f = line.split()
        if len(f) == 13 and f[1] == "W":
            offs.append(float(f[0]) - float(f[2]))
    off = statistics.median(offs)
    marks = [(float(a) - off + cue_delay_s, b) for a, b in
             (ln.split() for ln in Path(str(log) + ".marks").read_text(encoding="utf-8").splitlines())]
    proto = []
    for t, st in marks:
        if not proto or proto[-1][1] != st:
            proto.append((t, st))
    proto[0] = (0.0, proto[0][1])
    return proto, marks[-1][0]


def parse_protocol(text):
    out = []
    for item in text.split(","):
        s, st = item.split(":")
        out.append((float(s), {"open": OPEN, "closed": CLOSED}[st.strip()]))
    return out


def summary(name, r):
    fl = "  ".join(f"{'->C' if st == CLOSED else '->O'} {'never' if d is None else f'{d:.0f}s'}"
                   for st, d in r["flips"])
    return (f"{name:34s} {r['minutes']:5.1f} min  false {r['false']} ({r['per_min']:.2f}/min)  "
            f"right {100 * r['correct']:5.1f} %  flips: {fl or '-'}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--log", type=Path, help="one capture instead of the 12-08 set")
    ap.add_argument("--protocol", help="start_s:state,...  e.g. 0:open,60:closed,120:open")
    ap.add_argument("--end", type=float, help="last second to score")
    ap.add_argument("--grid", action="store_true", help="also search close/open ratio, blink limit, smoothing, hold")
    ap.add_argument("--trace", action="store_true", help="print the reported state each second")
    a = ap.parse_args()
    if a.log:
        sets = [(a.log, parse_protocol(a.protocol), a.end)]
    else:
        sets = [(ROOT / "data" / n, p, e) for n, p, e in DEFAULT]
        sets += [(ROOT / "data" / n, *marks_protocol(ROOT / "data" / n)) for n in MARKED if (ROOT / "data" / n).exists()]
    data = [(p, load(p), proto, end) for p, proto, end in sets]

    if a.grid:
        rows = []
        for cr, orr, bl, g, n, h in itertools.product((1.4, 1.5, 1.6, 1.8, 2.0), (1.1, 1.2, 1.3, 1.4),
                                                       (250, 300, 400, 600), (0, 1, 2, 3), (3, 5, 7), (1, 2, 3)):
            if orr >= cr:
                continue
            spec = dataclasses.replace(config.EYES, close_ratio=cr, open_ratio=orr, blink_ptp_uv=bl, blink_guard_s=g,
                                       smooth_n=n, hold_s=h)
            rs = [score(run(w, spec), proto, end) for _, w, proto, end in data]
            false = sum(r["false"] for r in rs)
            mins = sum(r["minutes"] for r in rs)
            fl = [d for r in rs for _, d in r["flips"]]
            missed = sum(d is None for d in fl)
            worst = max((d for d in fl if d is not None), default=0)
            rows.append((missed, false, worst, cr, orr, bl, g, n, h, false / mins))
        rows.sort()
        print("missed false worst_flip_s close open blink guard n hold false/min")
        for r in rows[:15]:
            print(f"{r[0]:6d} {r[1]:5d} {r[2]:10.0f} {r[3]:5.1f} {r[4]:4.1f} {r[5]:5.0f} {r[6]:5.0f} {r[7]:2d} {r[8]:4.0f} "
                  f"{r[9]:.2f}")
        print()

    s = config.EYES
    print(f"setting (config.EYES): close {s.close_ratio} open {s.open_ratio} blink {s.blink_ptp_uv:.0f} "
          f"guard {s.blink_guard_s:.0f} s median of {s.smooth_n} hold {s.hold_s:.0f} s baseline {s.baseline_s:.0f} s")
    for p, w, proto, end in data:
        st = run(w, s)
        print(summary(p.name, score(st, proto, end)))
        if a.trace:
            print("  " + "".join({OPEN: "o", CLOSED: "C", CALIBRATING: ".", "-": "-", "unsure": "?"}[x] for _, x in st))


if __name__ == "__main__":
    main()
