import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from PIL import Image, ImageDraw
import random
import numpy as np
from game import DECK, TRIPLES, choose, score, play
from vision import Reader, identify


class Table:
    def __init__(self):
        self.deck = sorted(DECK)
        random.Random(42).shuffle(self.deck)
        self.hand, self.mid, self.actions = [], [], []
        self.points = 0

    def read(self, matches=None, phase=None, refill=False, require_deck=False):
        return self.hand + [None]*(5-len(self.hand)), self.mid + [None]*(3-len(self.mid))

    def click(self, i, right=False):
        self.actions.append(i)
        if i == "deste":
            while self.deck and len(self.hand) < 5:
                self.hand.append(self.deck.pop())
        elif i == "bitir":
            assert not (self.deck or self.mid) and len(self.hand)<=2
        else:
            card = self.hand.pop(i)
            if not right:
                self.mid.append(card)
                if len(self.mid) == 3:
                    assert score(self.mid)
                    self.points += score(self.mid)
                    self.mid.clear()


class Strategy(unittest.TestCase):
    def test_points(self):
        self.assertEqual(len(TRIPLES), 170)
        for n in range(1,9):
            self.assertEqual(score([c+str(n) for c in "KSM"]), 10*(n+1))
        for n in range(1,7):
            for colors, bonus in [("SSS",40), ("KKK",40), ("MSM",0), ("KSM",0)]:
                self.assertEqual(score([c+str(n+i) for i,c in enumerate(colors)]), 10*n+bonus)
        for invalid in ("S1 S1 S1", "K1 M2 S4", "M8 K1 M2"):
            self.assertEqual(score(invalid.split()), 0)

    def test_last_hand(self):
        self.assertEqual(set(choose("K6 K7 K8 M8 S8".split(), [])), {"K6","K7","K8"})

    def test_wait_for_better(self):
        hand = "M1 K2 K3 S8 M6".split()
        self.assertIn(choose(hand, ["K4"]), [("M1",), ("S8",), ("M6",)])
        self.assertEqual(score(choose(hand, ["S5"])), 10)

    def test_round(self):
        t = Table()
        self.assertEqual(play(t), t.points)
        self.assertGreater(t.points, 0)
        self.assertEqual(t.actions.count("bitir"), 1)

    def test_ignored_click(self):
        t = Table()
        t.click = lambda i: t.actions.append(i)
        with self.assertRaises(ValueError):
            play(t)
        self.assertEqual(t.actions, ["deste"])

    def test_not_new(self):
        t = Table()
        t.hand = ["M1"]
        with self.assertRaises(ValueError):
            play(t)
        self.assertFalse(t.actions)

    def test_repeated_card(self):
        t = Table()
        t.deck = ["K1"] * 5
        with self.assertRaises(ValueError):
            play(t)
        self.assertEqual(t.actions, ["deste"])

    def test_discard_returns(self):
        t = Table()
        t.deck = "K1 M3 S5 K7 M8".split()
        click = t.click
        def recycle(i, right=False):
            if right:
                t.deck.append(t.hand[i])
            click(i, right)
        t.click = recycle
        with self.assertRaises(ValueError):
            play(t)
        self.assertEqual(len(t.actions), 3)
        self.assertEqual(t.actions[-1], "deste")

    def test_wrong_middle(self):
        t = Table()
        t.deck = "K6 K7 K8 M1 S2".split()
        click = t.click
        def wrong(i, right=False):
            click(i, right)
            if t.mid:
                t.mid[0] = "S3"
        t.click = wrong
        with self.assertRaises(ValueError):
            play(t)
        self.assertEqual(len(t.actions), 2)


class Recognition(unittest.TestCase):
    def test_reject(self):
        a = np.zeros((15,15,3), dtype=np.float32)
        for query in (a+10, a+100):
            with self.assertRaises(ValueError):
                identify(query, {"S1":a, "S2":a+20})

    def test_screen(self):
        with TemporaryDirectory() as tmp:
            boxes = [(24*i, 0, 24*i+24, 32) for i in range(11)]
            board = Image.new("RGB", (24*11,32), "gray")
            for i, box in enumerate(boxes):
                board.crop(box).save(Path(tmp)/f"{i}.png")
            cfg = dict(folder=tmp, boxes=boxes)
            with self.assertRaises(ValueError):
                Reader(cfg)
            for card in DECK:
                im = Image.new("RGB", (24,32), dict(K="red", S="yellow", M="blue")[card[0]])
                ImageDraw.Draw(im).text((4,1), card[1], fill="black", font_size=24)
                im.save(Path(tmp)/(card+".png"))
                if card == "S5":
                    board.paste(im, boxes[0])
            reader = Reader(cfg)
            self.assertEqual(reader.scan(board), (("S5",None,None,None,None),(None,)*3))
            board.paste("black", boxes[8])
            with self.assertRaises(ValueError):
                reader.scan(board, 8)
            board.paste("white", boxes[10])
            with self.assertRaises(ValueError):
                reader.scan(board)


if __name__ == "__main__":
    unittest.main()

