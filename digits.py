from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image


@lru_cache(maxsize=1)
def model_parameters():
    path = Path(__file__).parent / "models" / "digits.npz"
    with np.load(path, allow_pickle=False) as model:
        return tuple(model[key] for key in ("w1", "b1", "w2", "b2"))


def classify_digit(image):
    # модель ожидает светлую цифру на тёмном фоне и 64 входных значения
    gray = image.convert("L").resize((8, 8), Image.Resampling.BOX)
    pixels = np.asarray(gray, dtype=np.float64) / 255
    border = np.concatenate((pixels[0], pixels[-1], pixels[1:-1, 0], pixels[1:-1, -1]))
    if np.median(border) > 0.5:
        pixels = 1 - pixels

    w1, b1, w2, b2 = model_parameters()
    hidden = np.maximum(0, pixels.ravel() @ w1 + b1)
    logits = hidden @ w2 + b2
    weights = np.exp(logits - logits.max())
    digit = int(np.argmax(weights))
    return digit, float(weights[digit] / weights.sum())
