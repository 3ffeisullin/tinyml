"""Model comparison C0-C3, C2b, C2c under one protocol (REQ-ML-07, docs/model-comparison.md).

Data sets (feature caches in git-ignored data/cache/sleep_edf/, built by the `features` step):
  * "78": every Sleep-EDF Sleep Cassette subject with Fpz-Cz, both nights where they exist;
  * "20": subjects 0-19, first night only (the setup of reports/sleep_model.md, macro F1 0.707).

Protocol (identical for every candidate):
  * 5 folds split by subject, seeded, saved to reports/model_comparison_folds.json;
  * causal inputs only: running per-night standardisation as deployed (REQ-FEAT-10), clip,
    current and past epochs only;
  * tuning: at most 12 settings per candidate, chosen per outer fold by macro F1 on an inner
    validation split of that fold's training subjects (a seeded fifth of them), never the test fold;
  * neural candidates: 3 seeds, int8 per-tensor quantisation (as deployed), metrics on int8 outputs.

Steps (each writes its outputs; the run step keeps predictions in git-ignored data/model_comparison/):
    .\\venv\\Scripts\\python.exe scripts\\model_comparison.py features
    .\\venv\\Scripts\\python.exe scripts\\model_comparison.py folds
    .\\venv\\Scripts\\python.exe scripts\\model_comparison.py run C0 --set 20
    .\\venv\\Scripts\\python.exe scripts\\model_comparison.py run C0-tuned|C1|C2-10|C2-20|C3 [--set 78]
    .\\venv\\Scripts\\python.exe scripts\\model_comparison.py report
"""
import argparse
import itertools
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
from sklearn.metrics import accuracy_score, f1_score, recall_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from eegml import compare as cmp  # noqa: E402
from eegml import sleep_model as sm  # noqa: E402
from eegml.sleep_edf import STAGE_NAMES, DownloadError, cached_night, load_subject, subject_features  # noqa: E402

CACHE = ROOT / "data" / "cache" / "sleep_edf"
WORK = ROOT / "data" / "model_comparison"
FOLDS_FILE = ROOT / "reports" / "model_comparison_folds.json"
SEED = 241
SEEDS = [241, 242, 243]
K = 5
SC_SUBJECTS = [s for s in range(83) if s not in (39, 68, 69, 78, 79)]  # Sleep Cassette with Fpz-Cz: 78
# Device budget (REQ-ML-04) and the measured C0 cost on the XIAO (reports/xiao_bench_2026-11-21.txt).
FLASH_LIMIT, ARENA_LIMIT, TIME_LIMIT_US = 64 * 1024, 32 * 1024, 50_000
C0_MACS, C0_US = 90 * 32 + 32 * 16 + 16 * 5, 224
TREE_NODE_US = 0.2  # assumed cost of one tree-node step on the ESP32-S3 (flash-resident trees)
LAMBDAS = [0.0, 0.25, 0.5, 0.75, 1.0]


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def cache_file(s, night):
    return CACHE / (f"sc{s:02d}.npz" if night == 1 else f"sc{s:02d}_n{night}.npz")


# ---------------------------------------------------------------- data
def build_features(download=True):
    """Feature cache for every SC night (downloads a night the first time unless download=False)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    for s in SC_SUBJECTS:
        for night in (1, 2):
            f = cache_file(s, night)
            if f.exists() or (not download and cached_night(s, night) is None):
                continue
            try:
                x, fs, anns = load_subject(s, night)
            except DownloadError as e:
                log(f"  skipped SC{s:02d} night {night}: {e}"); continue
            ours, mne_f, y = subject_features(x, fs, anns)
            np.savez(f, ours=ours, mne=mne_f, y=y)
            log(f"  SC{s:02d} night {night}: {len(y)} epochs")


def set_nights(name):
    if name == "20":
        return [(s, 1) for s in range(20)]
    return [(s, n) for s in SC_SUBJECTS for n in (1, 2) if cache_file(s, n).exists()]


def load_set(name):
    """Per-epoch arrays in night order: x90 (C0 input), z30 (clipped running z-scores), y, subject,
    night index, and each epoch's night start (for causal context windows)."""
    x90, z30, y, subj, night, start, keys = [], [], [], [], [], [], []
    off = 0
    for i, (s, n) in enumerate(set_nights(name)):
        d = np.load(cache_file(s, n))
        if not len(d["y"]):
            continue
        z = np.clip(sm.running_standardise(d["ours"]), -sm.INPUT_CLIP, sm.INPUT_CLIP)
        x90.append(sm.stack_neighbours(z).astype(np.float32)); z30.append(z.astype(np.float32))
        m = len(d["y"]); y.append(d["y"]); subj.append(np.full(m, s)); night.append(np.full(m, len(keys)))
        start.append(np.full(m, off)); off += m; keys.append(f"SC{s:02d}n{n}")
    cat = np.concatenate
    return {"x90": np.vstack(x90), "z30": np.vstack(z30), "y": cat(y).astype(int), "subject": cat(subj),
            "night": cat(night), "start": cat(start), "keys": keys}


def make_folds():
    out = {"seed": SEED, "k": K, "method": "eegml.compare.subject_folds (seeded shuffle of subjects)",
           "inner_validation": "per outer fold k: the first of subject_folds(training subjects, 5, seed=241+k)",
           "sets": {}}
    for name in ("78", "20"):
        # folds depend only on the subject list, not on which nights are cached
        subj = SC_SUBJECTS if name == "78" else list(range(20))
        nights = set_nights(name)
        out["sets"][name] = {"subjects": len(subj), "nights": len(nights),
                             "nights_list": [f"SC{s:02d}n{n}" for s, n in nights],
                             "folds": cmp.subject_folds(subj, K, SEED)}
    FOLDS_FILE.write_text(json.dumps(out, indent=1))
    log(f"wrote {FOLDS_FILE.relative_to(ROOT)}: " + ", ".join(
        f"set {k}: {v['subjects']} subjects / {v['nights']} nights" for k, v in out["sets"].items()))


def splits(d, set_name):
    """[(k, train_rows, test_rows, inner_train_rows, inner_val_rows)] from the saved folds."""
    folds = json.loads(FOLDS_FILE.read_text())["sets"][set_name]["folds"]
    if set(sum(folds, [])) != set(np.unique(d["subject"]).tolist()):
        sys.exit("Error: folds file does not match the data set; rerun the folds step.")
    out = []
    for k, test_subj in enumerate(folds):
        te = np.isin(d["subject"], test_subj)
        train_subj = sorted(set(sum(folds, [])) - set(test_subj))
        iv_subj = cmp.subject_folds(train_subj, 5, SEED + k)[0]
        iv = np.isin(d["subject"], iv_subj) & ~te
        out.append((k, np.flatnonzero(~te), np.flatnonzero(te), np.flatnonzero(~te & ~iv), np.flatnonzero(iv)))
    return out


# ---------------------------------------------------------------- metrics
def metrics(d, rows, pred):
    from stage_minutes_report import compare_night, summarise
    y = d["y"][rows]
    labels = list(range(len(STAGE_NAMES)))
    nights = {}
    for n in np.unique(d["night"][rows]):
        m = d["night"][rows] == n
        nights[d["keys"][n]] = compare_night(y[m], pred[m])
    n3 = summarise(nights)["N3"]
    return {"accuracy": float(accuracy_score(y, pred)),
            "macro_f1": float(f1_score(y, pred, average="macro", labels=labels, zero_division=0)),
            "recall": dict(zip(STAGE_NAMES, recall_score(y, pred, average=None, labels=labels,
                                                          zero_division=0).round(4).tolist())),
            "deep_sleep_min": {"bias": n3["bias"], "mae": n3["mae"], "r": n3["r"],
                               "experts_mean": n3["experts_mean"], "nights": len(nights)}}


