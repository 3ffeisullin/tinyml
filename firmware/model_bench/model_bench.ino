// Model-comparison device bench (REQ-ML-07, REQ-ML-04) for the XIAO ESP32-S3.
// Runs every candidate in bench_models.h (from scripts/make_model_bench.py) on embedded int8 test
// inputs and prints, per model: arena used, microseconds per inference and output parity with the
// laptop's TFLite interpreter. A bench only: the demo firmware is firmware/eeg_node (reflash it after).
// USB from the laptop, no electrodes.
#include <Chirale_TensorFlowLite.h>
#include "bench_models.h"
#include "tensorflow/lite/micro/all_ops_resolver.h"
#include "tensorflow/lite/micro/micro_interpreter.h"
#include "tensorflow/lite/schema/schema_generated.h"

constexpr int kArenaSize = 160 * 1024;  // generous: the bench reports what each model really uses
alignas(16) static uint8_t arena[kArenaSize];
constexpr int kTimingRuns = 50;

static void run_all();

static void bench(const BenchModel &bm) {
  Serial.printf("MODEL %s\n", bm.name);
  const tflite::Model *model = tflite::GetModel(bm.model);
  if (model->version() != TFLITE_SCHEMA_VERSION) { Serial.println("  RESULT schema mismatch"); return; }
  static tflite::AllOpsResolver resolver;
  memset(arena, 0, kArenaSize);
  tflite::MicroInterpreter interp(model, resolver, arena, kArenaSize);
  if (interp.AllocateTensors() != kTfLiteOk) { Serial.println("  RESULT AllocateTensors failed"); return; }
  if ((int)interp.inputs_size() != bm.n_in || (int)interp.outputs_size() != bm.n_out) {
    Serial.printf("  RESULT tensor count mismatch (%d in, %d out)\n", (int)interp.inputs_size(),
                  (int)interp.outputs_size());
    return;
  }
  int in_total = 0, out_total = 0;
  for (int i = 0; i < bm.n_in; i++) {
    in_total += bm.in_len[i];
    if ((int)interp.input(i)->bytes != bm.in_len[i]) {
      Serial.printf("  RESULT input %d is %u bytes on the device, %d in the header\n", i,
                    (unsigned)interp.input(i)->bytes, bm.in_len[i]);
      return;
    }
  }
  for (int j = 0; j < bm.n_out; j++) out_total += bm.out_len[j];
  // TFLM may order the outputs differently from the laptop: map each expected output to the device
  // output of the same size that matches it best on the first test vector (after one Invoke below).
  int out_map[8];
  bool mapped = false;

  int exact = 0, argmax_ok = 0, worst = 0;
  uint32_t total_us = 0, max_us = 0;
  for (int v = 0; v < bm.n_vec; v++) {
    const int8_t *src = bm.in_data + v * in_total;
    const int8_t *ref = bm.out_data + v * out_total;
    // copy the inputs before every Invoke(): TFLM reuses input memory (see STATUS §3)
    uint32_t best = 0xffffffff;
    for (int r = 0; r < kTimingRuns; r++) {
      const int8_t *p = src;
      for (int i = 0; i < bm.n_in; i++) { memcpy(interp.input(i)->data.int8, p, bm.in_len[i]); p += bm.in_len[i]; }
      uint32_t t0 = micros();
      if (interp.Invoke() != kTfLiteOk) { Serial.println("  RESULT Invoke failed"); return; }
      uint32_t dt = micros() - t0;
      total_us += dt; if (dt > max_us) max_us = dt; if (dt < best) best = dt;
    }
    if (!mapped) {
      bool used[8] = {false};
      const int8_t *q0 = ref;
      for (int j = 0; j < bm.n_out; j++) {
        int best_k = -1; long best_d = 0x7fffffff;
        for (int k = 0; k < (int)interp.outputs_size(); k++) {
          if (used[k] || (int)interp.output(k)->bytes != bm.out_len[j]) continue;
          long dsum = 0;
          for (int c = 0; c < bm.out_len[j]; c++) dsum += abs((int)interp.output(k)->data.int8[c] - (int)q0[c]);
          if (dsum < best_d) { best_d = dsum; best_k = k; }
        }
        if (best_k < 0) { Serial.println("  RESULT no device output of the expected size"); return; }
        used[best_k] = true; out_map[j] = best_k; q0 += bm.out_len[j];
      }
      mapped = true;
    }
    bool all = true;
    const int8_t *q = ref;
    for (int j = 0; j < bm.n_out; j++) {
      const int8_t *o = interp.output(out_map[j])->data.int8;
      for (int c = 0; c < bm.out_len[j]; c++) {
        int diff = abs((int)o[c] - (int)q[c]);
        if (diff) all = false;
        if (diff > worst) worst = diff;
      }
      if (bm.out_len[j] == 5) {  // the stage probabilities (step models also output their state)
        int am = 0, ar = 0;
        for (int c = 1; c < bm.out_len[j]; c++) { if (o[c] > o[am]) am = c; if (q[c] > q[ar]) ar = c; }
        if (am == ar) argmax_ok++;
      }
      q += bm.out_len[j];
    }
    if (all) exact++;
  }
  Serial.printf("  model %u bytes, arena used %u bytes\n", bm.model_len, (unsigned)interp.arena_used_bytes());
  Serial.printf("  RESULT exact %d/%d, stage match %d/%d, worst diff %d LSB, mean %lu us, max %lu us\n",
                exact, bm.n_vec, argmax_ok, bm.n_vec, worst,
                (unsigned long)(total_us / (bm.n_vec * kTimingRuns)), (unsigned long)max_us);
}

void setup() {
  Serial.begin(115200);
  delay(2000);
  Serial.println("\n=== model_bench: model-comparison candidates on the XIAO ===");
  Serial.printf("%d models, %d test vectors each, %d timed runs per vector\n", BENCH_N_MODELS, BENCH_N_VEC,
                kTimingRuns);
  run_all();
}

static void run_all() {
  for (int m = 0; m < BENCH_N_MODELS; m++) bench(BENCH_MODELS[m]);
  Serial.println("BENCH DONE");
}

void loop() {  // send 'B' to run the bench again (the first run may print before the port is open)
  if (Serial.available() && Serial.read() == 'B') run_all();
  delay(10);
}
