#pragma once

#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <thread>
#include <vector>

#if defined(__linux__)
#include <pthread.h>
#include <sched.h>
#endif

#if defined(__x86_64__) || defined(_M_X64)
#include <x86intrin.h>
#endif

namespace rpc_disp {

inline const std::vector<int>& available_cores() {
  static const std::vector<int> cached = []() {
    std::vector<int> cores;
#if defined(__linux__)
    cpu_set_t set;
    CPU_ZERO(&set);
    if (sched_getaffinity(0, sizeof(set), &set) == 0) {
      for (int i = 0; i < CPU_SETSIZE; ++i) {
        if (CPU_ISSET(i, &set)) cores.push_back(i);
      }
    }
#endif
    if (cores.empty()) {
      unsigned hw = std::thread::hardware_concurrency();
      if (hw == 0) hw = 1;
      for (unsigned i = 0; i < hw; ++i) cores.push_back(static_cast<int>(i));
    }
    return cores;
  }();
  return cached;
}

inline bool pin_current_thread(int core_id) noexcept {
#if defined(__linux__)
  if (core_id < 0) return false;
  cpu_set_t set;
  CPU_ZERO(&set);
  CPU_SET(core_id, &set);
  return pthread_setaffinity_np(pthread_self(), sizeof(set), &set) == 0;
#else
  (void)core_id;
  return false;
#endif
}

namespace detail {

#if defined(__x86_64__) || defined(_M_X64)
constexpr std::size_t kMaxCpus = 256;

struct CpuTscAnchor {
  std::uint64_t base_tsc = 0;
  std::uint64_t base_ns = 0;
  bool valid = false;
};

struct TscCalibration {
  double ns_per_tick = 1.0;
  std::array<CpuTscAnchor, kMaxCpus> anchors{};

  static std::uint64_t steady_ns() noexcept {
    using Clock = std::chrono::steady_clock;
    return static_cast<std::uint64_t>(
        std::chrono::duration_cast<std::chrono::nanoseconds>(
            Clock::now().time_since_epoch())
            .count());
  }

  TscCalibration() {
    // 1. Measure invariant TSC tick rate on a single pinned core over 25 ms.
    const auto cores = available_cores();
    const int ref_core = cores.empty() ? 0 : cores[0];
    std::thread freq_th([&]() {
      pin_current_thread(ref_core);
      unsigned aux = 0;
      const std::uint64_t t0 = steady_ns();
      const std::uint64_t c0 = __rdtscp(&aux);
      while (steady_ns() - t0 < 25'000'000ULL) {
        __builtin_ia32_pause();
      }
      const std::uint64_t t1 = steady_ns();
      const std::uint64_t c1 = __rdtscp(&aux);
      ns_per_tick = static_cast<double>(t1 - t0) /
                    static_cast<double>(c1 > c0 ? (c1 - c0) : 1ULL);
    });
    freq_th.join();

    // 2. Calibrate per-CPU TSC offset against steady_clock so every core shares
    //    one global nanosecond epoch even if BIOS/suspend introduced a per-core
    //    TSC offset (e.g., Core 0 offset on AMD Ryzen laptops).
    for (int c : cores) {
      if (c < 0 || static_cast<std::size_t>(c) >= kMaxCpus) continue;
      std::thread cal_th([&, c]() {
        pin_current_thread(c);
        std::uint64_t best_span = UINT64_MAX;
        CpuTscAnchor best{};
        for (int iter = 0; iter < 7; ++iter) {
          unsigned aux = 0;
          const std::uint64_t t0 = steady_ns();
          const std::uint64_t tsc = __rdtscp(&aux);
          const std::uint64_t t1 = steady_ns();
          const std::uint64_t span = t1 - t0;
          if (span < best_span) {
            best_span = span;
            best.base_tsc = tsc;
            best.base_ns = t0 + span / 2;
            best.valid = true;
          }
        }
        anchors[static_cast<std::size_t>(c)] = best;
      });
      cal_th.join();
    }
  }
};

inline const TscCalibration& tsc_cal() noexcept {
  static const TscCalibration cal;
  return cal;
}
#endif

}  // namespace detail

inline void init_clock() noexcept {
#if defined(__x86_64__) || defined(_M_X64)
  (void)detail::tsc_cal();
#endif
}

// ~17ns globally synchronized monotonic clock using per-CPU calibrated RDTSCP.
inline std::uint64_t now_ns() noexcept {
#if defined(__x86_64__) || defined(_M_X64)
  const auto& cal = detail::tsc_cal();
  unsigned aux = 0;
  const std::uint64_t tsc = __rdtscp(&aux);
  const std::size_t cpu = static_cast<std::size_t>(aux & 0xFFFu);
  if (cpu < detail::kMaxCpus && cal.anchors[cpu].valid) {
    const auto& a = cal.anchors[cpu];
    const std::int64_t dt = static_cast<std::int64_t>(tsc - a.base_tsc);
    const double dns = static_cast<double>(dt) * cal.ns_per_tick;
    const std::int64_t ns =
        static_cast<std::int64_t>(a.base_ns) + static_cast<std::int64_t>(dns);
    return ns > 0 ? static_cast<std::uint64_t>(ns) : 0ULL;
  }
  return detail::TscCalibration::steady_ns();
#else
  using Clock = std::chrono::steady_clock;
  return static_cast<std::uint64_t>(
      std::chrono::duration_cast<std::chrono::nanoseconds>(
          Clock::now().time_since_epoch())
          .count());
#endif
}

inline void cpu_relax() noexcept {
#if defined(__x86_64__) || defined(__i386__)
  __builtin_ia32_pause();
#elif defined(__aarch64__)
  asm volatile("yield" ::: "memory");
#else
  std::this_thread::yield();
#endif
}

template <typename CheckFn>
inline std::uint64_t busy_spin_with_hook(std::uint64_t start_ns,
                                         std::uint64_t duration_ns,
                                         std::uint64_t check_interval_ns,
                                         CheckFn&& on_check) noexcept {
  const std::uint64_t end_ns = start_ns + duration_ns;
  std::uint64_t next_check =
      check_interval_ns > 0 ? start_ns + check_interval_ns : UINT64_MAX;
  std::uint64_t cur = now_ns();
  while (cur < end_ns) {
    if (cur >= next_check) {
      on_check(cur);
      next_check = cur + check_interval_ns;
    }
    asm volatile("" ::: "memory");
    cur = now_ns();
  }
  return cur;
}

inline std::uint64_t busy_spin_ns(std::uint64_t start_ns,
                                  std::uint64_t duration_ns) noexcept {
  const std::uint64_t end_ns = start_ns + duration_ns;
  std::uint64_t cur = now_ns();
  while (cur < end_ns) {
    asm volatile("" ::: "memory");
    cur = now_ns();
  }
  return cur;
}

}  // namespace rpc_disp
