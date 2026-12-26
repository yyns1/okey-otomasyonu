"""Çift tıklanabilir Windows başlatıcısı."""
import contextlib
import logging
from logging.handlers import RotatingFileHandler
from entry import entry
from tkinter import filedialog
from PIL import Image
import queue
import sys
import threading
import tkinter as tk
from tkinter import messagebox
from tkinter.scrolledtext import ScrolledText
import macro as m

BG, PANEL, TEXT, MUTED = "#101824", "#203147", "#f3f6fa", "#b3c4d6"
MINT = "#77e4c0"
events = queue.Queue()
history = logging.getLogger("okey")
history.setLevel(logging.INFO)
history.propagate = False


def open_history():
    if history.handlers:
        return
    try:
        dest = RotatingFileHandler(m.ROOT / "OkeyMakro.log", maxBytes=500000,
                                   backupCount=2, encoding="utf-8")
        dest.setFormatter(logging.Formatter("%(asctime)s  %(message)s"))
        history.addHandler(dest)
    except OSError:
        events.put(("log", "Günlük dosyasına yazılamadı.\n"))


class Log:
    def __init__(self):
        self.line = ""

    def write(self, s):
        events.put(("log", s))
        self.line += s
        while "\n" in self.line:
            line, self.line = self.line.split("\n",1)
            history.info(line)
        return len(s)

    def flush(self):
        pass


def worker(mode, own):
    watch = None
    result = "İşlem tamamlandı"
    try:
        cfg = None
        open_history()
        history.info("İşlem %s — F8 bekleniyor", mode)
        while m.pressed(0x77):
            if m.stop.wait(.025) or m.pressed(0x78):
                raise RuntimeError("İptal edildi")
        while not m.pressed(0x77):
            if m.stop.wait(.025) or m.pressed(0x78):
                raise RuntimeError("İptal edildi")
        if m.stop.is_set() or m.u.GetForegroundWindow() == own:
            raise RuntimeError("Önce oyun penceresine geçin.")
        m.select_window(cfg)
        watch = threading.Thread(target=m.monitor, daemon=True)
        watch.start()
        events.put(("status", "Pencere seçildi   •   F9 ile durdur"))
        m.stop.wait(m.uniform(.065,.105))
        m.guard()
        with contextlib.redirect_stdout(Log()):
            m.process(mode, cfg)
    except Exception as exc:
        result = f"Durduruldu — {exc}"
    finally:
        m.stop.set()
        if watch:
            watch.join()
        history.info(result)
        events.put(("done", result))


