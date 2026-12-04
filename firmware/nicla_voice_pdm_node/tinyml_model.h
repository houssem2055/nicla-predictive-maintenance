#ifndef TINYML_MODEL_H
#define TINYML_MODEL_H

#include <math.h>

// Auto-generated TinyML Predictive Maintenance Model (FFT + 2-Layer MLP)
// Classes: 0=Idle, 1=Normal, 2=Imbalance, 3=Bearing_Fault

#define TINYML_IN_DIM 8
#define TINYML_HIDDEN_DIM 16
#define TINYML_OUT_DIM 4

static const char* TINYML_LABELS[TINYML_OUT_DIM] = {"Idle", "Normal", "Imbalance", "Bearing_Fault"};

static const float TINYML_MEAN[TINYML_IN_DIM] = {1.419468f, 1.432070f, 0.872945f, 0.079697f, 0.103483f, 0.062213f, 3.658551f, 1.795661f};
static const float TINYML_STD[TINYML_IN_DIM]  = {1.109326f, 1.116645f, 0.764020f, 0.086024f, 0.156759f, 0.084145f, 2.791637f, 0.314549f};

static const float TINYML_W1[TINYML_IN_DIM * TINYML_HIDDEN_DIM] = {0.187414f, -0.479892f, 0.425064f, 0.166714f, -0.480157f, -0.530369f, 0.111283f, -0.194264f, 0.415834f, -0.027009f, 0.233844f, 0.213244f, -0.241625f, 0.059230f, 0.109661f, -0.031738f, 0.198037f, -0.463881f, 0.453454f, -0.026257f, -0.127032f, -0.407842f, 0.330682f, -0.160148f, 0.325019f, 0.072468f, 0.166452f, 0.136627f, -0.174730f, -0.081741f, 0.441940f, 0.059953f, -0.153891f, -0.400702f, 0.470137f, 0.446012f, -0.101609f, -0.382277f, -0.077530f, 0.014027f, 0.055535f, 0.167681f, 0.033088f, 0.400072f, -0.167137f, -0.076913f, 0.071294f, -0.052233f, 0.325200f, -0.258611f, 0.264285f, 0.003523f, -0.377622f, -0.152341f, -0.036796f, -0.456429f, 0.550261f, 0.462683f, -0.167960f, 0.111266f, -0.314437f, -0.026773f, 0.098679f, -0.080448f, 0.019796f, -0.033559f, 0.240073f, 0.189393f, 0.110669f, -0.104045f, -0.189921f, -0.418192f, -0.465931f, 0.106919f, 0.207680f, 0.551425f, -0.077117f, 0.056252f, -0.024385f, -0.470341f, -0.017169f, -0.334101f, 0.246365f, 0.198559f, -0.303753f, 0.000786f, -0.024178f, -0.173377f, -0.175323f, 0.106618f, 0.313548f, 0.386255f, -0.117564f, -0.021444f, -0.453088f, -0.633636f, -0.210073f, -0.470926f, 0.404401f, -0.089658f, -0.167225f, -0.016159f, 0.020032f, 0.033410f, 0.023223f, 0.070261f, -0.078099f, 0.130346f, -0.096379f, -0.519257f, 0.043894f, 0.126615f, -0.252642f, -0.210023f, -0.082452f, 0.031475f, 0.059481f, 0.518703f, 0.205398f, -0.461632f, -0.603277f, -0.081823f, 0.067832f, 0.397039f, 0.912660f, 0.613570f, 0.205598f, -1.228885f};
static const float TINYML_B1[TINYML_HIDDEN_DIM] = {0.076783f, 0.310004f, 0.312981f, 0.033568f, 0.097165f, 0.065738f, -0.105476f, 0.340045f, 0.217294f, 0.136979f, 0.085536f, 0.133076f, -0.079366f, -0.085554f, -0.018819f, 0.808333f};
static const float TINYML_W2[TINYML_HIDDEN_DIM * TINYML_OUT_DIM] = {-0.163940f, -0.316479f, 0.185844f, -0.371990f, 0.341652f, 0.426389f, -0.696526f, -0.486206f, -0.186942f, -0.227825f, 0.598298f, 1.028915f, 0.016323f, -0.252618f, -0.503298f, 0.251700f, 0.166601f, 0.092588f, -0.403116f, -0.252310f, 0.748250f, -0.080376f, -0.268470f, -0.393655f, -0.270660f, -0.152558f, 0.036047f, 0.297802f, -0.186275f, 0.735294f, -0.299857f, -0.363406f, -0.279950f, -0.400354f, 0.984484f, -0.380831f, 0.076407f, -0.333981f, 0.250583f, 0.257408f, -0.073935f, -0.044294f, -0.248115f, 0.285121f, -0.245125f, -0.367196f, -0.543669f, 0.598802f, 0.933461f, -0.293767f, -0.179396f, -0.079043f, 0.701038f, -0.265398f, -0.149050f, 0.157559f, 0.050509f, 0.184121f, 0.249274f, -0.299249f, -1.063417f, 1.072666f, 0.714002f, -0.357868f};
static const float TINYML_B2[TINYML_OUT_DIM] = {-0.251721f, 0.282298f, -0.029994f, -0.000583f};

