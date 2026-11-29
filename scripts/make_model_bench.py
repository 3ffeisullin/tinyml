"""Device bench for the model-comparison candidates (REQ-ML-07, REQ-ML-04): writes
firmware/model_bench/bench_models.h for firmware/model_bench/model_bench.ino.

For every candidate architecture it embeds an int8 .tflite, 8 int8 test inputs taken from real
Sleep-EDF epochs of fold 0's test subjects, and the outputs the laptop's TFLite interpreter gives
for them. The sketch runs each model on the XIAO and prints, per model: arena used, µs per
inference, and how many outputs match the laptop exactly (max difference in int8 steps).

What it measures is the device cost (arena, time, op support) and kernel parity. The weights come
from a short training run on fold 0 (accuracy is not what this checks; the comparison does that);
cost depends only on the architecture. The deployed model (firmware/eeg_node/sleep_model.h) is
included unchanged as the reference that was measured on 2026-11-21 (956 bytes, 224 µs).

    .\\venv\\Scripts\\python.exe scripts\\make_model_bench.py
"""
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
import model_comparison as mc  # noqa: E402
from eegml import sleep_model as sm  # noqa: E402

OUT = ROOT / "firmware" / "model_bench" / "bench_models.h"
N_VEC = 8
QUICK = {"max_epochs": 4, "patience": 2}


def deployed_tflite() -> bytes:
    txt = (ROOT / "firmware" / "eeg_node" / "sleep_model.h").read_text()
    body = re.search(r"g_sleep_model\[\] = \{(.*?)\};", txt, re.S).group(1)
    return bytes(int(v) for v in body.replace("\n", "").split(",") if v.strip())


def run_tflite(tfl, inputs):
    """inputs: list (per subgraph input, in interpreter order) of int8 arrays [N_VEC, ...]."""
    import tensorflow as tf
    it = tf.lite.Interpreter(model_content=tfl)
    it.allocate_tensors()
    ins, outs = it.get_input_details(), it.get_output_details()
    res = [[] for _ in outs]
    for v in range(N_VEC):
        for d, x in zip(ins, inputs):
            it.set_tensor(d["index"], x[v].reshape(d["shape"]))
        it.invoke()
        for j, o in enumerate(outs):
            res[j].append(it.get_tensor(o["index"]).ravel().copy())
    return [np.stack(r) for r in res]


def quantise_for(tfl, floats):
    """Quantise float inputs (interpreter order) with each input's own scale."""
    import tensorflow as tf
    it = tf.lite.Interpreter(model_content=tfl)
    out = []
    for d, x in zip(it.get_input_details(), floats):
        sc, zp = d["quantization"]
        out.append(np.clip(np.round(x / sc + zp), -128, 127).astype(np.int8))
    return out


def dense_like(name, tfl, X):
    return name, tfl, quantise_for(tfl, [X])


def step_vectors(kind, ks, info, reps, tfl, d, te):
    """Real int8 step inputs (state included), recorded while the int8 model runs through a test night
    with its state fed back; returned per input in interpreter order."""
    q = mc.Int8Step(tfl, ks, info["names"], reps)
    det = q.it.get_input_details()
    pos = {idx: n for n, (idx, _, _) in enumerate(q.inp)}
    rec = []

    def step(ins):
        qi = [np.clip(np.round(v / sc + zp), -128, 127).astype(np.int8) for (_, sc, zp), v in zip(q.inp, ins)]
        rec.append([qi[pos[x["index"]]] for x in det])
        return q(ins)
    s, _ = mc.night_spans(d, te)[0]
    mc.run_night(kind, info, d["z30"][s:s + 40], step)
    pick = rec[20:20 + N_VEC]  # past the start of the night, so the state is not all zeros
    return [np.stack([p[j] for p in pick]) for j in range(len(pick[0]))]


