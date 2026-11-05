#define SIM_FULL_NO_MAIN
#include "../src/sim_full.cpp"

int main() {
  // Check the bounded-Pareto root and the normalization used by the sampler.
  for (double target : {1., 4., 16., 64.}) {
    double log_r = pareto_log_range(target);
    double mean = pareto_moment(log_r, 1);
    double second = pareto_moment(log_r, 2);
    double actual = second / (mean * mean) - 1;
    if (std::abs(actual - target) > 1e-8 * target)
      throw std::runtime_error("Bounded-Pareto SCV root failed");
    if (!std::isfinite(mean) || mean <= 0)
      throw std::runtime_error("Bounded-Pareto mean invalid");
  }
  Args a;
  a.n = 100; a.lambda = .9; a.horizon = 20000; a.warm = 2000; a.seed = 9;
  auto jobs = workload(a);
  a.policy = "random";
  auto random = simulate(a, jobs);
  if (std::abs(random.mean - 10) > 1)
    throw std::runtime_error("M/M/1 reference failed");
  a.policy = "fresh2";
  auto two = simulate(a, jobs);
  if (std::abs(two.mean - 2.61) > .25)
    throw std::runtime_error("Fresh two-choice reference failed");
  if (two.probe_requests != 2 * two.jobs || two.probe_replies != 2 * two.jobs ||
      two.status_messages != 0) throw std::runtime_error("Fresh probe decomposition failed");
  for (int d : {1, 2, 4, 100}) {
    Args sampled = a;
    sampled.policy = "lsq_sample_d"; sampled.sample_d = d;
    sampled.horizon = 50; sampled.warm = 10;
    auto result = simulate(sampled, workload(sampled));
    if (result.messages != 2 * d * result.jobs || result.status_messages != 0 ||
        result.probe_requests != d * result.jobs || result.probe_replies != d * result.jobs)
      throw std::runtime_error("LSQ-Sample(d) measured-window accounting failed");
  }
  // Exact post-routing refresh order: at the second arrival worker 0 has
  // completed, but the stale board still routes to worker 1 before sampling.
  Args trace_args;
  trace_args.n = 2; trace_args.policy = "lsq_sample_d"; trace_args.sample_d = 2;
  trace_args.ties = "fixed"; trace_args.horizon = 1; trace_args.warm = 0;
  std::vector<Arrival> trace_jobs = {{.1, .05, .05, 0, 0, 0, 1, 0, 1},
                                    {.2, .5, .5, 0, 0, 0, 1, 0, 1}};
  std::vector<int> route;
  simulate(trace_args, trace_jobs, &route);
  if (route != std::vector<int>({0, 1}))
    throw std::runtime_error("LSQ sample/route ordering failed");
  std::mt19937_64 sampling_rng(42);
  std::vector<int> inclusions(5);
  for (int trial = 0; trial < 20000; ++trial) {
    auto sample = sample_distinct(5, 3, sampling_rng);
    auto sorted = sample; std::sort(sorted.begin(), sorted.end());
    if (std::adjacent_find(sorted.begin(), sorted.end()) != sorted.end())
      throw std::runtime_error("LSQ sampled duplicate workers");
    for (int worker : sample) ++inclusions.at(worker);
  }
  for (int count : inclusions)
    if (std::abs(count - 12000) > 350) throw std::runtime_error("Nonuniform LSQ sampling");
  // With no refresh, fixed-order record insert is exactly cyclic, despite
  // arbitrary service completions. Random tie order does not have this invariant.
  Args cyclic = a;
  cyclic.policy = "record_insert"; cyclic.ties = "fixed"; cyclic.interval = 1e9;
  cyclic.horizon = 100; cyclic.warm = 10;
  route.clear(); simulate(cyclic, workload(cyclic), &route);
  for (std::size_t i = 0; i < route.size(); ++i)
    if (route[i] != static_cast<int>(i % cyclic.n))
      throw std::runtime_error("Fixed ties without reports are not round robin");
  Args legacy = a;
  legacy.policy = "lsq_sample"; legacy.sample_prob = 0;
  auto no_samples = simulate(legacy, jobs);
  if (no_samples.messages != 0) throw std::runtime_error("Legacy zero-sampling budget failed");
  legacy.sample_prob = 1;
  auto one_sample = simulate(legacy, jobs);
  if (one_sample.messages != 2 * one_sample.jobs)
    throw std::runtime_error("Legacy one-probe budget failed");
  legacy.policy = "pull"; legacy.pull_rate = 0;
  auto no_pull = simulate(legacy, jobs);
  if (no_pull.messages != 0 || no_pull.mean != random.mean)
    throw std::runtime_error("Zero-rate suppressed pull must equal random routing");
  a.policy = "count_report"; a.completions = 3;
  auto counted = simulate(a, jobs); // also checks B_i-Q_i invariant at each event
  if (std::abs(counted.messages_per_job - 1. / 3) > .01)
    throw std::runtime_error("Completion-report budget failed");
  a.policy = "record_insert"; a.interval = 10;
  auto periodic = simulate(a, jobs);
  if (std::abs(periodic.messages_per_job - 1. / 9) > .01)
    throw std::runtime_error("Periodic-report budget failed");
  a.policy = "msr_et"; a.completions = 3;
  auto msr = simulate(a, jobs); // checks |estimated count - true count| < K at events
  if (msr.messages_per_job <= 0 || msr.messages_per_job >= 1.0 / 3)
    throw std::runtime_error("MSR event-trigger budget failed");
  a.horizon = 1000; a.warm = 100;
  a.dist = "lognormal"; a.scv = 16; a.prediction = "exact"; a.alpha = .5;
  auto exact = workload(a);
  a.prediction = "alpha";
  auto noisy = workload(a);
  if (exact.size() != noisy.size())
    throw std::runtime_error("Prediction changed arrival count");
  for (std::size_t i = 0; i < exact.size(); ++i)
    if (exact[i].time != noisy[i].time || exact[i].size != noisy[i].size ||
        exact[i].a != noisy[i].a || exact[i].tie != noisy[i].tie)
      throw std::runtime_error("Prediction changed the common workload");
  for (const auto& job : noisy) {
    if (job.size <= 0 || job.prediction < .5 * job.size ||
        job.prediction > 1.5 * job.size)
      throw std::runtime_error("Alpha prediction range failed");
  }
  a.dist = "bounded_pareto"; a.prediction = "exp";
  for (const auto& job : workload(a))
    if (job.size <= 0 || job.prediction <= 0)
      throw std::runtime_error("Heavy-tail generation failed");
  std::cout << "Validated Pareto moments, paired predictions, M/M/1, JSQ(2), LSQ distinct sampling/order, fixed ties, pull boundary, and message accounting\n";
}
