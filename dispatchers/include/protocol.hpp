#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <deque>
#include <stdexcept>
#include <string>

#include "spsc_ring.hpp"

namespace rpc_disp {

enum StatusFlags : std::uint32_t {
  kFlagNone = 0,
  kFlagPeriodic = 1u << 0,
  kFlagCompletionAck = 1u << 1,
  kFlagMsrEt = 1u << 2,
  kFlagWorkError = 1u << 3,
  kFlagWorkOverrun = 1u << 4,
  kFlagIdle = 1u << 5,
};

enum class PolicyKind {
  kRandom,
  kRoundRobin,
  kCompletionAck,         // Queue-count routing, report on every completion
  kFresh2,                // On-demand 2-worker probe (4 protocol msgs/RPC)
  kJiq,                   // Join-Idle-Queue idle token push
  kPeriodicAsync,         // Independent per-worker heartbeats, no age decay
  kPeriodicSync,          // Globally aligned periodic heartbeats + record-insert
  kPeriodicAge,           // Independent per-worker heartbeats + age decay
  kMsrEt,                 // Mirrored MSR virtual FIFO error trigger (real + virtual)
  kWorkPeriodic,          // Periodic FIFO predicted-work reconstruction
  kWorkCompletionAck,     // Predicted-work routing, rebuild on every completion (ll_updated)
  kWorkErrorCompletion,   // Ablation: predicted-work error trigger at completions ONLY
  kWorkOverrun,           // Predicted-work error trigger at completions + mid-RPC overruns
  kAdaptiveDarc,          // Online EWMA relative-error gater: work_overrun <-> msr_et
};

inline PolicyKind parse_policy(const std::string& name) {
  if (name == "random") return PolicyKind::kRandom;
  if (name == "round_robin") return PolicyKind::kRoundRobin;
  if (name == "completion_ack") return PolicyKind::kCompletionAck;
  if (name == "fresh2") return PolicyKind::kFresh2;
  if (name == "jiq") return PolicyKind::kJiq;
  if (name == "periodic_async") return PolicyKind::kPeriodicAsync;
  if (name == "periodic_sync") return PolicyKind::kPeriodicSync;
  if (name == "periodic_age") return PolicyKind::kPeriodicAge;
  if (name == "msr_et") return PolicyKind::kMsrEt;
  if (name == "work_periodic") return PolicyKind::kWorkPeriodic;
  if (name == "work_completion_ack") return PolicyKind::kWorkCompletionAck;
  if (name == "work_error_completion") return PolicyKind::kWorkErrorCompletion;
  if (name == "work_overrun") return PolicyKind::kWorkOverrun;
  if (name == "adaptive_darc") return PolicyKind::kAdaptiveDarc;
  throw std::runtime_error("Unknown policy: " + name);
}

inline std::string policy_name(PolicyKind p) {
  switch (p) {
    case PolicyKind::kRandom: return "random";
    case PolicyKind::kRoundRobin: return "round_robin";
    case PolicyKind::kCompletionAck: return "completion_ack";
    case PolicyKind::kFresh2: return "fresh2";
    case PolicyKind::kJiq: return "jiq";
    case PolicyKind::kPeriodicAsync: return "periodic_async";
    case PolicyKind::kPeriodicSync: return "periodic_sync";
    case PolicyKind::kPeriodicAge: return "periodic_age";
    case PolicyKind::kMsrEt: return "msr_et";
    case PolicyKind::kWorkPeriodic: return "work_periodic";
    case PolicyKind::kWorkCompletionAck: return "work_completion_ack";
    case PolicyKind::kWorkErrorCompletion: return "work_error_completion";
    case PolicyKind::kWorkOverrun: return "work_overrun";
    case PolicyKind::kAdaptiveDarc: return "adaptive_darc";
  }
  return "unknown";
}

// Single-cache-line RPC descriptor passed over the lock-free SPSC ring
// from dispatcher core -> worker core.
struct alignas(kCacheLineSize) RpcRequest {
  std::uint64_t id = 0;
  std::uint64_t worker_seq = 0;   // Monotonic sequence per worker (1, 2, ...)
  std::uint64_t arrival_ns = 0;   // Open-loop arrival timestamp (no coord. omission)
  std::uint64_t dispatch_ns = 0;  // Dispatcher enqueue timestamp (for exact mirroring)
  std::uint64_t service_ns = 0;   // True work duration
  std::uint64_t predicted_ns = 0; // Estimated work duration
  std::uint16_t rpc_type = 0;
  std::uint8_t is_measured = 0;   // 1 if post-warmup
  std::uint8_t is_shutdown = 0;   // 1 = sentinel to stop worker cleanly
};

static_assert(sizeof(RpcRequest) <= kCacheLineSize,
              "RpcRequest must fit in one 64-byte cache line");

// Deterministic virtual FIFO queue for MSR (Mean Service Requirement) mirroring.
class MsrVirtualQueue {
 public:
  void clear() { departures_.clear(); }

