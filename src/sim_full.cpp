#include <algorithm>
#include <cmath>
#include <cstdint>
#include <deque>
#include <iomanip>
#include <iostream>
#include <limits>
#include <numeric>
#include <queue>
#include <random>
#include <stdexcept>
#include <string>
#include <vector>

// Extended single-dispatcher event simulator. All policies in a seed use the
// same pre-generated workload, candidates, tie draws and prediction noise.
struct Args {
  std::string policy = "random", dist = "exp", prediction = "exact";
  std::string timing = "sync", ties = "random", overtime = "floor";
  int n = 100, completions = 9, sample_d = 2;
  double lambda = .9, horizon = 4000, warm = 400, interval = 10;
  double scv = 1, alpha = .5, sample_prob = .1, pull_rate = .5, error_threshold = 2;
  bool age_correct = false;
  std::uint64_t seed = 1;
};
Args parse(int argc, char** argv) {
  Args a;
  bool sample_prob_given = false;
  for (int i = 1; i < argc; i += 2) {
    if (i + 1 == argc) throw std::runtime_error("Every option requires a value");
    std::string k = argv[i], v = argv[i + 1];
    if (k == "--policy") a.policy = v;
    else if (k == "--dist") a.dist = v;
    else if (k == "--prediction") a.prediction = v;
    else if (k == "--timing") a.timing = v;
    else if (k == "--ties") a.ties = v;
    else if (k == "--overtime") a.overtime = v;
    else if (k == "--n") a.n = std::stoi(v);
    else if (k == "--sample-d") a.sample_d = std::stoi(v);
    else if (k == "--completions") a.completions = std::stoi(v);
    else if (k == "--lambda") a.lambda = std::stod(v);
    else if (k == "--horizon") a.horizon = std::stod(v);
    else if (k == "--warm") a.warm = std::stod(v);
    else if (k == "--interval") a.interval = std::stod(v);
    else if (k == "--scv") a.scv = std::stod(v);
    else if (k == "--alpha") a.alpha = std::stod(v);
    else if (k == "--sample-prob") { a.sample_prob = std::stod(v); sample_prob_given = true; }
    else if (k == "--pull-rate") a.pull_rate = std::stod(v);
    else if (k == "--error-threshold") a.error_threshold = std::stod(v);
    else if (k == "--age-correct") a.age_correct = v == "1" || v == "true";
    else if (k == "--seed") a.seed = std::stoull(v);
    else throw std::runtime_error("Unknown option: " + k);
  }
  const std::vector<std::string> policies = {"random", "round_robin", "fresh2", "fresh2_left",
      "stale2", "record_insert", "ri2", "time_based", "jiq", "pull", "pull_rcpb", "pull_rcpb_c1", "jiq_ri",
      "lsq_sample", "lsq_sample_d", "ll_total", "ll_none", "ll_updated", "ll_error", "count_report",
      "msr_dt", "msr_et"};
  if (std::find(policies.begin(), policies.end(), a.policy) == policies.end() ||
      (a.dist != "exp" && a.dist != "lognormal" && a.dist != "bounded_pareto") ||
      (a.prediction != "exact" && a.prediction != "alpha" && a.prediction != "exp") ||
      (a.timing != "sync" && a.timing != "staggered" &&
       a.timing != "sync_exp" && a.timing != "async_exp") ||
      (a.ties != "random" && a.ties != "fixed") ||
      (a.overtime != "floor" && a.overtime != "mean1") || a.n < 2 ||
      a.lambda <= 0 || a.lambda >= 1 || a.horizon <= a.warm || a.warm < 0 ||
      a.interval <= 0 || a.scv <= 0 || a.alpha < 0 || a.alpha >= 1 ||
      a.sample_prob < 0 || a.sample_prob > 1 || a.pull_rate < 0 ||
      a.error_threshold < 0 || a.completions < 1 || a.sample_d < 1 || a.sample_d > a.n)
    throw std::runtime_error("Invalid policy or model parameter");
  if (a.policy == "time_based" && a.timing != "sync")
    throw std::runtime_error("time_based requires synchronous reports");
  if (a.policy == "lsq_sample_d") {
    if (sample_prob_given && a.sample_prob != 1)
      throw std::runtime_error("LSQ-Sample(d) samples on every arrival; sample-prob must be 1");
    a.sample_prob = 1;
  }
  if (a.policy == "lsq_sample_d" && a.age_correct)
    throw std::runtime_error("Faithful LSQ-Sample(d) does not age-correct estimates");
  return a;
}

