from game import DECK, choose, score, choices
from random import Random
import sys

def simulate(order, smart):
    cards=list(order)
    hand=set()
    pts=0
    while cards or hand:
        while cards and len(hand)<5:
            hand.add(cards.pop())
        if smart:
            action=choose(hand,set(cards),pts)
        else:
            action=max(choices(hand),key=lambda a:(score(a),-int(a[0][1])))
        pts+=score(action)
        hand.difference_update(action)
    return pts

if __name__=="__main__":
    rng=Random(20261222)
    n=int(sys.argv[1]) if len(sys.argv)>1 else 500
    decks=[rng.sample(sorted(DECK),24) for _ in range(n)]
    for smart in [False,True]:
        results=[simulate(d,smart) for d in decks]
        print('target' if smart else 'greedy', n, sum(results)/n, sum(s>=300 for s in results),sum(s>=400 for s in results),flush=True)
