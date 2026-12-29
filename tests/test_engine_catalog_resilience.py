"""Offline engine catalog regression: mocks the upstream service, no network."""
import io
import os
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

with patch.dict(os.environ, {"NOVA_MEMBERSHIP_ENABLED": "0"}):
    from server import fuel_economy_xml, app

def failure(code):
    return HTTPError("https://www.fueleconomy.gov/ws/rest/vehicle/menu/model", code, "Test", {}, io.BytesIO())

class EngineCatalogResilience(unittest.TestCase):
    @patch("server.sleep")
    @patch("server.urlopen")
    def test_transient_503_then_success(self, open_mock, sleep_mock):
        open_mock.side_effect = [failure(503), io.BytesIO(b"<menuItems><menuItem><text>Wrangler</text></menuItem></menuItems>")]
        self.assertEqual(fuel_economy_xml("menu/model").findtext("menuItem/text"), "Wrangler")
        self.assertEqual(open_mock.call_count, 2)
        sleep_mock.assert_called_once_with(0.25)

    @patch("server.sleep")
    @patch("server.urlopen")
    def test_persistent_503_returns_error_without_unbounded_retry(self, open_mock, sleep_mock):
        open_mock.side_effect = [failure(503), failure(503)]
        with app.test_client() as client:
            response = client.get("/api/vehicle/engines?year=2017&make=Toyota&model=Camry")
        self.assertEqual(response.status_code, 502)
        self.assertEqual(open_mock.call_count, 2)
        sleep_mock.assert_called_once_with(0.25)

    @patch("server.sleep")
    @patch("server.urlopen")
    def test_do_not_retry_429(self, open_mock, sleep_mock):
        open_mock.side_effect = failure(429)
        with self.assertRaises(HTTPError):
            fuel_economy_xml("menu/model")
        open_mock.assert_called_once()
        sleep_mock.assert_not_called()

if __name__ == "__main__":
    unittest.main()