// Bounded Pareto shape 1.5, support [1,R], scaled to mean one. Solve R for SCV.
double pareto_moment(double log_r, int k) {
  constexpr double shape = 1.5;
  return shape * std::expm1((k - shape) * log_r) /
         ((k - shape) * -std::expm1(-shape * log_r));
}
double pareto_log_range(double scv) {
  double lo = 1e-5, hi = 30;
  for (int i = 0; i < 90; ++i) {
    double mid = (lo + hi) / 2;
    const double m1 = pareto_moment(mid, 1);
    const double cv2 = pareto_moment(mid, 2) / (m1 * m1) - 1;
    if (cv2 < scv) lo = mid; else hi = mid;
  }
  return (lo + hi) / 2;
}
struct Arrival {
  double time, size, prediction, tie, sample_u;
  int a, b, left, right;
};
std::vector<Arrival> workload(const Args& a) {
  std::mt19937_64 arrival_rng(a.seed ^ 0x243f6a8885a308d3ULL);
  std::mt19937_64 size_rng(a.seed ^ 0x13198a2e03707344ULL);
  std::mt19937_64 prediction_rng(a.seed ^ 0xa4093822299f31d0ULL);
  std::mt19937_64 choice_rng(a.seed ^ 0x082efa98ec4e6c89ULL);
  std::exponential_distribution<double> inter(a.n * a.lambda), exp1(1);
  std::uniform_int_distribution<int> worker(0, a.n - 1), left(0, a.n / 2 - 1),
      right(a.n / 2, a.n - 1);
  std::uniform_real_distribution<double> unit(0, 1);
  const double sigma2 = std::log1p(a.scv), log_r = pareto_log_range(a.scv);
  const double pareto_mean = pareto_moment(log_r, 1);
  std::lognormal_distribution<double> lognormal(-sigma2 / 2, std::sqrt(sigma2));
  std::vector<Arrival> jobs;
  for (double t = inter(arrival_rng); t < a.horizon; t += inter(arrival_rng)) {
    double size = 0;
    if (a.dist == "exp") size = exp1(size_rng);
    else if (a.dist == "lognormal") size = lognormal(size_rng);
    else {
      const double tail = -std::expm1(-1.5 * log_r);
      size = std::pow(1 - unit(size_rng) * tail, -1.0 / 1.5) / pareto_mean;
    }
    double pred = size;
    if (a.prediction == "alpha") pred *= 1 - a.alpha + 2 * a.alpha * unit(prediction_rng);
    else if (a.prediction == "exp") pred *= exp1(prediction_rng);
    jobs.push_back({t, size, pred, unit(choice_rng), unit(choice_rng),
                    worker(choice_rng), worker(choice_rng), left(choice_rng), right(choice_rng)});
  }
  return jobs;
}

// Algorithm 1, Vargaftik et al.: a uniform sample of d DISTINCT workers.
// Partial Fisher-Yates gives an ordered sample without replacement.
std::vector<int> sample_distinct(int n, int d, std::mt19937_64& rng) {
  if (d < 1 || d > n) throw std::runtime_error("Invalid sample size");
  std::vector<int> pool(n);
  std::iota(pool.begin(), pool.end(), 0);
  for (int i = 0; i < d; ++i) {
    std::uniform_int_distribution<int> pick(i, n - 1);
    std::swap(pool[i], pool[pick(rng)]);
  }
  pool.resize(d);
  return pool;
}

struct Job { double departure, start, predicted; };
struct Event {
  double time;
  int kind, worker, generation; // 0 completion, 1 report, 2 pull token, 3 emulated completion
  bool operator>(const Event& o) const {
    if (time != o.time) return time > o.time;
    return kind > o.kind;
  }
};
struct Result {
  double mean, p99, messages_per_job, regret_all, regret_examined, tie_rate;
  double estimate_error, early_queue, late_queue;
  std::size_t jobs, messages, probe_requests, probe_replies, status_messages;
  double service_mean, service_max;
};

