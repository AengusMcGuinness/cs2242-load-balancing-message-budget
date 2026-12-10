#pragma once

#include <atomic>
#include <cstddef>
#include <cstdint>
#include <type_traits>
#include <vector>

namespace rpc_disp {

constexpr std::size_t kCacheLineSize = 64;

// Lock-free Single-Producer Single-Consumer ring buffer with separate
// cache lines for producer head, consumer tail, and cached indices.
template <typename T>
class SpscRing {
  static_assert(std::is_trivially_copyable_v<T>,
                "SpscRing element must be trivially copyable");

 public:
  explicit SpscRing(std::size_t capacity_pow2 = 16384)
      : mask_(next_pow2(capacity_pow2) - 1), buf_(mask_ + 1) {}

  SpscRing(const SpscRing&) = delete;
  SpscRing& operator=(const SpscRing&) = delete;

  std::size_t capacity() const noexcept { return mask_; }

  bool try_push(const T& item) noexcept {
    const std::size_t h = head_.load(std::memory_order_relaxed);
    const std::size_t next = (h + 1) & mask_;
    if (next == cached_tail_) {
      cached_tail_ = tail_.load(std::memory_order_acquire);
      if (next == cached_tail_) return false;
    }
    buf_[h] = item;
    head_.store(next, std::memory_order_release);
    return true;
  }

  bool try_pop(T& out) noexcept {
    const std::size_t t = tail_.load(std::memory_order_relaxed);
    if (t == cached_head_) {
      cached_head_ = head_.load(std::memory_order_acquire);
      if (t == cached_head_) return false;
    }
    out = buf_[t];
    tail_.store((t + 1) & mask_, std::memory_order_release);
    return true;
  }

 private:
  static std::size_t next_pow2(std::size_t n) noexcept {
    std::size_t p = 16;
    while (p < n) p <<= 1;
    return p;
  }

  const std::size_t mask_;
  std::vector<T> buf_;

  alignas(kCacheLineSize) std::atomic<std::size_t> head_{0};
  std::size_t cached_tail_{0};

  alignas(kCacheLineSize) std::atomic<std::size_t> tail_{0};
  std::size_t cached_head_{0};
};

// Single-cache-line status snapshot sent from worker -> dispatcher.
struct alignas(kCacheLineSize) StatusPayload {
  std::uint64_t report_ns = 0;        // Worker wall-clock time of snapshot
  std::uint64_t last_seen_seq = 0;    // Last per-worker dispatch seq observed
  std::uint64_t head_elapsed_ns = 0;  // Service received by head RPC (0 if idle)
  std::uint32_t queue_len = 0;        // Actual jobs at worker (incl. head)
  std::uint32_t flags = 0;            // Bitmask: periodic, msr_et, overrun, idle, ack
  float ewma_rel_err = 0.0f;          // Piggybacked prediction relative-error EWMA
  std::uint32_t err_samples = 0;      // Number of completed RPCs in EWMA
};

static_assert(sizeof(StatusPayload) <= kCacheLineSize,
              "StatusPayload must fit inside a single 64-byte cache line");

// Wait-free, C++20 data-race-free 3-slot triple buffer for worker -> dispatcher
// status updates. The indices {write_idx_, shared_idx_ & 3, read_idx_} always
// form a permutation of {0, 1, 2}, so writer and reader never touch the same
// slot concurrently; acq_rel exchanges establish strict happens-before edges.
class alignas(kCacheLineSize) StatusMailbox {
 public:
  StatusMailbox() = default;
  StatusMailbox(const StatusMailbox&) = delete;
  StatusMailbox& operator=(const StatusMailbox&) = delete;

  // Worker publishes a new status snapshot (single writer, wait-free).
  // Counts as 1 logical protocol status message.
  void publish(const StatusPayload& p) noexcept {
    slots_[write_idx_] = p;
    const std::uint8_t next_shared = static_cast<std::uint8_t>(write_idx_ | kDirtyBit);
    const std::uint8_t prev =
        shared_idx_.exchange(next_shared, std::memory_order_acq_rel);
    write_idx_ = static_cast<std::uint8_t>(prev & kIdxMask);
    published_count_.fetch_add(1, std::memory_order_relaxed);
  }

  // Dispatcher consumes the latest snapshot if one has been published since
  // its last read (single reader, wait-free). Idle polls perform only a
  // relaxed load without dirtying the shared cache line.
  bool try_read(StatusPayload& out) noexcept {
    if ((shared_idx_.load(std::memory_order_relaxed) & kDirtyBit) == 0) {
      return false;
    }
    const std::uint8_t prev =
        shared_idx_.exchange(read_idx_, std::memory_order_acq_rel);
    read_idx_ = static_cast<std::uint8_t>(prev & kIdxMask);
    out = slots_[read_idx_];
    return true;
  }

  std::uint64_t published_count() const noexcept {
    return published_count_.load(std::memory_order_acquire);
  }

 private:
  static constexpr std::uint8_t kDirtyBit = 0x80u;
  static constexpr std::uint8_t kIdxMask = 0x03u;

  StatusPayload slots_[3]{};
  alignas(kCacheLineSize) std::uint8_t write_idx_{0};
  std::atomic<std::uint64_t> published_count_{0};
  alignas(kCacheLineSize) std::atomic<std::uint8_t> shared_idx_{1};
  alignas(kCacheLineSize) std::uint8_t read_idx_{2};
};

struct LiveProbeSnapshot {
  std::uint32_t queue_len = 0;
  std::uint64_t last_seen_seq = 0;
};

// Single writer and single reader. Atomic payload fields make retries legal in
// C++20; sequential consistency gives the version and both fields one order.
// Preserve the full 64-bit assignment sequence rather than packing/truncating it.
class alignas(kCacheLineSize) LiveProbeLine {
 public:
  void publish(std::uint32_t queue_len, std::uint64_t last_seen_seq) noexcept {
    const auto version = version_.load(std::memory_order_seq_cst);
    version_.store(version + 1, std::memory_order_seq_cst);
    queue_len_.store(queue_len, std::memory_order_seq_cst);
    last_seen_seq_.store(last_seen_seq, std::memory_order_seq_cst);
    version_.store(version + 2, std::memory_order_seq_cst);
  }

  LiveProbeSnapshot load() const noexcept {
    for (;;) {
      const auto before = version_.load(std::memory_order_seq_cst);
      if (before & 1u) continue;
      const LiveProbeSnapshot snapshot{
          queue_len_.load(std::memory_order_seq_cst),
          last_seen_seq_.load(std::memory_order_seq_cst)};
      if (version_.load(std::memory_order_seq_cst) == before) return snapshot;
    }
  }

 private:
  std::atomic<std::uint64_t> version_{0};
  std::atomic<std::uint32_t> queue_len_{0};
  std::atomic<std::uint64_t> last_seen_seq_{0};
};

}  // namespace rpc_disp
