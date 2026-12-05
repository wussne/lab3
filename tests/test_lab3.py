import re
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image, ImageOps

from app import MAX_UPLOAD_BYTES, app
from captcha import new_challenge, verify_challenge
from digits import classify_digit
from processing import draw_cross, histogram, open_image


ROOT = Path(__file__).resolve().parents[1]


class ImageTests(unittest.TestCase):
    def setUp(self):
        self.source = Image.new("RGB", (101, 101), (10, 20, 30))
        self.color = "#fa8040"
        self.rgb = (250, 128, 64)

    def test_vertical_cross(self):
        result = draw_cross(self.source, "vertical", self.color)
        self.assertEqual(result.size, self.source.size)
        self.assertEqual(result.getpixel((50, 20)), self.rgb)
        self.assertEqual(result.getpixel((20, 50)), (10, 20, 30))
        self.assertEqual(self.source.getpixel((50, 20)), (10, 20, 30))

    def test_horizontal_cross(self):
        result = draw_cross(self.source, "horizontal", self.color)
        self.assertEqual(result.getpixel((50, 20)), (10, 20, 30))
        self.assertEqual(result.getpixel((20, 50)), self.rgb)
        self.assertEqual(result.getpixel((50, 50)), self.rgb)

    def test_histogram_counts_every_pixel(self):
        before = histogram(self.source)
        after = histogram(draw_cross(self.source, "horizontal", self.color))
        self.assertEqual([len(channel) for channel in before], [256] * 3)
        self.assertEqual([int(channel.sum()) for channel in before + after], [10201] * 6)
        self.assertEqual(before[0][10], 10201)
        # 69×5 + 38×5 - 5×5 = 510 перекрашенных пикселей
        self.assertEqual([int(after[i][value]) for i, value in enumerate(self.rgb)], [510] * 3)
        self.assertEqual(after[0][10], 9691)

    def test_open_image_checks_resolution(self):
        png = BytesIO()
        Image.new("RGB", (2000, 1600)).save(png, format="PNG")
        with self.assertRaisesRegex(ValueError, "превышает 3 Мп"):
            open_image(png.getvalue())

    def test_recognizes_known_digit_on_dark_and_light_backgrounds(self):
        with Image.open(ROOT / "examples" / "digit-7.png") as image:
            for sample in (image, ImageOps.invert(image)):
                digit, probability = classify_digit(sample)
                self.assertEqual(digit, 7)
                self.assertGreater(probability, 0.5)


class CaptchaTests(unittest.TestCase):
    @patch("captcha.TTL_SECONDS", 300)
    @patch("captcha.monotonic", side_effect=[100, 401])
    @patch("captcha.secrets.choice", return_value="K")
    def test_rejects_expired_code(self, _choice, _clock):
        token, _ = new_challenge()
        self.assertFalse(verify_challenge(token, "KKKKK"))


class WebTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        image = BytesIO()
        Image.new("RGB", (101, 101), (10, 20, 30)).save(image, format="PNG")
        self.image = ("sample.png", image.getvalue(), "image/png")

    def challenge(self):
        # подменяем случайность только в тесте, серверный обработчик остаётся обычным
        with patch("captcha.secrets.choice", return_value="H"):
            response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Код с картинки", response.text)
        token = re.search(r'name="token" value="([^"]+)"', response.text).group(1)
        return {"token": token, "answer": "hhhhh", "orientation": "horizontal"}

    def test_health(self):
        self.assertEqual(self.client.get("/health").json(), {"status": "ok"})

    def test_process_image_and_show_both_charts(self):
        response = self.client.post("/", data=self.challenge(), files={"image": self.image})
        self.assertEqual(response.status_code, 200)
        self.assertIn("Изображение с крестом", response.text)
        self.assertIn("Распределение RGB до обработки", response.text)
        self.assertIn("Распределение RGB после обработки", response.text)
        self.assertEqual(response.text.count('src="data:image/png;base64,'), 5)

    def test_rejects_wrong_code_and_replay(self):
        data = self.challenge()
        response = self.client.post("/", data={**data, "answer": "ZZZZZ"},
                                    files={"image": self.image})
        self.assertEqual(response.status_code, 400)
        self.assertIn("Неверный или просроченный код", response.text)
        self.assertNotIn("Изображение с крестом", response.text)
        replay = self.client.post("/", data=data, files={"image": self.image})
        self.assertEqual(replay.status_code, 400)

    def test_rejects_non_image(self):
        response = self.client.post("/", data=self.challenge(),
                                    files={"image": ("fake.png", b"text", "image/png")})
        self.assertEqual(response.status_code, 400)
        self.assertIn("Не удалось открыть изображение", response.text)

    def test_rejects_missing_image(self):
        response = self.client.post("/", data=self.challenge())
        self.assertEqual(response.status_code, 400)
        self.assertIn("Выберите изображение.", response.text)

    def test_validates_orientation_and_color(self):
        for field in ("orientation", "color"):
            with self.subTest(field=field):
                data = self.challenge()
                data[field] = "wrong"
                response = self.client.post("/", data=data, files={"image": self.image})
                self.assertEqual(response.status_code, 400)
                self.assertIn("Проверьте ориентацию и цвет", response.text)

    def test_rejects_oversize_upload(self):
        data = self.challenge()
        for extra in (1, 100_000):
            with self.subTest(extra=extra):
                sample = b"x" * (MAX_UPLOAD_BYTES + extra)
                response = self.client.post("/", data=data,
                                            files={"image": ("large.png", sample, "image/png")})
                self.assertEqual(response.status_code, 413)


if __name__ == "__main__":
    unittest.main()