def macro_f1(y, pred):
    return float(f1_score(y, pred, average="macro", labels=list(range(5)), zero_division=0))


# ---------------------------------------------------------------- neural training
def class_weight(y, kind):
    c = np.bincount(y, minlength=5).astype(float)
    if kind == "none":
        return None
    if kind == "inv-sqrt":  # as deployed (scripts/train_sleep_model.class_weights)
        w = 1 / np.sqrt(np.maximum(c, 1)); w *= len(c) / w.sum()
    elif kind == "balanced":
        w = c.sum() / (len(c) * np.maximum(c, 1))
    else:
        raise ValueError(kind)
    return {i: float(v) for i, v in enumerate(w)}


def build_tcn(length, filters, dropout=0.2):
    """Causal dilated 1-D conv over the last `length` epochs of the 30 features; output at t."""
    import tensorflow as tf
    L = tf.keras.layers
    inp = tf.keras.Input((length, sm.N_FEATURES))
    h, dil = inp, 1
    while True:
        h = L.Conv1D(filters, 3, dilation_rate=dil, padding="causal", activation="relu")(h)
        h = L.Dropout(dropout)(h)
        if 1 + 2 * (2 * dil - 1) >= length:  # receptive field 1 + 2*(1+2+..+dil) covers the window
            break
        dil *= 2
    h = L.Flatten()(L.Cropping1D((length - 1, 0))(h))
    m = tf.keras.Model(inp, L.Dense(5, activation="softmax")(h))
    m.compile(tf.keras.optimizers.Adam(2e-3), "sparse_categorical_crossentropy", metrics=["accuracy"])
    return m


def fit_net(build, X, d, rows, seed, cw, max_epochs=150, patience=10, batch=128):
    """Train on `rows`; early stopping on 3 of their subjects (as scripts/train_sleep_model.fit_float).

    X(rows) returns the model input for those rows. Returns (model, best_epoch).
    """
    import tensorflow as tf
    rng = np.random.default_rng(seed)
    tf.keras.utils.set_random_seed(int(rng.integers(1 << 30)))
    y, g = d["y"][rows], d["subject"][rows]
    val = np.isin(g, rng.choice(np.unique(g), 3, replace=False))
    model = build()
    es = tf.keras.callbacks.EarlyStopping(monitor="val_loss", patience=patience, restore_best_weights=True)
    h = model.fit(X(rows[~val]), y[~val], validation_data=(X(rows[val]), y[val]), epochs=max_epochs,
                  batch_size=batch, verbose=0, class_weight=class_weight(y, cw), callbacks=[es])
    return model, int(np.argmin(h.history["val_loss"]) + 1)


def int8_eval(model, X, d, train_rows, test_rows, seed):
    """int8-convert with a representative set from the training rows; returns float probs, int8 probs,
    tflite bytes."""
    rng = np.random.default_rng(seed)
    rep = X(train_rows[rng.choice(len(train_rows), min(1000, len(train_rows)), replace=False)])
    tfl = cmp.to_int8_per_tensor(model, rep)
    if sm.per_channel_tensors(tfl):
        sys.exit("Error: per-channel tensors in the int8 model (the XIAO needs per-tensor).")
    xt = X(test_rows)
    pf = model.predict(xt, batch_size=1024, verbose=0)
    r = sm.Int8Runner(tfl)
    pq = (r.predict_q(r.quantise(xt)).astype(np.float32) - r.out_zero) * r.out_scale
    return pf.astype(np.float32), pq, tfl


def neural_cost(model, tfl, macs):
    from train_sleep_model import arena_estimate
    import tensorflow as tf
    it = tf.lite.Interpreter(model_content=tfl)
    ops = sorted({o["op_name"] for o in it._get_ops_details()})
    ar = arena_estimate(tfl)
    us = C0_US * macs / C0_MACS
    fits = len(tfl) <= FLASH_LIMIT and ar["recommended_arena_bytes"] <= ARENA_LIMIT and us <= TIME_LIMIT_US
    return {"params": int(model.count_params()), "macs": int(macs), "int8_bytes": len(tfl),
            "arena_bytes": ar["recommended_arena_bytes"], "us_per_epoch_est": round(us),
            "ops": ops, "fits_req_ml_04": bool(fits)}


def dense_macs(hidden):
    sizes = [sm.N_INPUT, *hidden, 5]
    return sum(a * b for a, b in zip(sizes, sizes[1:]))


def tcn_macs(model):
    import tensorflow as tf
    macs = 0
    for lyr in model.layers:
        if isinstance(lyr, tf.keras.layers.Conv1D):
            k, cin, cout = lyr.kernel.shape
            macs += int(lyr.output.shape[1]) * k * cin * cout
        elif isinstance(lyr, tf.keras.layers.Dense):
            macs += int(np.prod(lyr.kernel.shape))
    return macs


def run_neural(cand, d, set_name, grid, X_of, build_of, macs_of, fixed=None, fit_kw=None):
    """Shared loop for C0 / C0-tuned / C2. grid: list of setting dicts (fixed=one setting, no tuning)."""
    sp = splits(d, set_name)
    n, S = len(d["y"]), len(SEEDS)
    P_int8 = np.zeros((S, n, 5), np.float16); P_float = np.zeros((S, n, 5), np.float16)
    inner = {}   # (k, setting idx) -> float probs on inner-val rows (for C1's smoothing strength)
    folds_out, cost, agree = [], None, []
    t_start = time.time()
    for k, tr, te, itr, iv in sp:
        tk = time.time()
        if fixed is not None:
            chosen, scores = fixed, None
        else:
            scores = []
            for j, st in enumerate(grid):
                X = X_of(st)
                m, _ = fit_net(lambda: build_of(st), X, d, itr, SEED, st["cw"], **(fit_kw or {}))
                p = m.predict(X(iv), batch_size=1024, verbose=0)
                inner[(k, j)] = p.astype(np.float16)
                scores.append(macro_f1(d["y"][iv], p.argmax(1)))
                log(f"  {cand} fold {k} inner {st}: macro F1 {scores[-1]:.3f}")
            chosen = grid[int(np.argmax(scores))]
        X = X_of(chosen)
        best_epochs = []
        for si, seed in enumerate(SEEDS):
            m, be = fit_net(lambda: build_of(chosen), X, d, tr, seed, chosen["cw"], **(fit_kw or {}))
            pf, pq, tfl = int8_eval(m, X, d, tr, te, seed)
            P_float[si, te], P_int8[si, te] = pf, pq
            agree.append(float((pf.argmax(1) == pq.argmax(1)).mean()))
            best_epochs.append(be)
            if cost is None:
                cost = neural_cost(m, tfl, macs_of(chosen, m))
        folds_out.append({"fold": k, "chosen": chosen, "inner_macro_f1": scores, "best_epochs": best_epochs,
                          "seconds": round(time.time() - tk)})
        log(f"{cand} fold {k}: chosen {chosen}, best epochs {best_epochs}, "
            f"int8 F1 seed0 {macro_f1(d['y'][te], P_int8[0, te].argmax(1)):.3f}, {time.time() - tk:.0f} s")
    return {"P_int8": P_int8, "P_float": P_float, "inner": inner, "folds": folds_out, "cost": cost,
            "agreement": float(np.mean(agree)), "seconds": round(time.time() - t_start)}


