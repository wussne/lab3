import os
import re
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from captcha import new_challenge, verify_challenge
from digits import classify_digit
from processing import (
    MAX_PIXELS,
    ORIENTATIONS,
    chart_url,
    draw_cross,
    histogram,
    image_url,
    open_image,
)


ROOT = Path(__file__).parent
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "5"))
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024
COLOR_PATTERN = re.compile(r"#[0-9a-fA-F]{6}")

app = FastAPI(title="Обработка изображений", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
templates = Jinja2Templates(directory=ROOT / "templates")


def page(request, status=200, error=None, result=None, orientation="vertical",
         color="#f44732", recognize=False):
    token, captcha = new_challenge()
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        status_code=status,
        headers={"Cache-Control": "no-store"},
        context={
            "token": token,
            "captcha": captcha,
            "orientations": ORIENTATIONS,
            "orientation": orientation,
            "color": color,
            "recognize": recognize,
            "max_mb": MAX_UPLOAD_MB,
            "max_mp": MAX_PIXELS // 1_000_000,
            "error": error,
            "result": result,
        },
    )


@app.middleware("http")
async def check_body_size(request, call_next):
    # резерв нужен для заголовков и текстовых полей multipart/form-data
    size = int(request.headers.get("content-length", "0") or "0")
    if request.method == "POST" and size > MAX_UPLOAD_BYTES + 64 * 1024:
        return page(request, 413, error=f"Размер файла превышает {MAX_UPLOAD_MB} МБ.")
    return await call_next(request)


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return page(request)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/", response_class=HTMLResponse)
def process(
    request: Request,
    image: Annotated[UploadFile | None, File()] = None,
    orientation: Annotated[str, Form()] = "vertical",
    color: Annotated[str, Form()] = "#f44732",
    recognize: Annotated[bool, Form()] = False,
    token: Annotated[str, Form()] = "",
    answer: Annotated[str, Form()] = "",
):
    valid_orientation = orientation in ORIENTATIONS
    valid_color = COLOR_PATTERN.fullmatch(color) is not None
    form = {
        "orientation": orientation if valid_orientation else "vertical",
        "color": color if valid_color else "#f44732",
        "recognize": recognize,
    }

    # проверяем капчу до декодирования и обработки изображения
    if not verify_challenge(token, answer):
        return page(request, 400, error="Неверный или просроченный код. Введите новый.", **form)
    if not valid_orientation or not valid_color:
        return page(request, 400, error="Проверьте ориентацию и цвет креста.", **form)
    if image is None or not image.filename:
        return page(request, 400, error="Выберите изображение.", **form)
    data = image.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        return page(request, 413, error=f"Размер файла превышает {MAX_UPLOAD_MB} МБ.", **form)
    try:
        original = open_image(data)
    except ValueError as error:
        return page(request, 400, error=str(error), **form)

    processed = draw_cross(original, orientation, color)
    before = histogram(original)
    after = histogram(processed)
    max_count = max(channel.max() for channel in before + after)
    result = {
        "before": image_url(original),
        "after": image_url(processed),
        "before_chart": chart_url(before, max_count),
        "after_chart": chart_url(after, max_count),
        "width": original.width,
        "height": original.height,
    }
    if recognize:
        digit, probability = classify_digit(original)
        result["digit"] = digit
        result["confidence"] = round(probability * 100, 1)
    return page(request, result=result, **form)
