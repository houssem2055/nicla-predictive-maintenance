#ifndef TINYML_MODEL_H
#define TINYML_MODEL_H

#include <math.h>

// Auto-generated TinyML Predictive Maintenance Model trained on Real CWRU Bearing Data
// Classes: 0=Normal, 1=Inner_Race_Fault, 2=Ball_Fault, 3=Outer_Race_Fault

#define TINYML_IN_DIM 8
#define TINYML_HIDDEN_DIM 24
#define TINYML_OUT_DIM 4

static const char* TINYML_LABELS[TINYML_OUT_DIM] = {"Normal", "Inner_Race_Fault", "Ball_Fault", "Outer_Race_Fault"};

static const float TINYML_MEAN[TINYML_IN_DIM] = {0.225156f, 0.273414f, 0.192373f, 0.005155f, 0.006804f, 0.005607f, 0.963367f, 2.351840f};
static const float TINYML_STD[TINYML_IN_DIM]  = {0.105073f, 0.087105f, 0.075324f, 0.003321f, 0.007227f, 0.004509f, 0.390287f, 0.235369f};

static const float TINYML_W1[TINYML_IN_DIM * TINYML_HIDDEN_DIM] = {0.297391f, -0.240342f, 0.153845f, 0.086263f, -0.555191f, -0.357333f, 0.178745f, -0.040302f, -0.398453f, -0.214141f, 0.514561f, 0.065427f, 0.174219f, 0.315917f, 0.162155f, -0.226711f, 0.352524f, -0.299300f, 0.259812f, 0.069112f, 0.067306f, -0.528731f, 0.443488f, -0.123581f, -0.081990f, -0.055426f, 0.291550f, -0.263430f, -0.117746f, 0.894214f, 0.565103f, -0.289895f, -0.530235f, -0.164274f, 0.324120f, 0.472909f, 0.049903f, 0.207143f, 0.008872f, 0.775171f, 0.253584f, -0.344143f, 0.144733f, 0.160392f, -0.126366f, -0.333926f, 0.317230f, 0.293458f, -0.428240f, 0.256090f, -0.198577f, 0.447708f, -0.137649f, -0.630498f, -0.003418f, -0.118056f, 0.370814f, 0.133743f, -0.748549f, -0.196980f, -0.514598f, -0.047752f, 0.103449f, 0.036926f, 0.411296f, 0.743941f, -0.045105f, -0.101238f, 0.201572f, 0.334813f, -0.018871f, -0.733097f, -0.226317f, 0.251965f, -0.101934f, 0.434039f, -0.137580f, -0.110053f, -0.027915f, 0.023796f, 0.210490f, -0.186185f, -0.108427f, -0.219439f, 0.023944f, -0.103060f, -0.111769f, 0.193475f, 0.332496f, 0.486382f, -0.012945f, -0.075751f, -0.192082f, -0.061505f, -0.181842f, -0.459226f, -0.448108f, -0.250785f, -0.030066f, -0.410209f, -0.113736f, 0.312659f, 0.192542f, 0.038212f, -0.354543f, -0.131650f, -0.267279f, -0.177708f, 0.120329f, -0.040951f, 0.260286f, 0.117492f, 0.057897f, -0.427100f, 0.253803f, -0.010921f, -0.088093f, -0.082234f, 0.469614f, -0.189444f, -0.473668f, 0.159400f, -0.101827f, 0.150598f, 0.232559f, -0.483340f, 0.637596f, -0.269418f, -0.146701f, -0.299979f, -0.324192f, -0.582473f, 0.116201f, 0.396345f, -0.130528f, -0.161056f, 0.245517f, 0.203390f, 0.735672f, 0.664980f, 0.095388f, -0.168752f, -0.318137f, -0.279607f, -0.258246f, -0.039938f, -0.165220f, -0.138559f, 0.121189f, 0.180880f, 0.149530f, -0.295704f, -0.528496f, -0.183338f, 0.040144f, 0.279327f, 0.125469f, 0.398026f, 0.023746f, -0.048220f, 0.037170f, -0.258445f, 0.593247f, -0.097993f, 0.061633f, -0.349069f, 0.367745f, 0.031228f, -0.093010f, -0.033900f, -0.398369f, 0.026066f, -0.075094f, -0.351268f, -0.016694f, 0.026347f, 0.274457f, -0.096293f, 0.055802f, -0.194594f, 0.679725f, 0.139669f, -0.003152f, 0.051817f, 0.251759f, 0.160822f, 0.166971f, -0.277551f, -0.733512f, 0.336099f, 0.317300f, 0.000329f};
static const float TINYML_B1[TINYML_HIDDEN_DIM] = {0.251057f, 0.094374f, 0.070715f, 0.268420f, 0.046534f, 0.151969f, -0.049368f, 0.176761f, 0.425466f, 0.145147f, 0.108026f, 0.025066f, 0.141266f, -0.002871f, -0.107275f, 0.014328f, 0.250700f, 0.290650f, 0.061876f, 0.036982f, -0.079369f, 0.245812f, 0.106294f, 0.320691f};
static const float TINYML_W2[TINYML_HIDDEN_DIM * TINYML_OUT_DIM] = {-0.511315f, 0.665675f, -0.391732f, 0.052668f, 0.002591f, -0.236476f, 0.369550f, -0.119633f, 0.060008f, 0.541763f, -0.252129f, 0.146274f, -0.427617f, -0.145051f, 0.405390f, -0.664908f, -0.384863f, -0.185054f, 0.258403f, -0.013039f, -0.178859f, 0.020855f, -0.801866f, 1.004178f, 0.657210f, 0.038469f, -0.271715f, -0.218949f, -0.316418f, 0.225816f, 0.093231f, -0.180465f, -0.430766f, 0.158527f, 1.089639f, 0.125207f, -0.446274f, -0.068845f, -0.001252f, -0.122585f, -0.086720f, 0.609201f, -0.798976f, 0.304139f, -0.469154f, 0.044277f, -0.640661f, 0.285175f, -0.236721f, 0.385714f, -0.701913f, -0.286258f, 0.662305f, -0.392830f, -0.163189f, 0.210105f, 0.574241f, -0.226769f, -0.072480f, 0.066371f, 0.299935f, -0.462278f, -0.191650f, 0.608773f, 0.345240f, -0.381128f, 0.278619f, -0.532753f, -0.189725f, -0.051097f, 0.767788f, -0.692509f, 0.805636f, -0.106558f, -0.079784f, -0.221005f, 0.249172f, 0.038362f, -0.290115f, -0.067784f, -0.106990f, 0.830776f, 0.242132f, -0.174900f, -0.464320f, -0.305715f, 0.675317f, 0.010403f, 0.368649f, -0.437083f, 0.175287f, -0.083368f, -0.604404f, 0.134241f, -0.424805f, 0.641812f};
static const float TINYML_B2[TINYML_OUT_DIM] = {-0.547760f, -0.000104f, 0.386197f, 0.161666f};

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
  // 500ms @ 800Hz -> bin resolution = 2Hz/bin; k=8..200 covers 16Hz..400Hz
  const float two_pi_over_n = 6.2831853f / (float)n_samples;
  for (int k = 8; k <= 200; k++) {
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
    if (k < 50) low_e += p;
    else if (k < 125) mid_e += p;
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