DENSE_GRID = [{"hidden": h, "cw": c} for h, c in itertools.product(
    [(16, 8), (32, 16), (64, 32)], ["none", "inv-sqrt", "balanced"])]
C0_SETTING = {"hidden": (32, 16), "cw": "inv-sqrt"}
TCN_GRID = [{"filters": f, "cw": c} for f, c in itertools.product([16, 32], ["none", "inv-sqrt", "balanced"])]
C2_FIT = {"batch": 512, "patience": 5}  # the TCN early-stops within ~10 epochs; keeps C2 under ~2 h
LGBM_GRID = [{"trees": t, "depth": dp, "cw": c} for t, dp, c in itertools.product(
    [100, 300], [3, 5, 7], ["none", "balanced"])]


def save(cand, set_name, res, extra=None):
    out = WORK / set_name
    out.mkdir(parents=True, exist_ok=True)
    arrays = {k: res[k] for k in ("P_int8", "P_float") if k in res}
    if res.get("inner"):
        arrays.update({f"inner_{k}_{j}": v for (k, j), v in res["inner"].items()})
    np.savez_compressed(out / f"{cand}.npz", **arrays)
    meta = {k: v for k, v in res.items() if k not in ("P_int8", "P_float", "inner")}
    meta.update(extra or {})
    (out / f"{cand}.json").write_text(json.dumps(meta, indent=1, default=list))
    log(f"saved {cand} ({set_name}) in {res.get('seconds')} s")


# ---------------------------------------------------------------- candidates
def run_c0(d, set_name, tuned):
    x90 = d["x90"]
    X_of = lambda st: (lambda rows: x90[rows])  # noqa: E731
    build_of = lambda st: sm.build_model(hidden=tuple(st["hidden"]))  # noqa: E731
    macs_of = lambda st, m: dense_macs(st["hidden"])  # noqa: E731
    if tuned:
        res = run_neural("C0-tuned", d, set_name, DENSE_GRID, X_of, build_of, macs_of)
        save("C0-tuned", set_name, res, {"budget": DENSE_GRID,
                                         "epochs": "early stopping (patience 10, max 150) on 3 training subjects"})
    else:
        res = run_neural("C0", d, set_name, None, X_of, build_of, macs_of, fixed=C0_SETTING)
        save("C0", set_name, res, {"setting": C0_SETTING})


def run_c2(d, set_name, length):
    z = d["z30"]
    pos = np.arange(len(d["y"])) - d["start"]
    idx = np.maximum(pos[:, None] - np.arange(length - 1, -1, -1)[None, :], 0) + d["start"][:, None]
    X_of = lambda st: (lambda rows: z[idx[rows]])  # noqa: E731
    build_of = lambda st: build_tcn(length, st["filters"])  # noqa: E731
    macs_of = lambda st, m: tcn_macs(m)  # noqa: E731
    cand = f"C2-{length}"
    res = run_neural(cand, d, set_name, TCN_GRID, X_of, build_of, macs_of, fit_kw=C2_FIT)
    save(cand, set_name, res, {"budget": TCN_GRID, "context_epochs": length,
                               "architecture": "causal dilated Conv1D (kernel 3, dilations 1,2,4[,8]), "
                                               "dropout 0.2, output at the newest epoch, Dense(5)",
                               "training": C2_FIT})


def run_c1(d, set_name):
    """HMM forward pass over C0's and C0-tuned's int8 outputs; strength tuned on inner validation."""
    sp = splits(d, set_name)
    out = {}
    for base in ("C0-tuned", "C0"):
        src = WORK / set_name / "C0-tuned.npz"
        meta = json.loads((WORK / set_name / f"{base}.json").read_text())
        base_npz = np.load(WORK / set_name / f"{base}.npz")
        inner_npz = np.load(src)
        P = base_npz["P_int8"].astype(np.float64)
        Pc = np.zeros_like(P, dtype=np.float16)
        folds = []
        for (k, tr, te, itr, iv), fmeta in zip(sp, meta["folds"]):
            st = fmeta.get("chosen") or C0_SETTING
            if base == "C0":
                st = C0_SETTING
            j = next(i for i, g in enumerate(DENSE_GRID) if tuple(g["hidden"]) == tuple(st["hidden"])
                     and g["cw"] == st["cw"])
            p_iv = inner_npz[f"inner_{k}_{j}"].astype(np.float64)
            A_in = cmp.transition_matrix([d["y"][itr][d["night"][itr] == n] for n in np.unique(d["night"][itr])])
            scores = []
            for lam in LAMBDAS:
                pred = np.empty(len(iv), int)
                for n in np.unique(d["night"][iv]):
                    m = d["night"][iv] == n
                    pred[m] = cmp.hmm_forward(p_iv[m], A_in, lam).argmax(1)
                scores.append(macro_f1(d["y"][iv], pred))
            lam = LAMBDAS[int(np.argmax(scores))]
            A = cmp.transition_matrix([d["y"][tr][d["night"][tr] == n] for n in np.unique(d["night"][tr])])
            for si in range(P.shape[0]):
                for n in np.unique(d["night"][te]):
                    rows = te[d["night"][te] == n]
                    Pc[si, rows] = cmp.hmm_forward(P[si, rows], A, lam)
            folds.append({"fold": k, "strength": lam, "inner_macro_f1": scores, "A": A.round(4).tolist()})
            log(f"C1 on {base} fold {k}: strength {lam} (inner F1 {max(scores):.3f})")
        cand = "C1" if base == "C0-tuned" else "C1-on-C0"
        save(cand, set_name, {"P_int8": Pc, "folds": folds, "seconds": 0},
             {"base": base, "budget": LAMBDAS, "cost": {"note": "adds a 5x5 matrix and ~50 multiply-adds "
                                                         "per epoch to the base model"}})


def lgbm_fit(x, y, st, seed=SEED):
    import lightgbm as lgb
    clf = lgb.LGBMClassifier(n_estimators=st["trees"], max_depth=st["depth"], num_leaves=2 ** st["depth"] - 1,
                             learning_rate=0.1, class_weight=None if st["cw"] == "none" else "balanced",
                             random_state=seed, n_jobs=8, verbose=-1)
    return clf.fit(x, y)


def lgbm_cost(clf):
    """Bytes a C export would need, and an estimate of the time per epoch on the ESP32-S3."""
    info = clf.booster_.dump_model()["tree_info"]
    leaves = sum(t["num_leaves"] for t in info)
    internal = leaves - len(info)

    def depth(node):
        return 0 if "leaf_value" in node else 1 + max(depth(node["left_child"]), depth(node["right_child"]))
    mean_depth = float(np.mean([depth(t["tree_structure"]) for t in info]))
    c_float = internal * (1 + 4 + 2 + 2) + leaves * 4    # feature u8, float threshold, 2 child u16; float leaf
    c_int8 = internal * (1 + 1 + 2 + 2) + leaves * 2     # int8 threshold on the quantised input; int16 leaf
    us = len(info) * mean_depth * TREE_NODE_US
    return {"trees": len(info), "internal_nodes": internal, "leaves": leaves, "mean_depth": round(mean_depth, 2),
            "c_export_float_bytes": c_float, "c_export_int8_bytes": c_int8, "us_per_epoch_est": round(us),
            "arena_bytes": 5 * 4 + 90, "fits_req_ml_04": bool(c_int8 <= FLASH_LIMIT and us <= TIME_LIMIT_US)}


