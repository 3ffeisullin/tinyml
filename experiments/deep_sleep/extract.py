"""Slow-wave/spindle features for every cached Sleep Cassette night (no download).

Same device signal as the PR #19 feature cache (eegml.sleep_edf.device_segment, 250 Hz, device
filter chain with 50 Hz notch), so rows line up with data/cache/sleep_edf/*.npz; checked per night.
Writes git-ignored data/cache/deep_sleep/<same name>.npz with feats[n, 5] (sw_features.FEATURE_NAMES).

    .\\venv\\Scripts\\python.exe -m experiments.deep_sleep.extract
"""
import time
import warnings
from pathlib import Path

import numpy as np

from eegml import filters
from eegml.config import FilterSpec
from eegml.sleep_edf import cached_night, device_segment

from . import sw_features as swf
from .common import CACHE, DS_CACHE, SC_SUBJECTS, cache_name


def load_fpz(subject, night):
    import mne
    psg, hyp = cached_night(subject, night)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        raw = mne.io.read_raw_edf(psg, include=["EEG Fpz-Cz"], preload=True, verbose=False)
    x = raw.get_data()[0] * 1e6
    t0 = raw.first_time
    anns = [{"onset": a["onset"] - t0, "duration": a["duration"], "description": a["description"]}
            for a in mne.read_annotations(hyp)]
    return x, raw.info["sfreq"], anns


def night_features(x_uv, fs_in, anns):
    seg, offsets, y, _ = device_segment(x_uv, fs_in, anns)
    filt = filters.apply(seg, FilterSpec(line_freq=50.0))
    return swf.epoch_features(filt, offsets), y


def main():
    DS_CACHE.mkdir(parents=True, exist_ok=True)
    for s in SC_SUBJECTS:
        for night in (1, 2):
            name = cache_name(s, night)
            ref, out = CACHE / name, DS_CACHE / name
            if out.exists() or not ref.exists():
                continue
            t = time.time()
            y_ref = np.load(ref)["y"]
            f, y = night_features(*load_fpz(s, night))
            if len(y) != len(y_ref) or not np.array_equal(y, y_ref):
                # PR #19 dropped NaN rows; those only occur where an epoch has no full window
                raise SystemExit(f"SC{s:02d} night {night}: labels differ from the PR #19 cache "
                                 f"({len(y)} vs {len(y_ref)})")
            np.savez(out, feats=f.astype(np.float32), y=y)
            print(f"{time.strftime('%H:%M:%S')} SC{s:02d} n{night}: {len(y)} epochs, "
                  f"N3 sw_frac_75 mean {f[y == 3, 2].mean() if (y == 3).any() else float('nan'):.2f}, "
                  f"{time.time() - t:.0f} s", flush=True)


if __name__ == "__main__":
    main()
