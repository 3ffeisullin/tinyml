"""Write reference vectors for checking the firmware against Python (REQ-FEAT-09).

A fixed synthetic 12 s signal (alpha, delta, a spindle burst, noise, 60 Hz hum,
DC offset and drift) goes through eegml; the raw samples, filter coefficients,
filtered samples and per-window features are saved as JSON (for tests) and as a
C header (for the firmware's on-device parity test). Also writes
firmware/eeg_node/eeg_config.h, the C copy of eegml/config.py that the node
firmware uses, and a copy of the vectors header next to the eeg_node sketch
(Arduino can't include files from outside the sketch folder).
    python scripts/export_test_vectors.py
"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from eegml import acquisition, config, filters  # noqa: E402
from eegml import slow_waves as sw  # noqa: E402
from eegml.features import FEATURE_NAMES, sliding_features  # noqa: E402

VERSION = 1
JSON_OUT = ROOT / "tests" / "vectors" / f"feature_vectors_v{VERSION}.json"
H_OUT = ROOT / "firmware" / "test_vectors" / f"feature_vectors_v{VERSION}.h"
NODE_DIR = ROOT / "firmware" / "eeg_node"
H_NODE_COPY = NODE_DIR / f"feature_vectors_v{VERSION}.h"
CONFIG_H = NODE_DIR / "eeg_config.h"


def make_signal(seconds: float = 12.0, fs: float = config.FS, seed: int = 635):
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * fs)) / fs
    x = (15 * np.sin(2 * np.pi * 10 * t)                      # alpha, uV
         + 8 * np.sin(2 * np.pi * 2 * t + 0.3)                 # delta
         + 6 * np.sin(2 * np.pi * 13 * t) * ((t > 5) & (t < 7))  # spindle burst
         + 4 * rng.standard_normal(len(t))                     # background
         + 20 * np.sin(2 * np.pi * 60 * t)                     # mains hum
         + 200 + 30 * t / seconds)                             # electrode offset + drift
    return x


def make_slow_wave_signal(fs: float = config.FS, seed: int = 1203):
    """Two 30 s epochs for the slow-wave check: large and small 0.5-2 Hz waves (well clear of the
    55 uV threshold), alpha, noise, DC offset."""
    rng = np.random.default_rng(seed)
    n = 2 * sw.EPOCH_N
    t = np.arange(n) / fs
    x = (60 * np.sin(2 * np.pi * 0.8 * t) * ((t > 3) & (t < 11))      # 120 uV p-p: counts
         + 15 * np.sin(2 * np.pi * 1.5 * t) * ((t > 14) & (t < 24))   # 30 uV p-p: too small
         + 45 * np.sin(2 * np.pi * 1.2 * t) * ((t > 34) & (t < 46))   # 90 uV p-p: counts
         + 40 * np.sin(2 * np.pi * 3.5 * t) * ((t > 48) & (t < 52))   # too fast
         + 5 * np.sin(2 * np.pi * 10 * t) + 3 * rng.standard_normal(n) + 200.0)
    return x


def rule_cases(n: int = 40, seed: int = 1204):
    """int8 softmax outputs (scale 1/256, zero point -128) and covered samples -> rule A2 stage."""
    rng = np.random.default_rng(seed)
    q, cov = [], []
    for i in range(n):
        p = rng.dirichlet(np.full(5, 0.6))
        if i % 2 == 0:                                   # half the cases on the N2/N3 boundary
            p = np.array([0.02, 0.03, 0.0, 0.0, 0.02]); m = rng.uniform(0.2, 0.8)
            p[2], p[3] = 0.93 * m, 0.93 * (1 - m)
        q.append(np.clip(np.round(p * 256 - 128), -128, 127).astype(int))
        cov.append(int(rng.integers(0, sw.EPOCH_N // 2)))
    q, cov = np.array(q), np.array(cov)
    return q, cov, sw.deep_rule(q, 1 / 256, -128, cov)


def build():
    raw = make_signal()
    sos = filters.design_sos()
    filt = filters.apply(raw, sos=sos)
    starts, feats = sliding_features(filt, raw)
    sw_raw = make_slow_wave_signal()
    sw_cov = sw.covered_samples(filters.apply(sw_raw, sos=sos), 2)
    rq, rcov, rstage = rule_cases()
    return {"sw_raw_uv": sw_raw.tolist(), "sw_covered": sw_cov.tolist(),
            "rule_q": rq.tolist(), "rule_covered": rcov.tolist(), "rule_stage": rstage.tolist(),
            "version": VERSION, "fs": config.FS, "win_s": config.WIN_S, "hop_s": config.HOP_S,
            "nfft": config.NFFT, "bands": config.BANDS, "feature_names": FEATURE_NAMES,
            "sos": sos.tolist(), "raw_uv": raw.tolist(), "filtered_uv": filt.tolist(),
            "window_starts": starts.tolist(), "features": feats.tolist()}


def flit(v) -> str:
    """A valid C float literal: '1.0f', not '1f' (which doesn't compile)."""
    s = f"{float(v):.9g}"
    if not any(c in s for c in ".eEn"):
        s += ".0"
    return s + "f"


def carr(name, data, ctype="float"):
    lit = flit if ctype == "float" else (lambda v: repr(float(v)))  # double: full precision
    vals = ",".join(lit(v) for v in np.ravel(data))
    return f"static const {ctype} {name}[{np.size(data)}] = {{{vals}}};\n"


def cint(name, data, ctype):
    vals = ",".join(str(int(v)) for v in np.ravel(data))
    return f"static const {ctype} {name}[{np.size(data)}] = {{{vals}}};\n"


def config_header() -> str:
    """eegml/config.py as C constants (REQ-FEAT-01..04): the firmware's only source of these values."""
    from eegml.features import FEATURE_NAMES as names
    sos60 = filters.design_sos(config.FilterSpec(line_freq=60.0))
    sos50 = filters.design_sos(config.FilterSpec(line_freq=50.0))
    lines = ["// Generated by scripts/export_test_vectors.py from eegml/config.py - do not edit.",
             "#pragma once", "",
             f"#define EEG_FS {flit(config.FS)}",
             f"#define EEG_WIN {int(round(config.WIN_S * config.FS))}",
             f"#define EEG_HOP {int(round(config.HOP_S * config.FS))}",
             f"#define EEG_NFFT {config.NFFT}",
             f"#define EEG_EPOCH {int(round(config.EPOCH_S * config.FS))}",
             f"#define EEG_EPS {flit(config.EPS)}",
             f"#define EEG_LINE_HALF_WIDTH {flit(config.LINE_BAND_HALF_WIDTH)}",
             f"#define EEG_TOTAL_LO {flit(config.TOTAL_BAND[0])}",
             f"#define EEG_TOTAL_HI {flit(config.TOTAL_BAND[1])}",
             f"#define EEG_N_BANDS {len(config.BANDS)}",
             f"#define EEG_N_FEATURES {len(names)}",
             "// Bands, half-open [lo, hi) Hz: " + ", ".join(config.BANDS),
             "static const float EEG_BAND_LO[EEG_N_BANDS] = {" + ", ".join(flit(lo) for lo, _ in config.BANDS.values()) + "};",
             "static const float EEG_BAND_HI[EEG_N_BANDS] = {" + ", ".join(flit(hi) for _, hi in config.BANDS.values()) + "};",
             "// Window feature order: " + ", ".join(names),
             "// ADS1115 front end (REQ-HW-02/03, REQ-ACQ-01/02); config words from eegml/acquisition.py.",
             f"#define EEG_ADC_I2C_ADDR 0x{config.ADC_I2C_ADDR:02X}",
             f"#define EEG_ADC_I2C_HZ {config.ADC_I2C_HZ}",
             f"#define EEG_ADC_SPS {config.ADC_SPS}",
             f"#define EEG_ADC_CONFIG_DIFF 0x{acquisition.CONFIG_DIFF:04X}  // A0-A1, +-{config.ADC_PGA_FS_V:g} V, {config.ADC_SPS} SPS, RDY",
             f"#define EEG_ADC_CONFIG_SINGLE 0x{acquisition.CONFIG_SINGLE:04X}  // A0-GND, +-{config.ADC_FALLBACK_PGA_FS_V:g} V (fallback)",
             f"#define EEG_ADC_LSB_UV_DIFF {flit(acquisition.lsb_uv(config.ADC_PGA_FS_V))}",
             f"#define EEG_ADC_LSB_UV_SINGLE {flit(acquisition.lsb_uv(config.ADC_FALLBACK_PGA_FS_V))}",
             f"#define EEG_PILL_GAIN {flit(config.PILL_GAIN)}  // PLACEHOLDER until bench calibration (REQ-ACQ-01)",
             "// Filter chain (b0, b1, b2, a0, a1, a2 per section): notches, high-pass, low-pass.",
             "// Double precision: float32 coefficients and state put skew out of tolerance on the board",
             "// (the 0.5 Hz high-pass poles sit close to the unit circle). Found in task 6, 2026-11-21.",
             f"#define EEG_N_SOS_60 {len(sos60)}",
             carr("EEG_SOS_60", sos60, "double").rstrip(),
             f"#define EEG_N_SOS_50 {len(sos50)}",
             carr("EEG_SOS_50", sos50, "double").rstrip(),
             "// Slow waves and deep-sleep rule A2 (REQ-FEAT-12 partial; eegml/slow_waves.py). Low-pass of the",
             "// device-filtered samples (float32) in double; waves between downward zero crossings.",
             carr("EEG_SW_SOS", sw.slow_wave_sos()[0], "double").rstrip(),
             f"#define EEG_SW_MIN_N {sw.SW_MIN_N}",
             f"#define EEG_SW_MAX_N {sw.SW_MAX_N}",
             f"#define EEG_SW_THRESHOLD_UV {config.SW_THRESHOLD_UV!r}",
             f"#define EEG_DEEP_COVERAGE {config.DEEP_RULE_COVERAGE!r}",
             f"#define EEG_DEEP_BETA {config.DEEP_RULE_BETA!r}",
             f"#define EEG_DEEP_THETA {config.DEEP_RULE_THETA!r}",
             f"#define EEG_DEEP_EPS_P {config.DEEP_RULE_EPS_P!r}",
             f"#define EEG_DEEP_N2 {config.DEEP_RULE_N2}",
             f"#define EEG_DEEP_N3 {config.DEEP_RULE_N3}", ""]
    return "\n".join(lines)


def main():
    v = build()
    JSON_OUT.parent.mkdir(parents=True, exist_ok=True)
    JSON_OUT.write_text(json.dumps(v))
    H_OUT.parent.mkdir(parents=True, exist_ok=True)
    feats = np.array(v["features"])
    h = ["// Generated by scripts/export_test_vectors.py - do not edit.\n#pragma once\n",
         f"#define TV_VERSION {VERSION}\n#define TV_FS {flit(v['fs'])}\n",
         f"#define TV_N_SAMPLES {len(v['raw_uv'])}\n#define TV_N_SOS {len(v['sos'])}\n",
         f"#define TV_N_WINDOWS {feats.shape[0]}\n#define TV_N_FEATURES {feats.shape[1]}\n",
         "// Feature order: " + ", ".join(FEATURE_NAMES) + "\n",
         carr("tv_sos", v["sos"]), carr("tv_raw_uv", v["raw_uv"]),
         carr("tv_filtered_uv", v["filtered_uv"]), carr("tv_features", feats),
         "// Slow-wave check: raw samples (60 Hz chain), covered samples per epoch; rule A2 cases.\n",
         f"#define TV_SW_N_SAMPLES {len(v['sw_raw_uv'])}\n#define TV_SW_N_EPOCHS {len(v['sw_covered'])}\n",
         carr("tv_sw_raw_uv", v["sw_raw_uv"]),
         cint("tv_sw_covered", v["sw_covered"], "int32_t"),
         f"#define TV_RULE_N {len(v['rule_stage'])}\n#define TV_RULE_SCALE (1.0f / 256.0f)\n#define TV_RULE_ZP (-128)\n",
         cint("tv_rule_q", v["rule_q"], "int8_t"),
         cint("tv_rule_covered", v["rule_covered"], "int32_t"),
         cint("tv_rule_stage", v["rule_stage"], "int8_t")]
    H_OUT.write_text("".join(h))
    NODE_DIR.mkdir(parents=True, exist_ok=True)
    H_NODE_COPY.write_text("".join(h))
    CONFIG_H.write_text(config_header())
    print(f"wrote {JSON_OUT.relative_to(ROOT)} and {H_OUT.relative_to(ROOT)}: "
          f"{len(v['raw_uv'])} samples, {feats.shape[0]} windows x {feats.shape[1]} features")


if __name__ == "__main__":
    main()