def run_c3(d, set_name):
    sp = splits(d, set_name)
    x, y = d["x90"], d["y"]
    P = np.zeros((1, len(y), 5), np.float16)
    folds, cost, t0 = [], None, time.time()
    for k, tr, te, itr, iv in sp:
        tk = time.time()
        scores = []
        for st in LGBM_GRID:
            scores.append(macro_f1(y[iv], lgbm_fit(x[itr], y[itr], st).predict(x[iv])))
            log(f"  C3 fold {k} inner {st}: macro F1 {scores[-1]:.3f}")
        chosen = LGBM_GRID[int(np.argmax(scores))]
        clf = lgbm_fit(x[tr], y[tr], chosen)
        P[0, te] = clf.predict_proba(x[te])
        c = lgbm_cost(clf)
        cost = cost or c
        folds.append({"fold": k, "chosen": chosen, "inner_macro_f1": scores, "cost": c,
                      "seconds": round(time.time() - tk)})
        log(f"C3 fold {k}: chosen {chosen}, F1 {macro_f1(y[te], P[0, te].argmax(1)):.3f}, {c['c_export_int8_bytes']:,} B")
    costs = [f["cost"] for f in folds]
    cost = max(costs, key=lambda c: c["c_export_int8_bytes"])
    save("C3", set_name, {"P_int8": P, "folds": folds, "cost": cost, "seconds": round(time.time() - t0)},
         {"budget": LGBM_GRID, "seeds": "1 (LightGBM without bagging is deterministic)",
          "note": "float inputs; P_int8 holds LightGBM's probabilities (no int8 conversion)"})


# ---------------------------------------------------------------- C2b / C2c: run one epoch at a time
# Both are trained as sequence models over chunks of each night, then exported as a *step* model: one
# 30-second epoch in, the stage probabilities and the new state out. The firmware keeps the state
# (TCN: the earlier layers' recent outputs; GRU: the hidden vector) between epochs, so the device needs
# no window of past epochs and runs a few dense layers per epoch. The int8 step model is run epoch by
# epoch through every test night with its state fed back, as the firmware would.
TCN_DILATIONS = [1, 2, 4]            # receptive field 1 + 2 * (1 + 2 + 4) = 15 epochs
SEQ_LEN, SEQ_BURN = 96, 16           # training chunks: 96 epochs, the first 16 as unscored context
SEQ_FIT = {"batch": 32, "patience": 5, "max_epochs": 80}
C2B_GRID = [{"filters": f, "cw": c} for f, c in itertools.product([16, 32], ["none", "inv-sqrt", "balanced"])]
C2C_GRID = [{"units": u, "cw": c} for u, c in itertools.product([16, 32, 48], ["inv-sqrt", "balanced"])]


def night_spans(d, rows):
    """(start, end) of every night in `rows` (rows hold whole nights)."""
    out = []
    for n in np.unique(d["night"][rows]):
        r = np.flatnonzero(d["night"] == n)
        out.append((int(r[0]), int(r[-1]) + 1))
    return out


def seq_data(d, rows, cw_vec=None):
    idx, w = [], []
    for s, e in night_spans(d, rows):
        i, wt = cmp.sequence_chunks([e - s], SEQ_LEN, SEQ_BURN)
        idx.append(i + s)
        w.append(wt)
    idx, w = np.vstack(idx), np.vstack(w)
    y = d["y"][idx]
    if cw_vec is not None:
        w = w * cw_vec[y]
    return d["z30"][idx], y, w.astype(np.float32)


def build_seq(kind, st, dropout=0.2):
    import tensorflow as tf
    L = tf.keras.layers
    inp = tf.keras.Input((None, sm.N_FEATURES))
    h = inp
    if kind == "C2b":
        for dil in TCN_DILATIONS:
            h = L.Conv1D(st["filters"], 3, dilation_rate=dil, padding="causal", activation="relu",
                         name=f"conv{dil}")(h)
            h = L.Dropout(dropout)(h)
    else:
        h = L.GRU(st["units"], return_sequences=True, name="gru")(h)
        h = L.Dropout(dropout)(h)
    m = tf.keras.Model(inp, L.Dense(5, activation="softmax", name="head")(h))
    m.compile(tf.keras.optimizers.Adam(2e-3), "sparse_categorical_crossentropy")
    return m


def fit_seq(kind, st, d, rows, seed):
    """Train on chunks of the nights in `rows`; early stopping on 3 of their subjects (as fit_net)."""
    import tensorflow as tf
    rng = np.random.default_rng(seed)
    tf.keras.utils.set_random_seed(int(rng.integers(1 << 30)))
    g = d["subject"][rows]
    val = np.isin(g, rng.choice(np.unique(g), 3, replace=False))
    cwd = class_weight(d["y"][rows[~val]], st["cw"])
    cw_vec = None if cwd is None else np.array([cwd[i] for i in range(5)], np.float32)
    Xt, Yt, Wt = seq_data(d, rows[~val], cw_vec)
    Xv, Yv, Wv = seq_data(d, rows[val])
    model = build_seq(kind, st)
    es = tf.keras.callbacks.EarlyStopping(monitor="val_loss", patience=SEQ_FIT["patience"],
                                          restore_best_weights=True)
    h = model.fit(Xt, Yt, sample_weight=Wt, validation_data=(Xv, Yv, Wv), epochs=SEQ_FIT["max_epochs"],
                  batch_size=SEQ_FIT["batch"], verbose=0, callbacks=[es])
    return model, int(np.argmin(h.history["val_loss"]) + 1)


def seq_predict(model, d, rows):
    """Float probabilities, each night run from its start (causal: equals running it epoch by epoch)."""
    out = np.zeros((len(d["y"]), 5), np.float32)
    for s, e in night_spans(d, rows):
        out[s:e] = np.asarray(model(d["z30"][s:e][None], training=False))[0]
    return out[rows]


def step_model(kind, seq):
    """Keras step model carrying the trained weights; returns (model, info with input names)."""
    import tensorflow as tf
    L = tf.keras.layers
    nf = sm.N_FEATURES
    if kind == "C2b":
        f = seq.get_layer("conv1").filters
        assert cmp.tcn_taps(TCN_DILATIONS) == [[2, 1, 0], [4, 2, 0], [8, 4, 0]]
        # inputs: x at t-2, t-1, t; layer-1 outputs at t-4, t-2; layer-2 outputs at t-8, t-4
        names = ["s0_x2", "s1_x1", "s2_x0", "s3_a4", "s4_a2", "s5_b8", "s6_b4"]
        shapes = [nf, nf, nf, f, f, f, f]
        ins = [tf.keras.Input((n,), name=nm) for nm, n in zip(names, shapes)]
        prev = [ins[0], ins[1], ins[2]]
        hist = [(ins[3], ins[4]), (ins[5], ins[6])]
        outs, y = [], None
        for li, dil in enumerate(TCN_DILATIONS):
            k, b = seq.get_layer(f"conv{dil}").get_weights()
            dense = L.Dense(f, activation="relu", name=f"step_conv{dil}")
            y = dense(L.Concatenate()(prev))
            dense.set_weights([k.reshape(-1, f), b])
            if li < 2:
                outs.append(y)
                prev = [hist[li][0], hist[li][1], y]
        hd = L.Dense(5, activation="softmax", name="step_head")
        p = hd(y)
        hd.set_weights(seq.get_layer("head").get_weights())
        return tf.keras.Model(ins, [p] + outs), {"names": names, "filters": f}
    gru = seq.get_layer("gru")
    u = gru.units
    W, U, b = gru.get_weights()   # kernel [nf, 3u], recurrent [u, 3u], bias [2, 3u]; gates z, r, h
    x = tf.keras.Input((nf,), name="s0_x")
    hp = tf.keras.Input((u,), name="s1_h")

    def dn(inp, w, bb, nm):
        lyr = L.Dense(u, name=nm)
        o = lyr(inp)
        lyr.set_weights([w, bb])
        return o
    zs, rs, ns = slice(0, u), slice(u, 2 * u), slice(2 * u, 3 * u)
    z = L.Activation("sigmoid")(L.Add()([dn(x, W[:, zs], b[0, zs], "xz"), dn(hp, U[:, zs], b[1, zs], "hz")]))
    r = L.Activation("sigmoid")(L.Add()([dn(x, W[:, rs], b[0, rs], "xr"), dn(hp, U[:, rs], b[1, rs], "hr")]))
    n = L.Activation("tanh")(L.Add()([dn(x, W[:, ns], b[0, ns], "xn"),
                                      L.Multiply()([r, dn(hp, U[:, ns], b[1, ns], "hn")])]))
    hn = L.Add()([n, L.Multiply()([z, L.Subtract()([hp, n])])])   # z * h + (1 - z) * n
    hd = L.Dense(5, activation="softmax", name="step_head")
    p = hd(hn)
    hd.set_weights(seq.get_layer("head").get_weights())
    return tf.keras.Model([x, hp], [p, hn]), {"names": ["s0_x", "s1_h"], "units": u}


