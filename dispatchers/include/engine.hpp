#pragma once

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <deque>
#include <limits>
#include <memory>
#include <numeric>
#include <random>
#include <stdexcept>
#include <thread>
#include <utility>
#include <vector>

#if defined(__linux__)
#include <sys/resource.h>
#endif

#include "clock.hpp"
#include "protocol.hpp"
#include "spsc_ring.hpp"
#include "workload.hpp"

namespace rpc_disp {

namespace detail {

struct DispatchedMeta {
  std::uint64_t worker_seq;
  std::uint64_t dispatch_ns;
  std::uint64_t predicted_ns;
};

inline std::uint64_t thread_nivcsw() noexcept {
#if defined(__linux__) && defined(RUSAGE_THREAD)
  struct rusage ru{};
  if (getrusage(RUSAGE_THREAD, &ru) == 0 && ru.ru_nivcsw > 0) {
    return static_cast<std::uint64_t>(ru.ru_nivcsw);
  }
#endif
  return 0;
}

inline std::uint64_t thread_cpu_ns() noexcept {
#if defined(__linux__) && defined(RUSAGE_THREAD)
  struct rusage ru{};
  if (getrusage(RUSAGE_THREAD, &ru) == 0) {
    return (static_cast<std::uint64_t>(ru.ru_utime.tv_sec) +
            static_cast<std::uint64_t>(ru.ru_stime.tv_sec)) * 1'000'000'000ULL +
           (static_cast<std::uint64_t>(ru.ru_utime.tv_usec) +
            static_cast<std::uint64_t>(ru.ru_stime.tv_usec)) * 1000ULL;
  }
#endif
  return 0;
}

// Per-worker shared communication channels (each structure cache-line isolated).
struct alignas(kCacheLineSize) WorkerChannels {
  SpscRing<RpcRequest> rx_ring;
  StatusMailbox mailbox;
  LiveProbeLine live_probe;  // Touched ONLY under fresh2 policy
  alignas(kCacheLineSize) std::atomic<std::uint64_t> measured_status_msgs{0};
  std::atomic<std::uint64_t> measured_idle_msgs{0};
  std::atomic<std::uint64_t> measured_overrun_msgs{0};

