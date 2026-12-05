import os
import secrets
from threading import Lock
from time import monotonic

from PIL import Image, ImageDraw, ImageFont

from processing import image_url


ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
TTL_SECONDS = int(os.getenv("CAPTCHA_TTL_SECONDS", "300"))
MAX_CHALLENGES = 256
challenges = {}
lock = Lock()


def captcha_image(code):
    image = Image.new("RGB", (148, 48), "#edf0f7")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=25)
    for _ in range(10):
        x, y = secrets.randbelow(148), secrets.randbelow(48)
        draw.line((x, y, x + 24, y + 9), fill="#a6b0c6")
    for index, character in enumerate(code):
        draw.text((10 + 26 * index, 7 + secrets.randbelow(7)), character, font=font, fill="#192645")
    return image_url(image)


def new_challenge():
    code = "".join(secrets.choice(ALPHABET) for _ in range(5))
    token = secrets.token_urlsafe(24)
    now = monotonic()
    with lock:
        expired = [key for key, (_, deadline) in challenges.items() if deadline <= now]
        for key in expired:
            del challenges[key]
        if len(challenges) >= MAX_CHALLENGES:
            del challenges[next(iter(challenges))]
        challenges[token] = (code, now + TTL_SECONDS)
    return token, captcha_image(code)


def verify_challenge(token, answer):
    # извлекаем код один раз, даже если ответ неверный
    with lock:
        challenge = challenges.pop(token, None)
    if challenge is None:
        return False
    code, deadline = challenge
    return monotonic() < deadline and secrets.compare_digest(
        code.encode(), answer.strip().upper().encode()
    )
