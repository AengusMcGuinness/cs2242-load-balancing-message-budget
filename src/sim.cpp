#include <algorithm>
#include <cmath>
#include <cstdint>
#include <deque>
#include <iomanip>
#include <iostream>
#include <limits>
#include <queue>
#include <random>
#include <stdexcept>
#include <string>
#include <vector>

// One central dispatcher, N identical FIFO workers, Exp(1) service times.
// Every policy sees the same pre-generated arrivals, sizes and random choices.
struct Arrival {
  double time, size, tie;
  int a, b;
};
struct Job { double departure; };
struct Completion {
  double time;
  int worker;
  bool operator>(const Completion& other) const { return time > other.time; }
};

struct Args {
  std::string policy = "random";
  int n = 100;
  double lambda = 0.9, horizon = 4000, warm = 400, interval = 10;
  int completions = 9;
  std::uint64_t seed = 1;
};

Args parse(int argc, char** argv) {
  Args x;
  for (int i = 1; i < argc; i += 2) {
    if (i + 1 == argc) throw std::runtime_error("Every option needs a value");
    const std::string key = argv[i], value = argv[i + 1];
    if (key == "--policy") x.policy = value;
    else if (key == "--n") x.n = std::stoi(value);
    else if (key == "--lambda") x.lambda = std::stod(value);
    else if (key == "--horizon") x.horizon = std::stod(value);
    else if (key == "--warm") x.warm = std::stod(value);
    else if (key == "--interval") x.interval = std::stod(value);
    else if (key == "--completions") x.completions = std::stoi(value);
    else if (key == "--seed") x.seed = std::stoull(value);
    else throw std::runtime_error("Unknown option: " + key);
  }
  if (x.n < 2 || x.lambda <= 0 || x.lambda >= 1 || x.horizon <= x.warm ||
      x.warm < 0 || x.interval <= 0 || x.completions < 1)
    throw std::runtime_error("Invalid model parameter");
  if (x.policy != "random" && x.policy != "round_robin" && x.policy != "fresh2" &&
      x.policy != "stale2" && x.policy != "record_insert" && x.policy != "count_report")
    throw std::runtime_error("Unknown policy");
  return x;
}

std::vector<Arrival> workload(const Args& x) {
  std::mt19937_64 rng(x.seed);
  std::exponential_distribution<double> interarrival(x.n * x.lambda), service(1.0);
  std::uniform_int_distribution<int> worker(0, x.n - 1);
  std::uniform_real_distribution<double> unit(0.0, 1.0);
  std::vector<Arrival> out;
  for (double time = interarrival(rng); time < x.horizon; time += interarrival(rng))
    out.push_back({time, service(rng), unit(rng), worker(rng), worker(rng)});
  return out;
}

struct Result { double mean, p99, messages_per_job; std::size_t jobs, messages; };

Result simulate(const Args& x, const std::vector<Arrival>& arrivals) {
  const bool periodic = x.policy == "stale2" || x.policy == "record_insert";
  const bool insert = x.policy == "record_insert" || x.policy == "count_report";
  std::vector<std::deque<Job>> queues(x.n);
  std::vector<double> last_departure(x.n, 0.0);
  std::vector<int> board(x.n, 0);
  std::vector<int> unreported_completions(x.n, 0);
  std::priority_queue<Completion, std::vector<Completion>, std::greater<Completion>> events;
  std::vector<double> responses;
  std::size_t messages = 0;
  int rr = 0;
  double next_report = x.interval;

  auto finish_through = [&](double time) {
    while (!events.empty() && events.top().time <= time) {
      const auto event = events.top();
      events.pop();
      auto& q = queues[event.worker];
      if (q.empty() || q.front().departure != event.time)
        throw std::runtime_error("Completion order invariant violated");
      q.pop_front();
      if (x.policy == "count_report" && ++unreported_completions[event.worker] >= x.completions) {
        board[event.worker] = static_cast<int>(q.size());
        unreported_completions[event.worker] = 0;
        if (event.time >= x.warm) ++messages;
      }
      if (x.policy == "count_report" &&
          board[event.worker] - static_cast<int>(q.size()) != unreported_completions[event.worker])
        throw std::runtime_error("Count-report estimate invariant violated");
    }
  };
  auto update_through = [&](double time) {
    if (periodic) {
      while (next_report <= time) {
        finish_through(next_report);
        for (int s = 0; s < x.n; ++s)
          board[s] = static_cast<int>(queues[s].size());
        if (next_report >= x.warm) messages += x.n;
        next_report += x.interval;
      }
    }
    finish_through(time);
  };

  for (const auto& job : arrivals) {
    update_through(job.time);
    int s = 0;
    if (x.policy == "random") s = job.a;
    else if (x.policy == "round_robin") { s = rr; rr = (rr + 1) % x.n; }
    else if (x.policy == "fresh2" || x.policy == "stale2") {
      const int a = job.a, b = job.b;
      const int qa = x.policy == "fresh2" ? static_cast<int>(queues[a].size()) : board[a];
      const int qb = x.policy == "fresh2" ? static_cast<int>(queues[b].size()) : board[b];
      s = qa < qb || (qa == qb && job.tie < 0.5) ? a : b;
      if (x.policy == "fresh2" && job.time >= x.warm) messages += 4;
    } else {
      const int min_count = *std::min_element(board.begin(), board.end());
      int ties = 0;
      for (int count : board) ties += count == min_count;
      int rank = std::min(ties - 1, static_cast<int>(job.tie * ties));
      for (s = 0; s < x.n; ++s) if (board[s] == min_count && rank-- == 0) break;
      if (s == x.n) throw std::runtime_error("Tie selection invariant violated");
    }
    const double departure = std::max(job.time, last_departure[s]) + job.size;
    last_departure[s] = departure;
    queues[s].push_back({departure});
    events.push({departure, s});
    if (insert) ++board[s];
    if (x.policy == "count_report" &&
        board[s] - static_cast<int>(queues[s].size()) != unreported_completions[s])
      throw std::runtime_error("Count-report estimate invariant violated");
    if (job.time >= x.warm) responses.push_back(departure - job.time);
  }
  update_through(x.horizon);
  if (responses.empty()) throw std::runtime_error("No measured arrivals");
  double sum = 0;
  for (double r : responses) sum += r;
  const auto p = static_cast<std::size_t>(std::ceil(0.99 * responses.size()) - 1);
  std::nth_element(responses.begin(), responses.begin() + p, responses.end());
  return {sum / responses.size(), responses[p],
          static_cast<double>(messages) / responses.size(), responses.size(), messages};
}

int main(int argc, char** argv) {
  try {
    const Args x = parse(argc, argv);
    const auto r = simulate(x, workload(x));
    std::cout << std::setprecision(12) << x.policy << ',' << x.n << ',' << x.lambda << ','
              << x.horizon << ',' << x.warm << ',' << x.interval << ',' << x.completions << ','
              << x.seed << ',' << r.jobs << ',' << r.messages << ',' << r.messages_per_job
              << ',' << r.mean << ',' << r.p99 << '\n';
  } catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 1;
  }
}