def run_night(kind, info, z, step):
    """One night epoch by epoch with the state fed back. step(list of [1, k] inputs) -> outputs."""
    n = len(z)
    out = np.zeros((n, 5), np.float32)
    if kind == "C2b":
        f = info["filters"]
        X = np.vstack([np.zeros((2, z.shape[1]), np.float32), z])   # zeros before the night (causal pad)
        A = np.zeros((n + 4, f), np.float32)                          # layer-1 outputs, A[t + 4] = y1[t]
        B = np.zeros((n + 8, f), np.float32)                          # layer-2 outputs, B[t + 8] = y2[t]
        for t in range(n):
            ins = [X[t], X[t + 1], X[t + 2], A[t], A[t + 2], B[t], B[t + 4]]
            p, a, bb = step([v[None] for v in ins])
            out[t], A[t + 4], B[t + 8] = p[0], a[0], bb[0]
    else:
        h = np.zeros((1, info["units"]), np.float32)
        for t in range(n):
            p, h = step([z[t][None], h])
            out[t] = p[0]
    return out


def keras_step_fn(ks):
    return lambda ins: [np.asarray(o) for o in ks(ins, training=False)]


def step_reps(kind, info, ks, d, rows, rng, n=1000):
    """Representative step inputs, recorded while the float step model runs through training nights."""
    spans = night_spans(d, rows)
    run = keras_step_fn(ks)
    samples = []
    for i in rng.choice(len(spans), min(6, len(spans)), replace=False):
        s, e = spans[i]

        def step(ins):
            samples.append([v[0].copy() for v in ins])
            return run(ins)
        run_night(kind, info, d["z30"][s:e], step)
    pick = rng.choice(len(samples), min(n, len(samples)), replace=False)
    return [np.stack([samples[i][j] for i in pick]).astype(np.float32) for j in range(len(samples[0]))]


def step_int8(ks, reps):
    import tensorflow as tf
    conv = tf.lite.TFLiteConverter.from_keras_model(ks)
    conv.optimizations = [tf.lite.Optimize.DEFAULT]
    names = [t.name for t in ks.inputs]  # the converter orders inputs its own way: feed them by name
    conv.representative_dataset = lambda: ({nm: r[i][None] for nm, r in zip(names, reps)}
                                           for i in range(len(reps[0])))
    conv.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
    conv.inference_input_type = tf.int8
    conv.inference_output_type = tf.int8
    conv._experimental_disable_per_channel = True
    conv._experimental_disable_per_channel_quantization_for_dense_layers = True
    return conv.convert()


class Int8Step:
    """The int8 step model in the TFLite interpreter, float in / float out (quantise, run, dequantise),
    as the firmware would feed its state back. Inputs are mapped by name, outputs by matching them to
    the float step model on representative inputs."""

    def __init__(self, tfl, ks, names, reps):
        import tensorflow as tf
        self.it = tf.lite.Interpreter(model_content=tfl)
        self.it.allocate_tensors()
        det = self.it.get_input_details()
        self.inp = []
        for nm in names:
            m = [x for x in det if nm in x["name"]]
            if len(m) != 1:
                sys.exit(f"Error: cannot map step input {nm} in {[x['name'] for x in det]}")
            self.inp.append((m[0]["index"], *m[0]["quantization"]))
        self.outs = self.it.get_output_details()
        k = min(200, len(reps[0]))
        ref = keras_step_fn(ks)([r[:k] for r in reps])
        raw = [self._raw([r[i:i + 1] for r in reps]) for i in range(k)]
        got = [np.vstack([x[j] for x in raw]) for j in range(len(self.outs))]
        self.order, worst = [], 1.0
        for rf in ref:
            sc = [np.corrcoef(g.ravel(), rf.ravel())[0, 1] if g.shape == rf.shape else -1.0 for g in got]
            self.order.append(int(np.argmax(sc)))
            worst = min(worst, max(sc))
        if len(set(self.order)) != len(ref) or worst < 0.9:
            sys.exit(f"Error: int8 step outputs do not match the float step model (worst r {worst:.3f})")

    def _raw(self, ins):
        for (idx, sc, zp), v in zip(self.inp, ins):
            self.it.set_tensor(idx, np.clip(np.round(v / sc + zp), -128, 127).astype(np.int8))
        self.it.invoke()
        res = []
        for o in self.outs:
            sc, zp = o["quantization"]
            res.append((self.it.get_tensor(o["index"]).astype(np.float32) - zp) * sc)
        return res

    def __call__(self, ins):
        r = self._raw(ins)
        return [r[i] for i in self.order]