  std::size_t size() const noexcept { return departures_.size(); }

  void advance(std::uint64_t now_ns) noexcept {
    while (!departures_.empty() && departures_.front() <= now_ns) {
      departures_.pop_front();
    }
  }

  void on_assign(std::uint64_t dispatch_ns, double mean_service_ns) {
    advance(dispatch_ns);
    const std::uint64_t step = static_cast<std::uint64_t>(
        std::max<long long>(1LL, std::llround(mean_service_ns)));
    const std::uint64_t start =
        departures_.empty() ? dispatch_ns : std::max(dispatch_ns, departures_.back());
    departures_.push_back(start + step);
  }

  void reset_on_report(std::uint64_t report_ns, std::uint32_t qlen,
                       double mean_service_ns) {
    departures_.clear();
    for (std::uint32_t j = 1; j <= qlen; ++j) {
      const std::uint64_t dep =
          report_ns + static_cast<std::uint64_t>(std::llround(j * mean_service_ns));
      departures_.push_back(dep);
    }
  }

  std::uint64_t next_virtual_departure() const noexcept {
    return departures_.empty() ? UINT64_MAX : departures_.front();
  }

 private:
  std::deque<std::uint64_t> departures_;
};

// Deterministic decaying predicted-work estimator mirrored between worker and
// dispatcher. Uses FIFO reconstruction with overdue-head residual ("mean1" or
// "floor") on reports.
class WorkMirror {
 public:
  void clear() noexcept {
    work_est_ns_ = 0.0;
    ref_ns_ = 0;
  }

  double value_at(std::uint64_t t_ns) const noexcept {
    if (t_ns <= ref_ns_) return work_est_ns_;
    const double elapsed = static_cast<double>(t_ns - ref_ns_);
    return std::max(0.0, work_est_ns_ - elapsed);
  }

  void on_assign(std::uint64_t dispatch_ns, std::uint64_t predicted_ns) noexcept {
    if (dispatch_ns >= ref_ns_) {
      work_est_ns_ = value_at(dispatch_ns) + static_cast<double>(predicted_ns);
      ref_ns_ = dispatch_ns;
    } else {
      work_est_ns_ += static_cast<double>(predicted_ns);
    }
  }

  void reset_on_report(std::uint64_t report_ns, double rebuilt_work_ns) noexcept {
    work_est_ns_ = std::max(0.0, rebuilt_work_ns);
    ref_ns_ = report_ns;
  }

  std::uint64_t ref_ns() const noexcept { return ref_ns_; }

