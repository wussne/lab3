import unittest
from io import BytesIO
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

from app import app, draw_cross


class LabTests(unittest.TestCase):
    def test_cross_orientations(self):
        image = Image.new("RGB", (80, 80), "white")
        for orientation, point in [("vertical", (40, 17)), ("horizontal", (17, 40))]:
            result = draw_cross(image, orientation, "#ff0000")
            self.assertEqual(result.getpixel(point), (255, 0, 0))
            self.assertEqual(image.getpixel(point), (255, 255, 255))

    def submit(self, answer):
        with TestClient(app) as client:
            with patch("app.randbelow", return_value=2345):
                token = client.get("/").context["token"]
            image = BytesIO()
            Image.new("RGB", (80, 80), "white").save(image, "PNG")
            return client.post(
                "/", data={"token": token, "answer": answer,
                           "orientation": "horizontal", "color": "#ff0000"},
                files={"image": ("sample.png", image.getvalue(), "image/png")},
            )

    def test_processing(self):
        response = self.submit("12345")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Графики RGB до и после обработки", response.text)

    def test_wrong_code(self):
        response = self.submit("00000")
        self.assertEqual(response.status_code, 400)
        self.assertIn("Неверный или просроченный код", response.text)