def run_seq(kind, d, set_name):
    grid = C2B_GRID if kind == "C2b" else C2C_GRID
    sp = splits(d, set_name)
    n, S = len(d["y"]), len(SEEDS)
    P_int8 = np.zeros((S, n, 5), np.float16)
    P_float = np.zeros((S, n, 5), np.float16)
    inner, folds_out, cost, agree = {}, [], None, []
    t_start = time.time()
    for k, tr, te, itr, iv in sp:
        tk = time.time()
        scores = []
        for j, st in enumerate(grid):
            m, _ = fit_seq(kind, st, d, itr, SEED)
            p = seq_predict(m, d, iv)
            inner[(k, j)] = p.astype(np.float16)
            scores.append(macro_f1(d["y"][iv], p.argmax(1)))
            log(f"  {kind} fold {k} inner {st}: macro F1 {scores[-1]:.3f}")
        chosen = grid[int(np.argmax(scores))]
        best_epochs = []
        for si, seed in enumerate(SEEDS):
            m, be = fit_seq(kind, chosen, d, tr, seed)
            best_epochs.append(be)
            pf = seq_predict(m, d, te)
            ks, info = step_model(kind, m)
            if si == 0:  # the float step model must reproduce the sequence model
                s, e = night_spans(d, te)[0]
                ps = run_night(kind, info, d["z30"][s:e], keras_step_fn(ks))
                diff = float(np.abs(ps - seq_predict(m, d, np.arange(s, e))).max())
                if diff > 1e-3:
                    sys.exit(f"Error: step model differs from the sequence model ({diff:.2e})")
            reps = step_reps(kind, info, ks, d, tr, np.random.default_rng(seed))
            tfl = step_int8(ks, reps)
            if sm.per_channel_tensors(tfl):
                sys.exit("Error: per-channel tensors in the int8 model (the XIAO needs per-tensor).")
            q = Int8Step(tfl, ks, info["names"], reps)
            pq = np.zeros((n, 5), np.float32)
            for s, e in night_spans(d, te):
                pq[s:e] = run_night(kind, info, d["z30"][s:e], q)
            P_float[si, te], P_int8[si, te] = pf, pq[te]
            agree.append(float((pf.argmax(1) == pq[te].argmax(1)).mean()))
            if cost is None:
                macs = sum(int(np.prod(lyr.get_weights()[0].shape)) for lyr in ks.layers
                           if lyr.get_weights() and len(lyr.get_weights()[0].shape) == 2)
                cost = neural_cost(ks, tfl, macs)
                cost["state_bytes"] = (2 * sm.N_FEATURES + 12 * info["filters"] if kind == "C2b"
                                       else info["units"])
                (WORK / set_name).mkdir(parents=True, exist_ok=True)
                (WORK / set_name / f"{kind}_fold0_seed0.tflite").write_bytes(tfl)
        folds_out.append({"fold": k, "chosen": chosen, "inner_macro_f1": scores, "best_epochs": best_epochs,
                          "seconds": round(time.time() - tk)})
        log(f"{kind} fold {k}: chosen {chosen}, best epochs {best_epochs}, "
            f"int8 F1 seed0 {macro_f1(d['y'][te], P_int8[0, te].argmax(1)):.3f}, "
            f"float/int8 agreement {np.mean(agree[-S:]):.3f}, {time.time() - tk:.0f} s")
    res = {"P_int8": P_int8, "P_float": P_float, "inner": inner, "folds": folds_out, "cost": cost,
           "agreement": float(np.mean(agree)), "seconds": round(time.time() - t_start)}
    arch = (f"streaming causal TCN: Conv1D kernel 3, dilations {TCN_DILATIONS} (15-epoch receptive field), "
            "run as a step model with the earlier layers' outputs kept as state" if kind == "C2b" else
            "GRU (reset_after) over the 30 features, run as a step model with the hidden vector kept as state")
    save(kind, set_name, res, {"budget": grid, "architecture": arch,
                               "training": {**SEQ_FIT, "chunk": SEQ_LEN, "burn_in": SEQ_BURN}})


def run_smooth(d, set_name, base):
    """C1's HMM forward pass over a saved base candidate whose inner-validation outputs are stored."""
    sp = splits(d, set_name)
    meta = json.loads((WORK / set_name / f"{base}.json").read_text())
    npz = np.load(WORK / set_name / f"{base}.npz")
    P = npz["P_int8"].astype(np.float64)
    Pc = np.zeros_like(P, dtype=np.float16)
    folds = []
    for (k, tr, te, itr, iv), fmeta in zip(sp, meta["folds"]):
        j = meta["budget"].index(fmeta["chosen"])
        p_iv = npz[f"inner_{k}_{j}"].astype(np.float64)
        A_in = cmp.transition_matrix([d["y"][itr][d["night"][itr] == n] for n in np.unique(d["night"][itr])])
        scores = []
        for lam in LAMBDAS:
            pred = np.empty(len(iv), int)
            for n in np.unique(d["night"][iv]):
                m = d["night"][iv] == n
                pred[m] = cmp.hmm_forward(p_iv[m], A_in, lam).argmax(1)
            scores.append(macro_f1(d["y"][iv], pred))
        lam = LAMBDAS[int(np.argmax(scores))]
        A = cmp.transition_matrix([d["y"][tr][d["night"][tr] == n] for n in np.unique(d["night"][tr])])
        for si in range(P.shape[0]):
            for n in np.unique(d["night"][te]):
                rows = te[d["night"][te] == n]
                Pc[si, rows] = cmp.hmm_forward(P[si, rows], A, lam)
        folds.append({"fold": k, "strength": lam, "inner_macro_f1": scores, "A": A.round(4).tolist()})
        log(f"C1 on {base} fold {k}: strength {lam} (inner F1 {max(scores):.3f})")
    save(f"C1-on-{base}", set_name, {"P_int8": Pc, "folds": folds, "seconds": 0},
         {"base": base, "budget": LAMBDAS, "cost": {"note": "adds a 5x5 matrix and ~50 multiply-adds "
                                                     "per epoch to the base model"}})


# ---------------------------------------------------------------- report
def summarise_candidate(d, set_name, cand):
    meta = json.loads((WORK / set_name / f"{cand}.json").read_text())
    P = np.load(WORK / set_name / f"{cand}.npz")["P_int8"].astype(np.float32)
    rows = np.arange(len(d["y"]))
    per_seed = [metrics(d, rows, P[s].argmax(1)) for s in range(P.shape[0])]
    mean = lambda f: float(np.mean([f(m) for m in per_seed]))  # noqa: E731
    rng = lambda f: [float(min(f(m) for m in per_seed)), float(max(f(m) for m in per_seed))]  # noqa: E731
    return {"seeds": len(per_seed),
            "accuracy": mean(lambda m: m["accuracy"]), "accuracy_range": rng(lambda m: m["accuracy"]),
            "macro_f1": mean(lambda m: m["macro_f1"]), "macro_f1_range": rng(lambda m: m["macro_f1"]),
            "recall": {s: mean(lambda m, s=s: m["recall"][s]) for s in STAGE_NAMES},
            "deep_sleep_min": {k: mean(lambda m, k=k: m["deep_sleep_min"][k]) for k in ("bias", "mae", "r")},
            "deep_sleep_mae_range": rng(lambda m: m["deep_sleep_min"]["mae"]),
            "nights": per_seed[0]["deep_sleep_min"]["nights"],
            "agreement": meta.get("agreement"), "cost": meta.get("cost"), "folds": meta.get("folds"),
            "budget": meta.get("budget"), "seconds": meta.get("seconds"), "per_seed": per_seed}


def report():
    res = {}
    for set_name in ("78", "20"):
        if not (WORK / set_name).exists():
            continue
        d = load_set(set_name)
        res[set_name] = {c.stem: summarise_candidate(d, set_name, c.stem)
                         for c in sorted((WORK / set_name).glob("*.json"))}
    (ROOT / "reports" / "model_comparison.json").write_text(json.dumps(res, indent=1))
    md = ROOT / "reports" / "model_comparison.md"
    md.write_text(report_md(res, kept_interpretation(md)), encoding="utf-8")
    for set_name, cands in res.items():
        print(f"\nset {set_name}")
        for c, r in cands.items():
            print(f"  {c:10s} acc {r['accuracy']:.3f} F1 {r['macro_f1']:.3f} {r['macro_f1_range']} "
                  f"N3 MAE {r['deep_sleep_min']['mae']:.1f} bias {r['deep_sleep_min']['bias']:+.1f} "
                  f"r {r['deep_sleep_min']['r']:.2f}")



ORDER = ["C0", "C0-tuned", "C1-on-C0", "C1", "C2-10", "C2-20", "C2b", "C1-on-C2b", "C2c", "C1-on-C2c",
         "C3"]
LABEL = {"C0": "C0 dense net (deployed settings)", "C0-tuned": "C0-tuned dense net",
         "C1-on-C0": "C1 = C0 + HMM smoothing", "C1": "C1 = C0-tuned + HMM smoothing",
         "C2-10": "C2 TCN, last 10 epochs", "C2-20": "C2 TCN, last 20 epochs",
         "C2b": "C2b streaming TCN (step model)", "C1-on-C2b": "C2b + HMM smoothing",
         "C2c": "C2c stateful GRU (step model)", "C1-on-C2c": "C2c + HMM smoothing", "C3": "C3 LightGBM"}


