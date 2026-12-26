"""Windows masaüstü adaptörü. İçe aktarma veya parametresiz çağrı tıklama yapmaz."""
import argparse
import os
import sys
import ctypes as ct
from ctypes import wintypes as wt
import json
from pathlib import Path
import threading
import time
import uuid
from random import uniform
import mss
from PIL import Image, ImageGrab
from game import DECK, play, choose
from vision import Reader
from auto import AutoReader
from entry import entry, play_sets
from progress import Progress

ROOT = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
CONFIG = ROOT / "ayar.json"
stop = threading.Event()
u = ct.WinDLL("user32", use_last_error=True)
u.GetForegroundWindow.restype = wt.HWND
u.WindowFromPoint.argtypes = [wt.POINT]
u.WindowFromPoint.restype = wt.HWND
u.GetAncestor.argtypes = [wt.HWND, wt.UINT]
u.GetAncestor.restype = wt.HWND
u.GetClientRect.argtypes = [wt.HWND, ct.POINTER(wt.RECT)]
u.ClientToScreen.argtypes = [wt.HWND, ct.POINTER(wt.POINT)]
u.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ct.c_int]
u.GetAsyncKeyState.restype = ct.c_short


def pressed(key):
    return bool(u.GetAsyncKeyState(key) & 0x8000)


def geometry(hwnd):
    rect, pt = wt.RECT(), wt.POINT()
    if not u.GetClientRect(hwnd, ct.byref(rect)) or not u.ClientToScreen(hwnd, ct.byref(pt)):
        raise RuntimeError("Pencere okunamadı")
    return pt.x, pt.y, rect.right, rect.bottom


def title(hwnd):
    buf = ct.create_unicode_buffer(512)
    if not u.GetWindowTextW(hwnd, buf, len(buf)):
        raise RuntimeError("Başlıksız pencere")
    return buf.value


def guard():
    if stop.is_set() or pressed(0x78):
        raise RuntimeError("F9")
    if u.GetForegroundWindow() != target or geometry(target) != bounds or title(target) != caption:
        raise RuntimeError("Odak, başlık veya konum değişti")


def monitor():
    try:
        while not stop.wait(.015):
            guard()
    except RuntimeError:
        stop.set()


screens = threading.local()


def capture():
    guard()
    x, y, w, h = bounds
    region=(x,y,x+w,y+h)
    try:
        if not hasattr(screens,"device"):
            screens.device=mss.MSS()
        shot=screens.device.grab(region)
        im=Image.frombytes("RGB",(w,h),shot.bgra,"raw","BGRX")
    except (mss.exception.ScreenShotError,OSError,ImportError):
        im=ImageGrab.grab(region,all_screens=True).convert("RGB")
    guard()
    return im


def folder(cfg):
    return ROOT / cfg["folder"]


