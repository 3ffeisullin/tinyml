// Raw samples -> 30 s epoch features -> sleep-model input, on the device (task 6b).
//
// Mirrors the Python reference step by step:
//   EpochFeatures   eegml.sleep_edf.device_epoch_features + eegml.epochs.epoch_features
//                   (REQ-FEAT-06): filter every sample; one window every EEG_HOP samples;
//                   the 29 windows that lie fully inside a 30 s epoch are summarised as the
//                   mean and population SD of logp_*, rel_*, skew, kurtosis (14 each), plus
//                   max peak-to-peak and mean mains ratio = 30 features.
//   ModelInput      eegml.sleep_model.running_standardise + model_input (REQ-FEAT-10):
//                   Welford mean / population SD per feature; the first SLEEP_MODEL_WARMUP_EPOCHS
//                   epochs are held back and emitted together once the warm-up completes; then
//                   z = clip((x - mean) / max(sd, floor)), input = [z_t, z_t-1, z_t-2], where the
//                   missing earlier epochs at the start repeat epoch 0.
//   SlowWaveTracker eegml.slow_waves.covered_samples (REQ-FEAT-12 partial): slow-wave samples per epoch
//                   for the deep-sleep rule A2 (deep_rule), applied to the int8 model output.
// Epochs are counted from the first sample pushed after begin(); the caller aligns them.
#pragma once
#include <math.h>
#include <string.h>

#include "eeg_config.h"
#include "eeg_features.h"
#include "sleep_model.h"

namespace eeg {

constexpr int kSummarised = 2 * EEG_N_BANDS + 2;              // logp x6, rel x6, skew, kurtosis
constexpr int kEpochFeatures = 2 * kSummarised + 2;          // 30
constexpr int kWindowsPerEpoch = (EEG_EPOCH - EEG_WIN) / EEG_HOP + 1;  // 29
static_assert(kEpochFeatures == SLEEP_MODEL_N_FEATURES, "epoch features differ from the model input");
static_assert(SLEEP_MODEL_N_INPUT == kEpochFeatures * (SLEEP_MODEL_NEIGHBOURS + 1), "model input layout");

// Window feature index of each summarised feature, in eegml.epochs.SUMMARISED order.
inline int summarised_index(int i) {
  return i < 2 * EEG_N_BANDS ? F_LOGP + i : (i == 2 * EEG_N_BANDS ? F_SKEW : F_KURT);
}

// Slow waves for the deep-sleep rule A2 (eegml/slow_waves.py, REQ-FEAT-12 partial). Fed every
// device-filtered sample (float, as kept in filt_); one low-pass biquad in double (transposed direct
// form II, as BiquadCascade); a wave runs from one downward zero crossing to the next and counts if it
// lasts EEG_SW_MIN_N..EEG_SW_MAX_N samples with peak-to-peak > EEG_SW_THRESHOLD_UV. Its length is
// credited to the epoch of the closing crossing (integer sample counts, no look-ahead).
class SlowWaveTracker {
 public:
  void init() {
    const double* r = EEG_SW_SOS;
    b0_ = r[0] / r[3]; b1_ = r[1] / r[3]; b2_ = r[2] / r[3]; a1_ = r[4] / r[3]; a2_ = r[5] / r[3];
    reset();
  }
  void reset() { z1_ = z2_ = 0; prev_nonneg_ = false; start_ = -1; hi_ = lo_ = 0; covered_ = 0; }

  // n: index of this sample in the session (0-based).
  void push(float filt, long n) {
    const double x = filt;
    const double y = b0_ * x + z1_;
    z1_ = b1_ * x - a1_ * y + z2_;
    z2_ = b2_ * x - a2_ * y;
    if (prev_nonneg_ && y < 0) {  // downward zero crossing closes the open wave
      if (start_ >= 0) {
        const long len = n - start_;
        if (len >= EEG_SW_MIN_N && len <= EEG_SW_MAX_N && hi_ - lo_ > EEG_SW_THRESHOLD_UV) covered_ += len;
      }
      start_ = n; hi_ = lo_ = y;
    } else if (start_ >= 0) {
      if (y > hi_) hi_ = y;
      if (y < lo_) lo_ = y;
    }
    prev_nonneg_ = y >= 0;
  }

  // Covered samples credited since the last call (= the epoch that just ended).
  long take_epoch() { const long c = covered_; covered_ = 0; return c; }