class App:
    def __init__(self, root):
        self.root = root
        self.busy = self.closing = False
        root.title("Okey Makro")
        root.configure(bg=BG, padx=24, pady=20)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.option_add("*Font", "{Segoe UI} 10")
        def label(text, size=10, color=TEXT, weight="normal"):
            item = tk.Label(root, text=text, anchor="w", bg=BG, fg=color,
                            font=("Segoe UI", size, weight))
            item.pack(fill="x", pady=3)
            return item
        label("Okey Makro", 20, TEXT, "bold")
        self.status = label("Beklemede", 11, MINT, "bold")
        label("Kayıtlı elden devam eder     •     Tüm setleri oynar     •     F9 durdurur", color=MUTED)
        self.bar = tk.Canvas(root, height=5, bg=PANEL, highlightthickness=0)
        self.bar.pack(fill="x", pady=(4,16))
        self.buttons = {}
        def button(row, name, mode, bg=PANEL, fg=TEXT):
            b = tk.Button(row, text=name, command=lambda: self.start(mode),
                          bg=bg, fg=fg, relief="flat", cursor="hand2", pady=9,
                          activebackground="#a4d8f5", disabledforeground="#788b9d")
            b.pack(side="left", fill="x", expand=True, padx=2)
            self.buttons[mode] = b
        row = tk.Frame(root, bg=BG)
        row.pack(fill="x")
        button(row, "Ekranı kontrol et", "kontrol")
        button(row, "Görüntü dosyası dene", "file")
        label("Bir işlem seçin, oyuna geçin ve F8’e basın.", color=MUTED)
        row = tk.Frame(root, bg=BG)
        row.pack(fill="x", pady=8)
        button(row, "Tüm setleri oynamaya hazırla", "oyna", MINT, BG)
        button(row, "Durdur   F9", "stop", "#733747")
        label("İşlem günlüğü", weight="bold")
        self.log = ScrolledText(root, width=70, height=10, bg="#0a111c", fg=TEXT,
                                font=("Consolas",10), wrap="word", relief="flat",
                                padx=10, pady=10, state="disabled")
        self.log.pack(fill="both", expand=True)
        self.refresh()
        root.update_idletasks()
        root.minsize(root.winfo_reqwidth(), root.winfo_reqheight())
        root.after(60, self.poll)

    def append(self, text):
        self.log.configure(state="normal")
        self.log.insert("end", text)
        self.log.see("end")
        self.log.configure(state="disabled")

    def refresh(self):
        for key,button in self.buttons.items():
            button.configure(state="disabled" if key=="stop" else "normal")

    def inspect(self):
        path=filedialog.askopenfilename(title="Okey panelini içeren ekran görüntüsü",filetypes=[("Görüntü","*.png *.jpg *.jpeg *.bmp")])
        if not path:
            return
        try:
            with Image.open(path) as im:
                image=im.convert("RGB")
            state,reader=entry(image)
            if state!="masa":
                self.append(f"Sıradaki işlem   {state}   {reader}\n")
                return
            slots,center=reader.scan(image)
            self.append(f"Dosya   Üst {slots}   Orta {center}\n")
        except Exception as exc:
            self.append(f"Okunamadı — {exc}\n")

    def start(self, mode):
        if mode == "file":
            return self.inspect()
        if mode == "stop":
            m.stop.set()
            self.status.configure(text="Durduruluyor…")
            return
        if self.busy:
            return
        if mode == "oyna" and not messagebox.askyesno(
                "Tüm setleri oyna", "F8 sonrasında tüm Okey setleri tükenene kadar oynar.\nHer yeni tur set ve Yang harcar. Güvenli modu kapatır.\nBitir sonrası Evet seçilir ve sonraki tura geçilir.\n"
                "Sağ tık kartı kalıcı siler. Otomasyon hesap riski taşır.\n\n"
                "F8 ile oynamak için hazırlansın mı?", default="no"):
            return
        self.busy = True
        for key,b in self.buttons.items():
            b.configure(state="normal" if key=="stop" else "disabled")
        self.status.configure(text="Oyuna geçin   •   F8 başlatır   •   F9 iptal eder")
        self.append("\n"+self.buttons[mode]["text"]+"  •  F8 bekleniyor\n")
        m.stop.clear()
        own = m.u.GetAncestor(self.root.winfo_id(), 2)
        threading.Thread(target=worker, args=(mode,own)).start()

    def close(self):
        self.closing = True
        m.stop.set()
        if not self.busy:
            self.root.destroy()

    def poll(self):
        while not events.empty():
            kind, value = events.get()
            if kind == "log":
                self.append(value)
            elif kind == "status":
                self.status.configure(text=value)
            else:
                if self.closing:
                    self.root.destroy()
                    return
                self.append(value+"\n")
                self.busy = False
                self.status.configure(text="Beklemede")
                self.refresh()
        self.root.after(60, self.poll)


if __name__ == "__main__":
    if not m.u.SetProcessDpiAwarenessContext(m.ct.c_void_p(-4)):
        m.u.SetProcessDPIAware()
    root = tk.Tk()
    if "--self-test" in sys.argv:
        root.withdraw()
    app = App(root)
    if "--self-test" in sys.argv:
        root.update()
        from entry import REF,words
        import cv2
        list(words(cv2.resize(255-REF['safe'],None,fx=5,fy=5)))
        assert len(m.DECK)==24
        assert m.choose(["K1","M2","K3","S4","M6"],m.DECK.difference(["K1","M2","K3","S4","M6"]))
        assert not app.busy and app.buttons["stop"]["state"] == "disabled"
        root.destroy()
    else:
        root.mainloop()

