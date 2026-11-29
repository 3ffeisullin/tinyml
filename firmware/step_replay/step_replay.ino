// Full-night check of the step models C2b (streaming TCN) and C2c (GRU) on the XIAO ESP32-S3
// (REQ-ML-07, REQ-ML-04). step_replay.h comes from scripts/make_step_replay.py. The board runs one
// held-out night epoch by epoch and keeps the model state itself, then compares every epoch with the
// laptop's int8 result. A bench only: the demo firmware is firmware/eeg_node (reflash it after).
// USB from the laptop, no electrodes. Send 'R' to run again.
#include <Chirale_TensorFlowLite.h>
#include <math.h>
#include "step_replay.h"
#include "tensorflow/lite/micro/micro_mutable_op_resolver.h"
#include "tensorflow/lite/micro/micro_interpreter.h"
#include "tensorflow/lite/schema/schema_generated.h"

constexpr int kArenaSize = 16 * 1024;
alignas(16) static uint8_t arena[kArenaSize];
constexpr int NF = REPLAY_N_FEATURES;
constexpr int N = REPLAY_N_EPOCHS;

struct Step {
  tflite::MicroInterpreter *interp;
  TfLiteTensor *in[8];   // by role
  TfLiteTensor *out[4];  // by role: 0 = stage probabilities, then state
};

static int8_t quant(float v, const TfLiteTensor *t) {
  long q = lrintf(v / t->params.scale + t->params.zero_point);  // round half to even, as numpy
  return (int8_t)(q < -128 ? -128 : q > 127 ? 127 : q);
}
static float dequant(int8_t q, const TfLiteTensor *t) { return ((float)q - t->params.zero_point) * t->params.scale; }
static void set_in(TfLiteTensor *t, const float *v, int n) { for (int i = 0; i < n; i++) t->data.int8[i] = quant(v[i], t); }

static bool open_step(const unsigned char *bytes, const int *in_tensor, const int *in_role, int n_in,
                      const int *out_tensor, const int *out_role, int n_out, Step &s) {
  static tflite::MicroMutableOpResolver<10> resolver;  // only the ops the two step models use
  static bool init = false;
  if (!init) {
    resolver.AddFullyConnected(); resolver.AddSoftmax(); resolver.AddConcatenation(); resolver.AddAdd();
    resolver.AddMul(); resolver.AddSub(); resolver.AddLogistic(); resolver.AddTanh();
    init = true;
  }
  const tflite::Model *model = tflite::GetModel(bytes);
  memset(arena, 0, kArenaSize);
  static uint8_t interp_mem[sizeof(tflite::MicroInterpreter)];
  s.interp = new (interp_mem) tflite::MicroInterpreter(model, resolver, arena, kArenaSize);
  if (s.interp->AllocateTensors() != kTfLiteOk) { Serial.println("  AllocateTensors failed"); return false; }
  const auto *sg = model->subgraphs()->Get(0);
  for (int i = 0; i < (int)s.interp->inputs_size(); i++) {
    int tidx = sg->inputs()->Get(i), role = -1;
    for (int k = 0; k < n_in; k++) if (in_tensor[k] == tidx) role = in_role[k];
    if (role < 0) { Serial.println("  input role not found"); return false; }
    s.in[role] = s.interp->input(i);
  }
  for (int j = 0; j < (int)s.interp->outputs_size(); j++) {
    int tidx = sg->outputs()->Get(j), role = -1;
    for (int k = 0; k < n_out; k++) if (out_tensor[k] == tidx) role = out_role[k];
    if (role < 0) { Serial.println("  output role not found"); return false; }
    s.out[role] = s.interp->output(j);
  }
  Serial.printf("  arena used %u bytes\n", (unsigned)s.interp->arena_used_bytes());
  return true;
}

static void report(const char *name, int same_stage, int same_probs, int correct, uint32_t us_total, uint32_t us_max) {
  Serial.printf("  RESULT %s: stages = laptop %d/%d (%.2f %%), probabilities identical %d/%d, "
                "accuracy vs experts %.3f, mean %lu us/epoch, max %lu us\n",
                name, same_stage, N, 100.0 * same_stage / N, same_probs, N, (double)correct / N,
                (unsigned long)(us_total / N), (unsigned long)us_max);
}

