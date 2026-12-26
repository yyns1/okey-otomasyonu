from pathlib import Path
import unittest
from PIL import Image
from auto import AutoReader, CENTERS, DECK

def reference(k):
    with Image.open(Path("build")/(k+".png")) as im:
        return im.convert("RGB")

def scene(theme,cards,scale=1):
    panel=reference(theme)
    for k,(x,y) in zip(cards,CENTERS):
        panel.paste(reference(k),(x-19,y-26))
    panel=panel.resize((round(panel.width*scale),round(panel.height*scale)),Image.Resampling.BILINEAR)
    im=Image.new("RGB",(900,900),"#354964")
    im.paste(panel,(122,84))
    return im

@unittest.skipUnless(Path("build/summer.png").exists(),"optional local image fixtures")
class Automatic(unittest.TestCase):
    def test_blank(self):
        for theme in ("winter","summer"):
            im=scene(theme,[])
            r=AutoReader(im)
            for button in ("new",8,9):
                self.assertEqual(r.scan(im,button),((None,)*5,(None,)*3))

    def test_all(self):
        for scale in (1,1.25,1.5,2):
            for n in range(0,24,8):
                with self.subTest(scale=scale,n=n):
                    cards=tuple(sorted(DECK)[n:n+8])
                    im=scene("winter",cards,scale)
                    self.assertEqual(AutoReader(im).scan(im),(cards[:5],cards[5:]))

    def test_bad(self):
        im=scene("summer",["K1","K1"])
        r=AutoReader(im)
        with self.assertRaises(ValueError): r.scan(im)
        im.paste("purple",(155,140,205,200))
        with self.assertRaises(ValueError): r.scan(im)
        im.paste(reference("winter"),(510,170))
        with self.assertRaises(ValueError): AutoReader(im)
        with self.assertRaises(ValueError): AutoReader(Image.new("RGB",(700,600)))