def calibrate(im, parent=None):
    import tkinter as tk
    from PIL import ImageTk
    gui = tk.Toplevel(parent) if parent else tk.Tk()
    gui.title("Okey kalibrasyonu — geri almak için Backspace")
    msg = tk.StringVar()
    tk.Label(gui, textvariable=msg).pack()
    width = min(im.width, gui.winfo_screenwidth()-70)
    height = min(im.height, gui.winfo_screenheight()-160)
    panel = tk.Frame(gui)
    panel.pack()
    cv = tk.Canvas(panel, width=width, height=height, scrollregion=(0,0,*im.size))
    for direction, side in (("horizontal","bottom"), ("vertical","right")):
        axis = "x" if side == "bottom" else "y"
        bar = tk.Scrollbar(panel, orient=direction, command=getattr(cv, axis+"view"))
        bar.pack(side=side, fill=axis)
        cv.configure(**{axis+"scrollcommand": bar.set})
    cv.pack()
    photo = ImageTk.PhotoImage(im)
    cv.create_image(0, 0, image=photo, anchor="nw")
    names = [f"Üst {i+1}" for i in range(5)] + [f"Orta {i+1}" for i in range(3)]
    names += ["Deste (sabit kısım)", "Bitir", "Sabit panel işareti"]
    boxes = []
    start = None

    def show():
        cv.delete("mark")
        for b in boxes:
            cv.create_rectangle(*b, outline="lime", tags="mark")
        i = len(boxes)
        if i == 11:
            msg.set("Enter ile kaydet • Backspace ile geri al")
        else:
            msg.set(names[i] + (" — sol üst köşeye tıkla" if 1 <= i <= 7 else " — dikdörtgen çiz"))

    def point(e):
        return int(cv.canvasx(e.x)), int(cv.canvasy(e.y))

    def down(e):
        nonlocal start
        start = point(e)

    def up(e):
        if len(boxes) >= 11 or start is None:
            return
        x, y = start
        r, b = point(e)
        if 1 <= len(boxes) <= 7:
            a, t, c, d = boxes[0]
            r, b = x+c-a, y+d-t
        if 0 <= x <= r-10 and 0 <= y <= b-10 and r <= im.width and b <= im.height:
            boxes.append((x,y,r,b))
        show()

    def save(e):
        if len(boxes) != 11:
            return
        cfg = dict(title=caption, size=im.size, boxes=boxes, folder="ornekler/"+uuid.uuid4().hex[:10])
        folder(cfg).mkdir(parents=True)
        for i, box in enumerate(boxes):
            im.crop(box).save(folder(cfg) / f"{i}.png")
        CONFIG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
        gui.destroy()
        print("Kaydedildi", cfg["folder"])

    cv.bind("<Button-1>", down)
    cv.bind("<B1-Motion>", lambda e: (show(), cv.create_rectangle(*start, *point(e), outline="cyan", tags="mark")))
    cv.bind("<ButtonRelease-1>", up)
    gui.bind("<BackSpace>", lambda e: (boxes and boxes.pop(), show()))
    gui.bind("<Return>", save)
    show()
    if parent:
        gui.grab_set()
        parent.wait_window(gui)
    else:
        gui.mainloop()


def teach(cfg, im, parent=None):
    import tkinter as tk
    from PIL import ImageTk
    gui = tk.Toplevel(parent) if parent else tk.Tk()
    gui.title("Üst sıra • K1…K8 / S1…S8 / M1…M8 • boşları atla")
    fields, photos = [], []
    for i, box in enumerate(cfg["boxes"][:5]):
        crop = im.crop(box)
        photos.append(ImageTk.PhotoImage(crop.resize((crop.width*2, crop.height*2))))
        tk.Label(gui, image=photos[-1]).grid(row=0, column=i)
        entry = tk.Entry(gui, width=8)
        entry.grid(row=1, column=i)
        fields.append(entry)
    msg = tk.StringVar()
    tk.Label(gui, textvariable=msg).grid(row=2, columnspan=5)
    def save():
        labels = [e.get().strip().upper() for e in fields]
        filled = list(filter(None, labels))
        if not set(filled) <= DECK or len(set(filled)) != len(filled):
            msg.set("Hatalı veya tekrarlı kod")
            return
        for i, name in enumerate(labels):
            if name:
                im.crop(cfg["boxes"][i]).save(folder(cfg) / (name+".png"))
        print("Eksikler", sorted(c for c in DECK if not (folder(cfg)/(c+".png")).exists()))
        gui.destroy()
    tk.Button(gui, text="Örnekleri kaydet (aynı kodu günceller)", command=save).grid(row=3, columnspan=5)
    if parent:
        gui.grab_set()
        parent.wait_window(gui)
    else:
        gui.mainloop()


class MouseInput(ct.Structure):
    _fields_=[("dx",wt.LONG),("dy",wt.LONG),("data",wt.DWORD),
              ("flags",wt.DWORD),("time",wt.DWORD),("extra",ct.c_size_t)]


class Input(ct.Structure):
    _fields_=[("type",wt.DWORD),("mouse",MouseInput)]


def mouse_input(flags):
    event=Input(0,MouseInput(flags=flags))
    if u.SendInput(1,ct.byref(event),ct.sizeof(event))!=1:
        raise RuntimeError(f"Windows fare olayını kabul etmedi ({ct.get_last_error()})")


