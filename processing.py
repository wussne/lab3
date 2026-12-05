from base64 import b64encode
from io import BytesIO
from threading import Lock

import numpy as np
from matplotlib.figure import Figure
from PIL import Image, ImageDraw, ImageOps, UnidentifiedImageError


ORIENTATIONS = {"vertical": "Вертикальный", "horizontal": "Горизонтальный"}
MAX_PIXELS = 3_000_000
FIGURE_LOCK = Lock()


def open_image(data):
    try:
        with Image.open(BytesIO(data), formats=["PNG", "JPEG", "WEBP"]) as image:
            if image.width * image.height > MAX_PIXELS:
                raise ValueError("Разрешение изображения превышает 3 Мп.")
            if getattr(image, "n_frames", 1) != 1:
                raise ValueError("Загрузите изображение из одного кадра.")
            return ImageOps.exif_transpose(image).convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as error:
        raise ValueError("Не удалось открыть изображение. Выберите PNG, JPEG или WebP.") from error


def draw_cross(original, orientation, color):
    result = original.copy()
    width, height = result.size
    side = min(width, height)
    long_arm = max(1, round(0.68 * side))
    short_arm = max(1, round(0.38 * side))
    thickness = max(1, round(0.045 * side))
    horizontal, vertical = {
        "vertical": (short_arm, long_arm),
        "horizontal": (long_arm, short_arm),
    }[orientation]

    # координаты двух прямоугольников, центрированных на изображении
    draw = ImageDraw.Draw(result)
    for arm_width, arm_height in [(horizontal, thickness), (thickness, vertical)]:
        left = (width - arm_width) // 2
        top = (height - arm_height) // 2
        draw.rectangle((left, top, left + arm_width - 1, top + arm_height - 1), fill=color)
    return result


def histogram(image):
    pixels = np.asarray(image).reshape(-1, 3)
    return [np.bincount(channel, minlength=256) for channel in pixels.T]


def data_url(png):
    return "data:image/png;base64," + b64encode(png.getvalue()).decode("ascii")


def image_url(image):
    png = BytesIO()
    image.save(png, format="PNG")
    return data_url(png)


def chart_url(channels, max_count):
    # одинаковые шкалы упрощают сравнение графиков до и после обработки
    with FIGURE_LOCK:
        figure = Figure(figsize=(5.4, 2.8), dpi=125, layout="constrained")
        axes = figure.subplots()
        for values, name, color in zip(channels, "RGB", ("#d13638", "#16814c", "#2463cb")):
            axes.plot(range(256), values, color=color, label=name, linewidth=1.2)
        axes.set(xlim=(0, 255), ylim=(0, max_count * 1.08))
        axes.set(xticks=[0, 64, 128, 192, 255])
        axes.set(xlabel="Интенсивность", ylabel="Количество пикселей")
        axes.grid(alpha=0.25)
        axes.legend(loc="upper center", ncols=3, frameon=False)
        png = BytesIO()
        figure.savefig(png, format="png")
        figure.clear()
    return data_url(png)