 private:
  double work_est_ns_ = 0.0;
  std::uint64_t ref_ns_ = 0;
};

inline double reconstruct_fifo_work(bool has_head, std::uint64_t head_pred_ns,
                                    std::uint64_t head_elapsed_ns,
                                    double waiting_pred_sum_ns,
                                    double mean_service_ns,
                                    bool overtime_mean1) noexcept {
  if (!has_head) return 0.0;
  double head_rem = 0.0;
  if (head_elapsed_ns < head_pred_ns) {
    head_rem = static_cast<double>(head_pred_ns - head_elapsed_ns);
  } else if (overtime_mean1) {
    head_rem = mean_service_ns;
  }
  return head_rem + waiting_pred_sum_ns;
}

// Online prediction-quality monitor for Persephone/DARC-style adaptive gating.
// Bounded +/-50% noise yields E[|X - Xhat|/X] = 0.25; exponential noise yields ~0.736.
class AdaptiveErrorGater {
 public:
  explicit AdaptiveErrorGater(double high_thresh = 0.50,
                              double low_thresh = 0.40,
                              std::uint32_t min_samples = 64) noexcept
      : high_thresh_(high_thresh),
        low_thresh_(low_thresh),
        min_samples_(min_samples) {}

  void observe_worker_ewma(float worker_ewma, std::uint32_t worker_samples) noexcept {
    if (worker_samples < 8) return;
    if (observations_ == 0) {
      cluster_ewma_ = static_cast<double>(worker_ewma);
    } else {
      cluster_ewma_ = 0.85 * cluster_ewma_ + 0.15 * static_cast<double>(worker_ewma);
    }
    ++observations_;
    total_samples_ = std::max(total_samples_, worker_samples);
    if (total_samples_ >= min_samples_) {
      if (use_work_ && cluster_ewma_ > high_thresh_) {
        use_work_ = false;
      } else if (!use_work_ && cluster_ewma_ < low_thresh_) {
        use_work_ = true;
      }
    }
  }

  bool use_work_mode() const noexcept { return use_work_; }
  double cluster_ewma() const noexcept { return cluster_ewma_; }

 private:
  double high_thresh_;
  double low_thresh_;
  std::uint32_t min_samples_;
  bool use_work_ = true;
  double cluster_ewma_ = 0.0;
  std::uint64_t observations_ = 0;
  std::uint32_t total_samples_ = 0;
};

struct DispatchConfig {
  PolicyKind policy = PolicyKind::kMsrEt;
  int num_workers = 6;
  double mean_service_us = 25.0;

  double report_interval_mult = 10.0;
  int msr_k = 3;
  double work_err_mult = 1.0;
  double overrun_cooldown_mult = 1.5;
  double spin_check_mult = 0.25;
  bool overtime_mean1 = true;
  bool pin_cores = true;
  std::size_t ring_capacity = 32768;
};

struct RunMetrics {
  std::string policy;
  int num_workers = 0;
  std::size_t measured_rpcs = 0;

  // Explicitly separated dispatch-window vs drain-inclusive completed throughput.
  double dispatch_elapsed_sec = 0.0;
  double drain_elapsed_sec = 0.0;
  double dispatch_rate_krps = 0.0;
  double completed_krps = 0.0;

  // End-to-end open-loop latency in microseconds (no coordinated omission).
  double mean_us = 0.0;
  double p50_us = 0.0;
  double p95_us = 0.0;
  double p99_us = 0.0;
  double p999_us = 0.0;

  // Logical protocol communication accounting (not hardware PMU coherence counts).
  std::uint64_t status_messages = 0;
  std::uint64_t probe_messages = 0;
  std::uint64_t idle_messages = 0;
  std::uint64_t overrun_alerts = 0;
  double protocol_msgs_per_rpc = 0.0;

  // Path wall time excludes between-arrival polling; thread CPU time includes
  // polling and busy-waiting throughout the measured dispatch window.
  double dispatch_path_ns_per_rpc = 0.0;
  double dispatcher_thread_cpu_ns_per_rpc = 0.0;
  double mean_service_actual_us = 0.0;
  std::uint64_t involuntary_ctx_switches = 0;
  double latency_growth_ratio = 1.0;  // last-quarter mean / first-quarter mean

  // Adaptive DARC diagnostics.
  double adaptive_work_frac = 0.0;
  double adaptive_final_ewma = 0.0;
};

}  // namespace rpc_disp