def build_models():
    d = mc.load_set("78")
    k, tr, te, itr, iv = mc.splits(d, "78")[0]
    rng = np.random.default_rng(0)
    vec_rows = te[rng.choice(len(te), N_VEC, replace=False)]
    models = [dense_like("C0 deployed (eeg_node)", deployed_tflite(), d["x90"][vec_rows])]
    x90 = lambda rows: d["x90"][rows]  # noqa: E731
    for hidden in [(64, 32)]:
        m, _ = mc.fit_net(lambda: sm.build_model(hidden=hidden), x90, d, tr, mc.SEED, "inv-sqrt", **QUICK)
        _, _, tfl = mc.int8_eval(m, x90, d, tr, te[:10], mc.SEED)
        models.append(dense_like(f"C0-tuned {hidden[0]}/{hidden[1]}", tfl, d["x90"][vec_rows]))
    for length in (10, 20):
        pos = np.arange(len(d["y"])) - d["start"]
        idx = np.maximum(pos[:, None] - np.arange(length - 1, -1, -1)[None, :], 0) + d["start"][:, None]
        X = lambda rows, idx=idx: d["z30"][idx[rows]]  # noqa: E731
        m, _ = mc.fit_net(lambda: mc.build_tcn(length, 32), X, d, tr, mc.SEED, "inv-sqrt",
                          batch=512, **QUICK)
        _, _, tfl = mc.int8_eval(m, X, d, tr, te[:10], mc.SEED)
        models.append(dense_like(f"C2 TCN {length} epochs, 32 filters", tfl, X(vec_rows)))
    mc.SEQ_FIT = {"batch": 32, "patience": 1, "max_epochs": 2}
    for kind, sizes in (("C2b", [16, 32]), ("C2c", [16, 32, 48])):
        for size in sizes:
            st = {"filters": size, "cw": "inv-sqrt"} if kind == "C2b" else {"units": size, "cw": "inv-sqrt"}
            m, _ = mc.fit_seq(kind, st, d, tr, mc.SEED)
            ks, info = mc.step_model(kind, m)
            reps = mc.step_reps(kind, info, ks, d, tr, np.random.default_rng(mc.SEED))
            tfl = mc.step_int8(ks, reps)
            label = (f"C2b streaming TCN step, {size} filters" if kind == "C2b"
                     else f"C2c GRU step, {size} units")
            models.append((label, tfl, step_vectors(kind, ks, info, reps, tfl, d, te)))
    return models


def carr(name, ctype, vals, align=False):
    vals = [str(int(v)) for v in np.asarray(vals).ravel()]
    body = ",\n  ".join(",".join(vals[i:i + 32]) for i in range(0, len(vals), 32))
    return f"{'alignas(16) ' if align else ''}static const {ctype} {name}[] = {{\n  {body}\n}};\n"


def header(models) -> str:
    import tensorflow as tf
    out = ["// Generated by scripts/make_model_bench.py -- do not edit", "#pragma once", "#include <stdint.h>",
           "", "struct BenchModel {", "  const char *name; const unsigned char *model; unsigned int model_len;",
           "  int n_in; const int *in_len; int n_out; const int *out_len; int n_vec;",
           "  const int8_t *in_data; const int8_t *out_data;  // per vector: all inputs (outputs) in order",
           "};", f"#define BENCH_N_VEC {N_VEC}", ""]
    entries = []
    for i, (name, tfl, ins) in enumerate(models):
        if sm.per_channel_tensors(tfl):
            sys.exit(f"Error: per-channel tensors in {name}")
        outs = run_tflite(tfl, ins)
        it = tf.lite.Interpreter(model_content=tfl)
        ops = sorted({o["op_name"] for o in it._get_ops_details()})
        in_len = [int(np.prod(x.shape[1:])) for x in ins]
        out_len = [int(o.shape[1]) for o in outs]
        in_data = np.concatenate([np.concatenate([x[v].ravel() for x in ins]) for v in range(N_VEC)])
        out_data = np.concatenate([np.concatenate([o[v] for o in outs]) for v in range(N_VEC)])
        out += [f"// {name}: {len(tfl)} bytes, ops {', '.join(ops)}",
                carr(f"m{i}_model", "unsigned char", np.frombuffer(tfl, np.uint8), align=True),
                carr(f"m{i}_in_len", "int", in_len), carr(f"m{i}_out_len", "int", out_len),
                carr(f"m{i}_in", "int8_t", in_data), carr(f"m{i}_out", "int8_t", out_data)]
        entries.append(f'  {{"{name}", m{i}_model, sizeof(m{i}_model), {len(in_len)}, m{i}_in_len, '
                       f'{len(out_len)}, m{i}_out_len, {N_VEC}, m{i}_in, m{i}_out}},')
        print(f"{name}: {len(tfl):,} bytes, inputs {in_len}, outputs {out_len}, ops {ops}")
    out += ["static const BenchModel BENCH_MODELS[] = {", *entries, "};",
            f"static const int BENCH_N_MODELS = {len(models)};", ""]
    return "\n".join(out)


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(header(build_models()), encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