def base_of(c):
    return {"C1": "C0-tuned", "C1-on-C0": "C0", "C1-on-C2b": "C2b", "C1-on-C2c": "C2c"}.get(c)


# Measured on the XIAO on 2026-11-28 (reports/xiao_model_bench_2026-11-28.txt: 8 test vectors x 50 runs;
# reports/xiao_step_replay_2026-11-28.txt: a whole held-out night with the state kept on the board).
# Keyed by candidate and size (hidden units of the first layer, filters or GRU units). arena/us are what the
# board reported; "same" says whether the board computes the laptop's int8 results.
DEVICE = {
    ("C0", 32): {"arena": 956, "us": 224, "same": True, "parity": "exact 8/8"},
    ("C0-tuned", 64): {"arena": 988, "us": 466, "same": True, "parity": "exact 8/8"},
    ("C2-10", 32): {"arena": 4732, "us": 4337, "same": False,
                    "parity": "differs: 0/8 exact, up to 44 LSB, 7/8 stages"},
    ("C2-20", 32): {"arena": 6620, "us": 9306, "same": False,
                    "parity": "differs: 0/8 exact, up to 191 LSB, 3/8 stages"},
    ("C2b", 16): {"arena": 2148, "us": 224, "same": True, "parity": "exact 8/8"},
    ("C2b", 32): {"arena": 2212, "us": 690, "same": True,
                  "parity": "exact 8/8; whole night 100 % stages (1,025 epochs)"},
    ("C2c", 16): {"arena": 2600, "us": 760, "same": True, "parity": "exact 8/8"},
    ("C2c", 32): {"arena": 2712, "us": 1431, "same": True, "parity": "≤ 3 LSB, 8/8 stages"},
    ("C2c", 48): {"arena": 2824, "us": 2153, "same": True,
                  "parity": "≤ 3 LSB, 8/8 stages; whole night 99.9 % stages (1,025 epochs)"},
}


def size_of(c, r):
    if c == "C0":
        return 32
    sizes = []
    for f in r.get("folds") or []:
        ch = f.get("chosen") or {}
        sizes.append(ch.get("filters") or ch.get("units") or (ch.get("hidden") or [None])[0])
    sizes = [x for x in sizes if x]
    return max(sizes) if sizes else None


def device_of(cands, c):
    b = base_of(c) or c
    if b not in cands:
        return None
    key = "C2-10" if b == "C2-10" else "C2-20" if b == "C2-20" else b
    return DEVICE.get((key, size_of(b, cands[b]) or (32 if key.startswith("C2-") else None)))


def cost_cells(c, base_cost=None, dev=None):
    """int8 size, arena, µs per epoch, fits REQ-ML-04, on the XIAO. Measured values where the XIAO ran it."""
    if c is None:
        return ["—"] * 5
    hmm = "note" in c
    b = (base_cost or {}) if hmm else c
    if "c_export_int8_bytes" in c:
        return [f"{c['c_export_int8_bytes']:,} B (C export)", f"{c['arena_bytes']:,} B (est.)",
                f"~{c['us_per_epoch_est']:,} (est.)", "no (flash)", "not run (does not fit)"]
    size = b.get("int8_bytes", 0) + (100 if hmm else 0)
    if dev:
        us = dev["us"] + (5 if hmm else 0)
        ok = size <= FLASH_LIMIT and dev["arena"] <= ARENA_LIMIT and us <= TIME_LIMIT_US and dev["same"]
        why = "yes" if ok else ("no: results differ on the XIAO" if not dev["same"] else "no")
        par = dev["parity"] + (" (HMM step on the laptop only)" if hmm else "")
        return [f"{size:,} B", f"{dev['arena']:,} B", f"{us:,}" + (" + HMM" if hmm else ""), why, par]
    est_ok = b.get("fits_req_ml_04")
    return [f"{size:,} B", f"{b.get('arena_bytes', 0):,} B (est.)", f"~{b.get('us_per_epoch_est', 0):,} (est.)",
            "yes (est.)" if est_ok else "no (est.)", "not run"]


def table(cands):
    head = ("| Candidate | Seeds | Accuracy | Macro F1 (seed range) | "
            + " | ".join(f"Recall {s}" for s in STAGE_NAMES)
            + " | Deep sleep bias / MAE / r (min) | int8 size | Arena (XIAO) | µs/epoch (XIAO) | Fits REQ-ML-04 "
              "| On the XIAO vs laptop | Float/int8 agreement |")
    rows = [head, "|---|---|---|---|" + "---|" * len(STAGE_NAMES) + "---|---|---|---|---|---|---|"]
    for c in [c for c in ORDER if c in cands]:
        r = cands[c]
        base = cands.get(base_of(c), {}).get("cost") if base_of(c) else None
        lo, hi = r["macro_f1_range"]
        f1 = f"{r['macro_f1']:.3f} ({lo:.3f}–{hi:.3f})" if r["seeds"] > 1 else f"{r['macro_f1']:.3f}"
        ds = r["deep_sleep_min"]
        ag = r.get("agreement")
        if ag is None and base_of(c):
            ag = cands.get(base_of(c), {}).get("agreement")
        ag = f"{ag:.1%}" if ag is not None else "— (float model)"
        label = LABEL[c] + (" (strength 0 in every fold: same as its base)" if no_op_smoothing(cands, c) else "")
        rows.append(f"| {label} | {r['seeds']} | {r['accuracy']:.3f} | {f1} | "
                    + " | ".join(f"{r['recall'][s]:.2f}" for s in STAGE_NAMES)
                    + f" | {ds['bias']:+.1f} / {ds['mae']:.1f} / {ds['r']:.2f} | "
                    + " | ".join(cost_cells(r.get("cost"), base, device_of(cands, c))) + f" | {ag} |")
    return "\n".join(rows)


def no_op_smoothing(cands, c):
    """True for an HMM variant whose tuned strength is 0 in every fold: it equals its base model."""
    return bool(base_of(c)) and all(f.get("strength") == 0.0 for f in cands[c].get("folds") or [{}])


def fits(cands, c):
    """REQ-ML-04 with the measured XIAO numbers where they exist (and the board must compute the laptop's
    results), else the laptop estimate."""
    return cost_cells(cands[c].get("cost"), cands.get(base_of(c), {}).get("cost") if base_of(c) else None,
                      device_of(cands, c))[3].startswith("yes")


def decide(cands):
    """docs/model-comparison.md c): best macro F1 that does not worsen per-night deep-sleep MAE and fits the
    device; a gain under 0.01 macro F1 does not justify a firmware change."""
    c0 = cands["C0"]
    ok = [c for c in cands if c != "C0" and fits(cands, c) and not no_op_smoothing(cands, c)
          and cands[c]["deep_sleep_min"]["mae"] <= c0["deep_sleep_min"]["mae"]]
    if not ok:
        return "C0", None, "no other candidate fits the device without a worse deep-sleep MAE"
    best = max(ok, key=lambda c: cands[c]["macro_f1"])
    gain = cands[best]["macro_f1"] - c0["macro_f1"]
    return (best if gain >= 0.01 else "C0"), best, gain


INTERP_START, INTERP_END = "<!-- interpretation -->", "<!-- /interpretation -->"


