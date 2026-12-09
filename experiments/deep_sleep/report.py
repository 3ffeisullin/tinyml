"""Score every arm the same way and write reports/deep_sleep_experiments.{md,json}."""
import json
from pathlib import Path

import numpy as np

from . import common as C

OUT_MD = C.ROOT / "reports" / "deep_sleep_experiments.md"
OUT_JSON = C.ROOT / "reports" / "deep_sleep_experiments.json"
RULE = {"deep_mae_drop_min": 3.0, "macro_f1_drop_max": 0.005, "rem_rise_max": 2.0, "tst_rise_max": 2.0}


def arm_sources():
    """name -> (P [S, n, 5], n3_min [S, n] or None, meta). Bases first."""
    out = {}
    for b in ("C0", "C2c"):
        P = np.load(C.MC_WORK / "78" / f"{b}.npz")["P_int8"].astype(np.float32)
        out[b] = (P, None, {"base": b, "kind": "base"})
        out[f"A3-{b}"] = (P, P[:, :, 3] * C.EPOCH_MIN, {"base": b, "kind": "A3"})
    for f in sorted(C.WORK.glob("A*.json")):
        name = f.stem
        meta = json.loads(f.read_text())
        P = np.load(C.WORK / f"{name}.npz")["P_int8"].astype(np.float32)
        out[name] = (P, None, meta)
        if not name.startswith("A2"):                 # A2 outputs are hard labels
            out[f"A3+{name}"] = (P, P[:, :, 3] * C.EPOCH_MIN, {**meta, "kind": "A3 on top"})
    return out


def score(d, rows, P, n3, ref):
    S = P.shape[0]
    preds = [P[s, rows].argmax(1) for s in range(S)]
    n3s = None if n3 is None else [n3[s, rows] for s in range(S)]
    per_seed = [C.metrics(d, rows, preds[s], None if n3s is None else n3s[s]) for s in range(S)]
    res = C.seed_mean(per_seed)
    err, subj, nt = C.per_night_abs_err(d, rows, preds, n3s, "n3")
    signed = np.mean([[r["mod_n3"] - r["exp_n3"] for r in C.night_table(d, rows, preds[s],
                       None if n3s is None else n3s[s])] for s in range(S)], 0)
    rem, _, _ = C.per_night_abs_err(d, rows, preds, None, "rem")
    tst, _, _ = C.per_night_abs_err(d, rows, preds, None, "tst")
    res["_err"], res["_rem"], res["_tst"], res["_subj"], res["_nt"], res["_signed"] = err, rem, tst, subj, nt, signed
    if ref is not None:
        dm, ci = C.bootstrap_diff(err - ref["_err"], subj)
        res["vs"] = {"deep_mae_change": dm, "deep_mae_ci95": ci,
                     "macro_f1_change": res["macro_f1"] - ref["macro_f1"],
                     "rem_mae_change": res["rem_mae"] - ref["rem_mae"],
                     "tst_mae_change": res["tst_mae"] - ref["tst_mae"]}
        v = res["vs"]
        v["passes"] = bool(dm <= -RULE["deep_mae_drop_min"] and ci[1] < 0
                           and v["macro_f1_change"] >= -RULE["macro_f1_drop_max"]
                           and v["rem_mae_change"] <= RULE["rem_rise_max"]
                           and v["tst_mae_change"] <= RULE["tst_rise_max"])
        res["age"] = C.by_age(nt, err, ref["_err"], signed)
    else:
        res["age"] = C.by_age(nt, err, None, signed)
    return res


def public(r):
    return {k: v for k, v in r.items() if not k.startswith("_")}


def fmt_row(name, r, label):
    v = r.get("vs")
    ch = "—" if v is None else f"{v['deep_mae_change']:+.1f} [{v['deep_mae_ci95'][0]:+.1f}, {v['deep_mae_ci95'][1]:+.1f}]"
    f1c = "—" if v is None else f"{v['macro_f1_change']:+.3f}"
    remc = "—" if v is None else f"{v['rem_mae_change']:+.1f}"
    tstc = "—" if v is None else f"{v['tst_mae_change']:+.1f}"
    ok = "" if v is None else ("**pass**" if v["passes"] else "no")
    return (f"| {label} | {r['deep_mae']:.1f} | {ch} | {r['deep_bias']:+.1f} | {r['deep_worst']:+.0f} | {r['deep_r']:.2f} "
            f"| {r['n3_recall']:.2f} / {r['n3_precision']:.2f} | {r['macro_f1']:.3f} ({f1c}) | {r['rem_mae']:.1f} ({remc}) "
            f"| {r['tst_mae']:.1f} ({tstc}) | {ok} |")