def send_click(x, y, right=False, reward=False, fast=False):
    guard()
    if not u.SetCursorPos(x, y):
        raise RuntimeError("Fare taşınamadı")
    time.sleep(uniform(.048,.072) if reward else uniform(.042,.057) if fast else uniform(.028,.043))
    pt = wt.POINT()
    if not u.GetCursorPos(ct.byref(pt)) or (pt.x, pt.y) != (x, y):
        raise RuntimeError("Fare hareket etti")
    if u.GetAncestor(u.WindowFromPoint(pt), 2) != target or any(pressed(k) for k in (1,2,16,17,18)):
        raise RuntimeError("Hedef kapalı veya tuş basılı")
    guard()
    down, up = (8, 16) if right else (2, 4)
    if reward:
        mouse_input(down)
        try:
            time.sleep(uniform(.046,.062))
        finally:
            mouse_input(up)
        print("Windows sol basma ve bırakma olaylarını kabul etti.",flush=True)
    else:
        try:
            u.mouse_event(down, 0, 0, 0, 0)
            time.sleep(uniform(.044,.059) if fast else uniform(.036,.049))
        finally:
            u.mouse_event(up, 0, 0, 0, 0)
    guard()


def wait_guarded(delay):
    stop.wait(delay)
    guard()


def entry_click(x, y):
    send_click(bounds[0]+x,bounds[1]+y)
    u.SetCursorPos(bounds[0]+bounds[2]//2,bounds[1]+25)


def reward_click(x,y,attempt):
    dx,dy=((-2,1),(-13,0),(13,1))[attempt-1]
    x,y=x+dx,y+dy
    print("Evet hedefi",x,y,"deneme",attempt,flush=True)
    if attempt==1:
        return entry_click(x,y)
    send_click(bounds[0]+x,bounds[1]+y,reward=True)
    wait_guarded(uniform(.048,.074))
    u.SetCursorPos(bounds[0]+bounds[2]//2,bounds[1]+25)


class Desktop:
    def __init__(self, cfg, reader=None, progress=None):
        self.reader = reader if reader is not None else Reader(cfg)
        self.initial = True
        self.last = None
        self.counter = None
        self.progress = progress
        self.pending = None
        self.frame = None

    def restore(self,state):
        if not self.progress:
            return None
        if not any(state[0]) and not any(state[1]):
            try:
                self.reader.scan(self.frame,"new")
            except ValueError:
                pass
            else:
                self.progress.save(None,b"")
                return None
        saved=self.progress.restore(state,self.reader.counter_pixels(self.frame))
        if not saved:
            raise ValueError("Açık tur kayıtla eşleşmedi")
        self.initial=False
        return saved

    def save(self,data):
        if self.progress:
            self.progress.save(data,self.reader.counter_pixels(self.frame))

    def read(self, matches=None, phase="kontrol", refill=False, require_deck=False):
        """Only accept two stable frames matching the action's postcondition."""
        started = time.monotonic()
        timeout = 8 if phase == "puan" else 6 if phase == "dağıtım" else 3
        previous = None
        pending=self.pending
        unchanged = pending is not None and self.counter is not None
        deck_click = pending is not None and pending[0]=="deste"
        retry_at=started+(2.4 if deck_click else 1.0)
        attempts=0
        same_frames = 0
        detail = "görüntü alınamadı"
        quick=phase.startswith("seçim") or phase=="atma"
        wait_guarded(uniform(.022,.038) if quick else uniform(.04,.065))
        while time.monotonic()-started < timeout:
            image = capture()
            try:
                state = self.reader.scan(image, 8 if require_deck else None)
            except ValueError as exc:
                # Unknown frames may be animation. Never send input during them.
                detail = str(exc)
                previous = None
                unchanged = False
                wait_guarded(uniform(.048,.074))
                continue
            detail = f"üst {state[0]}, orta {state[1]}"
            if matches is None or matches(state):
                unchanged=False
                if previous == state:
                    self.last = state
                    self.frame = image
                    self.pending = None
                    if phase not in ("kontrol","başlangıç"):
                        print(phase, "doğrulandı", round(time.monotonic()-started,2), "sn")
                    return state
                previous = state
                wait_guarded(uniform(.155,.215) if phase == "puan" else uniform(.019,.031) if quick else uniform(.028,.043))
                continue
            previous = None
            if unchanged:
                unchanged = (state == self.last and
                             self.reader.counter_pixels(image) == self.counter)
                same_frames += 1
                if unchanged and same_frames>=5 and time.monotonic()>=retry_at:
                    where,right=pending
                    attempts+=1
                    print("Hamle işlenmedi",phase,"yeniden deneme",attempts,
                          "hedef",where if deck_click else self.last[0][where],flush=True)
                    self.click(where,right=right,retry=True)
                    unchanged=not deck_click and attempts<2
                    same_frames=0
                    retry_at=time.monotonic()+1.15
                    started=time.monotonic()
            wait_guarded(uniform(.023,.037) if quick else uniform(.04,.064))
        raise ValueError(f"{phase} için {timeout} sn içinde beklenen görüntü gelmedi — {detail}")

    def center(self, i):
        l, t, r, b = self.reader.boxes[i]
        return bounds[0]+(l+r)//2, bounds[1]+(t+b)//2

    def click(self, where, right=False, retry=False):
        i = {"deste":8, "bitir":9}.get(where, where)
        image = capture()
        if self.initial and isinstance(self.reader, AutoReader):
            if i != 8 or self.reader.scan(image, "new") != self.last:
                raise ValueError("Yeni tur doğrulanamadı")
            self.initial = False
        if self.reader.scan(image, i) != self.last:
            raise ValueError("Tıklama öncesinde el değişti")
        if isinstance(self.reader, AutoReader):
            counter = self.reader.counter_pixels(image)
            if retry and (self.counter!=counter or self.pending!=(where,right)):
                raise ValueError("Tekrar öncesi sayaç veya hamle değişti")
            if retry and i==8 and (any(self.last[1]) or all(self.last[0])):
                raise ValueError("Deste tekrarı için uygun olmayan el")
            if i==9:
                self.reader.ending=tuple(self.last[0])
            self.counter = counter
        self.pending=(where,right)
        x, y = self.center(i)
        send_click(x,y,right,fast=i<5 and not retry)
        if i<5:
            wait_guarded(uniform(.034,.049))
        u.SetCursorPos(*self.center(10))


def select_window(cfg):
    global target, bounds, caption
    target = u.GetForegroundWindow()
    bounds, caption = geometry(target), title(target)
    if cfg and (caption != cfg["title"] or list(bounds[2:]) != cfg["size"]):
        raise ValueError("Kalibre edilen pencere başlığı/boyutu farklı")


def process(mode, cfg):
    reader = None
    if not cfg:
        if mode == "oyna":
            allowed = os.environ.get("OKEY_WINDOW_TITLE", "").strip()
            if not allowed or caption != allowed:
                raise ValueError("OKEY_WINDOW_TITLE, izin verilen ön pencere başlığıyla aynı olmalı")
            return play_sets(capture,entry_click,wait_guarded,
                             lambda board: play(Desktop(None,board,Progress(ROOT,target))), reward_click)
        else:
            state, reader = entry(capture())
            if state != "masa":
                print("Sıradaki işlem",state,reader)
                return
    io = Desktop(cfg,reader)
    if not cfg:
        print("Panel bulundu", io.reader.x, io.reader.y, "ölçek", io.reader.scale)
    if mode == "kontrol":
        slots, center = io.read()
        print("Üst", slots, "Orta", center)
        cards = list(filter(None, slots))
        if len(cards) != len(set(cards)):
            raise ValueError("Tekrarlı kart")
        if len(cards) == 5 and not any(center):
            print("İlk el varsayımıyla öneri", choose(cards, DECK.difference(cards)))
    else:
        play(io)


def main():
    global target, bounds, caption
    parser = argparse.ArgumentParser(description="F8 hedefi seçer ve komutu başlatır. F9 durdurur.")
    parser.add_argument("mode", choices=["kalibre", "ogret", "kontrol", "oyna"])
    mode = parser.parse_args().mode
    if not u.SetProcessDpiAwarenessContext(ct.c_void_p(-4)):
        u.SetProcessDPIAware()
    cfg = None
    if mode != "kalibre":
        cfg = json.loads(CONFIG.read_text(encoding="utf8"))
        cfg["folder"] = str(folder(cfg))
    if mode == "oyna":
        if input("Sağ tık kalıcı siler. Yeni tur, boş el, onay kapalı. Devam için OYNA yazın > ") != "OYNA":
            return
    print("Oyun penceresine geçin. F8 başlatır, F9 durdurur.", flush=True)
    while not pressed(0x77):
        if pressed(0x78):
            return
        time.sleep(.025)
    select_window(cfg)
    threading.Thread(target=monitor, daemon=True).start()
    time.sleep(uniform(.065,.105))
    if mode == "kalibre":
        calibrate(capture())
    elif mode == "ogret":
        teach(cfg, capture())
    else:
        process(mode, cfg)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, KeyboardInterrupt) as error:
        raise SystemExit(f"Durduruldu — {error}")