 private:
  double b0_ = 0, b1_ = 0, b2_ = 0, a1_ = 0, a2_ = 0, z1_ = 0, z2_ = 0, hi_ = 0, lo_ = 0;
  bool prev_nonneg_ = false;
  long start_ = -1, covered_ = 0;
};

// Deep-sleep rule A2 on the int8 model output (eegml.slow_waves.deep_rule): among epochs whose argmax
// is N2 or N3, N3 if ln(max(P3, eps) / max(P2, eps)) + beta * (fraction - coverage) > theta, else N2.
// P = (q - zero_point) * scale in double. *model_stage gets the model's own argmax.
inline int deep_rule(const int8_t* q, float scale, int zero_point, long covered, int* model_stage) {
  int s = 0;
  for (int i = 1; i < 5; i++) if (q[i] > q[s]) s = i;
  if (model_stage) *model_stage = s;
  if (s != EEG_DEEP_N2 && s != EEG_DEEP_N3) return s;
  const double p2 = ((double)q[EEG_DEEP_N2] - zero_point) * (double)scale;
  const double p3 = ((double)q[EEG_DEEP_N3] - zero_point) * (double)scale;
  double frac = (double)covered / (double)EEG_EPOCH;
  if (frac > 1.0) frac = 1.0;
  const double score = log(fmax(p3, EEG_DEEP_EPS_P) / fmax(p2, EEG_DEEP_EPS_P)) +
                       EEG_DEEP_BETA * (frac - EEG_DEEP_COVERAGE);
  return score > EEG_DEEP_THETA ? EEG_DEEP_N3 : EEG_DEEP_N2;
}

class EpochFeatures {
 public:
  explicit EpochFeatures(WindowFeatures* wf) : wf_(wf) {}

  void begin(const double* sos, int n_sos, float line_freq, float adc_full_scale_uv = 0.0f) {
    chain_.init(sos, n_sos);
    sw_.init();
    line_freq_ = line_freq;
    adc_fs_ = adc_full_scale_uv;
    n_ = 0;
    epochs_ = 0;
    new_window_ = false;
    reset_epoch();
  }

  // Push one raw sample (uV). Returns true when an epoch completed; its features go to out.
  bool push(float raw, float out[kEpochFeatures]) {
    const int pos = (int)(n_ % EEG_WIN);
    raw_[pos] = raw;
    filt_[pos] = chain_.process(raw);
    sw_.push(filt_[pos], n_);
    n_++;
    if (n_ >= EEG_WIN && (n_ - EEG_WIN) % EEG_HOP == 0) {
      const long start = n_ - EEG_WIN;
      compute_window();  // every window, for the 1 s live output
      // Only windows that lie fully inside one epoch count (REQ-FEAT-06, decision D-2).
      if (start / EEG_EPOCH == (start + EEG_WIN - 1) / EEG_EPOCH) add_window();
    }
    if (n_ % EEG_EPOCH == 0) {
      last_covered_ = sw_.take_epoch();
      finish_epoch(out);
      epochs_++;
      return true;
    }
    return false;
  }

  long epochs() const { return epochs_; }
  // Samples of the last completed epoch covered by qualifying slow waves (rule A2 input).
  long last_covered() const { return last_covered_; }
  int last_window_count() const { return last_windows_; }
  long samples() const { return n_; }

  // The newest 1 s window's features, once per window (start sample in *start).
  bool take_window(float out[EEG_N_FEATURES], long* start = nullptr) {
    if (!new_window_) return false;
    new_window_ = false;
    memcpy(out, win_, sizeof win_);
    if (start) *start = win_start_;
    return true;
  }

 private:
  void reset_epoch() {
    memset(sum_, 0, sizeof sum_);
    memset(sumsq_, 0, sizeof sumsq_);
    ptp_max_ = -INFINITY;
    line_sum_ = 0;
    windows_ = 0;
  }

  void compute_window() {
    const int head = (int)(n_ % EEG_WIN);  // oldest sample of the last EEG_WIN
    for (int i = 0; i < EEG_WIN; i++) {
      const int k = (head + i) % EEG_WIN;
      wraw_[i] = raw_[k];
      wfilt_[i] = filt_[k];
    }
    wf_->compute(wfilt_, wraw_, line_freq_, adc_fs_, win_);
    win_start_ = n_ - EEG_WIN;
    new_window_ = true;
  }

  void add_window() {
    const float* f = win_;
    for (int i = 0; i < kSummarised; i++) {
      const double v = f[summarised_index(i)];
      sum_[i] += v;
      sumsq_[i] += v * v;
    }
    if (f[F_PTP] > ptp_max_) ptp_max_ = f[F_PTP];
    line_sum_ += f[F_LINE];
    windows_++;
  }

