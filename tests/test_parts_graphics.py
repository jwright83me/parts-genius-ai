"""Run with python -m unittest discover -s tests -p test_parts_graphics.py.
Membership is explicitly disabled; tests use only local asset requests.
"""
import os
import unittest
from pathlib import Path
from unittest.mock import patch

with patch.dict(os.environ, {"NOVA_MEMBERSHIP_ENABLED": "0"}):
    from server import app

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ("parts-genius-showroom-v4.webp", "parts-genius-realistic-icons-v6.webp")


class PartsGraphicsTest(unittest.TestCase):
    def test_local_image_routes_return_original_webps(self):
        with app.test_client() as client:
            for name in ASSETS:
                with self.subTest(name=name):
                    response = client.get("/" + name)
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.mimetype, "image/webp")
                    self.assertEqual(response.data, (ROOT / name).read_bytes())
                    self.assertEqual(response.data[8:12], b"WEBP")
                    response.close()

    def test_home_uses_local_graphics(self):
        with app.test_client() as client:
            response = client.get("/")
            self.assertEqual(response.status_code, 200)
            html = response.get_data(as_text=True)
            for name in ASSETS:
                self.assertIn(name, html)
                self.assertNotIn("shop-parts-redesign/" + name, html)
            self.assertIn('const IMAGE_URL =\n    "parts-genius-showroom-v4.webp"', html)
            self.assertIn('const URL =\n    "parts-genius-realistic-icons-v6.webp"', html)
            self.assertIn('url("parts-genius-realistic-icons-v6.webp") !important', html)
            response.close()

if __name__ == "__main__":
    unittest.main()
