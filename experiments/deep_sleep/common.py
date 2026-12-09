"""Shared data, evaluation and statistics for the deep-sleep experiments.

Every arm is scored on the same instances: the 78-subject Sleep Cassette set of PR #19
(153 nights), its saved 5 subject folds (reports/model_comparison_folds.json) and seeds 241-243.
"""
import csv
import sys
from pathlib import Path

import numpy as np
from sklearn.metrics import f1_score, precision_score, recall_score

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

CACHE = ROOT / "data" / "cache" / "sleep_edf"
DS_CACHE = ROOT / "data" / "cache" / "deep_sleep"
MC_WORK = ROOT / "data" / "model_comparison"
WORK = ROOT / "data" / "deep_sleep"
SC_SUBJECTS = [s for s in range(83) if s not in (39, 68, 69, 78, 79)]
SEEDS = [241, 242, 243]
EPOCH_MIN = 0.5
SLEEP = [1, 2, 3, 4]
AGE_GROUPS = [(25, 39), (40, 59), (60, 79), (80, 101)]
BOOT = 2000


def cache_name(s, night):
    return f"sc{s:02d}.npz" if night == 1 else f"sc{s:02d}_n{night}.npz"


def ages():
    """Subject -> age (years) from MNE's Sleep-EDF record list (no download)."""
    import mne
    p = Path(mne.__file__).parent / "datasets" / "sleep_physionet" / "age_records.csv"
    with open(p, newline="") as f:
        return {int(r["subject"]): int(r["age"]) for r in csv.DictReader(f)}


def age_group(a):
    for lo, hi in AGE_GROUPS:
        if lo <= a <= hi:
            return f"{lo}-{hi}"
    raise ValueError(a)


def load(set_name="78", with_sw=True):
    """The PR #19 data set (model_comparison.load_set) plus the slow-wave/spindle features and the raw
    (unstandardised) epoch features, row-aligned."""
    import model_comparison as mc
    d = mc.load_set(set_name)
    if with_sw:
        sw, raw = [], []
        for key in d["keys"]:
            s, n = int(key[2:4]), int(key[-1])
            f = np.load(DS_CACHE / cache_name(s, n))
            c = np.load(CACHE / cache_name(s, n))
            assert np.array_equal(f["y"], c["y"]), key
            sw.append(f["feats"]); raw.append(c["ours"].astype(np.float32))
        d["sw"], d["raw30"] = np.vstack(sw), np.vstack(raw)
        assert len(d["sw"]) == len(d["y"])
    a = ages()
    d["age"] = np.array([a[s] for s in d["subject"]])
    d["night_subject"] = np.array([int(k[2:4]) for k in d["keys"]])
    d["night_no"] = np.array([int(k[-1]) for k in d["keys"]])
    return d


def splits(d, set_name="78"):
    import model_comparison as mc
    return mc.splits(d, set_name)


def night_table(d, rows, pred, n3_min=None):
    """Per night in `rows`: experts' and model's N3, REM and total-sleep minutes.

    n3_min: optional per-row deep-sleep minutes (A3: P(N3) x 0.5) replacing the argmax count."""
    y = d["y"][rows]
    nights = d["night"][rows]
    out = []
    for n in np.unique(nights):
        m = nights == n
        t, p = y[m], pred[m]
        mod_n3 = float(n3_min[m].sum()) if n3_min is not None else float((p == 3).sum() * EPOCH_MIN)
        out.append({"night": int(n), "key": d["keys"][n], "subject": int(d["night_subject"][n]),
                    "age": int(d["age"][rows][m][0]),
                    "exp_n3": float((t == 3).sum() * EPOCH_MIN), "mod_n3": mod_n3,
                    "exp_rem": float((t == 4).sum() * EPOCH_MIN), "mod_rem": float((p == 4).sum() * EPOCH_MIN),
                    "exp_tst": float(np.isin(t, SLEEP).sum() * EPOCH_MIN),
                    "mod_tst": float(np.isin(p, SLEEP).sum() * EPOCH_MIN)})
    return out


def metrics(d, rows, pred, n3_min=None):
    y = d["y"][rows]
    nt = night_table(d, rows, pred, n3_min)
    e = np.array([r["mod_n3"] - r["exp_n3"] for r in nt])
    t = np.array([r["exp_n3"] for r in nt]); p = np.array([r["mod_n3"] for r in nt])
    worst = int(np.argmax(np.abs(e)))
    return {"deep_mae": float(np.abs(e).mean()), "deep_bias": float(e.mean()),
            "deep_worst": float(e[worst]), "deep_worst_night": nt[worst]["key"],
            "deep_r": float(np.corrcoef(t, p)[0, 1]) if p.std() > 0 else float("nan"),
            "n3_recall": float(recall_score(y == 3, pred == 3, zero_division=0)),
            "n3_precision": float(precision_score(y == 3, pred == 3, zero_division=0)),
            "macro_f1": float(f1_score(y, pred, average="macro", labels=list(range(5)), zero_division=0)),
            "rem_mae": float(np.mean([abs(r["mod_rem"] - r["exp_rem"]) for r in nt])),
            "tst_mae": float(np.mean([abs(r["mod_tst"] - r["exp_tst"]) for r in nt])),
            "nights": len(nt)}


def seed_mean(per_seed):
    keys = [k for k, v in per_seed[0].items() if isinstance(v, float)]
    out = {k: float(np.mean([m[k] for m in per_seed])) for k in keys}
    out["deep_mae_range"] = [min(m["deep_mae"] for m in per_seed), max(m["deep_mae"] for m in per_seed)]
    out["deep_worst_night"] = per_seed[0]["deep_worst_night"]
    out["nights"] = per_seed[0]["nights"]
    return out


def per_night_abs_err(d, rows, preds, n3_mins=None, what="n3"):
    """Per-night |error| (minutes) averaged over seeds; preds: list over seeds."""
    errs = []
    for i, p in enumerate(preds):
        nt = night_table(d, rows, p, None if n3_mins is None else n3_mins[i])
        errs.append([abs(r[f"mod_{what}"] - r[f"exp_{what}"]) for r in nt])
    nt = night_table(d, rows, preds[0])
    return np.mean(errs, 0), np.array([r["subject"] for r in nt]), nt


def bootstrap_diff(diff, subj, n=BOOT, seed=0):
    """Mean per-night difference and a subject-level bootstrap 95 % interval."""
    rng = np.random.default_rng(seed)
    us = np.unique(subj)
    by = {s: diff[subj == s] for s in us}
    means = np.empty(n)
    for b in range(n):
        pick = rng.choice(us, len(us), replace=True)
        v = np.concatenate([by[s] for s in pick])
        means[b] = v.mean()
    return float(diff.mean()), [float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))]


def by_age(nt_rows, abs_err, base_abs_err=None, signed=None):
    """Deep-sleep MAE per age group (and the paired change vs a base, if given)."""
    out = {}
    g = np.array([age_group(r["age"]) for r in nt_rows])
    for lo, hi in AGE_GROUPS:
        k = f"{lo}-{hi}"
        m = g == k
        if not m.any():
            continue
        row = {"nights": int(m.sum()), "experts_n3_mean": float(np.mean([r["exp_n3"] for r, mm in zip(nt_rows, m) if mm])),
               "deep_mae": float(abs_err[m].mean())}
        if signed is not None:
            row["deep_bias"] = float(signed[m].mean())
        if base_abs_err is not None:
            row["change_vs_base"] = float((abs_err - base_abs_err)[m].mean())
        out[k] = row
    return out
