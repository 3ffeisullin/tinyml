"""Deep-sleep error experiments, arms A1-A4 (readout request 2026-12-03; REQ-FEAT-12 stays open).

Bases: PR #19's saved int8 predictions of C0 (deployed settings) and C2c (GRU), 78 subjects, same folds
and seeds. Retrained arms use the PR #19 recipe (scripts/model_comparison.py: fit_net / fit_seq, int8
per-tensor, metrics on int8 outputs) with each fold's PR #19 setting (no re-tuning).

    python -m experiments.deep_sleep.run a2            # slow-wave rule on top of C0 / C2c (no training)
    python -m experiments.deep_sleep.run train C0 all  # A1: C0 + absolute features (groups: all swf swmax delta spin)
    python -m experiments.deep_sleep.run train C2c all
    python -m experiments.deep_sleep.run train C0 carry   # A4: running stats carried night 1 -> night 2
    python -m experiments.deep_sleep.run report
A3 (minutes from probabilities) needs no step of its own: the report computes it for every arm.
"""
import argparse
import itertools
import json
import sys
import time

import numpy as np

from . import common as C
from . import sw_features as swf

GROUPS = {"swf": ["swf"], "swmax": ["swmax"], "delta": ["delta"], "spin": ["spin"],
          "all": ["swf", "swmax", "delta", "spin"]}
A2_BETAS = [0.0, 2.0, 5.0, 10.0, 20.0, 40.0, 80.0]
A2_THETAS = [-1.0, -0.5, 0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0]
CLIP = 6.0


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def base_P(cand):
    """PR #19 base (C0, C2c) or one of this experiment's retrained arms (e.g. A1-C0-all)."""
    f = C.WORK / f"{cand}.npz" if cand.startswith("A") else C.MC_WORK / "78" / f"{cand}.npz"
    return np.load(f)["P_int8"].astype(np.float32)


def save_arm(name, P, meta, n3_min=None):
    C.WORK.mkdir(parents=True, exist_ok=True)
    arrays = {"P_int8": P.astype(np.float16)}
    if n3_min is not None:
        arrays["n3_min"] = n3_min.astype(np.float32)
    np.savez_compressed(C.WORK / f"{name}.npz", **arrays)
    (C.WORK / f"{name}.json").write_text(json.dumps(meta, indent=1, default=str))
    log(f"saved {name}")


# ---------------------------------------------------------------- A2: slow-wave rule
def fast_deep_mae(night, y, pred, n_nights):
    e = (np.bincount(night, (pred == 3).astype(float), n_nights)
         - np.bincount(night, (y == 3).astype(float), n_nights)) * C.EPOCH_MIN
    present = np.bincount(night, minlength=n_nights) > 0
    return float(np.abs(e[present]).mean())


def a2_apply(P, swf_t, beta, theta):
    pred = P.argmax(1)
    cand = np.isin(pred, [2, 3])
    score = np.log((P[:, 3] + 1e-4) / (P[:, 2] + 1e-4)) + beta * (swf_t - 0.2)
    out = pred.copy()
    out[cand] = np.where(score[cand] > theta, 3, 2)
    return out


