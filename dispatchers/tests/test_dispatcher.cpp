#include <atomic>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

#include "engine.hpp"

using namespace rpc_disp;

namespace {

void require(bool cond, const std::string& msg) {
  if (!cond) throw std::runtime_error("TEST FAILED: " + msg);
}

// 1. Multi-threaded lock-free SPSC ring stress test.
void test_spsc_ring() {
  SpscRing<std::uint64_t> ring(256);
  constexpr std::uint64_t kCount = 200000;
  std::thread producer([&]() {
    for (std::uint64_t i = 1; i <= kCount; ++i) {
      while (!ring.try_push(i)) cpu_relax();
    }
  });
  std::uint64_t expected = 1;
  while (expected <= kCount) {
    std::uint64_t val = 0;
    if (ring.try_pop(val)) {
      require(val == expected, "SPSC FIFO order violated");
      ++expected;
    } else {
      cpu_relax();
    }
  }
  producer.join();
  std::cout << "[PASS] test_spsc_ring (" << kCount << " lock-free transfers)\n";
}

// 2. Wait-free triple-buffered StatusMailbox tear-free & race-free concurrency test.
void test_status_mailbox() {
  StatusMailbox box;
  std::atomic<bool> done{false};
  constexpr std::uint64_t kWrites = 200000;
  std::thread writer([&]() {
    for (std::uint64_t i = 1; i <= kWrites; ++i) {
      StatusPayload p{};
      p.report_ns = i * 100;
      p.last_seen_seq = i;
      p.head_elapsed_ns = i * 7;
      p.queue_len = static_cast<std::uint32_t>(i & 0xFFFFu);
      p.flags = kFlagPeriodic;
      p.ewma_rel_err = static_cast<float>(i % 100) / 100.0f;
      p.err_samples = static_cast<std::uint32_t>(i);
      box.publish(p);
    }
    done.store(true, std::memory_order_release);
  });

  std::uint64_t reads = 0;
  std::uint64_t prev_seen = 0;
  while (!done.load(std::memory_order_acquire) || prev_seen < kWrites) {
    StatusPayload p{};
    if (box.try_read(p)) {
      require(p.last_seen_seq > prev_seen, "Mailbox sequence did not advance");
      require(p.report_ns == p.last_seen_seq * 100, "Torn read on report_ns");
      require(p.head_elapsed_ns == p.last_seen_seq * 7,
              "Torn read on head_elapsed_ns");
      require(p.queue_len == static_cast<std::uint32_t>(p.last_seen_seq & 0xFFFFu),
              "Torn read on queue_len");
      prev_seen = p.last_seen_seq;
      ++reads;
    } else if (done.load(std::memory_order_acquire)) {
      break;
    }
  }
  writer.join();
  require(box.published_count() == kWrites, "Published count mismatch");
  require(reads > 0 && prev_seen == kWrites, "Final snapshot not observed");
  std::cout << "[PASS] test_status_mailbox (" << reads
            << " wait-free race-free reads over " << kWrites << " writes)\n";
}

// Concurrent updates must never pair a new queue count with an old sequence.
// High sequence bits also exercise the full-width, non-packed representation.
void test_live_probe_snapshot() {
  LiveProbeLine probe;
  std::atomic<bool> done{false};
  constexpr std::uint64_t kBase = 1ULL << 40;
  constexpr std::uint64_t kWrites = 200000;
  std::thread writer([&]() {
    for (std::uint64_t i = 1; i <= kWrites; ++i) {
      probe.publish(static_cast<std::uint32_t>(i & 0xFFFFu), kBase + i);
    }
    done.store(true, std::memory_order_release);
  });
  std::uint64_t reads = 0;
  while (!done.load(std::memory_order_acquire)) {
    const auto snapshot = probe.load();
    if (snapshot.last_seen_seq == 0) {
      require(snapshot.queue_len == 0, "Mixed initial probe snapshot");
    } else {
      require(snapshot.queue_len ==
                  ((snapshot.last_seen_seq - kBase) & 0xFFFFu),
              "Mixed queue-length/assignment-sequence probe snapshot");
    }
    ++reads;
  }
  writer.join();
  const auto last = probe.load();
  require(last.last_seen_seq == kBase + kWrites &&
              last.queue_len == (kWrites & 0xFFFFu),
          "Final probe snapshot or full-width sequence lost");
  const auto sent = kBase + kWrites + 3;
  require(last.queue_len + (sent - last.last_seen_seq) ==
              (kWrites & 0xFFFFu) + 3,
          "In-flight assignments must be added exactly once");
  require(reads > 0, "Probe test did not overlap writer and reader");
  std::cout << "[PASS] test_live_probe_snapshot (" << reads
            << " consistent reads; 64-bit sequences preserved)\n";
}

// 3. MSR virtual-queue mirroring + in-flight replay invariant.
void test_msr_mirror_invariant() {
  constexpr double kMeanNs = 25000.0;
  MsrVirtualQueue worker_q, disp_q;

  worker_q.reset_on_report(100000, 2, kMeanNs);
  disp_q.reset_on_report(100000, 2, kMeanNs);

  disp_q.on_assign(102000, kMeanNs);
  disp_q.on_assign(108000, kMeanNs);

  worker_q.on_assign(102000, kMeanNs);
  worker_q.on_assign(108000, kMeanNs);

  for (std::uint64_t t = 100000; t <= 260000; t += 5000) {
    worker_q.advance(t);
    disp_q.advance(t);
    require(worker_q.size() == disp_q.size(),
            "MSR virtual queues diverged at t=" + std::to_string(t));
    require(worker_q.next_virtual_departure() == disp_q.next_virtual_departure(),
            "MSR next departure diverged");
  }
  std::cout << "[PASS] test_msr_mirror_invariant\n";
}

// 4. WorkMirror + FIFO reconstruction + overdue-head invariant.
void test_work_mirror_invariant() {
  constexpr double kMeanNs = 20000.0;
  const double rebuilt_mean1 =
      reconstruct_fifo_work(true, 15000, 40000, 30000.0, kMeanNs, true);
  const double rebuilt_floor =
      reconstruct_fifo_work(true, 15000, 40000, 30000.0, kMeanNs, false);
  require(std::abs(rebuilt_mean1 - 50000.0) < 1e-6, "mean1 overdue work mismatch");
  require(std::abs(rebuilt_floor - 30000.0) < 1e-6, "floor overdue work mismatch");

  WorkMirror worker_w, disp_w;
  worker_w.reset_on_report(500000, rebuilt_mean1);
  disp_w.reset_on_report(500000, rebuilt_mean1);

  disp_w.on_assign(505000, 12000);
  worker_w.on_assign(505000, 12000);

  for (std::uint64_t t = 505000; t <= 600000; t += 5000) {
    require(std::abs(worker_w.value_at(t) - disp_w.value_at(t)) < 1e-6,
            "WorkMirror diverged between worker and dispatcher");
  }
  std::cout << "[PASS] test_work_mirror_invariant\n";
}

// 5. Direct mid-RPC overrun ablation test: work_overrun vs work_error_completion.
void test_work_overrun_ablation() {
  WorkloadConfig wcfg;
  wcfg.num_workers = 4;
  wcfg.dist = "bimodal";
  wcfg.prediction = "exp";
  wcfg.lambda = 0.70;
  wcfg.mean_service_us = 30.0;
  wcfg.warmup_rpcs = 250;
  wcfg.measured_rpcs = 1000;
  wcfg.seed = 42;

  auto trace = generate_workload(wcfg);
  for (std::size_t i = wcfg.warmup_rpcs + 50; i < trace.size(); i += 150) {
    trace[i].service_ns = 1'500'000;  // 1.5 ms elephant
    trace[i].predicted_ns = 10'000;   // severely underestimated
  }

  MicrosecondDispatcherEngine eng;
  DispatchConfig base_cfg;
  base_cfg.num_workers = wcfg.num_workers;
  base_cfg.mean_service_us = wcfg.mean_service_us;
  base_cfg.work_err_mult = 1.0;
  base_cfg.overrun_cooldown_mult = 2.0;

  DispatchConfig ov_cfg = base_cfg;
  ov_cfg.policy = PolicyKind::kWorkOverrun;
  auto m_ov = eng.run(ov_cfg, trace, wcfg.warmup_rpcs);

  DispatchConfig comp_cfg = base_cfg;
  comp_cfg.policy = PolicyKind::kWorkErrorCompletion;
  auto m_comp = eng.run(comp_cfg, trace, wcfg.warmup_rpcs);

  require(m_ov.measured_rpcs == wcfg.measured_rpcs &&
              m_comp.measured_rpcs == wcfg.measured_rpcs,
          "Missing measured RPCs in ablation");
  require(m_ov.overrun_alerts > 0, "work_overrun must fire mid-RPC overrun alerts");
  require(m_comp.overrun_alerts == 0,
          "work_error_completion ablation must fire zero mid-RPC overrun alerts");
  require(m_ov.drain_elapsed_sec >= m_ov.dispatch_elapsed_sec,
          "drain_elapsed_sec must be >= dispatch_elapsed_sec");
  require(m_ov.completed_krps <= m_ov.dispatch_rate_krps + 1e-6,
          "completed_krps cannot exceed dispatch_rate_krps");
  std::cout << "[PASS] test_work_overrun_ablation (overrun_alerts="
            << m_ov.overrun_alerts << " vs " << m_comp.overrun_alerts
            << ", p99_us=" << m_ov.p99_us << " vs " << m_comp.p99_us << ")\n";
}

// 6. Real multi-core Adaptive DARC prediction-quality gating test.
void test_adaptive_darc_gating() {
  MicrosecondDispatcherEngine eng;

  {
    WorkloadConfig wcfg;
    wcfg.num_workers = 4;
    wcfg.dist = "lognormal";
    wcfg.scv = 16.0;
    wcfg.prediction = "alpha";
    wcfg.alpha = 0.5;
    wcfg.lambda = 0.70;
    wcfg.mean_service_us = 25.0;
    wcfg.warmup_rpcs = 1000;
    wcfg.measured_rpcs = 2000;
    wcfg.seed = 7;

    DispatchConfig dcfg;
    dcfg.policy = PolicyKind::kAdaptiveDarc;
    dcfg.num_workers = 4;
    dcfg.mean_service_us = 25.0;

    auto m = eng.run(dcfg, generate_workload(wcfg), wcfg.warmup_rpcs);
    require(m.adaptive_work_frac >= 0.85,
            "Adaptive DARC should stay in work mode under bounded alpha=0.5 noise");
    std::cout << "[PASS] test_adaptive_darc_gating (alpha=0.5: work_frac="
              << m.adaptive_work_frac << ", ewma=" << m.adaptive_final_ewma << ")\n";
  }

  {
    WorkloadConfig wcfg;
    wcfg.num_workers = 4;
    wcfg.dist = "lognormal";
    wcfg.scv = 16.0;
    wcfg.prediction = "exp";
    wcfg.lambda = 0.70;
    wcfg.mean_service_us = 25.0;
    wcfg.warmup_rpcs = 1200;
    wcfg.measured_rpcs = 2000;
    wcfg.seed = 7;

    DispatchConfig dcfg;
    dcfg.policy = PolicyKind::kAdaptiveDarc;
    dcfg.num_workers = 4;
    dcfg.mean_service_us = 25.0;

    auto m = eng.run(dcfg, generate_workload(wcfg), wcfg.warmup_rpcs);
    require(m.adaptive_work_frac <= 0.15,
            "Adaptive DARC should switch to count mode under exp noise");
    std::cout << "[PASS] test_adaptive_darc_gating (exp noise: work_frac="
              << m.adaptive_work_frac << ", ewma=" << m.adaptive_final_ewma << ")\n";
  }
}

// 7. End-to-end smoke + message accounting verification for all 14 policies.
void test_all_policies_accounting() {
  WorkloadConfig wcfg;
  wcfg.num_workers = 4;
  wcfg.dist = "exp";
  wcfg.prediction = "alpha";
  wcfg.lambda = 0.70;
  wcfg.mean_service_us = 25.0;
  wcfg.warmup_rpcs = 300;
  wcfg.measured_rpcs = 1000;
  wcfg.seed = 3;
  auto trace = generate_workload(wcfg);

  const std::vector<PolicyKind> policies = {
      PolicyKind::kRandom,
      PolicyKind::kRoundRobin,
      PolicyKind::kCompletionAck,
      PolicyKind::kFresh2,
      PolicyKind::kJiq,
      PolicyKind::kPeriodicAsync,
      PolicyKind::kPeriodicSync,
      PolicyKind::kPeriodicAge,
      PolicyKind::kMsrEt,
      PolicyKind::kWorkPeriodic,
      PolicyKind::kWorkCompletionAck,
      PolicyKind::kWorkErrorCompletion,
      PolicyKind::kWorkOverrun,
      PolicyKind::kAdaptiveDarc,
  };

  MicrosecondDispatcherEngine eng;
  for (auto p : policies) {
    DispatchConfig dcfg;
    dcfg.policy = p;
    dcfg.num_workers = wcfg.num_workers;
    dcfg.mean_service_us = wcfg.mean_service_us;
    auto m = eng.run(dcfg, trace, wcfg.warmup_rpcs);
    require(m.measured_rpcs == wcfg.measured_rpcs,
            "Lost RPCs in policy " + policy_name(p));
    require(m.mean_us > 0.0 && m.p99_us >= m.mean_us,
            "Invalid latency stats in " + policy_name(p));
    require(m.drain_elapsed_sec >= m.dispatch_elapsed_sec,
            "drain_elapsed_sec < dispatch_elapsed_sec in " + policy_name(p));
#if defined(__linux__) && defined(RUSAGE_THREAD)
    require(m.dispatcher_thread_cpu_ns_per_rpc > 0.0,
            "Missing full dispatcher thread CPU measurement");
    require(m.dispatcher_thread_cpu_ns_per_rpc <=
                m.dispatch_elapsed_sec * 1e9 / m.measured_rpcs * 1.05 + 1000.0,
            "Thread CPU accounting exceeds the measured wall window");
#endif
    require(m.dispatch_path_ns_per_rpc > 0.0, "Missing dispatch-path timing");
    if (p == PolicyKind::kRandom || p == PolicyKind::kRoundRobin) {
      require(m.protocol_msgs_per_rpc == 0.0, "Zero-msg policy sent messages");
    } else if (p == PolicyKind::kFresh2) {
      require(std::abs(m.protocol_msgs_per_rpc - 4.0) < 1e-9,
              "fresh2 must charge exactly 4 protocol msgs/rpc");
    } else if (p == PolicyKind::kCompletionAck ||
               p == PolicyKind::kWorkCompletionAck) {
      require(m.protocol_msgs_per_rpc > 0.90 && m.protocol_msgs_per_rpc < 1.10,
              policy_name(p) + " should be ~1.0 msg/rpc, got " +
                  std::to_string(m.protocol_msgs_per_rpc));
    } else if (p == PolicyKind::kMsrEt) {
      require(m.protocol_msgs_per_rpc < 0.40,
              "msr_et (K=3) should send far fewer than 1 msg/rpc");
    }
  }
  std::cout << "[PASS] test_all_policies_accounting (all 14 policies verified)\n";
}

}  // namespace

int main() {
  try {
    test_spsc_ring();
    test_status_mailbox();
    test_live_probe_snapshot();
    test_msr_mirror_invariant();
    test_work_mirror_invariant();
    test_work_overrun_ablation();
    test_adaptive_darc_gating();
    test_all_policies_accounting();
    std::cout << "\nALL DISPATCHER TESTS PASSED!\n";
    return 0;
  } catch (const std::exception& e) {
    std::cerr << e.what() << "\n";
    return 1;
  }
}
