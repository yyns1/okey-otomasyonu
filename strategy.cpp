#include <algorithm>
#include <random>
#include <vector>
#include <intrin.h>
using namespace std;
struct Group {int mask, pts;};
static const vector<Group> groups=[]{
    vector<Group> r;
    for(int n=0;n<8;n++) r.push_back({0x10101<<n,20+10*n});
    for(int n=0;n<6;n++) for(int a=0;a<3;a++) for(int b=0;b<3;b++) for(int c=0;c<3;c++)
        r.push_back({((1<<(8*a))|(2<<(8*b))|(4<<(8*c)))<<n,10+10*n+40*(a==b && b==c)});
    return r;
}();
static int indexOf(int bit){ unsigned long i; _BitScanForward(&i,bit); return i; }
// Fast continuation policy. Score each possible discard by the groups it breaks.
static Group policy(int h,int p){
    Group play{0,0};
    int v[24]={};
    for(auto g:groups){
        if(g.mask & ~(h|p)) continue;
        int x=g.mask&h;
        if(x==g.mask && g.pts>play.pts) play=g;
        int pair=x&(x-1);
        int weight=g.pts*g.pts*(pair?18:1);
        for(;x;x&=x-1) v[indexOf(x)]+=weight;
    }
    if(play.pts>=80 || (!p && play.pts)) return play;
    // Preserve live same-colour pairs, especially two disjoint 100-point runs.
    int pairCost=0;
    for(auto g:groups){
        if(g.pts<60 || (g.mask & ~(h|p))) continue;
        int two=g.mask & h;
        if(__popcnt(two)!=2 || (g.mask & 255 && g.mask & ~255) ||
           (g.mask & 65280 && g.mask & ~65280)) continue;
        int bonus=(g.pts-50)*4200;
        for(int z=two;z;z&=z-1) v[indexOf(z)]+=bonus;
        if(two & play.mask) pairCost=std::max(pairCost, g.pts);
    }
    if(play.pts>=40 && (pairCost<=play.pts+10 || __popcnt(p)<4)) return play;
    int low=100000000, drop=0;
    for(int x=h;x;x&=x-1){
        int cost=v[indexOf(x)];
        if(cost<low) low=cost,drop=x&-x;
    }
    if(play.pts && (low>400000 || __popcnt(p)<=3)) return play;
    return {drop,0};
}
extern "C" __declspec(dllexport) int decide(int h,int p,int total,int trials,double* values){
    vector<Group> acts;
    for(auto g:groups) if((g.mask&h)==g.mask) acts.push_back(g);
    for(int x=h;x;x&=x-1) acts.push_back({x&-x,0});
    vector<int> deck;
    for(int x=p;x;x&=x-1) deck.push_back(x&-x);
    mt19937 gen(1937u+h*31u+p);
    vector<int> wins(acts.size()),scores(acts.size());
    for(int t=0;t<trials;t++){
        shuffle(deck.begin(),deck.end(),gen);
        for(size_t j=0;j<acts.size();j++){
            int hand=h,left=p,pts=total,k=0;
            Group act=acts[j];
            while(hand){
                hand^=act.mask;
                pts+=act.pts;
                while(left && __popcnt(hand)<5){
                    int card=deck[k++];
                    left^=card; hand|=card;
                }
                if(!hand || (!left && __popcnt(hand)<3)) break;
                act=policy(hand,left);
            }
            scores[j]+=pts;
            wins[j]+=pts>=300;
        }
    }
    // Reward independent 100-point draws only if the simulated cost is modest.
    int bestMean=*max_element(scores.begin(),scores.end());
    size_t best=0;
    for(size_t j=0;j<acts.size();j++){
        if(values) values[j]=double(scores[j])/trials;
        int keep=h ^ acts[j].mask, routes=0;
        for(int shift=0;shift<=16;shift+=8){
            int run=224<<shift;
            if(__popcnt(keep&run)==2 && !(run&~(keep|p))) ++routes;
        }
        if(routes==2 && bestMean-scores[j]<=25*trials) scores[j]+=25*trials;
        if(make_pair(scores[j],wins[j])>make_pair(scores[best],wins[best])) best=j;
    }
    return acts[best].mask;
}

// Enumerate the next draw one card at a time. Memoized states merge draw orders.
#include <unordered_map>
struct Endgame {
    std::unordered_map<unsigned long long,double> cache;
    std::vector<Group> possible;
    double solve(int h,int p, int* decision=nullptr) {
        if(__popcnt(h|p)<3) return 0;
        const auto key=(static_cast<unsigned long long>(p)<<24)|h;
        auto found=cache.find(key);
        if(found!=cache.end()) return found->second;
        double best=0;
        if(p && __popcnt(h)<5){
            for(int x=p;x;x&=x-1){
                int bit=x&-x;
                best+=solve(h|bit,p^bit);
            }
            best/=__popcnt(p);
        } else {
            int move=h&-h, immediate=0;
            for(const auto& g:possible) if((h&g.mask)==g.mask){
                double value=g.pts+solve(h^g.mask,p);
                if(value>best+1e-8 || (std::abs(value-best)<1e-8 && g.pts>immediate)){
                    best=value; move=g.mask; immediate=g.pts;
                }
            }
            if(p) for(int x=h;x;x&=x-1){
                int bit=x&-x;
                double value=solve(h^bit,p);
                if(value>best+1e-8){best=value;move=bit;}
            }
            if(decision) *decision=move;
        }
        cache.emplace(key,best);
        return best;
    }
};

extern "C" __declspec(dllexport) int endgame(int h,int p,double *expected){
    Endgame solver;
    for(auto g:groups) if((g.mask&~(h|p))==0) solver.possible.push_back(g);
    int move=h&-h;
    *expected=solver.solve(h,p,&move);
    return move;
}
#include "prizes.h"
