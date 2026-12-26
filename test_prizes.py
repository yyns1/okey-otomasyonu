"""Independent Python check of the reward maximizing decision on small pools."""
from functools import lru_cache
from itertools import combinations
from random import Random
import unittest
from game import DECK,score,choices,choose


def prize(total):
    return 4 if total>=400 else int(total>=300)


@lru_cache(maxsize=20000)
def best(hand,pool,total):
    if len(hand)<3 and not pool:
        return prize(total),total
    return max(evaluate(hand,pool,total,a) for a in choices(hand))


def evaluate(hand,pool,total,action):
    keep=hand.difference(action)
    outcomes=[best(keep.union(d),pool.difference(d),total+score(action))
              for d in combinations(sorted(pool),min(len(pool),5-len(keep)))]
    return tuple(sum(part)/len(outcomes) for part in zip(*outcomes))


class PrizeTests(unittest.TestCase):
    def test_boundaries(self):
        self.assertEqual([prize(x) for x in [290,300,390,400]],[0,1,1,4])

    def test_exact(self):
        rng=Random(30704)
        for size in [1,2,3,4,4,4,5,5]:
            deck=rng.sample(sorted(DECK),size+5)
            hand,pool=frozenset(deck[:5]),frozenset(deck[5:])
            total=rng.choice([180,220,250,260,280,310,360])
            chosen=choose(hand,pool,total)
            result=evaluate(hand,pool,total,chosen)
            optimum=best(hand,pool,total)
            self.assertAlmostEqual(result[0],optimum[0])
            self.assertAlmostEqual(result[1],optimum[1])

    def test_full_deck_choices(self):
        rng=Random(999)
        for n in (8,10,14,19):
            deck=rng.sample(sorted(DECK),n+5)
            hand,pool=deck[:5],deck[5:]
            move=choose(hand,pool,0)
            self.assertEqual(move,choose(hand,pool[::-1],0))
            self.assertTrue(set(move)<=set(hand) and (len(move)==1 or score(move)))