def kept_interpretation(md):
    """The hand-written text between the interpretation markers of an earlier report, kept on regeneration."""
    if not md.exists():
        return ""
    pattern = re.escape(INTERP_START) + r"\n(.*?)" + re.escape(INTERP_END)
    m = re.search(pattern, md.read_text(encoding="utf-8"), re.S)
    return m.group(1).strip() if m else ""


def report_md(res, interpretation=""):
    main = res.get("78", {})
    folds = json.loads(FOLDS_FILE.read_text())
    out = ["# Model comparison C0–C3, C2b, C2c (REQ-ML-07)", "",
           "Generated by `scripts/model_comparison.py report` under the protocol in `docs/model-comparison.md`. "
           "C4 (the raw-EEG network) comes after the demo. No firmware change and no change to the deployed "
           "model before the demo (2026-12-04), whatever these results show.", ""]
    if main:
        n = next(iter(main.values()))
        out += [f"## Main table: {folds['sets']['78']['subjects']} subjects, {n['nights']} nights "
                "(Sleep Cassette, Fpz-Cz)", "",
                "Out-of-fold results over the 5 subject folds; neural candidates on their **int8** outputs, mean "
                "over 3 seeds. Deep sleep = N3 minutes per night against the experts, as in "
                "`scripts/stage_minutes_report.py`.", "", table(main), ""]
    if res.get("20"):
        out += ["## Continuity: the original 20 subjects (first night each)", "",
                "Same protocol and code on subjects 0–19, night 1 (the setup of `reports/sleep_model.md`: macro "
                "F1 0.707, with GroupKFold folds).", "", table(res["20"]), ""]
    if main and "C0" in main:
        win, best, gain = decide(main)
        c0 = main["C0"]
        lo, hi = c0["macro_f1_range"]
        noise = hi - lo
        if best is None:
            rule = f"**Decision rule: keep C0** ({gain})."
        else:
            within = abs(gain) <= max(noise, 0.005)
            rule = (f"**Decision rule: {'keep C0' if win == 'C0' else 'switch to ' + LABEL[win]}.** Best "
                    f"eligible candidate: {LABEL[best]}, macro F1 {main[best]['macro_f1']:.3f} vs C0 "
                    f"{c0['macro_f1']:.3f} ({gain:+.3f}; C0's seed range is {noise:.3f} wide"
                    + (", so the difference is within seed noise" if within else "") + "). "
                    + ("A gain under 0.01 macro F1 does not justify a firmware change." if win == "C0" else ""))
        out += ["## What this means", "", rule, "", INTERP_START, interpretation, INTERP_END, ""]
    out += ["## Protocol", "",
            f"- **Folds:** `reports/model_comparison_folds.json`: 5 folds by subject, seed {SEED} "
            "(`eegml.compare.subject_folds`), the same for every candidate; both nights of a subject stay in "
            "one fold.",
            "- **Causal:** inputs are each night's running mean/SD z-scores as deployed (REQ-FEAT-10), clipped "
            f"to ±{sm.INPUT_CLIP:g}; every candidate sees the current and past epochs only (the HMM is a "
            "forward pass).",
            "- **Tuning:** per outer fold, each setting is trained on the training subjects minus an inner "
            "validation fifth of them and scored by macro F1 on that fifth; the best setting is retrained on "
            "all training subjects. The test fold is never used for a choice.",
            "- **Neural training:** Adam 2e-3, dropout 0.2, early stopping on validation loss over 3 training "
            "subjects (best weights restored), as in `scripts/train_sleep_model.py`; C0 batch 128, patience 10; "
            f"C2 batch {C2_FIT['batch']}, patience {C2_FIT['patience']}. Seeds 241, 242, 243.",
            "- **int8:** full-integer post-training quantisation, per-tensor scales (as deployed), "
            "representative set of 1,000 epochs from the training subjects; no per-channel tensor in any model.",
            f"- **Device cost:** int8 size and arena from the `.tflite` (`arena_estimate`, 2× the estimate, as "
            f"for the deployed model); µs/epoch estimated by scaling the measured C0 time on the XIAO "
            f"({C0_US} µs for {C0_MACS:,} multiply-adds) by multiply-adds. LightGBM: bytes of a C export (int8 "
            f"thresholds on the quantised input, int16 leaves) and {TREE_NODE_US} µs per node step. REQ-ML-04 "
            "limits: 64 KB flash, 32 KB arena, 50 ms per epoch. Those laptop estimates are replaced by "
            "**measurements on the XIAO** (2026-11-28) wherever the board ran the model: arena used and µs per "
            "epoch from `firmware/model_bench` (8 real test inputs × 50 runs, "
            "`reports/xiao_model_bench_2026-11-28.txt`), and for C2b/C2c a whole held-out night with the state "
            "kept on the board (`firmware/step_replay`, `reports/xiao_step_replay_2026-11-28.txt`). The "
            "estimates were 4–15× too high (C0: 7,168 B estimated, 956 B used). A candidate fits only if the "
            "board also computes the laptop's int8 results: the windowed TCN (C2-10/C2-20) fits the budget "
            "but does not (its dilated convolutions are converted to SPACE_TO_BATCH/BATCH_TO_SPACE ops that "
            "TFLM computes differently); its streaming form C2b uses only FULLY_CONNECTED/CONCATENATION and "
            "matches exactly. The HMM step is not in the firmware yet (5×5 matrix, ~5 µs estimated).",
            ""]
    out += ["## Tuning budgets and chosen settings", ""]
    for c in [c for c in ORDER if c in main]:
        r = main[c]
        out.append(f"**{LABEL[c]}**: budget {len(r['budget']) if r.get('budget') else 1} setting(s)"
                   + (f": `{json.dumps(r['budget'])}`" if r.get("budget")
                      else " (fixed: hidden 32/16, inverse-sqrt class weights)") + ".")
        for f in r.get("folds") or []:
            ch = f.get("chosen", f.get("strength"))
            extra = f", best epochs {f['best_epochs']}" if f.get("best_epochs") else ""
            out.append(f"- fold {f['fold']}: `{json.dumps(ch)}`{extra}")
        if r.get("seconds"):
            out.append(f"- run time {r['seconds'] / 60:.0f} min")
        out.append("")
    return "\n".join(out) + "\n"


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["features", "folds", "run", "report"])
    ap.add_argument("candidate", nargs="?", choices=["C0", "C0-tuned", "C1", "C2-10", "C2-20", "C2b", "C2c",
                                                   "C1-C2b", "C1-C2c", "C3"])
    ap.add_argument("--set", default="78", choices=["78", "20"])
    ap.add_argument("--no-download", action="store_true", help="features: only nights already downloaded")
    a = ap.parse_args()
    if a.step == "features":
        return build_features(not a.no_download)
    if a.step == "folds":
        return make_folds()
    if a.step == "report":
        return report()
    d = load_set(a.set)
    log(f"set {a.set}: {len(d['keys'])} nights, {len(np.unique(d['subject']))} subjects, {len(d['y'])} epochs")
    {"C0": lambda: run_c0(d, a.set, False), "C0-tuned": lambda: run_c0(d, a.set, True),
     "C1": lambda: run_c1(d, a.set), "C2-10": lambda: run_c2(d, a.set, 10),
     "C2-20": lambda: run_c2(d, a.set, 20), "C3": lambda: run_c3(d, a.set),
     "C2b": lambda: run_seq("C2b", d, a.set), "C2c": lambda: run_seq("C2c", d, a.set),
     "C1-C2b": lambda: run_smooth(d, a.set, "C2b"),
     "C1-C2c": lambda: run_smooth(d, a.set, "C2c")}[a.candidate]()


if __name__ == "__main__":
    main()
