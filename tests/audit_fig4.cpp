// Test the production routing code using manually constructed report states.
#define FIG4_AUDIT_NO_MAIN
#include "../src/fig4_audit.cpp"

void check(const std::vector<int>& posted,double age,const std::vector<int>& eligible) {
  for(int quantile=0;quantile<64;++quantile) {
    Args a;a.n=posted.size();a.lambda=.5;a.policy="time_based";
    a.interval=10;a.horizon=19;a.warm=0;
    std::vector<Arrival> jobs;std::vector<int> prefix;
    for(int worker=0;worker<a.n;++worker)for(int j=0;j<posted[worker];++j) {
      jobs.push_back({.01*(jobs.size()+1),100,100,(worker+.5)/a.n,0,0,1,0,1});
      prefix.push_back(worker);
    }
    double tie=(quantile+.5)/64;
    jobs.push_back({10+age,100,100,tie,0,0,1,0,1});
    std::vector<int> route;simulate(a,jobs,&route);
    if(!std::equal(prefix.begin(),prefix.end(),route.begin()))
      throw std::runtime_error("Failed to construct the intended report snapshot");
    if(route.back()!=eligible[static_cast<std::size_t>(tie*eligible.size())])
      throw std::runtime_error("Time-based threshold/eligibility or uniform choice disagrees with hand calculation");
  }
}

int main() {
  const double epsilon=1e-7;
  // N=4, lambda=1/2, b=(1/2,1/4,0,1/4): t1=1, t2=5/2, t3=4.
  for(double age:{0.,1-epsilon})check({0,0,1,3},age,{0,1});
  for(double age:{1.,1+epsilon,2.5-epsilon,2.5,2.5+epsilon,4-epsilon})
    check({0,0,1,3},age,{0,1,2});
  for(double age:{4.,4+epsilon,8.})check({0,0,1,3},age,{0,1,2,3});
  // Missing low bins must be skipped at time zero. t1=t2=0, t3=1, t4=2.
  for(double age:{0.,epsilon,1-epsilon,1.,1+epsilon,2-epsilon})
    check({2,2,4,4},age,{0,1});
  for(double age:{2.,2+epsilon,8.})check({2,2,4,4},age,{0,1,2,3});
  // The state is a histogram, not worker order; reports reset the phase.
  check({3,0,1,0},0.,{1,3});check({3,0,1,0},1.,{1,2,3});
  check({3,0,1,0},4.,{0,1,2,3});
  for(double age:{0.,8.}) {
    check({0,0,0,0},age,{0,1,2,3});check({3,3,3,3},age,{0,1,2,3});
  }
  Args a;a.n=100;a.horizon=100;a.warm=10;a.policy="time_based";
  auto original=workload(a),corrected=original;distinct_second_choices(corrected,a.n,a.seed);
  for(std::size_t i=0;i<original.size();++i) {
    const auto& x=original[i];const auto& y=corrected[i];
    if(y.a==y.b || x.time!=y.time || x.size!=y.size || x.prediction!=y.prediction ||
       x.tie!=y.tie || x.sample_u!=y.sample_u || x.a!=y.a || x.left!=y.left || x.right!=y.right ||
       (x.a!=x.b && x.b!=y.b))throw std::runtime_error("Sampling audit changed an unrelated workload field");
  }
  std::vector<int> before,after;
  auto r1=simulate(a,original,&before),r2=simulate(a,corrected,&after);
  if(before!=after || r1.mean!=r2.mean || r1.p99!=r2.p99 || r1.messages!=r2.messages)
    throw std::runtime_error("Two-choice sampling convention affected the time-based control");
  std::cout<<"Passed 1728 routing probes over 27 hand-calculated snapshot/age cases; "
           <<"sampling isolation and time-based control passed\n";
}
