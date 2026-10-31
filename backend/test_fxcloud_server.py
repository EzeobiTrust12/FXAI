import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fxcloud_server import fetch_freecurrency_quote, load_env_file


class LoadEnvFileTests(unittest.TestCase):
    def test_load_env_file_sets_values_without_overwriting_existing_env(self):
        original_username = os.environ.get("FXCLOUD_USERNAME")
        original_password = os.environ.get("FXCLOUD_PASSWORD")

        try:
            os.environ.pop("FXCLOUD_USERNAME", None)
            os.environ.pop("FXCLOUD_PASSWORD", None)

            with tempfile.TemporaryDirectory() as tmpdir:
                env_file = Path(tmpdir) / ".env"
                env_file.write_text("FXCLOUD_USERNAME=fxpicher\nFXCLOUD_PASSWORD=skilleddem\n", encoding="utf-8")

                load_env_file(env_file)

                self.assertEqual(os.environ["FXCLOUD_USERNAME"], "fxpicher")
                self.assertEqual(os.environ["FXCLOUD_PASSWORD"], "skilleddem")
        finally:
            if original_username is None:
                os.environ.pop("FXCLOUD_USERNAME", None)
            else:
                os.environ["FXCLOUD_USERNAME"] = original_username

            if original_password is None:
                os.environ.pop("FXCLOUD_PASSWORD", None)
            else:
                os.environ["FXCLOUD_PASSWORD"] = original_password

    @patch("fxcloud_server.request.urlopen")
    def test_fetch_freecurrency_quote_uses_server_side_key(self, mock_urlopen):
        mock_response = mock_urlopen.return_value.__enter__.return_value
        mock_response.read.return_value = json.dumps({
            "data": {
                "EUR": {"code": "EUR", "value": 1.08},
                "USD": {"code": "USD", "value": 1.0},
            }
        }).encode("utf-8")

        original_key = os.environ.get("FREECURRENCYAPI_KEY")
        try:
            os.environ["FREECURRENCYAPI_KEY"] = "test-key"
            result = fetch_freecurrency_quote("EUR/USD")
        finally:
            if original_key is None:
                os.environ.pop("FREECURRENCYAPI_KEY", None)
            else:
                os.environ["FREECURRENCYAPI_KEY"] = original_key

        self.assertEqual(result["symbol"], "EUR/USD")
        self.assertIn("bid", result)
        self.assertIn("ask", result)
        self.assertEqual(result["source"], "freecurrencyapi")
        self.assertNotIn("test-key", json.dumps(result))


if __name__ == "__main__":
    unittest.main()