  void finish_epoch(float out[kEpochFeatures]) {
    last_windows_ = windows_;
    const double n = windows_ > 0 ? windows_ : 1;
    for (int i = 0; i < kSummarised; i++) {
      const double mean = sum_[i] / n;
      const double var = sumsq_[i] / n - mean * mean;
      out[i] = (float)mean;
      out[kSummarised + i] = (float)sqrt(var > 0 ? var : 0);
    }
    out[2 * kSummarised] = windows_ > 0 ? ptp_max_ : NAN;
    out[2 * kSummarised + 1] = (float)(line_sum_ / n);
    reset_epoch();
  }

  WindowFeatures* wf_;
  BiquadCascade chain_;
  SlowWaveTracker sw_;
  long last_covered_ = 0;
  float line_freq_ = 60.0f, adc_fs_ = 0.0f;
  long n_ = 0, epochs_ = 0;
  float raw_[EEG_WIN], filt_[EEG_WIN], wraw_[EEG_WIN], wfilt_[EEG_WIN];
  float win_[EEG_N_FEATURES];
  long win_start_ = 0;
  bool new_window_ = false;
  double sum_[kSummarised], sumsq_[kSummarised], line_sum_;
  float ptp_max_;
  int windows_ = 0, last_windows_ = 0;
};

class ModelInput {
 public:
  static constexpr int kWarm = SLEEP_MODEL_WARMUP_EPOCHS;
  static constexpr int kN = kEpochFeatures;

  void reset() { n_ = 0; memset(mean_, 0, sizeof mean_); memset(m2_, 0, sizeof m2_); }

  // Feed epoch t's features. Calls emit(epoch_index, float input[SLEEP_MODEL_N_INPUT]) for
  // every epoch that becomes ready: none during warm-up, kWarm at its end, then one per epoch.
  template <class Emit>
  void push(const float* x, Emit emit) {
    update(x);
    const long t = n_ - 1;
    if (t < kWarm) {
      memcpy(warm_[t], x, sizeof warm_[t]);
      if (n_ == kWarm) flush_warmup(emit);
    } else {
      float z[kN];
      standardise(x, z);
      emit_one(t, z, emit);
    }
  }

  // End of session shorter than the warm-up: score what there is with its own stats.
  template <class Emit>
  void finish(Emit emit) {
    if (n_ > 0 && n_ < kWarm) flush_warmup(emit);
  }

 private:
  void update(const float* x) {  // Welford, double
    n_++;
    for (int i = 0; i < kN; i++) {
      const double d = x[i] - mean_[i];
      mean_[i] += d / n_;
      m2_[i] += d * (x[i] - mean_[i]);
    }
  }

  void standardise(const float* x, float* z) const {
    for (int i = 0; i < kN; i++) {
      double sd = sqrt(m2_[i] / n_);
      if (sd < SLEEP_MODEL_SD_FLOOR) sd = SLEEP_MODEL_SD_FLOOR;
      double v = (x[i] - mean_[i]) / sd;
      if (v > SLEEP_MODEL_INPUT_CLIP) v = SLEEP_MODEL_INPUT_CLIP;
      if (v < -SLEEP_MODEL_INPUT_CLIP) v = -SLEEP_MODEL_INPUT_CLIP;
      z[i] = (float)v;
    }
  }

  template <class Emit>
  void flush_warmup(Emit emit) {
    for (long k = 0; k < n_; k++) {
      float z[kN];
      standardise(warm_[k], z);
      emit_one(k, z, emit);
    }
  }

  template <class Emit>
  void emit_one(long t, const float* z, Emit emit) {
    if (t == 0) { memcpy(prev1_, z, sizeof prev1_); memcpy(prev2_, z, sizeof prev2_); }
    float in[SLEEP_MODEL_N_INPUT];
    memcpy(in, z, sizeof(float) * kN);
    memcpy(in + kN, prev1_, sizeof(float) * kN);
    memcpy(in + 2 * kN, prev2_, sizeof(float) * kN);
    memcpy(prev2_, prev1_, sizeof prev2_);
    memcpy(prev1_, z, sizeof prev1_);
    emit(t, in);
  }

  long n_ = 0;
  double mean_[kN], m2_[kN];
  float warm_[kWarm][kN];
  float prev1_[kN], prev2_[kN];
};

// Quantise a float model input like eegml.sleep_model.Int8Runner.quantise: numpy 2 computes
// x / scale + zero_point in float32 (Python scalars don't widen a float32 array), then rounds
// half to even; clamp to int8.
inline int8_t quantise_input(float x, float scale, int zero_point) {
  const float v = x / scale + (float)zero_point;
  float q = nearbyintf(v);
  if (q > 127) q = 127;
  if (q < -128) q = -128;
  return (int8_t)q;
}

}  // namespace eeg