def run_a2(d, bases=("C0", "C2c")):
    from sklearn.metrics import f1_score
    sp = C.splits(d)
    n_n = len(d["keys"])
    for base in bases:
        P = base_P(base)
        out = np.zeros(P.shape[:2], np.int8)
        folds = []
        for si in range(P.shape[0]):
            for k, tr, te, _, _ in sp:
                # fitted on the training subjects' out-of-fold predictions (see report: method)
                y = d["y"][tr]
                f1b = f1_score(y, P[si, tr].argmax(1), average="macro", labels=list(range(5)))
                best = None
                for ti, (beta, theta) in itertools.product(range(len(swf.SW_THRESHOLDS_UV)),
                                                           itertools.product(A2_BETAS, A2_THETAS)):
                    p = a2_apply(P[si, tr], d["sw"][tr, ti], beta, theta)
                    f1 = f1_score(y, p, average="macro", labels=list(range(5)))
                    if f1 < f1b - 0.005:
                        continue
                    mae = fast_deep_mae(d["night"][tr], y, p, n_n)
                    if best is None or mae < best[0] - 1e-9:
                        best = (mae, ti, beta, theta, f1)
                mae, ti, beta, theta, f1 = best
                out[si, te] = a2_apply(P[si, te], d["sw"][te, ti], beta, theta)
                folds.append({"seed": C.SEEDS[si], "fold": k, "T_uv": swf.SW_THRESHOLDS_UV[ti], "beta": beta,
                              "theta": theta, "train_deep_mae": mae, "train_macro_f1": f1, "train_base_f1": f1b})
                log(f"A2 on {base} seed {si} fold {k}: T {swf.SW_THRESHOLDS_UV[ti]}, beta {beta}, "
                    f"theta {theta}, train deep MAE {mae:.1f}")
        # store as one-hot "probabilities" so the report treats it like any arm
        Ph = np.eye(5, dtype=np.float16)[out]
        save_arm(f"A2-{base}", Ph, {"base": base, "folds": folds, "betas": A2_BETAS, "thetas": A2_THETAS,
                                    "rule": "among epochs whose argmax is N2 or N3: N3 if "
                                            "log(P3/P2) + beta*(sw_frac_T - 0.2) > theta, else N2"})


def best_T():
    meta = json.loads((C.WORK / "A2-C0.json").read_text())
    ts = [f["T_uv"] for f in meta["folds"]]
    vals, counts = np.unique(ts, return_counts=True)
    return float(vals[np.argmax(counts)])


def fit_rule(P, sw, y, night, n_n):
    from sklearn.metrics import f1_score
    f1b = f1_score(y, P.argmax(1), average="macro", labels=list(range(5)))
    best = None
    for ti, beta, theta in itertools.product(range(len(swf.SW_THRESHOLDS_UV)), A2_BETAS, A2_THETAS):
        p = a2_apply(P, sw[:, ti], beta, theta)
        f1 = f1_score(y, p, average="macro", labels=list(range(5)))
        if f1 < f1b - 0.005:
            continue
        mae = fast_deep_mae(night, y, p, n_n)
        if best is None or mae < best[0] - 1e-9:
            best = (mae, ti, beta, theta)
    return best


def run_a2_nested(d):
    """Leakage-free A2 check on C0, seed 241: the rule is fitted on predictions for the fold's training
    subjects made by C0 models trained only on other training subjects (inner 5-fold), then applied to the
    test fold's saved C0 predictions."""
    import model_comparison as mc
    from eegml import compare as cmp
    from eegml import sleep_model as sm
    P = base_P("C0")[0]
    out = np.zeros(len(d["y"]), np.int8)
    folds, n_n = [], len(d["keys"])
    X = d["x90"]
    Xf = lambda rows: X[rows]  # noqa: E731
    for k, tr, te, _, _ in C.splits(d):
        t0 = time.time()
        train_subj = sorted(np.unique(d["subject"][tr]).tolist())
        Pin = np.zeros((len(d["y"]), 5), np.float32)
        for j, inner_test in enumerate(cmp.subject_folds(train_subj, 5, 1000 + k)):
            ite = tr[np.isin(d["subject"][tr], inner_test)]
            itr = tr[~np.isin(d["subject"][tr], inner_test)]
            m, _ = mc.fit_net(lambda: sm.build_model(hidden=(32, 16)), Xf, d, itr, C.SEEDS[0], "inv-sqrt")
            _, pq, _ = mc.int8_eval(m, Xf, d, itr, ite, C.SEEDS[0])
            Pin[ite] = pq
        mae, ti, beta, theta = fit_rule(Pin[tr], d["sw"][tr], d["y"][tr], d["night"][tr], n_n)
        out[te] = a2_apply(P[te], d["sw"][te, ti], beta, theta)
        folds.append({"fold": k, "T_uv": swf.SW_THRESHOLDS_UV[ti], "beta": beta, "theta": theta,
                      "train_deep_mae": mae, "seconds": round(time.time() - t0)})
        log(f"A2 nested fold {k}: T {swf.SW_THRESHOLDS_UV[ti]}, beta {beta}, theta {theta}, "
            f"inner deep MAE {mae:.1f}, {time.time() - t0:.0f} s")
    save_arm("A2n-C0", np.eye(5, dtype=np.float16)[out][None], {"base": "C0", "folds": folds, "seeds": [241],
             "rule": "A2 with the rule fitted on inner out-of-fold predictions (no test-subject influence)"})