// Optional research-only observations; never feed back into routing.
struct Diagnostics {
  std::size_t arrivals=0, score_decisions=0, score_ties=0, uniform_multiple=0;
  double all_worker_error=0;
  std::vector<std::size_t> age_count=std::vector<std::size_t>(7,0);
  std::vector<double> age_error=std::vector<double>(7,0), age_total=std::vector<double>(7,0);
};

Result simulate(const Args& a, const std::vector<Arrival>& arrivals,
                std::vector<int>* route_trace = nullptr, Diagnostics* diagnostics = nullptr) {
  const bool periodic = a.policy == "stale2" || a.policy == "record_insert" ||
      a.policy == "ri2" || a.policy == "time_based" || a.policy == "jiq_ri" ||
      a.policy == "ll_total";
  const bool use_work = a.policy == "ll_total" || a.policy == "ll_none" ||
      a.policy == "ll_updated" || a.policy == "ll_error";
  const bool insert = a.policy == "record_insert" || a.policy == "ri2" ||
      a.policy == "jiq_ri" || a.policy == "lsq_sample" || a.policy == "lsq_sample_d" ||
      a.policy == "count_report" || a.policy == "msr_dt" || a.policy == "msr_et";
  const bool msr = a.policy == "msr_dt" || a.policy == "msr_et";
  const bool rcpb = a.policy == "pull_rcpb" || a.policy == "pull_rcpb_c1";
  const int token_capacity = a.policy == "pull_rcpb_c1" ? 1 : a.n;
  const bool idle_policy = a.policy == "jiq" || a.policy == "jiq_ri" || a.policy == "pull" || rcpb;
  std::vector<std::deque<Job>> queues(a.n);
  std::vector<double> last_departure(a.n, 0), board(a.n, 0), board_time(a.n, 0);
  std::vector<double> work_est(a.n, 0), work_time(a.n, 0);
  std::vector<int> unreported(a.n, 0), pull_generation(a.n, 0);
  std::vector<int> emulation_generation(a.n, 0);
  std::vector<std::deque<double>> emulated(a.n);
  std::vector<bool> known_idle(a.n, idle_policy);
  std::priority_queue<Event, std::vector<Event>, std::greater<Event>> events;
  std::mt19937_64 sample_rng(a.seed ^ 0x94d049bb133111ebULL);
  std::mt19937_64 token_rng(a.seed ^ 0x9e3779b97f4a7c15ULL);
  std::mt19937_64 report_rng(a.seed ^ 0xd1b54a32d192ed03ULL);
  std::exponential_distribution<double> pull_wait(a.pull_rate > 0 ? a.pull_rate : 1);
  std::exponential_distribution<double> report_wait(1 / a.interval);
  if (periodic) {
    const double first_sync = a.timing == "sync_exp" ? report_wait(report_rng) : a.interval;
    for (int s = 0; s < a.n; ++s) {
      double first = first_sync;
      if (a.timing == "staggered") first = (s + 1.) * a.interval / a.n;
      if (a.timing == "async_exp") first = report_wait(report_rng);
      events.push({first, 1, s, 0});
    }
  }
  if (a.policy == "pull" || rcpb) {
    std::fill(known_idle.begin(), known_idle.end(), false);
    if (a.pull_rate > 0) for (int s = 0; s < a.n; ++s)
      events.push({pull_wait(token_rng), 2, s, pull_generation[s]});
  }
  std::vector<double> responses;
  std::size_t messages = 0, measured = 0, ties = 0, total_jobs = 0;
  double regret_all = 0, regret_examined = 0, estimate_error = 0;
  double early_queue = 0, late_queue = 0, service_sum = 0, service_max = 0;
  std::size_t probe_requests = 0, probe_replies = 0, status_messages = 0;
  std::size_t early_samples = 0, late_samples = 0;
  int rr = 0, idle_workers = a.n;
  double phase_start = 0;

  auto true_work = [&](int s, double t) { return std::max(0.0, last_departure[s] - t); };
  auto predicted_work = [&](int s, double t) {
    const auto& q = queues[s];
    if (q.empty()) return 0.0;
    double head = std::max(0.0, q.front().predicted - std::max(0.0, t - q.front().start));
    if (head == 0 && a.overtime == "mean1") head = 1.0;
    for (std::size_t i = 1; i < q.size(); ++i) head += q[i].predicted;
    return head;
  };
  auto refresh_work = [&](int s, double t) {
    work_est[s] = predicted_work(s, t);
    work_time[s] = t;
  };
  auto work_score = [&](int s, double t) {
    return std::max(0.0, work_est[s] - (t - work_time[s]));
  };
  auto count_score = [&](int s, double t) {
    return a.age_correct ? std::max(0.0, board[s] - (t - board_time[s])) : board[s];
  };
  auto report = [&](int s, double t, bool reply = false) {
    board[s] = static_cast<double>(queues[s].size());
    board_time[s] = t;
    if (use_work) refresh_work(s, t);
    if (msr) {
      ++emulation_generation[s];
      emulated[s].clear();
      for (std::size_t j = 0; j < queues[s].size(); ++j) {
        double emulated_departure = t + static_cast<double>(j + 1);
        emulated[s].push_back(emulated_departure);
        events.push({emulated_departure, 3, s, emulation_generation[s]});
      }
      unreported[s] = 0;
    }
    if (a.policy == "jiq_ri" && queues[s].empty()) known_idle[s] = true;
    if (t >= a.warm) {
      ++messages;
      if (reply) ++probe_replies; else ++status_messages;
    }
  };
  auto schedule_pull = [&](int s, double t) {
    ++pull_generation[s];
    if (a.pull_rate > 0) events.push({t + pull_wait(token_rng), 2, s, pull_generation[s]});
  };

  auto process_through = [&](double t) {
    while (!events.empty() && events.top().time <= t) {
      Event e = events.top(); events.pop();
      if (e.kind == 0) {
        auto& q = queues[e.worker];
        if (q.empty() || q.front().departure != e.time)
          throw std::runtime_error("Completion order invariant violated");
        q.pop_front(); --total_jobs;
        if (q.empty()) ++idle_workers;
        if (a.policy == "count_report" && ++unreported[e.worker] == a.completions) {
          report(e.worker, e.time);
          unreported[e.worker] = 0;
        }
        if (a.policy == "msr_dt" && ++unreported[e.worker] == a.completions)
          report(e.worker, e.time);
        if (a.policy == "msr_et" &&
            std::abs(board[e.worker] - static_cast<double>(q.size())) >= a.completions)
          report(e.worker, e.time);
        if (a.policy == "ll_updated") report(e.worker, e.time);
        if (a.policy == "ll_error" &&
            std::abs(work_score(e.worker, e.time) - predicted_work(e.worker, e.time)) >=
                a.error_threshold) report(e.worker, e.time);
        if (idle_policy && q.empty()) {
          if (a.policy == "pull" || rcpb) schedule_pull(e.worker, e.time);
          else if (!known_idle[e.worker]) {
            known_idle[e.worker] = true;
            if (e.time >= a.warm) { ++messages; ++status_messages; }
          }
        }
        if (a.policy == "count_report" &&
            static_cast<int>(board[e.worker]) - static_cast<int>(q.size()) != unreported[e.worker])
          throw std::runtime_error("Completion-report invariant violated");
        if (a.policy == "msr_et" &&
            std::abs(board[e.worker] - static_cast<double>(q.size())) >= a.completions)
          throw std::runtime_error("MSR error-trigger invariant violated");
      } else if (e.kind == 1) {
        report(e.worker, e.time);
        if (a.policy == "time_based") phase_start = e.time;
        if (a.timing == "sync_exp") {
          if (e.worker == 0) {
            double next = e.time + report_wait(report_rng);
            for (int s = 0; s < a.n; ++s) events.push({next, 1, s, 0});
          }
        } else {
          double next = e.time + (a.timing == "async_exp" ? report_wait(report_rng) : a.interval);
          events.push({next, 1, e.worker, 0});
        }
      } else if (e.kind == 2) {
        // RCPB Section 3.2.1: every idle worker keeps sending reminders.
        // Duplicate and full-memory messages are charged before discarding.
        if (rcpb && e.generation == pull_generation[e.worker] && queues[e.worker].empty()) {
          if (e.time >= a.warm) { ++messages; ++status_messages; }
          const int stored = std::count(known_idle.begin(), known_idle.end(), true);
          if (!known_idle[e.worker] && stored < token_capacity) known_idle[e.worker] = true;
          if (a.pull_rate > 0) events.push({e.time + pull_wait(token_rng), 2, e.worker, e.generation});
        } else if (!rcpb && e.generation == pull_generation[e.worker] &&
            queues[e.worker].empty() && !known_idle[e.worker]) {
          known_idle[e.worker] = true;
          if (e.time >= a.warm) { ++messages; ++status_messages; }
        }
      } else if (e.generation == emulation_generation[e.worker]) {
        auto& eq = emulated[e.worker];
        if (eq.empty() || eq.front() != e.time)
          throw std::runtime_error("Emulation order invariant violated");
        eq.pop_front();
        board[e.worker] -= 1;
        if (a.policy == "msr_et" &&
            std::abs(board[e.worker] - static_cast<double>(queues[e.worker].size())) >=
                a.completions) report(e.worker, e.time);
        if (a.policy == "msr_et" &&
            std::abs(board[e.worker] - static_cast<double>(queues[e.worker].size())) >=
                a.completions)
          throw std::runtime_error("MSR error-trigger invariant violated");
      }
    }
  };

  auto choose = [&](const std::vector<int>& candidates, const std::vector<double>& scores,
                    double tie_u, bool fixed, bool left_tie) {
    double best = std::numeric_limits<double>::infinity();
    for (int s : candidates) best = std::min(best, scores[s]);
    std::vector<int> equal;
    for (int s : candidates) if (std::abs(scores[s] - best) < 1e-10) equal.push_back(s);
    if (equal.empty()) throw std::runtime_error("No routing candidate");
    if (equal.size() > 1) ++ties;
    if (left_tie || fixed) return *std::min_element(equal.begin(), equal.end());
    return equal[std::min(equal.size() - 1,
                          static_cast<std::size_t>(tie_u * equal.size()))];
  };

  for (const auto& job : arrivals) {
    const double t = job.time;
    process_through(t);
    service_sum += job.size;
    service_max = std::max(service_max, job.size);
    if (t >= a.warm) {
      const double fraction = (t - a.warm) / (a.horizon - a.warm);
      if (fraction < .25) { early_queue += static_cast<double>(total_jobs) / a.n; ++early_samples; }
      if (fraction >= .75) { late_queue += static_cast<double>(total_jobs) / a.n; ++late_samples; }
    }
    if (a.policy == "lsq_sample" && job.sample_u < a.sample_prob) {
      report(job.a, t, true);
      if (t >= a.warm) { ++messages; ++probe_requests; } // request + reply
    }
    std::vector<int> candidates;
    int s = -1;
    if (a.policy == "random") { candidates = {job.a}; s = job.a; }
    else if (a.policy == "round_robin") { s = rr; rr = (rr + 1) % a.n; candidates = {s}; }
    else if (a.policy == "jiq" || a.policy == "pull" || rcpb || a.policy == "jiq_ri") {
      std::vector<int> idle;
      for (int i = 0; i < a.n; ++i) if (known_idle[i]) idle.push_back(i);
      if (!idle.empty()) {
        s = idle[std::min(idle.size() - 1,
                          static_cast<std::size_t>(job.tie * idle.size()))];
        candidates = idle;
      } else if (a.policy == "jiq_ri") {
        candidates.resize(a.n); std::iota(candidates.begin(), candidates.end(), 0);
      } else { s = job.a; candidates = {s}; }
    } else if (a.policy == "fresh2_left") candidates = {job.left, job.right};
    else if (a.policy == "fresh2" || a.policy == "stale2" || a.policy == "ri2")
      candidates = {job.a, job.b};
    else if (a.policy == "time_based") {
      // Mitzenmacher's cumulative phase thresholds t_{k+1}=t_k+sum_{i<=k}b_i/lambda.
      std::vector<int> hist;
      for (double q : board) {
        int count = static_cast<int>(q);
        if (count >= static_cast<int>(hist.size())) hist.resize(count + 1, 0);
        ++hist[count];
      }
      int k = 0, cumulative = 0;
      double boundary = 0;
      while (k < static_cast<int>(hist.size()) - 1) {
        cumulative += hist[k]; boundary += static_cast<double>(cumulative) / (a.n * a.lambda);
        if (t - phase_start < boundary && cumulative > 0) break;
        ++k;
      }
      for (int i = 0; i < a.n; ++i) if (board[i] <= k) candidates.push_back(i);
    } else {
      candidates.resize(a.n); std::iota(candidates.begin(), candidates.end(), 0);
    }

    const bool score_routing = s < 0 && a.policy != "time_based";
    std::vector<double> scores(a.n);
    if (s < 0) {
      for (int i : candidates) {
        if (use_work) scores[i] = work_score(i, t);
        else if (a.policy == "fresh2" || a.policy == "fresh2_left")
          scores[i] = static_cast<double>(queues[i].size());
        else scores[i] = count_score(i, t);
      }
      if (a.policy == "time_based") {
        if (candidates.empty()) throw std::runtime_error("No time-based candidate");
        if (candidates.size() > 1) ++ties;
        s = candidates[std::min(candidates.size() - 1,
                                static_cast<std::size_t>(job.tie * candidates.size()))];
      } else {
        s = choose(candidates, scores, job.tie, a.ties == "fixed", a.policy == "fresh2_left");
      }
    }
    if (t >= a.warm) {
      double global_min = idle_workers > 0 ? 0.0 : std::numeric_limits<double>::infinity();
      double examined_min = std::numeric_limits<double>::infinity();
      // Remaining work is nonnegative. Once zero is found the minimum
      // cannot decrease; this saves evaluator work without changing routing.
      for (int i = 0; i < a.n && global_min > 0; ++i) {
        global_min = std::min(global_min, true_work(i, t));
        if (global_min == 0) break;
      }
      // Full-board candidate lists contain every worker exactly once.
      if (candidates.size() == static_cast<std::size_t>(a.n) &&
          a.policy != "fresh2" && a.policy != "stale2" && a.policy != "ri2")
        examined_min = global_min;
      for (int i : candidates) {
        if (examined_min == 0) break;
        examined_min = std::min(examined_min, true_work(i, t));
        if (examined_min == 0) break;
      }
      regret_all += true_work(s, t) - global_min;
      regret_examined += true_work(s, t) - examined_min;
      if (use_work) estimate_error += std::abs(work_score(s, t) - true_work(s, t));
      if (diagnostics) {
        ++diagnostics->arrivals;
        auto distinct=candidates;
        std::sort(distinct.begin(),distinct.end());
        distinct.erase(std::unique(distinct.begin(),distinct.end()),distinct.end());
        if (score_routing) {
          ++diagnostics->score_decisions;
          double best=std::numeric_limits<double>::infinity();
          for (int i:distinct) best=std::min(best,scores[i]);
          int equal=0;
          for (int i:distinct) equal+=std::abs(scores[i]-best)<1e-10;
          diagnostics->score_ties+=equal>1;
        } else diagnostics->uniform_multiple+=distinct.size()>1;
        if (use_work) for (int i=0;i<a.n;++i) {
          const double error=std::abs(work_score(i,t)-true_work(i,t));
          diagnostics->all_worker_error+=error/a.n;
          const double age=t-board_time[i];
          int bucket=0;
          for (double boundary:{1.,2.,5.,10.,20.,50.}) bucket+=age>=boundary;
          ++diagnostics->age_count[bucket];
          diagnostics->age_error[bucket]+=error;
          diagnostics->age_total[bucket]+=age;
        }
      }
      ++measured;
    }
    if (route_trace) route_trace->push_back(s);
    if (idle_policy) {
      known_idle[s] = false;
      if (a.policy == "pull" || rcpb) ++pull_generation[s];
    }
    if (a.age_correct && insert) {
      board[s] = count_score(s, t);
      board_time[s] = t;
    }
    if (use_work) {
      work_est[s] = work_score(s, t) + job.prediction;
      work_time[s] = t;
    }
    const double start = std::max(t, last_departure[s]);
    const double dep = start + job.size;
    last_departure[s] = dep;
    if (queues[s].empty()) --idle_workers;
    queues[s].push_back({dep, start, job.prediction}); ++total_jobs;
    events.push({dep, 0, s, 0});
    if (insert) board[s] += 1;
    // The paper updates sampled entries at the end of the arrival slot,
    // AFTER routing and the assignment increment (Algorithm 1 / Section IV).
    // Our continuous-time specialization has one arrival per slot and no delay.
    if (a.policy == "lsq_sample_d") {
      for (int i : sample_distinct(a.n, a.sample_d, sample_rng)) {
        report(i, t, true);
        if (t >= a.warm) { ++messages; ++probe_requests; }
      }
    }
    if (msr) {
      double emulated_departure = std::max(t, emulated[s].empty() ? t : emulated[s].back()) + 1;
      emulated[s].push_back(emulated_departure);
      events.push({emulated_departure, 3, s, emulation_generation[s]});
    }
    if (a.policy == "count_report" &&
        static_cast<int>(board[s]) - static_cast<int>(queues[s].size()) != unreported[s])
      throw std::runtime_error("Assignment-report invariant violated");
    if ((a.policy == "fresh2" || a.policy == "fresh2_left") && t >= a.warm)
      { messages += 4; probe_requests += 2; probe_replies += 2; }
    if (t >= a.warm) responses.push_back(dep - t);
  }
  process_through(a.horizon);
  if (messages != probe_requests + probe_replies + status_messages)
    throw std::runtime_error("Message decomposition invariant violated");
  if (responses.empty()) throw std::runtime_error("No measured jobs");
  double sum = std::accumulate(responses.begin(), responses.end(), 0.0);
  const auto p = static_cast<std::size_t>(std::ceil(.99 * responses.size()) - 1);
  std::nth_element(responses.begin(), responses.begin() + p, responses.end());
  return {sum / responses.size(), responses[p], static_cast<double>(messages) / measured,
          regret_all / measured, regret_examined / measured, static_cast<double>(ties) / arrivals.size(),
          use_work ? estimate_error / measured : 0,
          early_queue / std::max<std::size_t>(1, early_samples),
          late_queue / std::max<std::size_t>(1, late_samples), measured, messages,
          probe_requests, probe_replies, status_messages,
          service_sum / arrivals.size(), service_max};
}

