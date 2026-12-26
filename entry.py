"""TR event entry via visible screen elements. No input is sent from this module."""
from pathlib import Path
from random import uniform
from time import monotonic
import ctypes as ct
import cv2
import numpy as np
from auto import gray, match, AutoReader, DATA, CENTERS, card

with np.load(Path(__file__).with_name("entry.npz")) as f:
    REF=dict(f)


def find(g, key, region=None, threshold=.88):
    left,top,right,bottom=region or (0,0,g.shape[1],g.shape[0])
    left,top=max(0,left),max(0,top)
    roi=g[top:bottom,left:right]
    ref=REF[key]
    h,w=ref.shape
    if roi.shape[0]<h or roi.shape[1]<w:
        return
    peaks=cv2.matchTemplate(roi,ref,cv2.TM_CCOEFF_NORMED)
    _,v,_,(x,y)=cv2.minMaxLoc(peaks)
    if v<threshold:
        return
    peaks[max(0,y-6):y+7,max(0,x-6):x+7]=-1
    if cv2.minMaxLoc(peaks)[1]>=threshold:
        raise ValueError("Birden fazla hedef bulundu — "+key)
    return left+x+w//2,top+y+h//2


def sets_available(g, label):
    """Stop only for the full 0/999 sample, including its blank left margin."""
    x,y=label
    roi=g[max(0,y-251):y-232,max(0,x-75):x-28]
    template=REF["no_sets"]
    if any(actual<needed for actual,needed in zip(roi.shape,template.shape)):
        return True
    return match(roi,template)[0]<.985


def reward_point(image, reader):
    """Require the finish question, both buttons, no playable triple and zero deck."""
    l,t,s=reader.x,reader.y,reader.scale
    panel=cv2.resize(np.asarray(image.crop((l,t,l+round(350*s),t+round(378*s))).convert("RGB")),(350,378))
    g=gray(panel)
    if match(g[:25],DATA["title"])[0]<.75 or match(g[310:350],DATA["footer"])[0]<.72:
        return None
    if not find(g,"emptydeck",(112,272,137,293),.91):
        return None
    q=find(g,"question",(0,30,350,320),.87)
    if not q:
        return None
    x,y=q
    yes=find(g,"yes",(x-76,y+23,x-3,y+55),.86)
    no=find(g,"no",(x+4,y+23,x+78,y+55),.86)
    if not yes or not no or abs(no[0]-yes[0]-80)>3 or abs(no[1]-yes[1])>3:
        return None
    remaining=tuple(card(panel[b-26:b+26,a-19:a+19]) for a,b in CENTERS[:5])
    if sum(bool(c) for c in remaining)>2 or (any(remaining) and remaining!=getattr(reader,"ending",remaining)):
        return None
    return l+round(yes[0]*s), t+round(yes[1]*s)


def entry(image,allow_icon=True):
    g=gray(np.asarray(image.convert("RGB")))
    h,w=g.shape
    if h>=300 and w>=320:
        foot=match(g,DATA["footer"])[0]
        if foot>.70:
            reader=AutoReader(image)
            point=reward_point(image,reader)
            if point:
                return "ödülü al",point
            return "masa",reader
        label=find(g,"safe")
        if label:
            x,y=label
            if not find(g,"intro",(x-160,y-365,x-10,y-309)):
                raise ValueError("Okey başlığı bulunamadı")
            if not sets_available(g,label):
                return "set kalmadı",None
            start=find(g,"start",(x-215,y-18,x-110,y+18),.78)
            if not start:
                raise ValueError("Başla okunamadı")
            check=find(g,"check",(x+35,y-16,x+80,y+16),.82)
            if check:
                return "güvenli modu kapat",check
            inner=g[y-8:y+4,x+46:x+67]
            if inner.shape!=(12,21) or np.max(inner)>52:
                raise ValueError("Güvenli mod kutusu belirsiz")
            return "başla",start
    head=find(g,"header")
    if head:
        x,y=head
        row=find(g,"row",(x-133,y+34,x+15,y+262),.81)
        if row:
            return "okey etkinliği",row
        arrow=find(g,"down",(x+135,y+235,x+174,y+280),.78)
        if not arrow:
            raise ValueError("Okey satırı veya kaydırma oku görünmüyor")
        return "aşağı kaydır",arrow
    if h>=370 and w>=340 and match(g,DATA["title"])[0]>.8:
        raise ValueError("Okey penceresi tam görünmüyor")
    if h>=370 and w>=340:
        try:
            return "masa",AutoReader(image)
        except ValueError:
            pass
    if allow_icon:
        # On a full game window the event button is beside the top-right minimap.
        area=(w-240,0,w,150) if w>=640 else None
        icon=find(g,"icon",area,threshold=.85)
        if icon:
            return "etkinlikleri aç",icon
    raise ValueError("E simgesi, etkinlik listesi veya Okey paneli bulunamadı")


def words(g):
    dll=ct.CDLL(str(Path(__file__).with_name("ocr.dll")))
    dll.words.argtypes=[ct.c_void_p,ct.c_int,ct.c_int,ct.c_wchar_p,ct.c_int]
    result=ct.create_unicode_buffer(32768)
    g=np.ascontiguousarray(g)
    if dll.words(g.ctypes.data,g.shape[1],g.shape[0],result,len(result)):
        raise ValueError("Windows Türkçe OCR kullanılamıyor")
    for line in result.value.splitlines():
        x,y,word=line.split(" ",2)
        yield int(x),int(y),word.lower().replace("ı","i").strip(" .?!:,")