static int argmax5(const int8_t *p) { int a = 0; for (int c = 1; c < 5; c++) if (p[c] > p[a]) a = c; return a; }

static void run_c2b() {
  Serial.printf("MODEL C2b streaming TCN step, %d filters\n", C2B_SIZE);
  Step s;
  if (!open_step(c2b_model, c2b_in_tensor, c2b_in_role, 7, c2b_out_tensor, c2b_out_role, 3, s)) return;
  constexpr int F = C2B_SIZE;
  // ring buffers, zero before the night (causal padding): inputs x(t-2..t), layer-1 outputs y1(t-4..t),
  // layer-2 outputs y2(t-8..t). Slot of epoch u in a ring of size R: (u + R) % R, with u >= -R.
  static float X[3][NF], A[5][F], B[9][F];
  memset(X, 0, sizeof(X)); memset(A, 0, sizeof(A)); memset(B, 0, sizeof(B));
  int same_stage = 0, same_probs = 0, correct = 0; uint32_t tot = 0, mx = 0;
  for (int t = 0; t < N; t++) {
    uint32_t t0 = micros();
    memcpy(X[t % 3], replay_features + t * NF, sizeof(float) * NF);
    set_in(s.in[0], X[(t + 1) % 3], NF); set_in(s.in[1], X[(t + 2) % 3], NF); set_in(s.in[2], X[t % 3], NF);
    set_in(s.in[3], A[(t + 1) % 5], F); set_in(s.in[4], A[(t + 3) % 5], F);   // y1(t-4), y1(t-2)
    set_in(s.in[5], B[(t + 1) % 9], F); set_in(s.in[6], B[(t + 5) % 9], F);   // y2(t-8), y2(t-4)
    if (s.interp->Invoke() != kTfLiteOk) { Serial.println("  Invoke failed"); return; }
    for (int c = 0; c < F; c++) { A[t % 5][c] = dequant(s.out[1]->data.int8[c], s.out[1]);
                                  B[t % 9][c] = dequant(s.out[2]->data.int8[c], s.out[2]); }
    uint32_t dt = micros() - t0; tot += dt; if (dt > mx) mx = dt;
    const int8_t *p = s.out[0]->data.int8, *r = c2b_ref_probs + 5 * t;
    int st = argmax5(p);
    same_stage += st == c2b_ref_stage[t]; correct += st == replay_labels[t];
    same_probs += memcmp(p, r, 5) == 0;
  }
  report("C2b", same_stage, same_probs, correct, tot, mx);
}

static void run_c2c() {
  Serial.printf("MODEL C2c GRU step, %d units\n", C2C_SIZE);
  Step s;
  if (!open_step(c2c_model, c2c_in_tensor, c2c_in_role, 2, c2c_out_tensor, c2c_out_role, 2, s)) return;
  constexpr int U = C2C_SIZE;
  static float h[U];
  memset(h, 0, sizeof(h));
  int same_stage = 0, same_probs = 0, correct = 0; uint32_t tot = 0, mx = 0;
  for (int t = 0; t < N; t++) {
    uint32_t t0 = micros();
    set_in(s.in[0], replay_features + t * NF, NF); set_in(s.in[1], h, U);
    if (s.interp->Invoke() != kTfLiteOk) { Serial.println("  Invoke failed"); return; }
    for (int c = 0; c < U; c++) h[c] = dequant(s.out[1]->data.int8[c], s.out[1]);
    uint32_t dt = micros() - t0; tot += dt; if (dt > mx) mx = dt;
    const int8_t *p = s.out[0]->data.int8, *r = c2c_ref_probs + 5 * t;
    int st = argmax5(p);
    same_stage += st == c2c_ref_stage[t]; correct += st == replay_labels[t];
    same_probs += memcmp(p, r, 5) == 0;
  }
  report("C2c", same_stage, same_probs, correct, tot, mx);
}

static void run_all() {
  Serial.printf("=== step_replay: one held-out night, %d epochs ===\n", N);
  run_c2b();
  run_c2c();
  Serial.println("REPLAY DONE");
}

void setup() {
  Serial.begin(115200);
  delay(2000);
  run_all();
}

void loop() {
  if (Serial.available() && Serial.read() == 'R') run_all();
  delay(10);
}