# ---------------------------------------------------------------- A1 / A4: inputs
def abs_block(d, groups, t_uv):
    """Unscaled absolute features for the chosen groups, [n, k], and their names."""
    from eegml.epochs import EPOCH_FEATURE_NAMES
    cols, names = [], []
    if "swf" in groups:
        cols.append(d["sw"][:, list(swf.SW_THRESHOLDS_UV).index(t_uv)]); names.append(f"sw_frac_{int(t_uv)}")
    if "swmax" in groups:
        cols.append(np.log10(1.0 + d["sw"][:, swf.FEATURE_NAMES.index("sw_max_ptp_uv")]))
        names.append("log10_1p_sw_max_ptp_uv")
    if "delta" in groups:
        cols.append(d["raw30"][:, EPOCH_FEATURE_NAMES.index("logp_delta_mean")]); names.append("logp_delta_mean_abs")
    if "spin" in groups:
        cols.append(d["sw"][:, swf.FEATURE_NAMES.index("sp_count")]); names.append("sp_count")
    return np.stack(cols, 1).astype(np.float32), names


def carried_z(d):
    """Running standardisation with the stats carried from a subject's night 1 into night 2 (no labels)."""
    from eegml import sleep_model as sm
    z = d["z30"].copy()
    for s in np.unique(d["night_subject"]):
        ns = np.flatnonzero(d["night_subject"] == s)
        if len(ns) < 2:
            continue
        n1, n2 = sorted(ns, key=lambda n: d["night_no"][n])
        r1, r2 = np.flatnonzero(d["night"] == n1), np.flatnonzero(d["night"] == n2)
        rs = sm.RunningStats(d["raw30"].shape[1])
        for row in d["raw30"][r1].astype(np.float64):
            rs.update(row)
        out = np.empty((len(r2), d["raw30"].shape[1]))
        for i, row in enumerate(d["raw30"][r2].astype(np.float64)):
            rs.update(row)
            out[i] = (row - rs.mean) / np.maximum(rs.sd, sm.SD_FLOOR)
        z[r2] = np.clip(out, -sm.INPUT_CLIP, sm.INPUT_CLIP)
    return z.astype(np.float32)


def stack_per_night(d, z):
    from eegml import sleep_model as sm
    out = np.empty((len(z), z.shape[1] * (sm.NEIGHBOURS + 1)), np.float32)
    for n in np.unique(d["night"]):
        r = np.flatnonzero(d["night"] == n)
        out[r] = sm.stack_neighbours(z[r])
    return out


def fold_inputs(d, tr, groups, t_uv, z_base):
    """z (per-night running z of the 30 features, possibly carried) beside fixed-scaled absolute features
    (mean/SD of this fold's training rows), clipped as the deployed input."""
    if not groups:
        return z_base, {}
    a, names = abs_block(d, groups, t_uv)
    mu, sd = a[tr].mean(0), np.maximum(a[tr].std(0), 1e-6)
    za = np.clip((a - mu) / sd, -CLIP, CLIP)
    return np.hstack([z_base, za]).astype(np.float32), {"names": names, "mean": mu.tolist(), "sd": sd.tolist()}


