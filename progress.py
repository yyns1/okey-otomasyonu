"""Recover only the last verified board, never infer hidden cards from a partial hand."""
import ast
import json
import re
from pathlib import Path


def from_old_log(path,state):
    if not path.is_file():
        return None
    log=path.read_text(encoding="utf8",errors="replace")
    section=log.rsplit("başlangıç doğrulandı",1)[-1]
    if "Bitir tıklandı" in section or "Tur kapandı" in section:
        return None
    failures=re.findall(r"Durduruldu — (atma|puan|seçim [12]) için .*?üst (\(.*?\)), orta (\(.*?\))",section)
    actions=re.findall(r"  El (\(.*?\)) Kalan (\d+) (?:Oyna|At) (\(.*?\))",section)
    if not failures or not actions:
        return None
    try:
        phase,top,mid=failures[-1]
        if (ast.literal_eval(top),ast.literal_eval(mid))!=state:
            return None
        initial,count,plan=actions[-1]
        plan=ast.literal_eval(plan)
        orig=ast.literal_eval(initial)
        history=re.findall(r"Atılan (\[.*?\]) Oynanan (\[.*?\]) Tahmini puan (\d+)",section)
        d,u,t=history[-1] if history else ("[]","[]","0")
        used,discarded=ast.literal_eval(u),ast.literal_eval(d)
        slots,center=state
        selected=[c for c in center if c]
        if (len(selected)!={"atma":0,"seçim 1":0,"seçim 2":1,"puan":2}[phase]
            or sorted(filter(None,orig))!=sorted(list(filter(None,slots))+selected)
            or len(used)+len(discarded)+len(list(filter(None,orig)))+int(count)!=24):
            return None
        return dict(slots=slots,center=center,used=used,discarded=discarded,
                    total=int(t),plan=plan,after_triple=False)
    except (ValueError,TypeError,SyntaxError):
        return None


class Progress:
    def __init__(self,folder,hwnd):
        self.path=Path(folder)/"tur.json"
        self.hwnd=hwnd

    def save(self,data,counter):
        if data is None:
            self.path.unlink(missing_ok=True)
            return
        tmp=self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(dict(data,hwnd=self.hwnd,counter=counter.hex())),encoding="utf8")
        tmp.replace(self.path)

    def restore(self,state,counter):
        if not self.path.exists():
            return from_old_log(self.path.with_name("OkeyMakro.log"),state)
        saved=json.loads(self.path.read_text(encoding="utf8"))
        if self.hwnd!=saved["hwnd"]:
            raise ValueError("Tur kaydı başka bir pencereye ait")
        same=state==(tuple(saved["slots"]),tuple(saved["center"]))
        changed=counter.hex()!=saved["counter"]
        if (same or saved["plan"]) and changed:
            raise ValueError("Kayıtlı deste sayacı değişti")
        if not saved["plan"] and not same and not changed:
            raise ValueError("Dağıtım kaydı ile sayaç uyuşmuyor")
        return saved
