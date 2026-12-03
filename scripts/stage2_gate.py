"""Stage 2 stretch gate (b): SC20 per-night errors of the final GRU + A2 within the CV spread.

Reference distribution: the cross-validated GRU (C2c, PR #19: 78 subjects, 5 subject folds, 3 seeds,
int8 outputs) with rule A2 as deployed (eegml.slow_waves; slow-wave counts from
data/deep_sleep/covered_eegml.npy, written by experiments/deep_sleep/final_rule.py). Per night and
seed, the signed error model - experts in minutes for N3, REM and total sleep; the 5th and 95th
percentiles over all night x seed values. Gate: the final model's SC20 per-night errors (Python, same
chain as the board) for N3, REM and total sleep EACH within [p5, p95] (Farid, 2026-12-03). C0 + A2 is
shown beside it. Writes reports/stage2_gate.json and prints the table.

    .\\venv\\Scripts\\python.exe scripts\\stage2_gate.py
"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import model_comparison as mc  # noqa: E402
import replay_night as rn  # noqa: E402
from eegml import slow_waves as sw  # noqa: E402

SLEEP = [1, 2, 3, 4]
MEASURES = {"N3": lambda s: (s == 3).sum() / 2, "REM": lambda s: (s == 4).sum() / 2,
            "TST": lambda s: np.isin(s, SLEEP).sum() / 2}
OUT = ROOT / "reports" / "stage2_gate.json"


def cv_errors():
    d = mc.load_set("78")
    cov = np.load(ROOT / "data" / "deep_sleep" / "covered_eegml.npy")
    assert len(cov) == len(d["y"])
    P = np.load(mc.WORK / "78" / "C2c.npz")["P_int8"].astype(np.float32)
    q = np.round(P * 256 - 128).astype(int)
    errs = {k: [] for k in MEASURES}
    for s in range(len(q)):
        final = sw.deep_rule(q[s], 1 / 256, -128, cov)
        for n in np.unique(d["night"]):
            m = d["night"] == n
            for k, f in MEASURES.items():
                errs[k].append(f(final[m]) - f(d["y"][m]))
    return {k: np.array(v) for k, v in errs.items()}


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    cv = cv_errors()
    band = {k: [float(np.percentile(v, 5)), float(np.percentile(v, 95))] for k, v in cv.items()}
    res = {"reference": "C2c + A2 cross-validation, 78 subjects x 3 seeds, signed per-night errors (min)",
           "n_values": int(len(cv["N3"])), "p5_p95": band, "sc20": {}}
    ok_all = True
    for night in (1, 2):
        seg32, labels = rn.prepare_night(20, 0, night)
        scored = labels >= 0
        y = labels[scored]
        row = {}
        for model in ("gru", "c0"):
            *_, final = rn.python_reference(seg32, len(labels), model)
            f = final[scored]
            e = {k: float(fn(f) - fn(y)) for k, fn in MEASURES.items()}
            inside = {k: band[k][0] <= e[k] <= band[k][1] for k in MEASURES}
            row[model] = {"errors": e, "inside": inside, "passes": all(inside.values())}
        ok_all &= row["gru"]["passes"]
        res["sc20"][f"night{night}"] = row
    res["gate_b_passes"] = bool(ok_all)
    OUT.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(f"CV 5th-95th percentile of per-night errors (min): " +
          ", ".join(f"{k} [{a:+.1f}, {b:+.1f}]" for k, (a, b) in band.items()))
    for nk, row in res["sc20"].items():
        for model, r in row.items():
            print(f"SC20 {nk} {model.upper()} + A2: " + ", ".join(
                f"{k} {r['errors'][k]:+.1f} {'in' if r['inside'][k] else 'OUT'}" for k in MEASURES)
                + f" -> {'pass' if r['passes'] else 'FAIL'}")
    print(f"Gate (b) for GRU + A2: {'PASS' if ok_all else 'FAIL'}")


if __name__ == "__main__":
    main()
