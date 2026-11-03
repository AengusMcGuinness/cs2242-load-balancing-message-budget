#define SIM_FULL_NO_MAIN
#include "sim_full.cpp"

// Optional multiple-dispatcher extension: each dispatcher sees only its own
// placements. Periodic worker reports are delivered to every dispatcher, so
// the physical fan-out is charged as one message per recipient.
int main(int argc, char** argv) {
  try {
    Args a;
    std::string policy = "local_ri2";
    int dispatchers = 4;
    for (int i = 1; i < argc; i += 2) {
      if (i + 1 == argc) throw std::runtime_error("Every option requires a value");
      const std::string key = argv[i], val = argv[i + 1];
      if (key == "--policy") policy = val;
      else if (key == "--dispatchers") dispatchers = std::stoi(val);
      else if (key == "--n") a.n = std::stoi(val);
      else if (key == "--lambda") a.lambda = std::stod(val);
      else if (key == "--horizon") a.horizon = std::stod(val);
      else if (key == "--warm") a.warm = std::stod(val);
      else if (key == "--interval") a.interval = std::stod(val);
      else if (key == "--dist") a.dist = val;
      else if (key == "--scv") a.scv = std::stod(val);
      else if (key == "--seed") a.seed = std::stoull(val);
      else throw std::runtime_error("Unknown option: " + key);
    }
    if (dispatchers < 1 || a.n < 2 || a.lambda <= 0 || a.lambda >= 1 ||
        a.horizon <= a.warm || a.warm < 0 || a.interval <= 0 || a.scv <= 0 ||
        (a.dist != "exp" && a.dist != "lognormal" && a.dist != "bounded_pareto") ||
        (policy != "random" && policy != "fresh2" && policy != "local_ri2" &&
         policy != "local_ri_all" && policy != "local_sample2"))
      throw std::runtime_error("Invalid multiple-dispatcher setting");
    auto arrivals = workload(a);
    std::vector<std::vector<int>> board(dispatchers, std::vector<int>(a.n));
    std::vector<int> queue_count(a.n);
    std::vector<double> last_dep(a.n);
    std::priority_queue<Event, std::vector<Event>, std::greater<Event>> departures;
    std::mt19937_64 dispatcher_rng(a.seed ^ 0x3c6ef372fe94f82bULL);
    std::uniform_int_distribution<int> dispatcher(0, dispatchers - 1);
    std::vector<double> responses;
    std::size_t messages = 0, measured = 0, total_jobs = 0;
    double early_queue = 0, late_queue = 0;
    std::size_t early_samples = 0, late_samples = 0;
    double next_report = a.interval;
    const bool periodic = policy == "local_ri2" || policy == "local_ri_all";
    for (const auto& job : arrivals) {
      const double t = job.time;
      // Completions at time t are processed before a simultaneous report or arrival.
      auto complete_until = [&](double end) {
        while (!departures.empty() && departures.top().time <= end) {
          int s = departures.top().worker; departures.pop();
          if (--queue_count[s] < 0) throw std::runtime_error("Negative queue count");
          --total_jobs;
        }
      };
      if (periodic) while (next_report <= t) {
        complete_until(next_report);
        for (int d = 0; d < dispatchers; ++d)
          board[d] = queue_count;
        if (next_report >= a.warm) messages += static_cast<std::size_t>(a.n) * dispatchers;
        next_report += a.interval;
      }
      complete_until(t);
      if (t >= a.warm) {
        double phase = (t - a.warm) / (a.horizon - a.warm);
        if (phase < .25) { early_queue += static_cast<double>(total_jobs) / a.n; ++early_samples; }
        if (phase >= .75) { late_queue += static_cast<double>(total_jobs) / a.n; ++late_samples; }
      }
      int d = dispatcher(dispatcher_rng);
      if (policy == "local_sample2") {
        board[d][job.a] = queue_count[job.a];
        board[d][job.b] = queue_count[job.b];
        if (t >= a.warm) messages += 4; // two probes and two replies
      }
      int s = job.a;
      if (policy == "fresh2") {
        if (queue_count[job.b] < queue_count[job.a] ||
            (queue_count[job.b] == queue_count[job.a] && job.tie >= .5)) s = job.b;
        if (t >= a.warm) messages += 4;
      } else if (policy != "random") {
        std::vector<int> candidates;
        if (policy == "local_ri2") candidates = {job.a, job.b};
        else { candidates.resize(a.n); std::iota(candidates.begin(), candidates.end(), 0); }
        int best = std::numeric_limits<int>::max();
        for (int i : candidates) best = std::min(best, board[d][i]);
        std::vector<int> tied;
        for (int i : candidates) if (board[d][i] == best) tied.push_back(i);
        s = tied[std::min(tied.size() - 1,
                          static_cast<std::size_t>(job.tie * tied.size()))];
        ++board[d][s];
      }
      double dep = std::max(t, last_dep[s]) + job.size;
      last_dep[s] = dep;
      ++queue_count[s]; ++total_jobs;
      departures.push({dep, 0, s, 0});
      if (t >= a.warm) { responses.push_back(dep - t); ++measured; }
    }
    if (periodic) while (next_report <= a.horizon) {
      if (next_report >= a.warm) messages += static_cast<std::size_t>(a.n) * dispatchers;
      next_report += a.interval;
    }
    if (responses.empty()) throw std::runtime_error("No measured jobs");
    double mean = std::accumulate(responses.begin(), responses.end(), 0.) / responses.size();
    std::size_t index = static_cast<std::size_t>(std::ceil(.99 * responses.size()) - 1);
    std::nth_element(responses.begin(), responses.begin() + index, responses.end());
    std::cout << std::setprecision(12) << policy << ',' << dispatchers << ',' << a.n << ','
              << a.lambda << ',' << a.interval << ',' << a.horizon << ',' << a.warm << ','
              << a.seed << ',' << a.dist << ',' << a.scv << ',' << measured << ',' << messages
              << ',' << static_cast<double>(messages) / measured << ',' << mean << ','
              << responses[index] << ','
              << early_queue / std::max<std::size_t>(1, early_samples) << ','
              << late_queue / std::max<std::size_t>(1, late_samples) << '\n';
  } catch (const std::exception& e) {
    std::cerr << e.what() << '\n'; return 1;
  }
}
