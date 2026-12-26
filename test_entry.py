from PIL import Image,ImageDraw,ImageFont
from entry import confirm,words,gray,np,cv2
def prompt(size=11):
    im=Image.new("RGB",(800,500),"#181818")
    d=ImageDraw.Draw(im)
    f=ImageFont.truetype("C:/Windows/Fonts/tahoma.ttf",size)
    for x,y,string in [(400,220,"Okey Kart Oyunu için 30.000 Yang"),(345,270,"Evet"),(455,270,"Hayır")]:
        d.text((x,y),string,font=f,anchor="mm",fill="#dddddd")
    return im
import unittest
from pathlib import Path
from entry import entry, navigate, yes_pair
from game import choose,DECK,score


def load(k):
    with Image.open("build/"+k+".png") as im:
        return im.convert("RGB")


class EntryTest(unittest.TestCase):
    def test_ocr(self):
        for size in (10,11,12,14):
            state,(x,y)=confirm(prompt(size))
            self.assertEqual(state,"evet")
            self.assertLess(abs(x-345)+abs(y-270),5)
        self.assertIsNone(yes_pair([(80,60,"evet"),(175,60,"hayir")]))
        self.assertIsNone(yes_pair([(50,20,"okey"),(80,60,"evet")]))

    def test_double_pair(self):
        hand=set("K6 K7 S6 S8 S5".split())
        self.assertEqual(choose(hand,DECK-hand),("S5",))
        self.assertEqual(score(choose(hand,[])),60)
        self.assertEqual(len(choose(hand,[])),3)

    @unittest.skipUnless(Path("build/efa28497.png").exists(),"TR fixtures")
    def test_flow(self):
        views=[load(k) for k in ("1e9f712d","fef5a007","fa0324d1","efa28497")]
        views[-1].paste(views[-1].crop((189,105,193,112)),(180,105))
        off=views[-1].copy()
        off.paste("black",(282,340,312,356))
        views.extend([off,prompt(),load("f10a5fa4")])
        clicks=[]
        r=navigate(lambda:views[len(clicks)],lambda x,y:clicks.append((x,y)),lambda delay:None)
        self.assertEqual(clicks[:5],[(41,45),(311,274),(103,256),(297,348),(78,349)])
        self.assertEqual(len(clicks),6)
        self.assertEqual(r.scan(views[-1],"new"),((None,)*5,(None,)*3))
        navigate(lambda:views[-1],lambda *args:self.fail("Açık masada giriş tıklaması"),lambda delay:None)
        with self.assertRaises(ValueError):
            navigate(lambda:views[3],lambda *args:None,lambda delay:None)

