from unittest import TestCase,skipUnless
from pathlib import Path
from entry import play_sets,entry,collect
from test_entry import load,prompt
from auto import AutoReader


@skipUnless(Path("build/reward.png").exists(),"TR captures")
class SetLoop(TestCase):
    def setUp(self):
        self.end=load("reward")
        self.empty=load("efa28497")
        self.ready=self.empty.copy()
        self.ready.paste("black",(282,340,312,356))
        self.ready.paste(self.empty.crop((189,105,193,112)),(180,105))
        self.board=load("f10a5fa4")

    def run_images(self,steps):
        actions=[]
        def advance(*action):
            self.assertEqual(steps[len(actions)][1],action)
            actions.append(action)
        n=play_sets(lambda:steps[len(actions)][0],advance,lambda dt:None,
                    lambda board:advance("play"))
        self.assertEqual(len(actions),len(steps)-1)
        return n

    def test_two_rounds(self):

        from entry import confirm
        _,p=confirm(prompt())
        steps=[(self.board,("play",)),(self.end,(144,228)),
               (load("1e9f712d"),(41,45)),(load("fa0324d1"),(103,256)),
               (self.ready,(78,349)),(prompt(),p),(self.board,("play",)),
               (self.end,(144,228)),(self.empty,None)]
        self.assertEqual(self.run_images(steps),2)

    def test_pending(self):
        self.assertEqual(self.run_images([(self.end,(144,228)),(self.empty,None)]),1)

    def test_empty(self):
        self.assertEqual(self.run_images([(self.empty,None)]),0)

    def test_stuck_question(self):
        actions=[]
        with self.assertRaisesRegex(ValueError,"kapanmadı"):
            collect(AutoReader(self.end),lambda:self.end,lambda *a:actions.append(a),lambda n:None)
        self.assertEqual(actions,[(144,228)]*3)

    def test_block_wrong_question_or_counter(self):
        for box in [(70,173,297,205),(112,277,126,289),(196,219,253,238)]:
            im=self.end.copy()
            im.paste("black",box)
            self.assertNotEqual(entry(im)[0],"ödülü al")
        self.empty.paste("black",(180,104,205,115))
        self.assertEqual(entry(self.empty)[0],"güvenli modu kapat")

    @skipUnless(Path("build/four.png").exists(),"TR 4/999")
    def test_four(self):
        im=load("four")
        self.assertEqual(entry(im),("güvenli modu kapat",(300,347)))
        im.paste("black",(285,339,315,355))
        self.assertEqual(entry(im)[0],"başla")

    def test_trailing_zero(self):
        im=self.empty.copy()
        im.paste(im.crop((189,105,193,112)),(175,105))
        self.assertEqual(entry(im)[0],"güvenli modu kapat")

    def test_variable_width(self):
        im=self.ready.copy()
        im.paste(self.empty.crop((199,58,204,65)),(179,105))
        self.assertEqual(entry(im)[0],"başla")



    def test_reward_targets(self):
        from unittest.mock import patch
        import macro
        with patch.object(macro,"bounds",(0,0,800,600),create=True), patch.object(macro,"send_click") as send, patch.object(macro,"u"), patch.object(macro,"wait_guarded"):
            with self.assertRaisesRegex(ValueError,"kapanmadı"):
                collect(AutoReader(self.end),lambda:self.end,None,lambda dt:None,macro.reward_click)
            self.assertEqual([c.args for c in send.call_args_list],[(142,229),(131,228),(157,229)])
            self.assertTrue(send.call_args_list[-1].kwargs["reward"])

class FastEntry(TestCase):
    def test_delay_ranges_and_late_transition(self):
        from entry import navigate
        from unittest.mock import patch
        from PIL import Image
        states=iter([("etkinlikleri aç",(41,45))]*4+
                    [("okey etkinliği",(103,256))]*2+
                    [("set kalmadı",None)]*2)
        waits=[]
        clicks=[]
        with patch("entry.entry",side_effect=lambda *args:next(states)):
            navigate(lambda:Image.new("RGB",(10,10)),lambda *p:clicks.append(p),waits.append)
        self.assertEqual(clicks,[(41,45),(103,256)])
        self.assertTrue(all(.028<=v<=.092 for v in waits))
        self.assertGreater(len(set(waits)),1)
