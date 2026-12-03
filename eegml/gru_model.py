"""Int8 GRU step model (C2c, REQ-ML-07) run exactly as firmware/eeg_node runs it (Stage 2 stretch).

One Invoke per 30 s epoch with two inputs, the epoch's 30 running-standardised features (z, clipped as
eegml.sleep_model) and the hidden vector h, and two outputs, the stage probabilities and the new h.
The firmware quantises inputs in float32 (x / scale + zero_point, round half to even, clamp), dequantises
the new h to float32 and feeds it back; h starts at zero at the start of every session (night).
Inputs and outputs are matched by the step model's signature names (s0_x, s1_h; output_0, output_1).
"""
import numpy as np

from . import sleep_model as sm

INPUT_NAMES = ("s0_x", "s1_h")


def quantise(x, scale: float, zero_point: int) -> np.ndarray:
    """As eeg::quantise_input: float32 x / scale + zero_point, round half to even, clamp to int8."""
    v = np.asarray(x, np.float32) / np.float32(scale) + np.float32(zero_point)
    return np.clip(np.rint(v), -128, 127).astype(np.int8)


def dequantise(q, scale: float, zero_point: int) -> np.ndarray:
    return (np.asarray(q, np.float32) - np.float32(zero_point)) * np.float32(scale)


class Int8Gru:
    def __init__(self, tflite: bytes):
        import tensorflow as tf
        self.it = tf.lite.Interpreter(model_content=tflite)
        self.it.allocate_tensors()
        sig = self.it._get_full_signature_list()["serving_default"]
        det = {d["index"]: d for d in self.it.get_input_details()}
        odet = {d["index"]: d for d in self.it.get_output_details()}
        self.x_in, self.h_in = (det[sig["inputs"][n]] for n in INPUT_NAMES)
        self.p_out, self.h_out = (odet[sig["outputs"][f"output_{j}"]] for j in range(2))
        self.units = int(self.h_in["shape"][-1])
        self.n_features = int(self.x_in["shape"][-1])
        # tensor index -> role, for the firmware's lookup by tensor index
        self.in_roles = {self.x_in["index"]: 0, self.h_in["index"]: 1}
        self.out_roles = {self.p_out["index"]: 0, self.h_out["index"]: 1}

    def step(self, z, h):
        """One epoch: returns (int8 stage outputs [5], new float32 h)."""
        for d, v in ((self.x_in, z), (self.h_in, h)):
            sc, zp = d["quantization"]
            self.it.set_tensor(d["index"], quantise(v, sc, zp)[None])
        self.it.invoke()
        q = self.it.get_tensor(self.p_out["index"])[0].copy()
        sc, zp = self.h_out["quantization"]
        return q, dequantise(self.it.get_tensor(self.h_out["index"])[0], sc, zp)

    def run_night(self, z: np.ndarray):
        """int8 stage outputs [n, 5] for one night of standardised features, h reset to zero at its start."""
        h = np.zeros(self.units, np.float32)
        out = np.empty((len(z), 5), np.int8)
        for t, row in enumerate(np.asarray(z, np.float32)):
            out[t], h = self.step(row, h)
        return out

    @property
    def out_scale(self):
        return float(self.p_out["quantization"][0])

    @property
    def out_zero(self):
        return int(self.p_out["quantization"][1])


def night_input(epoch_features: np.ndarray) -> np.ndarray:
    """The GRU's per-epoch input as the device computes it: running standardisation, clipped (REQ-FEAT-10)."""
    z = sm.running_standardise(epoch_features)
    return np.clip(z, -sm.INPUT_CLIP, sm.INPUT_CLIP).astype(np.float32)