inline void tinyml_extract_features(const float* buf, int n_samples, float* out_feat) {
  float mean_x = 0, mean_y = 0, mean_z = 0;
  for (int i = 0; i < n_samples; i++) {
    mean_x += buf[i * 3 + 0];
    mean_y += buf[i * 3 + 1];
    mean_z += buf[i * 3 + 2];
  }
  mean_x /= n_samples; mean_y /= n_samples; mean_z /= n_samples;

  float sq_x = 0, sq_y = 0, sq_z = 0, sq_tot = 0, peak = 0;
  // Compute dynamic RMS and peak
  for (int i = 0; i < n_samples; i++) {
    float dx = buf[i * 3 + 0] - mean_x;
    float dy = buf[i * 3 + 1] - mean_y;
    float dz = buf[i * 3 + 2] - mean_z;
    sq_x += dx * dx;
    sq_y += dy * dy;
    sq_z += dz * dz;
    float mag2 = dx * dx + dy * dy + dz * dz;
    sq_tot += mag2;
    float mag = sqrtf(mag2);
    if (mag > peak) peak = mag;
  }

  out_feat[0] = sqrtf(sq_x / n_samples);
  out_feat[1] = sqrtf(sq_y / n_samples);
  out_feat[2] = sqrtf(sq_z / n_samples);
  float rms_tot = sqrtf(sq_tot / n_samples) + 1e-6f;

  // Lightweight DFT for 3 frequency bands (15-35Hz, 35-65Hz, 65-100Hz at 200Hz / 200 samples -> 1Hz/bin)
  float low_e = 0, mid_e = 0, high_e = 0;
  const float two_pi_over_n = 6.2831853f / (float)n_samples;
  for (int k = 15; k <= 100; k++) {
    float re = 0, im = 0;
    for (int n = 0; n < n_samples; n++) {
      float dx = buf[n * 3 + 0] - mean_x;
      float dy = buf[n * 3 + 1] - mean_y;
      float dz = buf[n * 3 + 2] - mean_z;
      float mag = sqrtf(dx * dx + dy * dy + dz * dz);
      float angle = two_pi_over_n * k * n;
      re += mag * cosf(angle);
      im -= mag * sinf(angle);
    }
    float amp = sqrtf(re * re + im * im) / (float)n_samples;
    float p = amp * amp;
    if (k < 35) low_e += p;
    else if (k < 65) mid_e += p;
    else high_e += p;
  }

  out_feat[3] = low_e;
  out_feat[4] = mid_e;
  out_feat[5] = high_e;
  out_feat[6] = peak;
  out_feat[7] = peak / rms_tot;
}

inline void tinyml_predict(const float* buf, int n_samples, int* pred_class, float* confidence) {
  float feat[TINYML_IN_DIM];
  tinyml_extract_features(buf, n_samples, feat);

  float norm_x[TINYML_IN_DIM];
  for (int i = 0; i < TINYML_IN_DIM; i++) {
    norm_x[i] = (feat[i] - TINYML_MEAN[i]) / (TINYML_STD[i] + 1e-6f);
  }

  float hidden[TINYML_HIDDEN_DIM];
  for (int j = 0; j < TINYML_HIDDEN_DIM; j++) {
    float sum = TINYML_B1[j];
    for (int i = 0; i < TINYML_IN_DIM; i++) {
      sum += norm_x[i] * TINYML_W1[i * TINYML_HIDDEN_DIM + j];
    }
    hidden[j] = (sum > 0.0f) ? sum : 0.0f;
  }

  float logits[TINYML_OUT_DIM];
  float max_logit = -1e9f;
  for (int k = 0; k < TINYML_OUT_DIM; k++) {
    float sum = TINYML_B2[k];
    for (int j = 0; j < TINYML_HIDDEN_DIM; j++) {
      sum += hidden[j] * TINYML_W2[j * TINYML_OUT_DIM + k];
    }
    logits[k] = sum;
    if (sum > max_logit) max_logit = sum;
  }

  float sum_exp = 0.0f;
  for (int k = 0; k < TINYML_OUT_DIM; k++) {
    logits[k] = expf(logits[k] - max_logit);
    sum_exp += logits[k];
  }

  int best_idx = 0;
  float best_prob = 0.0f;
  for (int k = 0; k < TINYML_OUT_DIM; k++) {
    float p = logits[k] / sum_exp;
    if (p > best_prob) {
      best_prob = p;
      best_idx = k;
    }
  }

  *pred_class = best_idx;
  *confidence = best_prob;
}

#endif
