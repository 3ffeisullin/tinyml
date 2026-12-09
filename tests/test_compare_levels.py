"""scripts/compare_levels.py on invented values (never data/)."""
import importlib.util
from pathlib import Path

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location(
    "compare_levels", Path(__file__).resolve().parents[1] / "scripts" / "compare_levels.py")
cl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cl)


def test_amplitude_convention():
    # A sine of amplitude A in one band gives window power 128 * A^2 (docs/bringup.md step 5)
    p = np.full((4, 6), 1e-6)
    p[:, 2] = 128 * 5.0 ** 2
    lv = cl.levels_from_powers(p)
    assert lv["amp_alpha"] == pytest.approx(5.0)
    assert lv["rel_alpha"] == pytest.approx(1.0, abs=1e-6)


def test_relative_power_uses_delta_to_beta():
    p = np.array([[4.0, 2.0, 1.0, 1.0, 2.0, 100.0]])   # gamma is outside the 0.5-30 Hz total
    lv = cl.levels_from_powers(p)
    assert lv["rel_delta"] == pytest.approx(0.4)
    assert sum(lv[f"rel_{b}"] for b in cl.REL_BANDS) == pytest.approx(1.0)


def test_percentile_rank():
    q = list(range(1, 100))                # distribution whose k-th percentile is k
    assert cl.percentile_rank(50, q) == pytest.approx(50)
    assert cl.percentile_rank(-5, q) == 0.5
    assert cl.percentile_rank(500, q) == 99.5


def test_block_levels_calibration_and_blink_drop(tmp_path):
    # board windows: alpha 2.28 board µV (= 2.0 µV true at factor 1.14); one blink window dropped
    amp_board = 2.0 * 1.14
    lines = ["OK LIVE ADC"]
    for i in range(10):
        logp = [np.log10(128 * 1.0)] * 6
        logp[2] = np.log10(128 * amp_board ** 2)
        ptp = 900.0 if i == 3 else 80.0
        lines.append(f"{1000.0 + i:.3f} W {2.0 * i:.0f} " + " ".join(f"{v:.3f}" for v in logp) + f" 0.1 {ptp} 0.001 0.000")
    f = tmp_path / "log.txt"
    f.write_text("\n".join(lines) + "\n", encoding="utf-8")
    w = cl.read_windows(f)
    assert w.shape == (10, 11)
    lv, n_keep, n_all = cl.block_levels(w, 0, 18, cl.DEFAULT_FACTORS, blink_uv=200)
    assert (n_keep, n_all) == (9, 10)
    assert lv["amp_alpha"] == pytest.approx(2.0, rel=1e-3)
    assert lv["ptp_max"] == pytest.approx(900 / 1.14)
