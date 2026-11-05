// Isolated Figure 4 audit. The production simulator and archived studies
// retain their original sampling convention.
#define SIM_FULL_NO_MAIN
#include "sim_full.cpp"

void distinct_second_choices(std::vector<Arrival>& jobs, int n, unsigned long seed) {
  // Resample only collisions, using a separate stream. Conditional on the
  // first candidate, each of the other n-1 candidates has probability 1/(n-1).
  std::mt19937_64 correction(seed ^ 0x6a09e667f3bcc909ULL);
  std::uniform_int_distribution<int> other(0,n-2);
  for (auto& job:jobs) if (job.a==job.b) {
    int replacement=other(correction);
    job.b=replacement+(replacement>=job.a);
  }
}

#ifndef FIG4_AUDIT_NO_MAIN
int main(int argc,char** argv) {
  try {
    if(argc!=4) throw std::runtime_error("Usage: sim POLICY INTERVAL SEED");
    Args a;a.policy=argv[1];a.interval=std::stod(argv[2]);a.seed=std::stoul(argv[3]);
    a.n=100;a.lambda=.9;a.horizon=50000;a.warm=5000;
    if(a.policy!="stale2" && a.policy!="time_based")
      throw std::runtime_error("Audit is restricted to stale2 and time_based");
    auto jobs=workload(a);
    std::cout<<std::setprecision(12);
    std::cout<<"policy,interval,seed,sampling,n,load,horizon,warm,jobs,messages,mean,p99,completed_arrival_mean,censored_arrival_mean,unfinished_measured_jobs,duplicate_candidates\n";
    for(const auto& sampling:{"with_replacement","without_replacement"}) {
      if(a.policy=="time_based" && std::string(sampling)=="without_replacement") break;
      if(std::string(sampling)=="without_replacement") distinct_second_choices(jobs,a.n,a.seed);
      std::vector<int> routes;auto result=simulate(a,jobs,&routes);
      std::vector<double> last(a.n,0);
      double full=0,completed=0,censored=0;
      std::size_t completed_count=0,duplicates=0;
      for(std::size_t i=0;i<jobs.size();++i) {
        const auto& job=jobs[i];int worker=routes[i];
        double departure=std::max(job.time,last[worker])+job.size;last[worker]=departure;
        if(job.time<a.warm)continue;
        double response=departure-job.time;full+=response;
        censored+=std::min(departure,a.horizon)-job.time;
        if(departure<=a.horizon){completed+=response;++completed_count;}
        duplicates+=job.a==job.b;
      }
      if(std::abs(full/result.jobs-result.mean)>1e-8)
        throw std::runtime_error("Independent FIFO replay disagrees with reported response mean");
      std::cout<<a.policy<<','<<a.interval<<','<<a.seed<<','<<sampling<<','<<a.n<<','<<a.lambda<<','
        <<a.horizon<<','<<a.warm<<','<<result.jobs<<','<<result.messages<<','<<result.mean<<','<<result.p99<<','
        <<completed/completed_count<<','<<censored/result.jobs<<','<<result.jobs-completed_count<<','<<duplicates<<'\n';
    }
  } catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
}
#endif
