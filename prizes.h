// Suit order and bit assignment must match BITS in game.py.
// Enumerate at most C(24,5) distinct full hands once. Value of a terminal
// hand is its best triple: with at most 5 cards two triples cannot be paid.
#include <array>
#include <cmath>
#include <cstdint>
#include <limits>
namespace prizes {
struct Five {
    Group top;
    unsigned char cards[5];
};
static Group bestGroup(int h) {
    Group top{0,0};
    for(auto g:groups) if(g.pts>top.pts && (h&g.mask)==g.mask) top=g;
    return top;
}
struct Table {
    vector<unsigned short> index;
    vector<Five> hands;
    vector<unsigned char> two;
    // With <=8 remaining cards we can always realise any two disjoint
    // triples: at five cards, complete a group or discard an outsider.
    void mark(int mask,int pts,int left,int extras) {
        two[mask]=max(two[mask],(unsigned char)pts);
        if(!extras) return;
        for(int x=left;x;x&=x-1)
            mark(mask|(x&-x),pts,x&(x-1),extras-1);
    }
    Table():index(1<<24) {
        for(unsigned h=31;h<(1<<24);){
            index[h]=(unsigned short)hands.size();
            Five f{bestGroup(h)};
            int i=0;
            for(int x=h;x;x&=x-1) f.cards[i++]=(unsigned char)indexOf(x);
            hands.push_back(f);
            unsigned lo=h&-h, next=h+lo;
            h=next+(((next^h)/lo)>>2);
        }
        two.resize(1<<24);
        for(auto a:groups){
            mark(a.mask,a.pts,0xffffff^a.mask,5);
            for(auto b:groups) if(a.mask<b.mask && !(a.mask&b.mask))
                mark(a.mask|b.mask,a.pts+b.pts,0xffffff^(a.mask|b.mask),2);
        }
    }
    const Five& five(int h) const { return hands[index[h]]; }
};
static const Table& tables() { static Table t;return t; }

// Per-colour potential based on *live* connectors, not the original deck.
struct Potential {
    unsigned char value[8]={}, pair[8]={};
};
struct Patterns {
    Potential data[256][256]={};
    Patterns(){
        for(int live=0;live<256;live++) for(int h=live;h;h=(h-1)&live){
            auto &q=data[live][h];
            for(int k=0;k<6;k++){
                int run=7<<k;
                if((live&run)!=run) continue;
                int held=__popcnt(h&run), pts=50+10*k;
                for(int i=k;i<k+3;i++){
                    if(held==2) q.pair[i]=(unsigned char)pts;
                    if(held==1) q.value[i]+=(unsigned char)(pts/5);
                }
            }
        }
    }
};
static const Patterns& patterns(){static Patterns t;return t;}

// Policy for the hypothetical continuation only. It never reads future order.
static inline Group rollout(int h,int p,const Table& t,const Patterns& pat) {
    const Five& f=t.five(h);
    Group g=f.top;
    if(g.pts>=80) return g;
    int low=10000,drop=0,opportunity=0,live=h|p;
    for(int idx:f.cards){
        int n=idx&7,offset=idx-n,bit=1<<idx;
        auto& v=pat.data[(live>>offset)&255][(h>>offset)&255];
        int col=v.pair[n];
        int same=0, num=0x10101<<n;
        if((num&live)==num) same=__popcnt(num&h)==2 ? 20+10*n : 0;
        int pair=max(col,same);
        int weight=8*n+v.value[n]+(pair ? pair*3-85 : 0);
        if((g.mask&bit)!=0){
            opportunity=max(opportunity,pair);
            weight+=g.pts*2;
        }
        if(weight<low) low=weight,drop=bit;
    }
    if(g.pts && (g.pts>=opportunity-10 && g.pts>=40 || low>=120 || __popcnt(p)<=3)) return g;
    return {drop,0};
}

static inline int reward(int pts,int gold){
    return pts>=400 ? gold : (pts>=300);
}

// Exact endgame. Memo key contains current points because two routes to
// the same unplayed cards need not have the same reward distribution.
struct Exact {
    const Table& tbl;
    int gold;
    vector<Group> possible;
    unordered_map<uint64_t,double> memo;
    double solve(int h,int p,int pts,int* decision=nullptr) {
        if(!p){
            Group g=__popcnt(h)==5 ? tbl.five(h).top : bestGroup(h);
            if(decision) *decision=g.mask?g.mask:h&-h;
            int finalScore=pts+g.pts;
            return reward(finalScore,gold)+finalScore*1e-9;
        }
        if(!decision && __popcnt(h|p)<=8){
            int fs=pts+tbl.two[h|p];
            return reward(fs,gold)+fs*1e-9;
        }
        uint64_t key=(uint64_t(pts)<<48)|(uint64_t(p)<<24)|h;
        auto it=memo.find(key);
        if(it!=memo.end()) return it->second;
        double v=0;
        if(__popcnt(h)<5){
            for(int x=p;x;x&=x-1){
                int b=x&-x;
                v+=solve(h|b,p^b,pts);
            }
            v/=__popcnt(p);
        } else {
            int move=h&-h,immediate=0;
            for(auto g:possible) if((h&g.mask)==g.mask){
                double a=solve(h^g.mask,p,pts+g.pts);
                if(a>v+1e-13 || (abs(a-v)<1e-13 && g.pts>immediate)){
                    v=a;move=g.mask;immediate=g.pts;
                }
            }
            for(int x=h;x;x&=x-1){
                int b=x&-x;
                double a=solve(h^b,p,pts);
                if(a>v+1e-13){v=a;move=b;}
            }
            if(decision) *decision=move;
        }
        memo.emplace(key,v);
        return v;
    }
};

// Compare moves on the same shuffled decks. Smooth the early prize estimate
// with score to avoid sacrificing an entire round for a noisy tail estimate.
static int decide4(int h,int p,int total,int trials,int gold,int smooth,int limit){
    const Table& tbl=tables();
    if(__popcnt(p)<=limit){
        Exact eg{tbl,gold};
        for(auto g:groups) if((g.mask&~(h|p))==0) eg.possible.push_back(g);
        int move=0;
        eg.solve(h,p,total,&move);
        return move;
    }
    const auto& pat=patterns();
    vector<Group> acts;
    for(auto g:groups) if((g.mask&h)==g.mask) {
        if(g.pts==100 || total+g.pts>=400) return tbl.five(h).top.mask;
        acts.push_back(g);
    }
    for(int x=h;x;x&=x-1) acts.push_back({x&-x,0});
    int n=__popcnt(p);
    int deck[24],j=0;
    for(int x=p;x;x&=x-1) deck[j++]=x&-x;
    mt19937 gen(1937u+h*31u+p);
    vector<int> sums(acts.size()),prizes(acts.size());
    for(int t=0;t<trials;t++){
        shuffle(deck,deck+n,gen);
        for(size_t a=0;a<acts.size();a++){
            int hand=h,left=p,pts=total,k=0;
            Group move=acts[a];
            for(;;){
                hand^=move.mask;
                pts+=move.pts;
                if(__popcnt(hand|left)<=8){
                    pts+=tbl.two[hand|left];
                    break;
                }
                int fill=min(n-k,int(__popcnt(move.mask)));
                for(int i=0;i<fill;i++) hand|=deck[k++],left^=deck[k-1];
                if(!left){
                    pts+=(__popcnt(hand)==5 ? tbl.five(hand).top : bestGroup(hand)).pts;
                    break;
                }
                move=rollout(hand,left,tbl,pat);
            }
            sums[a]+=pts;
            if(smooth==0) prizes[a]+=reward(pts,gold)*100;
            else {
                // Smooth the two thresholds for early, noisy estimates.
                auto step=[&](int threshold){
                    return max(0,min(100,50+(pts-threshold+5)*50/smooth));
                };
                prizes[a]+=step(300)+(gold-1)*step(400);
            }
        }
    }
    int best=-1,move=0;
    for(size_t a=0;a<acts.size();a++){
        int val=prizes[a]*1000+sums[a];
        if(val>best) best=val,move=acts[a].mask;
    }
    return move;
}
}
extern "C" __declspec(dllexport) int prize_move(int h,int p,int pts,int trials,int gold,int smooth,int limit){
    return prizes::decide4(h,p,pts,trials,gold,smooth,limit);
}

