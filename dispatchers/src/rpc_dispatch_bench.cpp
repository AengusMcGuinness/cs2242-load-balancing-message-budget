#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

#include "engine.hpp"

using namespace rpc_disp;

namespace {

void print_header() {
  std::cout << "policy,workers,dist,prediction,scv,lambda,mean_service_us,seed,"
            << "measured_rpcs,dispatch_elapsed_sec,drain_elapsed_sec,"
            << "dispatch_rate_krps,completed_krps,protocol_msgs_per_rpc,"
            << "status_msgs,probe_msgs,idle_msgs,overrun_alerts,"
            << "mean_us,p50_us,p95_us,p99_us,p999_us,"
            << "dispatch_path_ns_per_rpc,dispatcher_thread_cpu_ns_per_rpc,actual_service_us,"
            << "involuntary_ctx_switches,latency_growth_ratio,"
            << "adaptive_work_frac,adaptive_ewma\n";
}

void print_row(const WorkloadConfig& wcfg, const RunMetrics& m) {
  std::cout << std::fixed << std::setprecision(4)
            << m.policy << "," << m.num_workers << ","
            << wcfg.dist << "," << wcfg.prediction << ","
            << wcfg.scv << "," << wcfg.lambda << ","
            << wcfg.mean_service_us << "," << wcfg.seed << ","
            << m.measured_rpcs << ","
            << m.dispatch_elapsed_sec << "," << m.drain_elapsed_sec << ","
            << m.dispatch_rate_krps << "," << m.completed_krps << ","
            << m.protocol_msgs_per_rpc << ","
            << m.status_messages << "," << m.probe_messages << ","
            << m.idle_messages << "," << m.overrun_alerts << ","
            << m.mean_us << "," << m.p50_us << "," << m.p95_us << ","
            << m.p99_us << "," << m.p999_us << ","
            << m.dispatch_path_ns_per_rpc << "," << m.dispatcher_thread_cpu_ns_per_rpc << ","
            << m.mean_service_actual_us << ","
            << m.involuntary_ctx_switches << "," << m.latency_growth_ratio << ","
            << m.adaptive_work_frac << "," << m.adaptive_final_ewma << "\n";
}

void print_usage() {
  std::cerr
      << "Usage: rpc_dispatch_bench [options]\n"
      << "  --policy NAME          random|round_robin|completion_ack|fresh2|jiq|\n"
      << "                         periodic_async|periodic_sync|periodic_age|\n"
      << "                         msr_et|work_periodic|work_completion_ack|\n"
      << "                         work_error_completion|work_overrun|adaptive_darc\n"
      << "  --workers N            Number of worker cores (default 6)\n"
      << "  --dist NAME            exp|lognormal|bounded_pareto|bimodal (default exp)\n"
      << "  --prediction NAME      exact|alpha|exp|class_noisy (default alpha)\n"
      << "  --lambda FLOAT         Offered load in (0,1) (default 0.85)\n"
      << "  --mean-us FLOAT        Mean RPC execution time in us (default 25)\n"
      << "  --scv FLOAT            Squared coeff of variation (default 16)\n"
      << "  --alpha FLOAT          Relative error bound for alpha noise (default 0.5)\n"
      << "  --warmup N             Warmup RPC count (default 3000)\n"
      << "  --rpcs N               Measured RPC count (default 20000)\n"
      << "  --interval-mult FLOAT  Periodic interval T in mean-service units (default 10)\n"
      << "  --msr-k INT            MSR-ET error threshold K (default 3)\n"
      << "  --work-thresh FLOAT    Work-error/overrun threshold in mean-service units (default 1.0)\n"
      << "  --overrun-cd FLOAT     Min gap between overrun alerts in mean-service units (default 1.5)\n"
      << "  --overtime MODE        mean1|floor (default mean1)\n"
      << "  --no-pin               Disable CPU core pinning\n"
      << "  --seed INT             RNG seed (default 1)\n"
      << "  --no-header            Omit CSV header line\n";
}

}  // namespace

int main(int argc, char** argv) {
  try {
    WorkloadConfig wcfg;
    DispatchConfig dcfg;
    wcfg.warmup_rpcs = 3000;
    wcfg.measured_rpcs = 20000;
    bool header = true;

    for (int i = 1; i < argc; ++i) {
      std::string k = argv[i];
      if (k == "--help" || k == "-h") {
        print_usage();
        return 0;
      }
      if (k == "--no-pin") {
        dcfg.pin_cores = false;
        continue;
      }
      if (k == "--no-header") {
        header = false;
        continue;
      }
      if (i + 1 >= argc) throw std::runtime_error("Missing value for " + k);
      std::string v = argv[++i];
      if (k == "--policy") dcfg.policy = parse_policy(v);
      else if (k == "--workers") {
        wcfg.num_workers = std::stoi(v);
        dcfg.num_workers = wcfg.num_workers;
      } else if (k == "--dist") wcfg.dist = v;
      else if (k == "--prediction") wcfg.prediction = v;
      else if (k == "--lambda") wcfg.lambda = std::stod(v);
      else if (k == "--mean-us") {
        wcfg.mean_service_us = std::stod(v);
        dcfg.mean_service_us = wcfg.mean_service_us;
      } else if (k == "--scv") wcfg.scv = std::stod(v);
      else if (k == "--alpha") wcfg.alpha = std::stod(v);
      else if (k == "--warmup") wcfg.warmup_rpcs = std::stoull(v);
      else if (k == "--rpcs") wcfg.measured_rpcs = std::stoull(v);
      else if (k == "--interval-mult") dcfg.report_interval_mult = std::stod(v);
      else if (k == "--msr-k") dcfg.msr_k = std::stoi(v);
      else if (k == "--work-thresh") dcfg.work_err_mult = std::stod(v);
      else if (k == "--overrun-cd") dcfg.overrun_cooldown_mult = std::stod(v);
      else if (k == "--overtime") dcfg.overtime_mean1 = (v != "floor");
      else if (k == "--seed") wcfg.seed = std::stoull(v);
      else throw std::runtime_error("Unknown option: " + k);
    }

    auto trace = generate_workload(wcfg);
    MicrosecondDispatcherEngine engine;
    auto metrics = engine.run(dcfg, trace, wcfg.warmup_rpcs);

    if (header) print_header();
    print_row(wcfg, metrics);
    return 0;
  } catch (const std::exception& e) {
    std::cerr << "Error: " << e.what() << "\n";
    return 1;
  }
}
