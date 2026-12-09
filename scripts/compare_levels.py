"""Headband EEG levels against Sleep-EDF, through the same pipeline (bring-up calibration, REQ-HW-02, REQ-ACQ-01).

Two subcommands:

  reference  Per-stage distributions of 30 s epoch levels from labelled Sleep-EDF Fpz-Cz nights, as the board would
             report them: each night is resampled to --fs-true (the board's measured ADC rate, 242.1 Hz) and run through
             the 250 Hz device pipeline, exactly as the board does (band edges shift by 250 / fs-true). Levels per
             epoch: band amplitude sqrt(10^mean(logp_b) / 128) (µV, sine-amplitude convention of docs/bringup.md step 5),
             relative power per band, max peak-to-peak. Writes JSON with percentiles 1..99 per stage and level.

  compare    Board logs (live_log.py or capture lines with "W ..." rows) against a reference. Blocks are given as
             LOG:T0-T1:LABEL (board window times in seconds of the log, i.e. the W line's first number). Windows with
             peak-to-peak above --blink-uv (calibrated) are dropped. Band powers are divided by the squared per-band
             calibration factor (--factors, true µV = board µV / factor) before levels are computed. For every block
             the report gives each level and its percentile in the reference Wake distribution.

    .\\venv\\Scripts\\python.exe scripts\\compare_levels.py reference --fs-true 242.1 --out reports\\level_reference_fs242.json
    .\\venv\\Scripts\\python.exe scripts\\compare_levels.py compare --reference reports\\level_reference_fs242.json \\
        --block data\\person_alpha_2026-12-08.txt:8-44:open --block data\\person_alpha_2026-12-08.txt:52-88:closed
"""
import argparse
import json
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eegml import filters  # noqa: E402
from eegml.config import BANDS, EPOCH_S, FS, FilterSpec  # noqa: E402
from eegml.features import FEATURE_NAMES, sliding_features  # noqa: E402

BAND_NAMES = list(BANDS)
REL_BANDS = BAND_NAMES[:5]          # delta..beta tile TOTAL_BAND (0.5-30 Hz) exactly
STAGES = ["W", "N1", "N2", "N3", "REM"]
LEVELS = [f"amp_{b}" for b in BAND_NAMES] + [f"rel_{b}" for b in BAND_NAMES] + ["ptp_max"]
PCTS = list(range(1, 100))
DEFAULT_FACTORS = {"delta": 1.12, "theta": 1.14, "alpha": 1.14, "sigma": 1.15, "beta": 1.17, "gamma": 1.06}


def levels_from_powers(p: np.ndarray) -> dict:
    """Levels of one block from window band powers p[n_windows, 6] (µV²) and nothing else.

    Amplitude uses the mean log power over the block (as the device's epoch summary does); relative power is
    P_b / sum(P_delta..P_beta) per window, averaged.
    """
    logp = np.log10(np.maximum(p, 1e-12))
    out = {f"amp_{b}": float(np.sqrt(10 ** logp[:, i].mean() / 128)) for i, b in enumerate(BAND_NAMES)}
    tot = p[:, :5].sum(1, keepdims=True)
    rel = p / np.where(tot > 0, tot, 1)
    out.update({f"rel_{b}": float(rel[:, i].mean()) for i, b in enumerate(BAND_NAMES)})
    return out


def percentile_rank(value: float, pct_values: list) -> float:
    """Where value falls in a distribution given by its percentiles 1..99 (clipped to 0.5 / 99.5)."""
    q = np.asarray(pct_values, float)
    if value <= q[0]:
        return 0.5
    if value >= q[-1]:
        return 99.5
    return float(np.interp(value, q, PCTS))


def _night_epochs(x_uv, fs_in, anns, fs_true):
    from eegml.sleep_edf import scored_epochs
    onsets, y = scored_epochs(anns)
    keep = onsets + EPOCH_S <= len(x_uv) / fs_in
    onsets, y = onsets[keep], y[keep]
    if not len(onsets):
        return []
    start = int(onsets.min() * fs_in)
    seg = x_uv[start:int(np.ceil((onsets.max() + EPOCH_S) * fs_in))]
    r = Fraction(fs_true / fs_in).limit_denominator(1000)
    seg = signal.resample_poly(seg, r.numerator, r.denominator)          # samples at the board's real rate
    filt = filters.apply(seg, FilterSpec(line_freq=60.0))                # the board's 250 Hz chain
    starts, wf = sliding_features(filt, seg, line_freq=60.0)             # 500-sample windows, as on the board
    win = int(round(2.0 * FS))
    i_ptp = FEATURE_NAMES.index("q_ptp_uv")
    out = []
    for o, lab in zip(onsets, y):
        e0 = int(round((o - start / fs_in) * fs_true))
        e1 = e0 + int(round(EPOCH_S * fs_true))
        m = (starts >= e0) & (starts + win <= e1)
        if m.sum() < 10:
            continue
        lv = levels_from_powers(10 ** wf[m, :6])
        lv["ptp_max"] = float(wf[m, i_ptp].max())
        out.append((int(lab), lv))
    return out


