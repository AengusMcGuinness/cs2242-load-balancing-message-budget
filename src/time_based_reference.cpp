// Independent exponential-service reference for the published time-based rule.
// Uses one renewal clock per busy worker and queue-area/Little's-law means,
// rather than pre-generated job requirements and per-job departure schedules.
#include <algorithm>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <numeric>
#include <queue>
#include <random>
#include <utility>
#include <vector>
int main(int argc,char** argv) {
  const double interval=argc>1?std::stod(argv[1]):25;
  const unsigned long seed=argc>2?std::stoul(argv[2]):1;
  constexpr int n=100;constexpr double lambda=.9,horizon=50000,warm=5000;
  std::mt19937_64 arrivals(seed^0x31e2f3a4ULL),services(seed^0x41526374ULL),routing(seed^0x576879abULL);
  std::exponential_distribution<double> arrival_wait(n*lambda),service_wait(1);
  std::vector<int> q(n),posted(n),eligible;
  std::vector<double> thresholds(1,0);
  using Departure=std::pair<double,int>;
  std::priority_queue<Departure,std::vector<Departure>,std::greater<Departure>> departures;
  double now=0,next_arrival=arrival_wait(arrivals),next_report=interval,phase=0,area=0;
  std::size_t total=0,measured=0;
  while(now<horizon) {
    const double completion=departures.empty()?horizon+1:departures.top().first;
    const double next=std::min({next_arrival,next_report,completion,horizon});
    area+=total*std::max(0.,next-std::max(now,warm));now=next;
    if(now==horizon)break;
    if(now==next_report) {
      posted=q;phase=now;next_report+=interval;
      thresholds.assign(*std::max_element(posted.begin(),posted.end())+1,0);
      for(std::size_t k=1;k<thresholds.size();++k)
        thresholds[k]=thresholds[k-1]+std::count_if(posted.begin(),posted.end(),[&](int length){return length<static_cast<int>(k);})/(n*lambda);
    } else if(now==completion) {
      const int worker=departures.top().second;departures.pop();--q[worker];--total;
      if(q[worker])departures.emplace(now+service_wait(services),worker);
    } else {
      const int level=std::upper_bound(thresholds.begin(),thresholds.end(),now-phase)-thresholds.begin()-1;
      eligible.clear();for(int i=0;i<n;++i)if(posted[i]<=level)eligible.push_back(i);
      if(eligible.empty())return 2;
      std::uniform_int_distribution<std::size_t> choose(0,eligible.size()-1);
      const int worker=eligible[choose(routing)];
      if(q[worker]++==0)departures.emplace(now+service_wait(services),worker);
      ++total;if(now>=warm)++measured;next_arrival+=arrival_wait(arrivals);
    }
  }
  std::cout<<std::setprecision(12)<<interval<<','<<seed<<','<<area/measured<<','<<measured<<'\n';
}