#ifndef SIM_FULL_NO_MAIN
int main(int argc, char** argv) {
  try {
    Args a = parse(argc, argv);
    Result r = simulate(a, workload(a));
    std::cout << std::setprecision(12) << a.policy << ',' << a.dist << ',' << a.prediction
              << ',' << a.timing << ',' << a.ties << ',' << a.overtime << ',' << a.n
              << ',' << a.lambda << ',' << a.horizon << ',' << a.warm << ',' << a.interval
              << ',' << a.scv << ',' << a.alpha << ',' << a.sample_prob << ',' << a.pull_rate
              << ',' << a.error_threshold
              << ',' << a.completions << ',' << a.seed << ',' << r.jobs << ',' << r.messages
              << ',' << r.messages_per_job << ',' << r.mean << ',' << r.p99 << ','
              << r.regret_all << ',' << r.regret_examined << ',' << r.tie_rate << ','
              << r.estimate_error << ',' << r.early_queue << ',' << r.late_queue
              << ',' << a.sample_d << ',' << r.probe_requests << ',' << r.probe_replies
              << ',' << r.status_messages << ',' << r.service_mean << ',' << r.service_max << '\n';
  } catch (const std::exception& e) {
    std::cerr << e.what() << '\n'; return 1;
  }
}
#endif