HEADER = ("| Arm | Deep-sleep MAE (min/night) | Change vs C0, 95 % CI | Bias | Worst night | r | N3 recall / precision "
          "| Macro F1 (change) | REM MAE (change) | Total-sleep MAE (change) | Rule |\n"
          "|---|---|---|---|---|---|---|---|---|---|---|")

LABELS = {"C0": "C0 (deployed settings), argmax minutes", "C2c": "C2c GRU, argmax minutes",
          "A3-C0": "A3: C0, minutes = Σ P(N3) × 0.5", "A3-C2c": "A3: C2c, minutes = Σ P(N3) × 0.5",
          "A2-C0": "A2: C0 + slow-wave rule", "A2-C2c": "A2: C2c + slow-wave rule",
          "A2n-C0": "A2 check: C0 + rule fitted without test-subject influence (seed 241)"}


def label(name, meta):
    if name in LABELS:
        return LABELS[name]
    if name.startswith("A2-A"):
        return "A2 rule on top of " + label(name[3:], meta)
    a3 = name.startswith("A3+")
    core = name[3:] if a3 else name
    parts = core.split("-")
    if core.startswith("A1"):
        s = f"A1: {parts[1]} + absolute features ({parts[2]})"
    elif core.startswith("A4"):
        s = f"A4: {parts[1]}, stats carried night 1 → 2"
    else:
        s = core
    return s + (" + A3 minutes" if a3 else "")


def main():
    d = C.load()
    rows_all = np.arange(len(d["y"]))
    two = [s for s in np.unique(d["night_subject"]) if (d["night_subject"] == s).sum() == 2]
    rows_two = np.flatnonzero(np.isin(d["subject"], two))
    srcs = arm_sources()
    res = {"all": {}, "two_night": {}}
    ref_all = score(d, rows_all, srcs["C0"][0], None, None)
    ref_two = score(d, rows_two, srcs["C0"][0], None, None)
    for name, (P, n3, meta) in srcs.items():
        if name == "C0":
            res["all"][name], res["two_night"][name] = ref_all, ref_two
            continue
        if "A4" not in name:
            res["all"][name] = score(d, rows_all, P, n3, ref_all)
        res["two_night"][name] = score(d, rows_two, P, n3, ref_two)
    meta = {n: m for n, (_, _, m) in srcs.items()}
    js = {"set": "78 Sleep Cassette subjects, 153 nights (PR #19 folds and seeds)", "rule": RULE,
          "two_night_subjects": len(two), "two_night_nights": int(len(np.unique(d["night"][rows_two]))),
          "results": {k: {n: public(r) for n, r in v.items()} for k, v in res.items()},
          "meta": {n: {k: v for k, v in m.items() if k != "folds"} for n, m in meta.items()},
          "a2_folds": {n: m.get("folds") for n, m in meta.items() if n.startswith("A2")}}
    OUT_JSON.write_text(json.dumps(js, indent=1, default=float), encoding="utf-8")
    tables = {}
    for k, v in res.items():
        tables[k] = "\n".join([HEADER] + [fmt_row(n, r, label(n, meta[n])) for n, r in v.items()
                                          if k == "all" or "A4" in n or n in ("C0", "C2c", "A3-C0")])
    ages = {}
    for k in ("all",):
        lines = ["| Arm | " + " | ".join(f"{g} y: MAE (change vs C0), bias" for g in res[k]["C0"]["age"]) + " |",
                 "|---|" + "---|" * len(res[k]["C0"]["age"])]
        for n, r in res[k].items():
            cells = []
            for g, a in r["age"].items():
                c = f" ({a['change_vs_base']:+.1f})" if "change_vs_base" in a else ""
                cells.append(f"{a['deep_mae']:.1f}{c}, {a['deep_bias']:+.1f}")
            lines.append(f"| {label(n, meta[n])} | " + " | ".join(cells) + " |")
        ages[k] = "\n".join(lines)
    nights_age = ", ".join(f"{g}: {a['nights']} nights (experts' mean N3 {a['experts_n3_mean']:.0f} min)"
                           for g, a in res["all"]["C0"]["age"].items())
    passing = [n for n, r in res["all"].items() if r.get("vs", {}).get("passes")] + \
              [f"{n} (two-night subjects)" for n, r in res["two_night"].items() if "A4" in n and r.get("vs", {}).get("passes")]
    (C.WORK / "tables.md").write_text(encoding="utf-8", data=f"## all\n{tables['all']}\n\n## two-night\n{tables['two_night']}\n\n"
                                      f"## age\n{ages['all']}\n\nAge groups: {nights_age}\n\nPassing: {passing}\n")
    print((C.WORK / "tables.md").read_text(encoding="utf-8"))
    return res, tables, ages, nights_age, passing, js
