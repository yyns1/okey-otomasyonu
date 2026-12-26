"""Replay the first 6-7-8 and refill. All input and screen calls are fakes."""
from unittest import TestCase, skipUnless
from unittest.mock import patch
from pathlib import Path
import macro
from auto import AutoReader, CENTERS
from test_auto import reference
from game import play


class Refilled(Exception):
    pass


@skipUnless(Path("build/winter.png").exists(),"optional local image fixtures")
class Transitions(TestCase):
    def setUp(self):
        self.clock=0
        self.actions=[]
        self.frames={}
        self.times=[]
        def frame(hand,mid=()):
            im=reference("winter")
            for names,locs in [(hand,CENTERS[:5]),(mid,CENTERS[5:8])]:
                for name,(x,y) in zip(names,locs):
                    im.paste(reference(name),(x-19,y-26))
            return im
        self.frames[0]=frame([])
        self.frames[1]=frame("K6 K7 K8 M1 S2".split())
        self.frames[2]=frame("K7 K8 M1 S2".split(),["K6"])
        self.frames[3]=frame("K8 M1 S2".split(),["K6","K7"])
        self.frames[4]=frame(["M1","S2"])
        self.frames[5]=frame("M1 S2 K1 M4 S7".split())
        self.animating=frame(["M1","S2"],["K6","K7","K8"])
        self.bad=self.animating.copy()
        self.bad.paste("purple",(115,154,150,190))
        self.partial=frame(["M1","S2","K1"])
        self.changed=self.frames[4].copy()
        self.changed.paste("black",(113,275,135,290))
        self.io=macro.Desktop(None,AutoReader(self.frames[0]))
        self.mode="normal"
        for key,fn in dict(bounds=(0,0,360,380),u=object(),capture=self.capture,
                           send_click=self.fake_click,wait_guarded=self.wait).items():
            if key=="u":
                from unittest.mock import Mock
                fn=Mock()
            manager=patch.object(macro,key,fn,create=True)
            manager.start()
            self.addCleanup(manager.stop)
        manager=patch.object(macro.time,"monotonic",lambda:self.clock)
        manager.start()
        self.addCleanup(manager.stop)

    def wait(self,dt):
        self.clock+=dt

    def capture(self):
        stage=len(self.actions)
        if stage==4:
            if self.mode=="stuck" or self.clock-self.times[-1]<1.6:
                return self.animating
            if self.clock-self.times[-1]<2.0:
                return self.bad
        if stage==5:
            if self.mode=="ignored": return self.frames[4]
            if self.mode=="partial": return self.partial
            if self.mode=="changed": return self.changed
        return self.frames[min(5,stage)]

    def fake_click(self,x,y,right,fast=False):
        if self.io.last[0]==("M1","S2","K1","M4","S7"):
            raise Refilled()
        self.actions.append((CENTERS.index((x,y)),right))
        self.times.append(self.clock)

    def test_score_animation_then_draw(self):
        with self.assertRaises(Refilled):
            play(self.io)
        self.assertEqual(self.actions,[(8,False),(0,False),(0,False),(0,False),(8,False)])
        self.assertLess(self.times[2]-self.times[1],.3)
        self.assertGreater(self.times[4]-self.times[3],2)

    def test_ignored_refill_once(self):
        self.mode="ignored"
        with self.assertRaises(Refilled):
            play(self.io)
        self.assertEqual(len(self.actions),6)
        self.assertEqual(self.actions[-2:],[(8,False)]*2)
        self.assertGreaterEqual(self.times[-1]-self.times[-2],2.4)

    def test_stuck(self):
        self.mode="stuck"
        with self.assertRaisesRegex(ValueError,"puan"):
            play(self.io)
        self.assertEqual(len(self.actions),4)

    def test_no_retry_partial(self):
        self.mode="partial"
        with self.assertRaisesRegex(ValueError,"6 sn"):
            play(self.io)
        self.assertEqual(len(self.actions),5)

    def test_no_retry_changed_counter(self):
        self.mode="changed"
        with self.assertRaisesRegex(ValueError,"6 sn"):
            play(self.io)
        self.assertEqual(len(self.actions),5)

    def test_missed_actions(self):
        for stage,where,right,phase in [(1,1,True,"atma"),(2,0,False,"seçim 2"),(3,0,False,"puan")]:
            with self.subTest(phase=phase):
                self.clock=0
                self.actions=[]
                self.times=[]
                before=self.frames[stage]
                after=self.frames[stage+1]
                if right:
                    after=before.copy()
                    x,y=CENTERS[1]
                    box=(x-19,y-26,x+19,y+26)
                    after.paste(self.frames[0].crop(box),box)
                self.io.initial=False
                self.io.last=self.io.reader.scan(before)
                expected=self.io.reader.scan(after)
                with patch.object(macro,"capture",lambda:before if len(self.actions)<2 else after):
                    self.io.click(where,right=right)
                    self.assertEqual(self.io.read(lambda s:s==expected,phase),expected)
                self.assertEqual(self.actions,[(where,right)]*2)

    def test_no_double_discard_after_change(self):
        self.io.initial=False
        self.io.last=self.io.reader.scan(self.frames[1])
        with patch.object(macro,"capture",lambda:self.frames[1] if not self.actions else self.frames[2]):
            self.io.click(1,right=True)
            with self.assertRaises(ValueError):
                self.io.read(lambda s:False,"atma")
        self.assertEqual(self.actions,[(1,True)])