def _load_fpz(subject: int, recording: int):
    import warnings

    import mne
    from eegml.sleep_edf import cached_night
    paths = cached_night(subject, recording)
    if paths is None:
        return None
    psg, hyp = paths
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        raw = mne.io.read_raw_edf(psg, include=["EEG Fpz-Cz"], preload=True, verbose=False)
    raw.set_annotations(mne.read_annotations(hyp), emit_warning=False)
    x = raw.get_data()[0] * 1e6
    anns = [{"onset": a["onset"] - raw.first_time, "duration": a["duration"], "description": a["description"]}
            for a in raw.annotations]
    return x, raw.info["sfreq"], anns


def cmd_reference(a):
    nights = []
    for s in range(83):
        for rec in (1, 2):
            nights.append((s, rec))
    data = {st: {k: [] for k in LEVELS} for st in STAGES}
    used = 0
    for s, rec in nights:
        if a.max_nights and used >= a.max_nights:
            break
        got = _load_fpz(s, rec)
        if got is None:
            continue
        for lab, lv in _night_epochs(*got, a.fs_true):
            for k in LEVELS:
                data[STAGES[lab]][k].append(lv[k])
        used += 1
        print(f"night SC4{s:02d}{rec}: total W epochs so far {len(data['W']['amp_alpha'])}", flush=True)
    ref = {"fs_true": a.fs_true, "nights": used, "pcts": PCTS,
           "stages": {st: {"n_epochs": len(v["amp_alpha"]),
                           **{k: list(np.percentile(v[k], PCTS)) for k in LEVELS}}
                      for st, v in data.items() if v["amp_alpha"]}}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(ref, indent=1))
    print(f"wrote {a.out}: {used} nights, " + ", ".join(f"{st} {ref['stages'][st]['n_epochs']}" for st in ref["stages"]))


def read_windows(path: Path) -> np.ndarray:
    """W rows from a live_log.py log or a capture file (time-stamped lines); columns as printed by the board."""
    rows = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        p = line.split()
        if p and p[0] != "W" and len(p) > 1 and p[1] == "W":
            p = p[1:]                                   # capture file: leading wall-clock time
        if p and p[0] == "W" and len(p) == 12:
            rows.append([float(v) for v in p[1:]])
    return np.array(rows)                               # t, logp*6, rel_alpha, ptp, line, clip


def block_levels(w: np.ndarray, t0: float, t1: float, factors: dict, blink_uv: float):
    m = (w[:, 0] >= t0) & (w[:, 0] <= t1)
    f = np.array([factors[b] for b in BAND_NAMES])
    ptp = w[:, 8] / factors["alpha"]
    keep = m & (ptp <= blink_uv)
    p = 10 ** w[keep, 1:7] / f ** 2
    lv = levels_from_powers(p)
    lv["ptp_max"] = float(ptp[m].max())
    return lv, int(keep.sum()), int(m.sum())


def cmd_compare(a):
    ref = json.loads(Path(a.reference).read_text())
    wake = ref["stages"]["W"]
    factors = dict(DEFAULT_FACTORS)
    if a.factors:
        factors.update(json.loads(a.factors))
    rows = []
    for spec in a.block:
        path, rng, label = spec.rsplit(":", 2)
        t0, t1 = (float(v) for v in rng.split("-"))
        lv, n_keep, n_all = block_levels(read_windows(Path(path)), t0, t1, factors, a.blink_uv)
        rows.append((label, Path(path).name, t0, t1, n_keep, n_all, lv))
    lines = [f"# Headband levels vs Sleep-EDF Wake ({ref['nights']} nights, board rate {ref['fs_true']} Hz modelled)", "",
             f"Calibrated with per-band factors {factors}; windows over {a.blink_uv:.0f} µV p-p dropped.", "",
             "| Level | Sleep-EDF Wake 10th / 50th / 90th | " + " | ".join(r[0] for r in rows) + " |",
             "|---|---|" + "---|" * len(rows)]
    for k in LEVELS:
        p = wake[k]
        ref_txt = f"{p[9]:.3g} / {p[49]:.3g} / {p[89]:.3g}"
        cells = [f"{r[6][k]:.3g} ({percentile_rank(r[6][k], p):.0f}th)" for r in rows]
        lines.append(f"| {k} | {ref_txt} | " + " | ".join(cells) + " |")
    lines += ["", "Blocks: " + "; ".join(f"{r[0]} = {r[1]} {r[2]:.0f}-{r[3]:.0f} s ({r[4]}/{r[5]} windows)" for r in rows)]
    other = [st for st in ("N1", "N2", "N3", "REM") if st in ref["stages"]]
    lines += ["", "Other stages, 50th percentile: " + "; ".join(
        f"{st}: " + ", ".join(f"{k} {ref['stages'][st][k][49]:.3g}" for k in ("amp_delta", "amp_alpha", "rel_alpha"))
        for st in other)]
    text = "\n".join(lines) + "\n"
    print(text)
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("reference")
    r.add_argument("--fs-true", type=float, default=242.1)
    r.add_argument("--max-nights", type=int, default=0)
    r.add_argument("--out", type=Path, default=ROOT / "reports" / "level_reference_fs242.json")
    c = sub.add_parser("compare")
    c.add_argument("--reference", required=True)
    c.add_argument("--block", action="append", required=True, help="LOG:T0-T1:LABEL (board window times)")
    c.add_argument("--factors", help='JSON, e.g. {"alpha": 1.14}')
    c.add_argument("--blink-uv", type=float, default=200.0)
    c.add_argument("--out")
    a = ap.parse_args()
    {"reference": cmd_reference, "compare": cmd_compare}[a.cmd](a)


if __name__ == "__main__":
    main()
