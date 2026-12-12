import os
from base64 import b64encode
from io import BytesIO
from pathlib import Path
from secrets import randbelow, token_hex
from time import monotonic

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.templating import Jinja2Templates
from matplotlib.figure import Figure
from PIL import Image, ImageColor, ImageDraw, ImageFont, ImageOps

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
templates = Jinja2Templates(directory=Path(__file__).parent / "templates")
captchas = {}
captcha_ttl = int(os.getenv("CAPTCHA_TTL_SECONDS", "300"))
max_mb = int(os.getenv("MAX_UPLOAD_MB", "5"))


def data_url(buffer):
    return "data:image/png;base64," + b64encode(buffer.getvalue()).decode()


def image_url(image):
    buffer = BytesIO()
    image.save(buffer, "PNG")
    return data_url(buffer)


def draw_cross(image, orientation, color):
    result = image.copy()
    x, y = image.width // 2, image.height // 2
    side = min(image.size)
    long_arm, short_arm = side // 3, side // 6
    dx, dy = (short_arm, long_arm) if orientation == "vertical" else (long_arm, short_arm)
    draw = ImageDraw.Draw(result)
    width = max(1, side // 22)
    draw.line((x - dx, y, x + dx, y), fill=color, width=width)
    draw.line((x, y - dy, x, y + dy), fill=color, width=width)
    return result


def rgb_graphs(original, result):
    figure = Figure(figsize=(7, 3), layout="constrained")
    axes = figure.subplots(1, 2, sharey=True)
    for ax, image, title in zip(axes, (original, result), ("До", "После")):
        counts = image.histogram()
        # для каждого канала берём его 256 значений
        for i, color in enumerate("rgb"):
            ax.plot(counts[i * 256:(i + 1) * 256], color=color, label=color.upper())
        ax.set(title=title, xlabel="Интенсивность", xlim=(0, 255), ylim=(0, None))
        ax.legend()
    axes[0].set_ylabel("Число пикселей")
    buffer = BytesIO()
    figure.savefig(buffer, format="png")
    return data_url(buffer)


def page(request, result=None, error=None, status=200):
    token = token_hex(16)
    code = str(randbelow(90000) + 10000)
    if len(captchas) >= 128:
        captchas.pop(next(iter(captchas)))
    captchas[token] = (code, monotonic())
    picture = Image.new("RGB", (110, 32), "#eeeeee")
    ImageDraw.Draw(picture).text((12, 3), code, fill="black", font=ImageFont.load_default(size=24))
    return templates.TemplateResponse(
        request=request, name="index.html", status_code=status,
        headers={"Cache-Control": "no-store"},
        context={"captcha": image_url(picture), "token": token,
                 "result": result, "error": error, "max_mb": max_mb},
    )


@app.get("/")
async def index(request: Request):
    return page(request)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/")
async def process(
    request: Request, image: UploadFile = File(), orientation: str = Form(),
    color: str = Form(), token: str = Form(), answer: str = Form(),
):
    # код удаляется после первой попытки
    saved = captchas.pop(token, None)
    if not saved or answer.strip() != saved[0] or monotonic() - saved[1] > captcha_ttl:
        return page(request, error="Неверный или просроченный код.", status=400)
    if orientation not in ("vertical", "horizontal"):
        return page(request, error="Выберите ориентацию креста.", status=400)
    max_bytes = max_mb * 1024 * 1024
    data = await image.read(max_bytes + 1)
    if len(data) > max_bytes:
        return page(request, error=f"Размер файла превышает {max_mb} МБ.", status=413)
    try:
        with Image.open(BytesIO(data), formats=["PNG", "JPEG", "WEBP"]) as opened:
            if opened.width * opened.height > 3_000_000:
                return page(request, error="Разрешение больше 3 Мп.", status=400)
            original = ImageOps.exif_transpose(opened).convert("RGB")
        color = ImageColor.getcolor(color, "RGB")
        result = draw_cross(original, orientation, color)
    except (OSError, ValueError, Image.DecompressionBombError):
        return page(request, error="Проверьте изображение и цвет.", status=400)

    return page(request, result=(image_url(original), image_url(result), rgb_graphs(original, result), color))
