#define SIM_FULL_NO_MAIN
#include "sim_full.cpp"
int main(int argc,char** argv) {
  try {
    Args a=parse(argc,argv);Diagnostics d;
    auto r=simulate(a,workload(a),nullptr,&d);
    std::cout<<std::setprecision(12);
    std::cout<<"kind,bucket,observations,mean_age,mean_error,selected_error,score_decisions,score_ties,uniform_multiple,measured_arrivals,legacy_tie_rate\n";
    std::cout<<"overall,all,"<<d.arrivals<<",0,"<<d.all_worker_error/d.arrivals<<','<<r.estimate_error<<','
        <<d.score_decisions<<','<<d.score_ties<<','<<d.uniform_multiple<<','<<d.arrivals<<','<<r.tie_rate<<'\n';
    for (std::size_t i=0;i<d.age_count.size();++i) if(d.age_count[i])
      std::cout<<"age,"<<i<<','<<d.age_count[i]<<','<<d.age_total[i]/d.age_count[i]<<','
          <<d.age_error[i]/d.age_count[i]<<",0,0,0,0,0,0\n";
  } catch(const std::exception& e) { std::cerr<<e.what()<<'\n';return 1; }
}
