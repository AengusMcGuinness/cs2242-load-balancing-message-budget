#pragma once

#include <cmath>
#include <cstdint>
#include <random>
#include <stdexcept>
#include <string>
#include <vector>

namespace rpc_disp {

struct GeneratedRpc {
  std::uint64_t id;
  std::uint64_t arrival_offset_ns;  // Offset from run start
  std::uint64_t service_ns;         // True CPU execution time
  std::uint64_t predicted_ns;       // Noisy or exact predicted service time
  std::uint16_t rpc_type;           // 0 = short / generic, 1 = long (bimodal)
  std::uint16_t cand_a;             // Paired random candidate A
  std::uint16_t cand_b;             // Paired random candidate B
  double tie_u;                     // Paired uniform [0,1) tie-breaker
};

struct WorkloadConfig {
  std::string dist = "exp";          // exp, lognormal, bounded_pareto, bimodal
  std::string prediction = "alpha";  // exact, alpha, exp, class_noisy
  int num_workers = 6;
  double lambda = 0.85;              // Offered load in (0, 1)
  double mean_service_us = 25.0;     // Mean RPC execution time in microseconds
  double scv = 16.0;                 // SCV for lognormal / bounded_pareto
  double alpha = 0.5;                // Relative error bound for alpha noise
  double bimodal_long_frac = 0.05;   // Fraction of elephant RPCs in bimodal
  double bimodal_ratio = 20.0;       // Long/short service ratio in bimodal
  std::size_t warmup_rpcs = 4000;
  std::size_t measured_rpcs = 25000;
  std::uint64_t seed = 1;
};

namespace detail {

// Exact Bounded Pareto helpers matching src/sim_full.cpp (shape 1.5, mean 1).
inline double pareto_moment(double log_r, int k) {
  constexpr double shape = 1.5;
  return shape * std::expm1((k - shape) * log_r) /
         ((k - shape) * -std::expm1(-shape * log_r));
}

inline double pareto_log_range(double scv) {
  double lo = 1e-5, hi = 30.0;
  for (int i = 0; i < 90; ++i) {
    double mid = 0.5 * (lo + hi);
    const double m1 = pareto_moment(mid, 1);
    const double cv2 = pareto_moment(mid, 2) / (m1 * m1) - 1.0;
    if (cv2 < scv) lo = mid;
    else hi = mid;
  }
  return 0.5 * (lo + hi);
}

}  // namespace detail

// Generates a paired deterministic open-loop RPC trace using separate RNG streams
// for arrivals, service sizes, prediction noise, and routing choices.
inline std::vector<GeneratedRpc> generate_workload(const WorkloadConfig& cfg) {
  if (cfg.num_workers < 2) throw std::runtime_error("num_workers must be >= 2");
  if (cfg.lambda <= 0.0 || cfg.lambda >= 1.0)
    throw std::runtime_error("lambda must be in (0, 1)");
  if (cfg.mean_service_us <= 0.0)
    throw std::runtime_error("mean_service_us must be > 0");
  if (cfg.dist != "exp" && cfg.dist != "lognormal" &&
      cfg.dist != "bounded_pareto" && cfg.dist != "bimodal")
    throw std::runtime_error("Unknown workload dist: " + cfg.dist);
  if (cfg.prediction != "exact" && cfg.prediction != "alpha" &&
      cfg.prediction != "exp" && cfg.prediction != "class_noisy")
    throw std::runtime_error("Unknown prediction model: " + cfg.prediction);

  std::mt19937_64 arrival_rng(cfg.seed ^ 0x243f6a8885a308d3ULL);
  std::mt19937_64 size_rng(cfg.seed ^ 0x13198a2e03707344ULL);
  std::mt19937_64 pred_rng(cfg.seed ^ 0xa4093822299f31d0ULL);
  std::mt19937_64 choice_rng(cfg.seed ^ 0x082efa98ec4e6c89ULL);

  const double mean_service_ns = cfg.mean_service_us * 1000.0;
  // Total Poisson arrival rate = N * lambda / mean_service_ns (arrivals per ns)
  const double rate_per_ns =
      (static_cast<double>(cfg.num_workers) * cfg.lambda) / mean_service_ns;

  std::exponential_distribution<double> inter_ns(rate_per_ns);
  std::exponential_distribution<double> exp1(1.0);
  std::uniform_real_distribution<double> unit(0.0, 1.0);
  std::uniform_int_distribution<int> worker_dist(0, cfg.num_workers - 1);

  const double sigma2 = std::log1p(cfg.scv);
  std::lognormal_distribution<double> lognormal(-0.5 * sigma2, std::sqrt(sigma2));
  const double log_r = detail::pareto_log_range(cfg.scv);
  const double pareto_mean = detail::pareto_moment(log_r, 1);

  // Bimodal normalization: p * (R * s_short) + (1 - p) * s_short = 1
  const double p_long = cfg.bimodal_long_frac;
  const double short_unit =
      1.0 / ((1.0 - p_long) + p_long * cfg.bimodal_ratio);
  const double long_unit = short_unit * cfg.bimodal_ratio;

  const std::size_t total = cfg.warmup_rpcs + cfg.measured_rpcs;
  std::vector<GeneratedRpc> trace;
  trace.reserve(total);

  double t_ns = 0.0;
  for (std::size_t i = 0; i < total; ++i) {
    t_ns += inter_ns(arrival_rng);

    double unit_size = 1.0;
    std::uint16_t rtype = 0;
    if (cfg.dist == "exp") {
      unit_size = exp1(size_rng);
    } else if (cfg.dist == "lognormal") {
      unit_size = lognormal(size_rng);
    } else if (cfg.dist == "bounded_pareto") {
      const double tail = -std::expm1(-1.5 * log_r);
      unit_size = std::pow(1.0 - unit(size_rng) * tail, -1.0 / 1.5) / pareto_mean;
    } else {  // bimodal (Persephone/Shinjuku GET vs SCAN mix, each with slight jitter)
      const bool is_long = unit(size_rng) < p_long;
      rtype = is_long ? 1 : 0;
      const double base = is_long ? long_unit : short_unit;
      // Add modest within-class exponential/uniform variation (within +/-25%)
      unit_size = base * (0.75 + 0.5 * unit(size_rng));
    }

    // Clamp extreme microsecond outlier only at 100ms to prevent single-seed
    // minutes-long wall-clock stalls in hardware tests while preserving heavy tails.
    double raw_service_ns = std::max(200.0, unit_size * mean_service_ns);
    raw_service_ns = std::min(raw_service_ns, 50'000'000.0);

    double pred_ns = raw_service_ns;
    if (cfg.prediction == "alpha") {
      pred_ns = raw_service_ns *
                (1.0 - cfg.alpha + 2.0 * cfg.alpha * unit(pred_rng));
    } else if (cfg.prediction == "exp") {
      pred_ns = raw_service_ns * exp1(pred_rng);
    } else if (cfg.prediction == "class_noisy") {
      // Persephone DARC-style RPC class average (knows class mean, +/-alpha noise)
      const double class_base_ns =
          (cfg.dist == "bimodal")
              ? ((rtype == 1 ? long_unit : short_unit) * mean_service_ns)
              : raw_service_ns;
      pred_ns = class_base_ns *
                (1.0 - cfg.alpha + 2.0 * cfg.alpha * unit(pred_rng));
    }
    pred_ns = std::max(100.0, pred_ns);

    const int a = worker_dist(choice_rng);
    int b = worker_dist(choice_rng);
    if (b == a) b = (b + 1) % cfg.num_workers;

    trace.push_back(GeneratedRpc{
        static_cast<std::uint64_t>(i),
        static_cast<std::uint64_t>(t_ns),
        static_cast<std::uint64_t>(raw_service_ns),
        static_cast<std::uint64_t>(pred_ns),
        rtype,
        static_cast<std::uint16_t>(a),
        static_cast<std::uint16_t>(b),
        unit(choice_rng),
    });
  }
  return trace;
}

}  // namespace rpc_disp
