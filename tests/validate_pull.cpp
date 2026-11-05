#define SIM_FULL_NO_MAIN
#include "../src/sim_full.cpp"

int main() {
  Args a;
  a.n=2; a.warm=0; a.horizon=10.2; a.pull_rate=100;
  std::vector<Arrival> jobs={{10,.1,.1,.25,0,0,1,0,1}};
  a.policy="pull";
  auto suppressed=simulate(a,jobs);
  if (suppressed.messages>3) throw std::runtime_error("Suppressed tokens repeat");
  for (const auto& policy : {"pull_rcpb","pull_rcpb_c1"}) {
    a.policy=policy;
    auto reminders=simulate(a,jobs);
    if (reminders.messages<500 || reminders.probe_requests || reminders.probe_replies ||
        reminders.status_messages!=reminders.messages)
      throw std::runtime_error("Duplicate/overflow idle reminders were not charged");
    a.pull_rate=0;
    auto zero=simulate(a,jobs);
    a.policy="random"; auto random=simulate(a,jobs);
    if (zero.messages || zero.mean!=random.mean)
      throw std::runtime_error("Zero-rate RCPB differs from random");
    a.pull_rate=100;
  }
  a.n=32; a.lambda=.7; a.horizon=8000; a.warm=1600; a.pull_rate=2;
  auto workload_jobs=workload(a);
  for (const auto& policy : {"pull_rcpb","pull_rcpb_c1"}) {
    a.policy=policy; auto result=simulate(a,workload_jobs);
    // In equilibrium each server is idle a fraction 1-lambda. Every idle
    // reminder costs a message, including duplicate and overflow messages.
    const double expected=a.pull_rate*(1-a.lambda)/a.lambda;
    if (std::abs(result.messages_per_job-expected)>.04)
      throw std::runtime_error("RCPB idle-message rate reference failed");
  }
  std::cout << "Validated RCPB duplicate/overflow accounting, zero rate and steady message rate\n";
}
