from pathlib import Path
import numpy as np
from PIL import Image
from game import DECK

LIMIT = 14
MARGIN = 6


def pixels(im):
    return np.array(im.convert("RGB"), dtype=np.float32)


def distance(a, b):
    if a.shape != b.shape:
        raise ValueError("Şablon boyutu yanlış")
    return float(np.sqrt(np.mean(np.square(a - b), dtype=np.float64)))


def identify(sample, templates):
    ranked = sorted((distance(sample, v), k) for k, v in templates.items())
    d, label = ranked[0]
    if d > LIMIT or ranked[1][0] - d < MARGIN:
        raise ValueError(f"Belirsiz görüntü {ranked[:2]}")
    return label or None


class Reader:
    def __init__(self, cfg):
        self.boxes = cfg["boxes"]
        folder = Path(cfg["folder"])
        missing = sorted(c for c in DECK if not (folder / (c + ".png")).exists())
        if missing:
            raise ValueError("Eksik örnekler " + " ".join(missing))
        def load(name):
            with Image.open(folder / (name + ".png")) as im:
                return pixels(im)
        self.cards = {c: load(c) for c in DECK}
        self.refs = [load(str(i)) for i in range(11)]
        for i in range(8):
            options = dict(self.cards, **{"": self.refs[i]})
            for k, v in options.items():
                if identify(v, options) != (k or None):
                    raise ValueError("Şablon çakışması")

    def scan(self, image, button=None):
        def crop(i):
            return pixels(image.crop(self.boxes[i]))
        for i in [10] + ([button] if button in (8, 9) else []):
            if distance(crop(i), self.refs[i]) > 9:
                raise ValueError(f"Panel veya düğme değişmiş ({i})")
        labels = []
        for i in range(8):
            try:
                labels.append(identify(crop(i), {**self.cards, "": self.refs[i]}))
            except ValueError as e:
                raise ValueError(f"Yuva {i+1} — {e}") from e
        return tuple(labels[:5]), tuple(labels[5:])
