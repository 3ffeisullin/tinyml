"""Tests for eegml.compare (model comparison helpers, REQ-ML-07)."""
import numpy as np
import pytest

from eegml.compare import context_index, hmm_forward, subject_folds, transition_matrix
from eegml.sleep_model import stack_neighbours


def test_subject_folds_partition_and_seeded():
    subj = [s for s in range(83) if s not in (39, 68, 69, 78, 79)]
    f = subject_folds(subj, 5, seed=1)
    assert sorted(sum(f, [])) == subj
    assert {len(x) for x in f} <= {15, 16}
    assert f == subject_folds(subj, 5, seed=1)
    assert f != subject_folds(subj, 5, seed=2)


def test_subject_folds_rejects_bad_k():
    with pytest.raises(ValueError):
        subject_folds([0, 1], 3)


def test_transition_matrix_counts_within_nights_only():
    A = transition_matrix([np.array([0, 0, 1]), np.array([2, 2])], n_classes=3, pseudo=0.0)
    # 0->0, 0->1 from night 1; 2->2 from night 2; no 1->2 across the nights
    assert np.allclose(A[0], [0.5, 0.5, 0.0])
    assert np.allclose(A[2], [0.0, 0.0, 1.0])
    assert np.allclose(transition_matrix([np.array([0, 1])], 3).sum(1), 1)


def test_hmm_forward_strength_zero_is_identity():
    p = np.random.default_rng(0).dirichlet(np.ones(5), 50)
    A = transition_matrix([np.random.default_rng(1).integers(0, 5, 200)])
    assert np.allclose(hmm_forward(p, A, 0.0), p / p.sum(1, keepdims=True), atol=1e-5)


def test_hmm_forward_is_causal_and_smooths():
    A = np.array([[0.98, 0.02], [0.02, 0.98]])
    p = np.array([[0.9, 0.1]] * 5 + [[0.4, 0.6]] + [[0.9, 0.1]] * 5)
    b = hmm_forward(p, A, 1.0)
    assert (b.argmax(1) == 0).all()  # one weak contrary epoch is smoothed away
    # changing a future epoch never changes earlier beliefs
    q = p.copy(); q[8] = [0.01, 0.99]
    assert np.allclose(hmm_forward(q, A, 1.0)[:8], b[:8])


def test_context_index_matches_stack_neighbours():
    x = np.arange(12.0).reshape(6, 2)
    idx = context_index(6, 3)
    # newest last; stack_neighbours puts t first, then t-1, t-2
    win = x[idx]  # [6, 3, 2]
    assert np.array_equal(win[:, ::-1].reshape(6, -1), stack_neighbours(x, 2))
    assert np.array_equal(context_index(3, 2, start=10), [[10, 10], [10, 11], [11, 12]])


def test_sequence_chunks_score_every_epoch_once_with_context():
    from eegml.compare import sequence_chunks
    idx, w = sequence_chunks([10, 7], length=6, burn_in=2)
    scored = idx[w > 0]
    assert sorted(scored.tolist()) == list(range(17))  # each epoch of both nights scored exactly once
    for r, wt in zip(idx, w):
        nights = {0 if i < 10 else 1 for i in r}
        assert len(nights) == 1  # a chunk never crosses nights
        assert (np.diff(r[wt > 0]) == 1).all()
    # the second chunk of night 0 starts 2 epochs early, unscored
    assert idx[1][:2].tolist() == [4, 5] and w[1][:2].tolist() == [0, 0]
    import pytest as _p
    with _p.raises(ValueError):
        sequence_chunks([5], length=4, burn_in=4)


def test_tcn_taps():
    from eegml.compare import tcn_taps
    assert tcn_taps([1, 2, 4]) == [[2, 1, 0], [4, 2, 0], [8, 4, 0]]
