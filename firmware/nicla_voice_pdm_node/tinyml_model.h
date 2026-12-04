#ifndef TINYML_MODEL_H
#define TINYML_MODEL_H

#include <math.h>

// Auto-generated TinyML Predictive Maintenance Model trained on Real CWRU Bearing Data
// Classes: 0=Normal, 1=Inner_Race_Fault, 2=Ball_Fault, 3=Outer_Race_Fault

#define TINYML_IN_DIM 8
#define TINYML_HIDDEN_DIM 24
#define TINYML_OUT_DIM 4

static const char* TINYML_LABELS[TINYML_OUT_DIM] = {"Normal", "Inner_Race_Fault", "Ball_Fault", "Outer_Race_Fault"};

static const float TINYML_MEAN[TINYML_IN_DIM] = {0.112575f, 0.115625f, 0.101933f, 0.003084f, 0.001974f, 0.001373f, 0.422203f, 2.642861f};
static const float TINYML_STD[TINYML_IN_DIM]  = {0.119253f, 0.116677f, 0.112067f, 0.003917f, 0.002270f, 0.001567f, 0.421115f, 1.619044f};

static const float TINYML_W1[TINYML_IN_DIM * TINYML_HIDDEN_DIM] = {0.033182f, -0.185387f, 0.155699f, 0.120471f, -0.526375f, -0.210494f, 0.207786f, -0.125520f, -0.243089f, -0.198809f, 0.234208f, 0.094914f, 0.056081f, 0.480086f, 0.245783f, -0.108516f, 0.262576f, -0.237822f, 0.349507f, 0.077509f, -0.153273f, -0.311843f, 0.271148f, -0.178107f, -0.216147f, -0.030561f, 0.113613f, 0.001667f, 0.038602f, 0.138869f, 0.620364f, -0.127166f, -0.297346f, -0.255358f, 0.110885f, 0.154468f, -0.053098f, 0.095245f, -0.004571f, 0.189083f, 0.345312f, 0.097760f, 0.050558f, 0.138740f, -0.113300f, -0.062942f, 0.208184f, -0.103197f, -0.004211f, 0.054841f, 0.063531f, 0.053228f, -0.329865f, -0.013793f, 0.088818f, -0.174645f, -0.244229f, 0.202365f, -0.192733f, 0.122699f, -0.373491f, 0.187735f, 0.185390f, 0.177663f, 0.331596f, 0.148867f, 0.104739f, -0.004632f, 0.035617f, -0.138683f, -0.220815f, -0.369743f, -0.296798f, 0.134603f, 0.014994f, 0.068885f, -0.128227f, 0.044475f, 0.167647f, -0.107919f, -0.087115f, -0.210512f, -0.080566f, -0.137913f, -0.257701f, 0.213742f, -0.051600f, 0.059651f, 0.166698f, 0.074135f, 0.168910f, 0.001114f, -0.178621f, -0.117534f, -0.331596f, -0.400692f, -0.388542f, -0.160724f, 0.095989f, -0.252240f, -0.134384f, 0.327846f, 0.180130f, 0.096483f, -0.383892f, -0.126844f, -0.198407f, -0.139384f, 0.140243f, -0.030054f, 0.296772f, 0.110597f, 0.126596f, -0.306234f, 0.256557f, 0.014471f, -0.098627f, -0.108161f, 0.371465f, -0.199945f, -0.323524f, 0.073872f, 0.057243f, 0.198067f, 0.104089f, 0.135795f, 0.528714f, -0.288455f, -0.329622f, -0.269059f, -0.081955f, -0.341084f, 0.103556f, 0.261008f, -0.103806f, -0.139998f, 0.296670f, 0.149719f, 0.626641f, 0.696016f, -0.060433f, -0.314857f, -0.382077f, -0.099183f, -0.226851f, -0.053121f, -0.114609f, -0.074629f, 0.127601f, 0.084638f, 0.163451f, -0.253768f, -0.569764f, -0.156869f, 0.026599f, 0.314602f, 0.044890f, 0.462180f, 0.064973f, -0.183042f, 0.005516f, -0.170321f, 0.612306f, -0.070659f, 0.028228f, -0.334487f, 0.185231f, -0.079977f, 0.025372f, -0.011209f, -0.135386f, 0.234557f, -0.049179f, -0.264232f, -0.325273f, 0.067392f, 0.261565f, 0.036834f, 0.023885f, 0.271851f, 0.303398f, -0.048546f, -0.113227f, 0.200667f, 0.013996f, 0.320508f, -0.030684f, -0.278383f, -0.334508f, 0.291537f, 0.127780f, -0.055620f};
static const float TINYML_B1[TINYML_HIDDEN_DIM] = {0.146635f, -0.045225f, 0.020899f, -0.056073f, 0.049934f, 0.072974f, 0.269227f, 0.058884f, 0.225561f, 0.100728f, 0.012305f, -0.070786f, 0.022922f, 0.308968f, 0.102375f, -0.071909f, 0.254828f, 0.018903f, 0.260847f, 0.129011f, -0.016011f, 0.127467f, 0.029543f, 0.133585f};
static const float TINYML_W2[TINYML_HIDDEN_DIM * TINYML_OUT_DIM] = {-0.455033f, 0.439521f, -0.182473f, 0.013282f, 0.038931f, -0.073800f, 0.054886f, -0.003986f, 0.239790f, 0.210373f, -0.024334f, 0.070086f, -0.325804f, 0.025743f, -0.302492f, -0.229634f, -0.376637f, -0.029288f, 0.273216f, -0.191844f, 0.225984f, -0.181261f, -0.121236f, 0.120823f, 0.737119f, 0.019607f, -0.186219f, -0.365493f, -0.319899f, 0.138328f, 0.092565f, -0.088829f, -0.499907f, 0.249417f, 0.601821f, 0.591277f, -0.438342f, 0.021466f, -0.210450f, -0.011629f, -0.008026f, 0.303157f, -0.191824f, -0.075662f, -0.378442f, 0.058091f, -0.371375f, -0.088636f, -0.246739f, 0.073928f, -0.381380f, -0.284989f, 0.760261f, -0.379272f, -0.302497f, 0.237898f, 0.628910f, -0.249111f, -0.089032f, 0.050595f, 0.313190f, -0.107971f, -0.145646f, 0.195207f, 0.471348f, -0.222295f, -0.121313f, -0.417761f, -0.112669f, -0.028307f, 0.127202f, -0.151770f, 0.800667f, -0.077225f, -0.143276f, -0.181877f, 0.336861f, -0.125971f, -0.226044f, -0.055210f, -0.033047f, 0.524856f, 0.119227f, 0.179982f, -0.489738f, -0.089642f, 0.337006f, 0.158059f, 0.143927f, -0.216497f, -0.002052f, 0.098105f, -0.536959f, 0.026538f, 0.082452f, 0.174815f};
static const float TINYML_B2[TINYML_OUT_DIM] = {0.158303f, -0.042100f, -0.131626f, 0.015423f};

inline void tinyml_extract_features(const float* buf, int n_samples, float* out_feat) {
  float mean_x = 0, mean_y = 0, mean_z = 0;
  for (int i = 0; i < n_samples; i++) {
    mean_x += buf[i * 3 + 0];
    mean_y += buf[i * 3 + 1];
    mean_z += buf[i * 3 + 2];
  }
  mean_x /= n_samples; mean_y /= n_samples; mean_z /= n_samples;

  float sq_x = 0, sq_y = 0, sq_z = 0, sq_tot = 0, peak = 0;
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