# ---------------------------------------------------------------- training
def train(d, cand, variant):
    import model_comparison as mc
    from eegml import sleep_model as sm
    groups = [] if variant == "carry" else GROUPS[variant]
    z_base = carried_z(d) if variant == "carry" else d["z30"]
    t_uv = best_T() if "swf" in groups else None
    mc_meta = json.loads((C.MC_WORK / "78" / f"{cand}.json").read_text())
    sp = C.splits(d)
    n, S = len(d["y"]), len(C.SEEDS)
    P_int8 = np.zeros((S, n, 5), np.float16)
    P_float = np.zeros((S, n, 5), np.float16)
    folds_out, cost, agree, t0 = [], None, [], time.time()
    nf0 = sm.N_FEATURES
    for (k, tr, te, _, _), fm in zip(sp, mc_meta["folds"]):
        tk = time.time()
        z, scaler = fold_inputs(d, tr, groups, t_uv, z_base)
        nf = z.shape[1]
        chosen = fm["chosen"]
        dd = dict(d, z30=z)
        if cand == "C0":
            X = stack_per_night(d, z)
            Xf = lambda rows: X[rows]  # noqa: E731
            for si, seed in enumerate(C.SEEDS):
                m, _ = mc.fit_net(lambda: sm.build_model(n_input=X.shape[1], hidden=tuple(chosen["hidden"])),
                                  Xf, dd, tr, seed, chosen["cw"])
                pf, pq, tfl = mc.int8_eval(m, Xf, dd, tr, te, seed)
                P_float[si, te], P_int8[si, te] = pf, pq
                agree.append(float((pf.argmax(1) == pq.argmax(1)).mean()))
                if cost is None:
                    sizes = [X.shape[1], *chosen["hidden"], 5]
                    cost = mc.neural_cost(m, tfl, sum(a * b for a, b in zip(sizes, sizes[1:])))
        else:
            mc.sm.N_FEATURES = nf          # build_seq / step_model read the input width from here
            try:
                for si, seed in enumerate(C.SEEDS):
                    m, _ = mc.fit_seq(cand, chosen, dd, tr, seed)
                    pf = mc.seq_predict(m, dd, te)
                    ks, info = mc.step_model(cand, m)
                    reps = mc.step_reps(cand, info, ks, dd, tr, np.random.default_rng(seed))
                    tfl = mc.step_int8(ks, reps)
                    if sm.per_channel_tensors(tfl):
                        sys.exit("Error: per-channel tensors in the int8 model.")
                    q = mc.Int8Step(tfl, ks, info["names"], reps)
                    pq = np.zeros((n, 5), np.float32)
                    for s, e in mc.night_spans(dd, te):
                        pq[s:e] = mc.run_night(cand, info, z[s:e], q)
                    P_float[si, te], P_int8[si, te] = pf, pq[te]
                    agree.append(float((pf.argmax(1) == pq[te].argmax(1)).mean()))
                    if cost is None:
                        macs = sum(int(np.prod(lyr.get_weights()[0].shape)) for lyr in ks.layers
                                   if lyr.get_weights() and len(lyr.get_weights()[0].shape) == 2)
                        cost = mc.neural_cost(ks, tfl, macs)
                        cost["state_bytes"] = info["units"]
            finally:
                mc.sm.N_FEATURES = nf0
        folds_out.append({"fold": k, "chosen": chosen, "scaler": scaler, "seconds": round(time.time() - tk)})
        log(f"{cand}+{variant} fold {k}: int8 F1 seed0 {mc.macro_f1(d['y'][te], P_int8[0, te].argmax(1)):.3f}, "
            f"agreement {np.mean(agree[-S:]):.3f}, {time.time() - tk:.0f} s")
    save_arm(f"A{'4' if variant == 'carry' else '1'}-{cand}-{variant}", P_int8,
             {"base": cand, "variant": variant, "groups": groups, "T_uv": t_uv, "folds": folds_out,
              "cost": cost, "agreement": float(np.mean(agree)), "seconds": round(time.time() - t0),
              "n_inputs": nf})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["a2", "a2n", "train", "report"])
    ap.add_argument("cand", nargs="?")
    ap.add_argument("variant", nargs="?")
    a = ap.parse_args()
    if a.step == "report":
        from .report import main as rep
        return rep()
    d = C.load()
    if a.step == "a2":
        run_a2(d, tuple(a.cand.split(",")) if a.cand else ("C0", "C2c"))
    elif a.step == "a2n":
        run_a2_nested(d)
    else:
        train(d, a.cand, a.variant)


if __name__ == "__main__":
    main()
