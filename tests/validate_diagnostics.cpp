#define SIM_FULL_NO_MAIN
#include "../src/sim_full.cpp"
int main() {
  Args a;a.n=2;a.warm=0;a.horizon=1;a.policy="fresh2";
  std::vector<Arrival> jobs={{.1,.1,.1,0,0,0,0,0,1}};
  Diagnostics d;auto observed=simulate(a,jobs,nullptr,&d);auto plain=simulate(a,jobs);
  if(d.score_ties || d.score_decisions!=1 || observed.tie_rate!=1 || observed.mean!=plain.mean)
    throw std::runtime_error("Distinct-worker tie definition or observer isolation failed");
  a.policy="lsq_sample_d";a.sample_d=2;a.ties="fixed";a.warm=.15;
  jobs={{.1,.05,.05,0,0,0,1,0,1},{.2,.5,.5,0,0,0,1,0,1}};
  d=Diagnostics{};simulate(a,jobs,nullptr,&d);
  if(d.arrivals!=1 || d.score_ties || d.score_decisions!=1)
    throw std::runtime_error("Diagnostic warm-up exclusion failed");
  a.policy="ll_none";a.warm=0;
  jobs={{.1,10,.1,0,0,0,1,0,1},{.2,10,.1,0,0,0,1,0,1}};
  d=Diagnostics{};observed=simulate(a,jobs,nullptr,&d);plain=simulate(a,jobs);
  if(std::abs(d.all_worker_error/d.arrivals-2.475)>1e-10 ||
      std::abs(observed.estimate_error-4.95)>1e-10 || observed.mean!=plain.mean ||
      std::accumulate(d.age_count.begin(),d.age_count.end(),std::size_t(0))!=4)
    throw std::runtime_error("All-worker/report-age diagnostic failed");
  std::cout<<"Validated measured distinct ties, warm-up, all-worker error and observer isolation\n";
}
