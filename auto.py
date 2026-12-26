from pathlib import Path
import cv2
import numpy as np
from game import DECK

with np.load(Path(__file__).with_name("features.npz")) as f:
    DATA = dict(f)

CENTERS = [(58,86),(117,86),(176,86),(235,86),(294,86),
           (132,175),(176,175),(220,175),(65,259),(176,359),(174,11)]
SCALES = (1.,1.25,1.5,2.,.8,.9,1.1,1.2,1.75)


def gray(rgb):
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)


def match(a,b):
    result=cv2.matchTemplate(a,b,cv2.TM_CCOEFF_NORMED)
    _,peak,_,pos=cv2.minMaxLoc(result)
    return peak,pos


def locate(image):
    screen=gray(np.asarray(image.convert("RGB")))
    screen=cv2.copyMakeBorder(screen,8,8,8,8,cv2.BORDER_CONSTANT)
    candidates=[]
    for s in SCALES:
        if screen.shape[0]<round(378*s) or screen.shape[1]<round(350*s):
            continue
        key=cv2.resize(DATA["title"],None,fx=s,fy=s,interpolation=cv2.INTER_LINEAR)
        peaks=cv2.matchTemplate(screen,key,cv2.TM_CCOEFF_NORMED)
        for _ in range(2):
            _,v,_,(x,y)=cv2.minMaxLoc(peaks)
            if v<.74:
                break
            peaks[max(0,y-12):y+13,max(0,x-30):x+31]=-1
            l,t=x-round(14*s),y-round(2*s)
            if l<0 or t<0 or l+round(350*s)>screen.shape[1] or t+round(378*s)>screen.shape[0]:
                continue
            ref=cv2.resize(screen[t:t+round(378*s),l:l+round(350*s)],(350,378))
            foot=match(ref[311:349,10:336],DATA["footer"])[0]
            if foot>.67:
                candidates.append((l-8,t-8,s))
    if len(candidates)!=1:
        raise ValueError("Tek bir TR Okey paneli bulunamadı. Paneli tamamen görünür yapın, doğal ölçekte deneyin.")
    return candidates[0]


def card(rgb):
    inner=rgb[6:46,6:32].astype(np.float32)
    if min(np.mean((inner-DATA[k])**2)**.5 for k in ("summer","winter"))<19:
        return None
    mean=inner.mean((0,1))
    g=gray(rgb)
    options=[]
    for k in sorted(DECK):
        if np.linalg.norm(mean-DATA[k+"color"])<70:
            val,_=match(g,DATA[k])
            options.append((val,k))
    options.sort(reverse=True)
    if len(options)<2 or options[0][0]<.76 or options[0][0]-options[1][0]<.065:
        raise ValueError(f"Kart belirsiz {options[:2]}")
    return options[0][1]


class AutoReader:
    def __init__(self,image):
        self.x,self.y,self.scale=locate(image)
        self.boxes=[(self.x+round((x-10)*self.scale),self.y+round((y-7)*self.scale),
                     self.x+round((x+10)*self.scale),self.y+round((y+7)*self.scale)) for x,y in CENTERS]

    def counter_pixels(self,image):
        # The numeric counter must remain unchanged for a second deck click.
        s=self.scale
        return image.crop((self.x+round(113*s), self.y+round(275*s),
                           self.x+round(135*s), self.y+round(290*s))).tobytes()

    def scan(self,image,button=None):
        l,t,s=self.x,self.y,self.scale
        panel=cv2.resize(np.asarray(image.crop((l,t,l+round(350*s),t+round(378*s))).convert("RGB")),(350,378))
        g=gray(panel)
        def verify(key,x,y,pad=3,threshold=.67):
            h,w=DATA[key].shape
            area=g[max(0,y-pad):y+h+pad,max(0,x-pad):x+w+pad]
            if match(area,DATA[key])[0]<threshold:
                raise ValueError(f"Panel doğrulanamadı ({key})")
        verify("title",14,2)
        verify("footer",15,315)
        if button==8:
            verify("deck",52,241,12,.62)
        if button==9:
            verify("finish",137,351)
        if button=="new":
            verify("count",113,275,2,.8)
        labels=[]
        for i,(x,y) in enumerate(CENTERS[:8]):
            try:
                labels.append(card(panel[y-26:y+26,x-19:x+19]))
            except ValueError as exc:
                raise ValueError(f"Yuva {i+1} — {exc}") from exc
        if len(set(filter(None,labels)))!=sum(bool(x) for x in labels):
            raise ValueError("Aynı kart iki yuvada görünüyor")
        return tuple(labels[:5]),tuple(labels[5:])