def yes_pair(items):
    yes=[(x,y) for x,y,w in items if w=="evet"]
    no=[(x,y) for x,y,w in items if w=="hayir"]
    if len(yes)!=1 or len(no)!=1:
        return
    x,y=yes[0]
    a,b=no[0]
    if not (40<=a-x<=235 and abs(b-y)<=6):
        return
    if any(("okey" in w or "yang" in w) and 11<y-j<145 and abs(i-(a+x)/2)<245
           for i,j,w in items):
        return x,y


def confirm(image):
    g=gray(np.asarray(image.convert("RGB")))
    h,w=g.shape
    # Only a newly opened Okey question near the window centre may be accepted.
    l,t=max(0,w//2-325),max(0,h//2-165)
    roi=g[t:h//2+165,l:w//2+325]
    large=cv2.resize(roi,None,fx=4,fy=4,interpolation=cv2.INTER_CUBIC)
    for threshold in (None,118,154,90):
        mask=255-large if threshold is None else cv2.threshold(large,threshold,255,cv2.THRESH_BINARY_INV)[1]
        pair=yes_pair([(x//4,y//4,s) for x,y,s in words(mask)])
        if pair:
            return "evet",(l+pair[0],t+pair[1])
    raise ValueError("Okey sorusu ile Evet ve Hayır birlikte doğrulanamadı")


def stable_target(detect, allowed, capture, wait):
    """Wait for a transition without repeating the click that initiated it."""
    deadline=monotonic()+4
    prior=None
    reason="ekran değişmedi"
    for _ in range(36):
        image=capture()
        try:
            state,point=detect(image)
        except ValueError as exc:
            reason=str(exc)
            prior=None
        else:
            if state in allowed:
                if state=="masa":
                    return state,point
                if prior==(state,point):
                    return state,AutoReader(image) if state=="ödülü al" else point
                prior=(state,point)
                reason="hedef henüz sabit değil"
            else:
                prior=None
                reason="beklenmeyen ekran — "+state
        if monotonic()>=deadline:
            break
        wait(uniform(.028,.047) if prior else uniform(.045,.075))
    raise ValueError("Giriş durdu — "+reason)


def navigate(capture,click,wait):
    allowed={"masa","ödülü al","etkinlikleri aç","aşağı kaydır","okey etkinliği","güvenli modu kapat","başla","set kalmadı"}
    after={
        "etkinlikleri aç":{"aşağı kaydır","okey etkinliği"},
        "aşağı kaydır":{"aşağı kaydır","okey etkinliği"},
        "okey etkinliği":{"güvenli modu kapat","başla","set kalmadı"},
        "güvenli modu kapat":{"başla","set kalmadı"},
        "başla":{"evet","masa"},
        "evet":{"masa"}}
    for _ in range(22):
        def detect(im):
            if "evet" in allowed:
                g=gray(np.asarray(im.convert("RGB")))
                if match(g,DATA["footer"])[0]>.70:
                    return "masa",AutoReader(im)
                try:
                    return confirm(im)
                except ValueError:
                    return "masa",AutoReader(im)
            return entry(im,"etkinlikleri aç" in allowed)
        state,point=stable_target(detect,allowed,capture,wait)
        if state in ("masa","ödülü al"):
            return point
        if state=="set kalmadı":
            return None
        print("Giriş",state,point,flush=True)
        click(*point)
        allowed=after[state]
        wait(uniform(.085,.125) if state=="aşağı kaydır" else uniform(.058,.092))
    raise ValueError("Etkinlik listesi arama sınırı")


def collect(reader, capture, click, wait, reward_click=None):
    previous=None
    for _ in range(24):
        wait(uniform(.06,.095))
        image=capture()
        point=reward_point(image,reader)
        if not point and find(gray(np.asarray(image.convert("RGB"))),"question",threshold=.84):
            reader=AutoReader(image)
            point=reward_point(image,reader)
        if point and previous==point:
            break
        previous=point
    else:
        raise ValueError("Bitir sonrası ödül sorusu ve boş deste doğrulanamadı")
    wait(uniform(.125,.185))
    if reward_point(capture(),reader)!=point:
        raise ValueError("Bitiş onayı değişti")
    print("Bitiş onayı doğrulandı. Evet tıklanıyor.",point,flush=True)
    if reward_click:
        reward_click(*point,1)
    else:
        click(*point)
    wait(uniform(.15,.23))
    # Do not click E or accept another question until the old table has closed.
    clear=0
    attempts=1
    for _ in range(48):
        image=capture()
        g=gray(np.asarray(image.convert("RGB")))
        if find(g,"question",threshold=.84) or (g.shape[1]>=316 and g.shape[0]>=30
                                                and match(g,DATA["footer"])[0]>.70):
            clear=0
            if attempts<3 and reward_point(image,reader)==point:
                wait(uniform(.21,.31))
                if reward_point(capture(),reader)==point:
                    attempts+=1
                    print("Bitiş sorusu hâlâ açık. Evet denemesi",attempts,flush=True)
                    if reward_click:
                        reward_click(*point,attempts)
                    else:
                        click(*point)
                    wait(uniform(.23,.34))
                    continue
        else:
            clear+=1
            if clear==2:
                return
        wait(uniform(.065,.105))
    raise ValueError(f"Evet için {attempts} deneme sonrası masa kapanmadı.")


def play_sets(capture, click, wait, play_round, reward_click=None):
    completed=0
    while True:
        reader=navigate(capture,click,wait)
        if reader is None:
            print("Okey seti kalmadı. Kapatılan tur sayısı",completed,flush=True)
            return completed
        if reward_point(capture(),reader) is None:
            print("Tur",completed+1,"başlıyor",flush=True)
            play_round(reader)
        else:
            print("Açık bitiş penceresi bulundu.",flush=True)
        collect(reader,capture,click,wait,reward_click)
        completed+=1
        print("Tur kapandı",completed,"Kalan setler kontrol ediliyor.",flush=True)
        wait(uniform(.085,.135))
