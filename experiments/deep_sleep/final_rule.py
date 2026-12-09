"""Cross-validated check of the deployed definition (eegml.slow_waves + config) on the 78-subject set.

Slow-wave counts are recomputed with eegml (float32 filtered samples, integer sample counts, eps floor)
and the rule is applied to PR #19's saved int8 C0 / C2c outputs (softmax heads: scale 1/256, zero point
-128). Writes data/deep_sleep/final_rule_<base>.npz (per-night errors for the step-6 percentile gate)
and prints the metrics.
    python -m experiments.deep_sleep.final_rule
"""
import sys

import numpy as np

from eegml import filters
from eegml import slow_waves as sw
from eegml.config import FilterSpec
from eegml.sleep_edf import device_segment

from . import common as C
from .extract import load_fpz
from .report import score

SCALE, ZP = 1 / 256, -128


def covered_all(d):
    f = C.WORK / "covered_eegml.npy"
    if f.exists():
        return np.load(f)
    out = np.zeros(len(d["y"]), np.int64)
    for n, key in enumerate(d["keys"]):
        s, night = int(key[2:4]), int(key[-1])
        seg, offsets, y, _ = device_segment(*load_fpz(s, night))
        if np.any(offsets % sw.EPOCH_N):
            sys.exit(f"{key}: epochs not on 30 s boundaries")
        filt = filters.apply(seg, FilterSpec(line_freq=50.0))
        c = sw.covered_samples(filt, len(seg) // sw.EPOCH_N)[offsets // sw.EPOCH_N]
        rows = np.flatnonzero(d["night"] == n)
        assert len(rows) == len(c) and np.array_equal(d["y"][rows], y), key
        out[rows] = c
    np.save(f, out)
    return out


def main():
    d = C.load()
    cov = covered_all(d)
    rows = np.arange(len(d["y"]))
    for base in ("C0", "C2c"):
        P = np.load(C.MC_WORK / "78" / f"{base}.npz")["P_int8"].astype(np.float32)
        q = np.round(P / SCALE + ZP).astype(int)
        assert np.allclose((q - ZP) * SCALE, P, atol=1e-6), "outputs are not on the 1/256 grid"
        A = np.stack([np.eye(5, dtype=np.float32)[sw.deep_rule(q[s], SCALE, ZP, cov)] for s in range(len(q))])
        ref = score(d, rows, P, None, None)
        r = score(d, rows, A, None, ref if base == "C0" else None)
        np.savez(C.WORK / f"final_rule_{base}.npz", n3=r["_signed"], abs_n3=r["_err"], rem=r["_rem"],
                 tst=r["_tst"], base_n3=ref["_signed"])
        v = r.get("vs", {})
        print(f"{base}: base {ref['deep_mae']:.1f} -> rule {r['deep_mae']:.1f} min, r {ref['deep_r']:.2f} -> "
              f"{r['deep_r']:.2f}, macro F1 {ref['macro_f1']:.3f} -> {r['macro_f1']:.3f}, "
              f"N3 rec/prec {r['n3_recall']:.2f}/{r['n3_precision']:.2f}, bias {r['deep_bias']:+.1f}, "
              f"REM {r['rem_mae']:.1f}, TST {r['tst_mae']:.1f}"
              + (f", change {v['deep_mae_change']:+.1f} {np.round(v['deep_mae_ci95'], 1).tolist()}, "
                 f"passes {v['passes']}" if v else ""))


if __name__ == "__main__":
    main()
