"""Helpers for the model comparison (REQ-ML-07, docs/model-comparison.md).

Offline only: nothing here is on the deployed path (eegml.sleep_model is).
  * subject_folds: seeded K-fold split by subject, the same for every candidate;
  * transition_matrix / hmm_forward: causal stage-transition smoothing (candidate C1);
  * context_index: causal windows of the last L epochs of one night (candidate C2);
  * to_int8_per_tensor: int8 conversion with per-tensor scales for every layer type
    (the XIAO's TFLM build needs per-tensor weights, see eegml.sleep_model.to_int8).
"""
import numpy as np


def subject_folds(subjects, k: int = 5, seed: int = 241) -> list:
    """Shuffle the subjects with a seeded RNG and deal them into k folds (sizes differ by at most 1).

    Returns a list of k sorted lists of subject IDs.
    """
    subj = np.array(sorted(set(int(s) for s in subjects)))
    if k < 2 or k > len(subj):
        raise ValueError(f"need 2 <= k <= {len(subj)} subjects, got k={k}")
    perm = np.random.default_rng(seed).permutation(subj)
    return [sorted(perm[i::k].tolist()) for i in range(k)]


def transition_matrix(label_seqs, n_classes: int = 5, pseudo: float = 1.0) -> np.ndarray:
    """Row-stochastic A[i, j] = P(stage j at t | stage i at t-1), counted within each night.

    label_seqs: iterable of 1-D label arrays, one per night in time order (transitions never
    cross nights). pseudo: count added to every cell so no transition has probability 0.
    """
    c = np.full((n_classes, n_classes), float(pseudo))
    for y in label_seqs:
        y = np.asarray(y, int)
        np.add.at(c, (y[:-1], y[1:]), 1.0)
    return c / c.sum(1, keepdims=True)


def hmm_forward(probs: np.ndarray, A: np.ndarray, strength: float = 1.0, eps: float = 1e-6) -> np.ndarray:
    """Causal HMM forward pass over one night's per-epoch class probabilities.

    belief_t is proportional to probs_t * (A^T belief_{t-1}) ** strength; belief_0 = probs_0.
    strength 0 returns the inputs (renormalised); 1 is the plain forward filter that treats the
    net's probabilities as emission scores. Uses epochs 0..t only, never future ones.
    Returns the beliefs [n, n_classes]; argmax(1) gives the smoothed stages.
    """
    p = np.maximum(np.asarray(probs, dtype=np.float64), eps)
    out = np.empty_like(p)
    b = p[0] / p[0].sum() if len(p) else None
    for t in range(len(p)):
        if t:
            b = p[t] * (A.T @ b) ** strength
            b /= b.sum()
        out[t] = b
    return out


def context_index(n: int, length: int, start: int = 0) -> np.ndarray:
    """Indices [n, length] of the last `length` epochs of one night, oldest first, newest (t) last.

    Before the start of the night the window repeats epoch 0, as eegml.sleep_model.stack_neighbours
    does. `start` offsets the indices into a larger array that holds several nights.
    """
    t = np.arange(n)[:, None] - np.arange(length - 1, -1, -1)[None, :]
    return np.maximum(t, 0) + start


def to_int8_per_tensor(model, representative: np.ndarray) -> bytes:
    """Full-integer int8 conversion (int8 in/out) with per-tensor scales for dense and conv layers."""
    import tensorflow as tf
    conv = tf.lite.TFLiteConverter.from_keras_model(model)
    conv.optimizations = [tf.lite.Optimize.DEFAULT]
    rep = np.asarray(representative, dtype=np.float32)
    conv.representative_dataset = lambda: ([r[None]] for r in rep)
    conv.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
    conv.inference_input_type = tf.int8
    conv.inference_output_type = tf.int8
    conv._experimental_disable_per_channel = True
    conv._experimental_disable_per_channel_quantization_for_dense_layers = True
    return conv.convert()