  explicit WorkerChannels(std::size_t ring_cap) : rx_ring(ring_cap) {}
};

// Per-worker private execution & latency stats (zero sharing during run).
struct WorkerStats {
  std::vector<std::pair<std::uint64_t, double>> id_and_lat_us;
  double total_service_us = 0.0;
  std::size_t measured_completed = 0;
  std::uint64_t max_measured_finish_ns = 0;
  std::uint64_t nivcsw_delta = 0;
};

inline double percentile_sorted(const std::vector<double>& sorted, double p) {
  if (sorted.empty()) return 0.0;
  const double idx = p * static_cast<double>(sorted.size() - 1);
  const std::size_t lo = static_cast<std::size_t>(std::floor(idx));
  const std::size_t hi = std::min(sorted.size() - 1, lo + 1);
  const double frac = idx - static_cast<double>(lo);
  return sorted[lo] * (1.0 - frac) + sorted[hi] * frac;
}

}  // namespace detail

class MicrosecondDispatcherEngine {
 public:
  RunMetrics run(const DispatchConfig& cfg,
                 const std::vector<GeneratedRpc>& trace,
                 std::size_t warmup_rpcs) {
    if (cfg.num_workers < 2) throw std::runtime_error("num_workers must be >= 2");
    if (trace.size() <= warmup_rpcs)
      throw std::runtime_error("trace must exceed warmup_rpcs");

    init_clock();

    const int N = cfg.num_workers;
    const double mean_service_ns = cfg.mean_service_us * 1000.0;
    const std::uint64_t interval_ns = static_cast<std::uint64_t>(
        std::max(1000.0, cfg.report_interval_mult * mean_service_ns));
    const double work_thresh_ns = cfg.work_err_mult * mean_service_ns;
    const std::uint64_t overrun_cooldown_ns = static_cast<std::uint64_t>(
        std::max(500.0, cfg.overrun_cooldown_mult * mean_service_ns));
    const std::uint64_t spin_check_ns = static_cast<std::uint64_t>(
        std::max(500.0, cfg.spin_check_mult * mean_service_ns));

    std::vector<std::unique_ptr<detail::WorkerChannels>> channels;
    channels.reserve(N);
    for (int i = 0; i < N; ++i) {
      channels.push_back(std::make_unique<detail::WorkerChannels>(cfg.ring_capacity));
    }
    std::vector<detail::WorkerStats> wstats(N);
    for (int i = 0; i < N; ++i) {
      wstats[i].id_and_lat_us.reserve((trace.size() - warmup_rpcs) / N + 4096);
    }

    // Core assignment: leave CPU 0 for Linux OS/IRQs when enough physical cores
    // exist; prefer distinct non-zero physical cores (even IDs on SMT layouts).
    const std::vector<int>& cores = available_cores();
    std::vector<int> ordered_cores;
    if (cores.size() >= static_cast<std::size_t>(N + 2)) {
      for (std::size_t i = 2; i < cores.size(); i += 2) ordered_cores.push_back(cores[i]);
      ordered_cores.push_back(cores[0]);
      for (std::size_t i = 3; i < cores.size(); i += 2) ordered_cores.push_back(cores[i]);
      ordered_cores.push_back(cores[1]);
    } else if (cores.size() >= static_cast<std::size_t>(N + 1)) {
      for (std::size_t i = 0; i < cores.size(); i += 2) ordered_cores.push_back(cores[i]);
      for (std::size_t i = 1; i < cores.size(); i += 2) ordered_cores.push_back(cores[i]);
    } else {
      ordered_cores = cores;
    }

    std::atomic<int> workers_ready{0};
    std::atomic<std::uint64_t> start_epoch_ns{0};
    std::atomic<bool> measure_active{false};

    const bool worker_needs_periodic =
        cfg.policy == PolicyKind::kPeriodicAsync ||
        cfg.policy == PolicyKind::kPeriodicSync ||
        cfg.policy == PolicyKind::kPeriodicAge ||
        cfg.policy == PolicyKind::kWorkPeriodic;
    const bool worker_async_periodic =
        cfg.policy == PolicyKind::kPeriodicAsync ||
        cfg.policy == PolicyKind::kPeriodicAge;
    const bool worker_uses_msr_et =
        cfg.policy == PolicyKind::kMsrEt || cfg.policy == PolicyKind::kAdaptiveDarc;
    const bool worker_uses_work_error_trigger =
        cfg.policy == PolicyKind::kWorkErrorCompletion ||
        cfg.policy == PolicyKind::kWorkOverrun ||
        cfg.policy == PolicyKind::kAdaptiveDarc;
    const bool worker_checks_work_mid_rpc =
        cfg.policy == PolicyKind::kWorkOverrun ||
        cfg.policy == PolicyKind::kAdaptiveDarc;
    const bool worker_uses_live_probe = cfg.policy == PolicyKind::kFresh2;
    const bool worker_uses_jiq = cfg.policy == PolicyKind::kJiq;
    const bool worker_uses_ack =
        cfg.policy == PolicyKind::kCompletionAck ||
        cfg.policy == PolicyKind::kWorkCompletionAck;

    // Launch N dedicated worker threads.
    std::vector<std::thread> threads;
    threads.reserve(N);
    for (int wid = 0; wid < N; ++wid) {
      threads.emplace_back([&, wid]() {
        if (cfg.pin_cores && !ordered_cores.empty()) {
          pin_current_thread(
              ordered_cores[(wid + 1) % static_cast<int>(ordered_cores.size())]);
        }

        auto& ch = *channels[wid];
        auto& st = wstats[wid];

        std::deque<RpcRequest> local_q;
        double waiting_pred_sum_ns = 0.0;
        std::uint64_t last_seen_seq = 0;
        std::uint64_t head_start_ns = 0;
        bool has_head = false;

        MsrVirtualQueue msr_mirror;
        WorkMirror work_mirror;
        double ewma_rel_err = 0.0;
        std::uint32_t err_samples = 0;

        std::mt19937_64 async_rng(0x9e3779b97f4a7c15ULL ^
                                  static_cast<std::uint64_t>(wid + 1) * 1315423911ULL);
        std::exponential_distribution<double> exp_interval(
            1.0 / static_cast<double>(interval_ns));

        workers_ready.fetch_add(1, std::memory_order_release);
        while (start_epoch_ns.load(std::memory_order_acquire) == 0) {
          cpu_relax();
        }
        const std::uint64_t nivcsw_start = detail::thread_nivcsw();
        const std::uint64_t t0 = start_epoch_ns.load(std::memory_order_relaxed);
        std::uint64_t last_report_ns = t0;
        std::uint64_t next_periodic_ns = UINT64_MAX;
        if (worker_needs_periodic) {
          if (worker_async_periodic) {
            next_periodic_ns =
                t0 + static_cast<std::uint64_t>(std::max(1000.0, exp_interval(async_rng)));
          } else {
            next_periodic_ns = t0 + interval_ns;
          }
        }

        auto publish_report = [&](std::uint64_t now, std::uint32_t flags) {
          const std::uint64_t head_elapsed =
              (has_head && now >= head_start_ns) ? (now - head_start_ns) : 0;
          StatusPayload p;
          p.report_ns = now;
          p.last_seen_seq = last_seen_seq;
          p.head_elapsed_ns = head_elapsed;
          p.queue_len = static_cast<std::uint32_t>(local_q.size());
          p.flags = flags;
          p.ewma_rel_err = static_cast<float>(ewma_rel_err);
          p.err_samples = err_samples;
          ch.mailbox.publish(p);
          last_report_ns = now;

          if (measure_active.load(std::memory_order_relaxed)) {
            if (flags & kFlagIdle) {
              ch.measured_idle_msgs.fetch_add(1, std::memory_order_relaxed);
            } else {
              ch.measured_status_msgs.fetch_add(1, std::memory_order_relaxed);
            }
            if (flags & kFlagWorkOverrun) {
              ch.measured_overrun_msgs.fetch_add(1, std::memory_order_relaxed);
            }
          }
        };

        auto rebuilt_local_work = [&](std::uint64_t now) -> double {
          if (local_q.empty()) return 0.0;
          const std::uint64_t head_elapsed =
              (has_head && now >= head_start_ns) ? (now - head_start_ns) : 0;
          return reconstruct_fifo_work(true, local_q.front().predicted_ns,
                                       head_elapsed, waiting_pred_sum_ns,
                                       mean_service_ns, cfg.overtime_mean1);
        };

        bool shutdown_seen = false;
        auto drain_rx = [&]() {
          RpcRequest req;
          while (ch.rx_ring.try_pop(req)) {
            if (req.is_shutdown) {
              shutdown_seen = true;
              continue;
            }
            last_seen_seq = req.worker_seq;
            if (!local_q.empty()) {
              waiting_pred_sum_ns += static_cast<double>(req.predicted_ns);
            }
            local_q.push_back(req);
            if (worker_uses_msr_et) {
              msr_mirror.on_assign(req.dispatch_ns, mean_service_ns);
            }
            if (worker_uses_work_error_trigger) {
              work_mirror.on_assign(req.dispatch_ns, req.predicted_ns);
            }
            if (worker_uses_live_probe) {
              ch.live_probe.publish(static_cast<std::uint32_t>(local_q.size()),
                                    last_seen_seq);
            }
          }
        };

        auto check_timers_and_triggers = [&](std::uint64_t now, bool on_completion) {
          drain_rx();

          if (worker_needs_periodic && now >= next_periodic_ns) {
            publish_report(now, kFlagPeriodic);
            if (worker_async_periodic) {
              next_periodic_ns =
                  now + static_cast<std::uint64_t>(std::max(1000.0, exp_interval(async_rng)));
            } else {
              do {
                next_periodic_ns += interval_ns;
              } while (next_periodic_ns <= now);
            }
            return;
          }

          const bool active_work_trigger =
              (cfg.policy == PolicyKind::kWorkOverrun) ||
              (cfg.policy == PolicyKind::kWorkErrorCompletion) ||
              (cfg.policy == PolicyKind::kAdaptiveDarc &&
               (err_samples < 32 || ewma_rel_err <= 0.50));
          const bool active_msr_trigger =
              (cfg.policy == PolicyKind::kMsrEt) ||
              (cfg.policy == PolicyKind::kAdaptiveDarc &&
               err_samples >= 32 && ewma_rel_err > 0.50);

          if (active_msr_trigger) {
            msr_mirror.advance(now);
            const int diff = std::abs(static_cast<int>(msr_mirror.size()) -
                                      static_cast<int>(local_q.size()));
            if (diff >= cfg.msr_k) {
              publish_report(now, kFlagMsrEt);
              msr_mirror.reset_on_report(
                  now, static_cast<std::uint32_t>(local_q.size()), mean_service_ns);
              if (worker_uses_work_error_trigger) {
                work_mirror.reset_on_report(now, rebuilt_local_work(now));
              }
              return;
            }
          }

          if (active_work_trigger) {
            // Under work_error_completion, mid-RPC overrun checks are explicitly
            // disabled so we isolate the causal effect of mid-RPC checking.
            if (!on_completion && !worker_checks_work_mid_rpc) return;

            const double rebuilt = rebuilt_local_work(now);
            const double est = work_mirror.value_at(now);
            const double err = std::abs(rebuilt - est);
            if (err >= work_thresh_ns) {
              if (on_completion) {
                publish_report(now, kFlagWorkError);
                work_mirror.reset_on_report(now, rebuilt);
                if (worker_uses_msr_et) {
                  msr_mirror.reset_on_report(
                      now, static_cast<std::uint32_t>(local_q.size()), mean_service_ns);
                }
                return;
              } else if (now >= last_report_ns + overrun_cooldown_ns) {
                publish_report(now, kFlagWorkOverrun);
                work_mirror.reset_on_report(now, rebuilt);
                if (worker_uses_msr_et) {
                  msr_mirror.reset_on_report(
                      now, static_cast<std::uint32_t>(local_q.size()), mean_service_ns);
                }
                return;
              }
            }
          }
        };

        // Main worker event loop.
        while (true) {
          drain_rx();
          if (local_q.empty()) {
            if (shutdown_seen) break;
            const std::uint64_t now = now_ns();
            check_timers_and_triggers(now, false);
            cpu_relax();
            continue;
          }

          const RpcRequest cur = local_q.front();
          has_head = true;
          head_start_ns = now_ns();

          const bool need_mid_rpc_hook =
              worker_needs_periodic || worker_uses_msr_et || worker_checks_work_mid_rpc;
          std::uint64_t finish_ns = 0;
          if (need_mid_rpc_hook) {
            finish_ns = busy_spin_with_hook(
                head_start_ns, cur.service_ns, spin_check_ns,
                [&](std::uint64_t t) { check_timers_and_triggers(t, false); });
          } else {
            finish_ns = busy_spin_ns(head_start_ns, cur.service_ns);
          }

          if (cur.is_measured) {
            const std::uint64_t exec_ns =
                (finish_ns > head_start_ns) ? (finish_ns - head_start_ns) : cur.service_ns;
            const std::int64_t raw_lat_ns =
                static_cast<std::int64_t>(finish_ns) -
                static_cast<std::int64_t>(cur.arrival_ns);
            const std::uint64_t lat_ns = static_cast<std::uint64_t>(
                std::max<std::int64_t>(static_cast<std::int64_t>(exec_ns), raw_lat_ns));
            st.id_and_lat_us.emplace_back(cur.id, static_cast<double>(lat_ns) / 1000.0);
            st.total_service_us += static_cast<double>(exec_ns) / 1000.0;
            ++st.measured_completed;
            if (finish_ns > st.max_measured_finish_ns) {
              st.max_measured_finish_ns = finish_ns;
            }
          }

          const double actual_d = static_cast<double>(cur.service_ns);
          const double pred_d = static_cast<double>(cur.predicted_ns);
          const double rel_err =
              std::min(5.0, std::abs(actual_d - pred_d) / std::max(actual_d, 100.0));
          ewma_rel_err =
              (err_samples == 0) ? rel_err : (0.98 * ewma_rel_err + 0.02 * rel_err);
          ++err_samples;

          local_q.pop_front();
          has_head = false;
          if (!local_q.empty()) {
            waiting_pred_sum_ns =
                std::max(0.0, waiting_pred_sum_ns -
                                  static_cast<double>(local_q.front().predicted_ns));
          } else {
            waiting_pred_sum_ns = 0.0;
          }

          drain_rx();

          if (worker_uses_live_probe) {
            ch.live_probe.publish(static_cast<std::uint32_t>(local_q.size()),
                                  last_seen_seq);
          }

          if (worker_uses_ack) {
            publish_report(finish_ns, kFlagCompletionAck);
          } else if (worker_uses_jiq) {
            if (local_q.empty()) {
              publish_report(finish_ns, kFlagIdle);
            }
          } else {
            check_timers_and_triggers(finish_ns, true);
          }
        }

        const std::uint64_t nivcsw_end = detail::thread_nivcsw();
        st.nivcsw_delta =
            (nivcsw_end >= nivcsw_start) ? (nivcsw_end - nivcsw_start) : 0;
      });
    }

    if (cfg.pin_cores && !ordered_cores.empty()) {
      pin_current_thread(ordered_cores[0]);
    }

    while (workers_ready.load(std::memory_order_acquire) < N) {
      cpu_relax();
    }

    const std::uint64_t disp_nivcsw_start = detail::thread_nivcsw();

    std::vector<std::uint64_t> sent_seq(N, 0);
    std::vector<double> count_est(N, 0.0);
    std::vector<std::uint64_t> count_time_ns(N, 0);
    std::vector<MsrVirtualQueue> disp_msr(N);
    std::vector<WorkMirror> disp_work(N);
    std::vector<std::deque<detail::DispatchedMeta>> disp_history(N);
    std::vector<bool> known_idle(N, cfg.policy == PolicyKind::kJiq);
    std::vector<int> idle_list;
    if (cfg.policy == PolicyKind::kJiq) {
      for (int i = 0; i < N; ++i) idle_list.push_back(i);
    }

    AdaptiveErrorGater adaptive_gater(0.50, 0.40, 64);
    std::uint64_t adaptive_work_decisions = 0;
    std::uint64_t adaptive_total_decisions = 0;

    int rr_idx = 0;
    std::uint64_t measured_probe_msgs = 0;
    std::uint64_t total_dispatch_path_ns = 0;

    const bool disp_polls_mailboxes =
        cfg.policy != PolicyKind::kRandom &&
        cfg.policy != PolicyKind::kRoundRobin &&
        cfg.policy != PolicyKind::kFresh2;
    const bool disp_uses_age_correction = cfg.policy == PolicyKind::kPeriodicAge;
    const bool disp_uses_work =
        cfg.policy == PolicyKind::kWorkPeriodic ||
        cfg.policy == PolicyKind::kWorkCompletionAck ||
        cfg.policy == PolicyKind::kWorkErrorCompletion ||
        cfg.policy == PolicyKind::kWorkOverrun ||
        cfg.policy == PolicyKind::kAdaptiveDarc;
    const bool disp_tracks_history =
        cfg.policy == PolicyKind::kMsrEt || disp_uses_work;

    const std::uint64_t t0 = now_ns();
    for (int i = 0; i < N; ++i) {
      count_time_ns[i] = t0;
      disp_work[i].reset_on_report(t0, 0.0);
    }
    start_epoch_ns.store(t0, std::memory_order_release);

    auto poll_all_mailboxes = [&](std::uint64_t now) {
      if (!disp_polls_mailboxes) return;
      for (int i = 0; i < N; ++i) {
        StatusPayload p;
        if (!channels[i]->mailbox.try_read(p)) continue;

        const std::uint64_t in_flight =
            (sent_seq[i] >= p.last_seen_seq) ? (sent_seq[i] - p.last_seen_seq) : 0;
        const double total_q =
            static_cast<double>(p.queue_len) + static_cast<double>(in_flight);

        count_est[i] = total_q;
        count_time_ns[i] = p.report_ns;

        if (cfg.policy == PolicyKind::kJiq) {
          if ((p.flags & kFlagIdle) && in_flight == 0 && !known_idle[i]) {
            known_idle[i] = true;
            idle_list.push_back(i);
          }
        }

        if (cfg.policy == PolicyKind::kAdaptiveDarc) {
          adaptive_gater.observe_worker_ewma(p.ewma_rel_err, p.err_samples);
        }

        if (disp_tracks_history) {
          auto& hist = disp_history[i];
          const std::uint64_t oldest_live_seq =
              (p.queue_len == 0)
                  ? (p.last_seen_seq + 1)
                  : ((p.last_seen_seq >= p.queue_len - 1)
                         ? (p.last_seen_seq - (p.queue_len - 1))
                         : 1);
          while (!hist.empty() && hist.front().worker_seq < oldest_live_seq) {
            hist.pop_front();
          }

          if (cfg.policy == PolicyKind::kMsrEt ||
              cfg.policy == PolicyKind::kAdaptiveDarc) {
            disp_msr[i].reset_on_report(p.report_ns, p.queue_len, mean_service_ns);
            for (const auto& m : hist) {
              if (m.worker_seq > p.last_seen_seq) {
                disp_msr[i].on_assign(m.dispatch_ns, mean_service_ns);
              }
            }
            disp_msr[i].advance(now);
          }

          if (disp_uses_work) {
            bool has_head = false;
            std::uint64_t head_pred = 0;
            double wait_sum = 0.0;
            for (const auto& m : hist) {
              if (m.worker_seq <= p.last_seen_seq) {
                if (!has_head) {
                  has_head = true;
                  head_pred = m.predicted_ns;
                } else {
                  wait_sum += static_cast<double>(m.predicted_ns);
                }
              }
            }
            const double rebuilt = reconstruct_fifo_work(
                has_head, head_pred, p.head_elapsed_ns, wait_sum,
                mean_service_ns, cfg.overtime_mean1);
            disp_work[i].reset_on_report(p.report_ns, rebuilt);
            for (const auto& m : hist) {
              if (m.worker_seq > p.last_seen_seq) {
                disp_work[i].on_assign(m.dispatch_ns, m.predicted_ns);
              }
            }
          }
        }
      }
    };

    auto pick_min_score = [&](auto&& score_fn, double tie_u) -> int {
      double best = std::numeric_limits<double>::infinity();
      int ties[64];
      int nties = 0;
      for (int i = 0; i < N; ++i) {
        const double sc = score_fn(i);
        if (sc + 1e-6 < best) {
          best = sc;
          ties[0] = i;
          nties = 1;
        } else if (std::abs(sc - best) <= 1e-6) {
          if (nties < 64) ties[nties++] = i;
        }
      }
      if (nties == 1) return ties[0];
      const int idx = std::min(nties - 1, static_cast<int>(tie_u * nties));
      return ties[idx];
    };

    std::uint64_t measure_start_ns = 0;
    std::uint64_t measure_cpu_start_ns = 0;
    const std::size_t total_rpcs = trace.size();

    for (std::size_t idx = 0; idx < total_rpcs; ++idx) {
      const auto& g = trace[idx];
      const std::uint64_t target_arrival_ns = t0 + g.arrival_offset_ns;

      if (idx == warmup_rpcs) {
        measure_start_ns = now_ns();
        measure_cpu_start_ns = detail::thread_cpu_ns();
        measure_active.store(true, std::memory_order_release);
      }

      std::uint64_t now = now_ns();
      while (now < target_arrival_ns) {
        poll_all_mailboxes(now);
        cpu_relax();
        now = now_ns();
      }

      const std::uint64_t d_start = now;
      poll_all_mailboxes(d_start);

      int chosen = 0;
      switch (cfg.policy) {
        case PolicyKind::kRandom:
          chosen = g.cand_a;
          break;

        case PolicyKind::kRoundRobin:
          chosen = rr_idx;
          rr_idx = (rr_idx + 1) % N;
          break;

        case PolicyKind::kFresh2: {
          const int a = g.cand_a;
          const int b = g.cand_b;
          const auto read_live_q = [&](int w) -> std::uint64_t {
            const auto snapshot = channels[w]->live_probe.load();
            const std::uint64_t inflight =
                (sent_seq[w] >= snapshot.last_seen_seq)
                    ? (sent_seq[w] - snapshot.last_seen_seq) : 0;
            return static_cast<std::uint64_t>(snapshot.queue_len) + inflight;
          };
          const std::uint64_t qa = read_live_q(a);
          const std::uint64_t qb = read_live_q(b);
          if (qa < qb) chosen = a;
          else if (qb < qa) chosen = b;
          else chosen = (g.tie_u < 0.5) ? a : b;
          if (idx >= warmup_rpcs) measured_probe_msgs += 4;
          break;
        }

        case PolicyKind::kJiq: {
          if (!idle_list.empty()) {
            const std::size_t pick = std::min(
                idle_list.size() - 1,
                static_cast<std::size_t>(g.tie_u * static_cast<double>(idle_list.size())));
            chosen = idle_list[pick];
            idle_list[pick] = idle_list.back();
            idle_list.pop_back();
            known_idle[chosen] = false;
          } else {
            chosen = g.cand_a;
          }
          break;
        }

        case PolicyKind::kCompletionAck:
        case PolicyKind::kPeriodicAsync:
        case PolicyKind::kPeriodicSync:
        case PolicyKind::kPeriodicAge: {
          chosen = pick_min_score(
              [&](int i) {
                if (!disp_uses_age_correction) return count_est[i];
                const double age_jobs =
                    (d_start > count_time_ns[i])
                        ? (static_cast<double>(d_start - count_time_ns[i]) /
                           mean_service_ns)
                        : 0.0;
                return std::max(0.0, count_est[i] - age_jobs);
              },
              g.tie_u);
          break;
        }

        case PolicyKind::kMsrEt: {
          for (int i = 0; i < N; ++i) disp_msr[i].advance(d_start);
          chosen = pick_min_score(
              [&](int i) { return static_cast<double>(disp_msr[i].size()); },
              g.tie_u);
          break;
        }

        case PolicyKind::kWorkPeriodic:
        case PolicyKind::kWorkCompletionAck:
        case PolicyKind::kWorkErrorCompletion:
        case PolicyKind::kWorkOverrun: {
          chosen = pick_min_score(
              [&](int i) { return disp_work[i].value_at(d_start); }, g.tie_u);
          break;
        }

        case PolicyKind::kAdaptiveDarc: {
          const bool work_mode = adaptive_gater.use_work_mode();
          if (idx >= warmup_rpcs) {
            ++adaptive_total_decisions;
            if (work_mode) ++adaptive_work_decisions;
          }
          if (work_mode) {
            chosen = pick_min_score(
                [&](int i) { return disp_work[i].value_at(d_start); }, g.tie_u);
          } else {
            for (int i = 0; i < N; ++i) disp_msr[i].advance(d_start);
            chosen = pick_min_score(
                [&](int i) { return static_cast<double>(disp_msr[i].size()); },
                g.tie_u);
          }
          break;
        }
      }

      const std::uint64_t wseq = ++sent_seq[chosen];
      const std::uint64_t disp_ts = now_ns();
      RpcRequest req;
      req.id = g.id;
      req.worker_seq = wseq;
      req.arrival_ns = target_arrival_ns;
      req.dispatch_ns = disp_ts;
      req.service_ns = g.service_ns;
      req.predicted_ns = g.predicted_ns;
      req.rpc_type = g.rpc_type;
      req.is_measured = (idx >= warmup_rpcs) ? 1 : 0;
      req.is_shutdown = 0;

      while (!channels[chosen]->rx_ring.try_push(req)) {
        poll_all_mailboxes(now_ns());
        cpu_relax();
      }

      if (disp_uses_age_correction) {
        const double age_jobs =
            (disp_ts > count_time_ns[chosen])
                ? (static_cast<double>(disp_ts - count_time_ns[chosen]) /
                   mean_service_ns)
                : 0.0;
        count_est[chosen] = std::max(0.0, count_est[chosen] - age_jobs) + 1.0;
        count_time_ns[chosen] = disp_ts;
      } else {
        count_est[chosen] += 1.0;
      }
      if (disp_tracks_history) {
        disp_history[chosen].push_back(
            detail::DispatchedMeta{wseq, disp_ts, g.predicted_ns});
        if (cfg.policy == PolicyKind::kMsrEt ||
            cfg.policy == PolicyKind::kAdaptiveDarc) {
          disp_msr[chosen].on_assign(disp_ts, mean_service_ns);
        }
        if (disp_uses_work) {
          disp_work[chosen].on_assign(disp_ts, g.predicted_ns);
        }
      }

      const std::uint64_t d_end = now_ns();
      if (idx >= warmup_rpcs) {
        total_dispatch_path_ns += (d_end - d_start);
      }
    }

    const std::uint64_t measure_dispatch_end_ns = now_ns();
    // Includes mailbox polling and busy-waiting between arrivals. Excludes
    // worker drain after the last dispatch; workers use separate CPU threads.
    const std::uint64_t measure_cpu_end_ns = detail::thread_cpu_ns();
    measure_active.store(false, std::memory_order_release);

    for (int i = 0; i < N; ++i) {
      RpcRequest stop{};
      stop.is_shutdown = 1;
      while (!channels[i]->rx_ring.try_push(stop)) {
        cpu_relax();
      }
    }
    for (auto& th : threads) th.join();

    const std::uint64_t disp_nivcsw_end = detail::thread_nivcsw();
    std::uint64_t total_nivcsw =
        (disp_nivcsw_end >= disp_nivcsw_start) ? (disp_nivcsw_end - disp_nivcsw_start) : 0;

    const std::size_t expected_meas = trace.size() - warmup_rpcs;
    std::vector<double> all_lat;
    all_lat.reserve(expected_meas);

    double total_srv = 0.0;
    double early_lat_sum = 0.0, late_lat_sum = 0.0;
    std::size_t early_cnt = 0, late_cnt = 0;
    const std::uint64_t early_cutoff_id = warmup_rpcs + expected_meas / 4;
    const std::uint64_t late_cutoff_id = warmup_rpcs + (3 * expected_meas) / 4;

    std::uint64_t status_msgs = 0, idle_msgs = 0, overrun_msgs = 0;
    std::uint64_t max_finish_ns = measure_dispatch_end_ns;

    for (int i = 0; i < N; ++i) {
      for (const auto& [id, lat] : wstats[i].id_and_lat_us) {
        all_lat.push_back(lat);
        if (id < early_cutoff_id) {
          early_lat_sum += lat;
          ++early_cnt;
        } else if (id >= late_cutoff_id) {
          late_lat_sum += lat;
          ++late_cnt;
        }
      }
      total_srv += wstats[i].total_service_us;
      status_msgs += channels[i]->measured_status_msgs.load();
      idle_msgs += channels[i]->measured_idle_msgs.load();
      overrun_msgs += channels[i]->measured_overrun_msgs.load();
      total_nivcsw += wstats[i].nivcsw_delta;
      if (wstats[i].max_measured_finish_ns > max_finish_ns) {
        max_finish_ns = wstats[i].max_measured_finish_ns;
      }
    }

    std::sort(all_lat.begin(), all_lat.end());
    const double sum_lat = std::accumulate(all_lat.begin(), all_lat.end(), 0.0);
    const std::size_t n_meas = all_lat.size();

    const double dispatch_elapsed_sec =
        static_cast<double>(
            std::max<std::uint64_t>(1, measure_dispatch_end_ns - measure_start_ns)) /
        1e9;
    const double drain_elapsed_sec =
        static_cast<double>(
            std::max<std::uint64_t>(1, max_finish_ns - measure_start_ns)) /
        1e9;
    const std::uint64_t total_msgs = status_msgs + idle_msgs + measured_probe_msgs;

    const double early_mean = early_cnt > 0 ? early_lat_sum / early_cnt : 1.0;
    const double late_mean = late_cnt > 0 ? late_lat_sum / late_cnt : 1.0;

    RunMetrics m;
    m.policy = policy_name(cfg.policy);
    m.num_workers = N;
    m.measured_rpcs = n_meas;
    m.dispatch_elapsed_sec = dispatch_elapsed_sec;
    m.drain_elapsed_sec = drain_elapsed_sec;
    m.dispatch_rate_krps = (static_cast<double>(n_meas) / dispatch_elapsed_sec) / 1000.0;
    m.completed_krps = (static_cast<double>(n_meas) / drain_elapsed_sec) / 1000.0;
    m.mean_us = n_meas > 0 ? sum_lat / static_cast<double>(n_meas) : 0.0;
    m.p50_us = detail::percentile_sorted(all_lat, 0.50);
    m.p95_us = detail::percentile_sorted(all_lat, 0.95);
    m.p99_us = detail::percentile_sorted(all_lat, 0.99);
    m.p999_us = detail::percentile_sorted(all_lat, 0.999);
    m.status_messages = status_msgs;
    m.probe_messages = measured_probe_msgs;
    m.idle_messages = idle_msgs;
    m.overrun_alerts = overrun_msgs;
    m.protocol_msgs_per_rpc =
        n_meas > 0 ? static_cast<double>(total_msgs) / static_cast<double>(n_meas) : 0.0;
    m.dispatch_path_ns_per_rpc =
        n_meas > 0
            ? static_cast<double>(total_dispatch_path_ns) / static_cast<double>(n_meas)
            : 0.0;
    m.dispatcher_thread_cpu_ns_per_rpc =
        n_meas > 0 && measure_cpu_end_ns >= measure_cpu_start_ns
            ? static_cast<double>(measure_cpu_end_ns - measure_cpu_start_ns) /
                  static_cast<double>(n_meas)
            : 0.0;
    m.mean_service_actual_us =
        n_meas > 0 ? total_srv / static_cast<double>(n_meas) : 0.0;
    m.involuntary_ctx_switches = total_nivcsw;
    m.latency_growth_ratio = (early_mean > 0.0) ? (late_mean / early_mean) : 1.0;
    m.adaptive_work_frac =
        adaptive_total_decisions > 0
            ? static_cast<double>(adaptive_work_decisions) /
                  static_cast<double>(adaptive_total_decisions)
            : 0.0;
    m.adaptive_final_ewma = adaptive_gater.cluster_ewma();
    return m;
  }
};

}  // namespace rpc_disp
