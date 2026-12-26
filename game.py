"""K1 = kırmızı 1, S = sarı, M = mavi."""
from functools import lru_cache
from itertools import combinations
from math import comb

DECK = frozenset(f"{c}{n}" for c in "KSM" for n in range(1, 9))


def score(cards):
    if len(cards) != 3 or len(set(cards)) != 3 or not DECK.issuperset(cards):
        return 0
    a, b, c = sorted(int(x[1]) for x in cards)
    if a == c:
        return 10 * (a + 1)
    if a + 1 == b == c - 1:
        return 10 * a + (40 if len({x[0] for x in cards}) == 1 else 0)
    return 0


TRIPLES = {frozenset(t): score(t) for t in combinations(sorted(DECK), 3) if score(t)}


def choices(hand):
    for n in (3, 1):
        for action in combinations(sorted(hand), n):
            if n == 1 or score(action):
                yield action


import ctypes
from pathlib import Path

BITS = {f"{c}{i+1}": 1 << (8*j+i) for j,c in enumerate("KSM") for i in range(8)}
ENGINE = ctypes.CDLL(str(Path(__file__).with_name("strategy.dll")))
ENGINE.decide.argtypes = [ctypes.c_int]*4+[ctypes.POINTER(ctypes.c_double)]
ENGINE.decide.restype = ctypes.c_int
ENGINE.endgame.argtypes = [ctypes.c_int,ctypes.c_int,ctypes.POINTER(ctypes.c_double)]
ENGINE.endgame.restype = ctypes.c_int
ENGINE.prize_move.argtypes = [ctypes.c_int]*7
ENGINE.prize_move.restype = ctypes.c_int

# Values relative to one silver chest. Bronze is treated as zero.
GOLD = 4
EXACT_LIMIT = 7
ROLLOUTS = 1024


@lru_cache(maxsize=60000)
def exact(hand, pool, need):
    if not hand:
        return float(need <= 0), 0., ()
    best = (-1., -1., 0, ())
    for action in choices(hand):
        points = score(action)
        keep = hand.difference(action)
        size = min(5-len(keep), len(pool))
        wins = future = 0.
        for draw in combinations(sorted(pool), size):
            prob, ev, _ = exact(keep.union(draw), pool.difference(draw), max(0,need-points))
            wins += prob
            future += ev
        n = comb(len(pool),size)
        best = max(best, (wins/n, points + future/n, points, action))
    return best[0], best[1], best[3]


def choose(hand, pool, total=0, trials=ROLLOUTS):
    """Select one discard or one triple. No access to the order of the deck."""
    hand, pool = frozenset(hand), frozenset(pool)
    if not hand or len(hand)>5 or hand & pool or not (hand | pool) <= DECK:
        raise ValueError("Geçersiz el/deste")
    if len(hand)<5 and pool:
        raise ValueError("Karardan önce boş yuvalar doldurulmalı")
    if not 1<=trials<=10000 or not 0<=total<=800:
        raise ValueError("Geçersiz deneme sayısı veya puan")
    mask=ENGINE.prize_move(sum(BITS[c] for c in hand),sum(BITS[c] for c in pool),
                           total,trials,GOLD,0,EXACT_LIMIT)
    action=tuple(sorted((c for c in hand if mask & BITS[c]),key=lambda c:(c[1],c[0])))
    if mask!=sum(BITS[c] for c in action) or (len(action)!=1 and not score(action)):
        raise RuntimeError("Geçersiz strateji yanıtı")
    return action


