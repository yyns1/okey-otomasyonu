import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from game import DECK,play,choose,score,exact
from progress import Progress,from_old_log
from test_okey import Table
from test_entry import load
from test_auto import CENTERS,reference,AutoReader
from entry import reward_point


class Recovery(unittest.TestCase):
    def test_pending_moves(self):
        order=sorted(DECK.difference("K6 K7 K8 M1 S2".split()))+"S2 M1 K8 K7 K6".split()
        uninterrupted=Table()
        uninterrupted.deck=order.copy()
        play(uninterrupted)
        for processed in (True,False):
            for stage in (1,2,3,4,5):
                with self.subTest(stage=stage,processed=processed),TemporaryDirectory() as folder:
                    table=Table()
                    table.deck=order.copy()
                    storage=Progress(folder,12)
                    counter=lambda:bytes([len(table.deck)])
                    table.restore=lambda state:storage.restore(state,counter())
                    table.save=lambda data:storage.save(data,counter())
                    click=table.click
                    def interrupt(where,right=False):
                        if len(table.actions)==stage-1:
                            if processed: click(where,right)
                            raise InterruptedError
                        click(where,right)
                    table.click=interrupt
                    with self.assertRaises(InterruptedError):
                        play(table)
                    table.click=click
                    self.assertEqual(play(table),table.points)
                    self.assertEqual(table.actions[:5],["deste",0,0,0,"deste"])
                    self.assertEqual(table.actions[-1],"bitir")
                    self.assertEqual(table.hand,uninterrupted.hand)
                    self.assertEqual(table.actions,uninterrupted.actions)
                    self.assertEqual(table.points,uninterrupted.points)

    def test_last_two(self):
        table=Table()
        table.deck=[]
        table.hand=["K1","S8"]
        slots,center=table.read()
        table.restore=lambda s:dict(slots=slots,center=center,used=[],discarded=sorted(DECK-set(table.hand)),
                                    plan=[],total=0,after_triple=False)
        play(table)
        self.assertEqual(table.actions,["bitir"])

    def test_unknown_hand(self):
        table=Table()
        table.hand=["K4","S5","M6","S3","S8"]
        table.restore=lambda s:dict(slots=["K4","K5","S5","S3","S8"],center=[None]*3,
                                    used=[],discarded=[],plan=["K5"],total=0,after_triple=False)
        with self.assertRaises(ValueError):
            play(table)
        self.assertFalse(table.actions)

    def test_old_round(self):
        with TemporaryDirectory() as folder:
            log=Path(folder)/"test.log"
            log.write_text("  El ('S8', 'S6', 'S3', 'M4', 'K7') Kalan 19 Oyna ('S6', 'K7', 'S8')\n"
                "Durduruldu — seçim 2 için 3 sn içinde beklenen görüntü gelmedi — üst ('S8', None, 'S3', 'M4', 'K7'), orta ('S6', None, None)",encoding="utf8")
            state=(('S8',None,'S3','M4','K7'),('S6',None,None))
            self.assertEqual(from_old_log(log,state)["plan"][1],"K7")
            self.assertIsNone(from_old_log(log,(state[0],(None,)*3)))

    @unittest.skipUnless(Path("build/reward.png").exists(),"TR fixtures")
    def test_finish_with_two(self):
        im=load("reward")
        reader=AutoReader(im)
        for c,(x,y) in zip(["S1","K2"],CENTERS):
            im.paste(reference(c),(reader.x+x-19,reader.y+y-26))
        reader.ending=("S1","K2",None,None,None)
        self.assertEqual(reward_point(im,reader),(144,228))
        im.paste(reference("M3"),(reader.x+176-19,60))
        self.assertIsNone(reward_point(im,reader))

    def test_exact_scores(self):
        import ctypes,random
        from game import ENGINE,BITS
        rng=random.Random(33)
        for _ in range(12):
            order=rng.sample(sorted(DECK),9)
            hand,pool=map(frozenset,(order[:5],order[5:]))
            ev=ctypes.c_double()
            ENGINE.endgame(sum(BITS[c] for c in hand),sum(BITS[c] for c in pool),ctypes.byref(ev))
            self.assertAlmostEqual(ev.value,exact(hand,pool,0)[1])
