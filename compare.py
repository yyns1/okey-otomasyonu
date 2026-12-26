"""Offline paired benchmark. The strategy sees an unordered pool, never the draw order."""
from concurrent.futures import ThreadPoolExecutor
from game import DECK, BITS, ENGINE, TRIPLES
from random import Random
import argparse, csv, time, ctypes
from pathlib import Path
from statistics import mean,stdev

SCORES={sum(BITS[c] for c in cards):points for cards,points in TRIPLES.items()}
SCORES.update({bit:0 for bit in BITS.values()})
ENGINE.prize_move.argtypes=[ctypes.c_int]*7
def run(deck,config):
    h=pts=i=0
    p=(1<<24)-1
    while True:
        while i<24 and h.bit_count()<5:
            bit=BITS[deck[-1-i]]
            h|=bit
            p^=bit
            i+=1
        if h.bit_count()<3:break
        move=ENGINE.prize_move(h,p,pts,*config)
        assert move and move&h==move and move in SCORES
        pts+=SCORES[move]
        h^=move
    return pts

def value(x):
    return 4 if x>=400 else int(x>=300)

def report(scores):
    r=[value(x) for x in scores]
    print(len(r),round(mean(scores),3),r.count(0),r.count(1),r.count(4),sum(r),round(mean(r),4),round(stdev(r),4),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('n',type=int)
    parser.add_argument('policies',nargs='+')
    parser.add_argument('--workers',type=int,default=6)
    parser.add_argument('--seed',type=int,default=493716)
    args=parser.parse_args()
    Path("build").mkdir(exist_ok=True)
    rng=Random(args.seed)
    decks=[rng.sample(sorted(DECK),24) for _ in range(args.n)]
    with ThreadPoolExecutor(args.workers) as ex:
        for opt in args.policies:
            config=tuple(map(int,opt.split('-')))
            trials,gold,smooth,limit=config
            if not (1<=trials<=2000 and 1<=gold<=9 and 0<=smooth<=100 and 4<=limit<=7):
                raise ValueError("Invalid policy")
            tic=time.monotonic()
            results=[]
            with open(f'build/score-{args.seed}-{opt}.csv','w',newline='') as f:
                for pts in ex.map(lambda d:run(d,config),decks):
                    results.append(pts)
                    print(pts,file=f)
                    if len(results)%250==0:f.flush()
            print(opt, round(time.monotonic()-tic,2),flush=True)
            report(results)