def play(io):
    slots,center=io.read(phase="başlangıç")
    state=(tuple(slots),tuple(center))
    restore=getattr(io,"restore",lambda _:None)
    save=getattr(io,"save",lambda _:None)
    saved=restore(state)
    if not saved:
        if any(slots) or any(center):
            raise ValueError("Yarım el kayıtla eşleşmedi. Yeni tur bekleniyor.")
        used,discarded,total=set(),set(),0
        plan=()
        after_triple=False
        observed=None
    else:
        used,discarded=set(saved["used"]),set(saved["discarded"])
        total=saved["total"]
        plan=tuple(saved["plan"])
        after_triple=saved["after_triple"]
        slots,center=tuple(saved["slots"]),tuple(saved["center"])
        observed=state if state!=(slots,center) else None
        print("Tur kaydı yüklendi. Puan",total,"Orta",center,"Plan",plan,flush=True)

    while True:
        hand=set(filter(None,slots))
        middle=tuple(filter(None,center))
        seen=used | discarded | hand | set(middle)
        if (len(seen)!=len(used)+len(discarded)+len(hand)+len(middle)
                or not seen<=DECK or len(slots)!=5 or len(center)!=3
                or len(hand)+len(middle)>5 or len(hand)!=sum(bool(c) for c in slots)):
            raise ValueError("Tutarsız tur kaydı")
        count=0 if middle else min(5-len(hand),24-len(seen))
        if not count and not middle and len(hand)<=2:
            if seen!=DECK or observed is not None:
                raise ValueError("Bitiş geçmişi doğrulanamadı")
            io.click("bitir")
            print("Bitir tıklandı. Tahmini puan",total,"Kalan",sorted(hand),flush=True)
            save(None)
            return total
        if count:
            if plan:
                raise ValueError("Eksik elde beklenmeyen plan")
            where,right,phase="deste",False,"dağıtım"
            expected,mid=hand,()
            print("Desteden çekilecek",count,"Elde kalan",sorted(hand),flush=True)
        else:
            if not plan:
                if middle:
                    raise ValueError("Orta sıra için hamle kaydı bulunamadı")
                plan=choose(hand,DECK-seen,total)
            right=len(plan)==1
            if (not right and not score(plan)) or len(middle)>=len(plan) or sorted(middle)!=sorted(plan[:len(middle)]) or not hand.issuperset(plan[len(middle):]):
                raise ValueError("Kayıtlı seçim el ile eşleşmiyor")
            if not middle:
                print("El",tuple(slots),"Kalan",24-len(seen),"At" if right else "Oyna",plan,flush=True)
            index=len(middle)
            card=plan[index]
            where=slots.index(card)
            expected=hand-{card}
            mid=plan[:index+1] if not right and index<2 else ()
            phase="atma" if right else ("puan" if index==2 else f"seçim {index+1}")

        def matches(frame):
            top,row=frame
            cards=[c for c in top if c]
            new=set(cards)-expected
            return (len(cards)==len(set(cards)) and sorted(filter(None,row))==sorted(mid)
                    and expected<=set(cards) and len(new)==count
                    and not new & seen and DECK.issuperset(cards))

        if observed is not None:
            next_state=observed
            observed=None
            if not matches(next_state):
                raise ValueError("Ekran kayıtlı hamlenin öncesi veya sonrasıyla eşleşmiyor")
            print("Son tıklama işlenmiş, tekrarlanmıyor.",flush=True)
        else:
            save(dict(slots=slots,center=center,used=sorted(used),discarded=sorted(discarded),
                      total=total,plan=plan,after_triple=after_triple))
            if count:
                io.click(where)
            else:
                io.click(where,right=right)
            next_state=io.read(matches,phase,after_triple and bool(count),phase=="puan" and len(seen)<24)
        if not matches(next_state):
            raise ValueError(f"{phase} — beklenmeyen el/orta {next_state}")
        slots,center=next_state
        if count:
            print("Dağıtım tamamlandı",tuple(slots),flush=True)
        elif not mid:
            (discarded if right else used).update(plan)
            total+=score(plan)
            after_triple=not right
            plan=()
            print("Atılan",sorted(discarded),"Oynanan",sorted(used),"Tahmini puan",total,"Hedefe kalan",max(0,300-total),flush=True)

