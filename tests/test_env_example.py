"""Tests for the `.env.example` template added in this PR."""
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def parse_env_file(path):
    """Minimal KEY=VALUE parser, sufficient for asserting on the example
    file's declared keys/values (mirrors how python-dotenv reads a file)."""
    values = {}
    for raw_line in path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip()
    return values


class EnvExampleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = REPO_ROOT / ".env.example"
        cls.text = cls.path.read_text()
        cls.values = parse_env_file(cls.path)

    def test_file_exists(self):
        self.assertTrue(self.path.is_file())

    def test_declares_exactly_the_expected_keys(self):
        expected_keys = {
            "DJANGO_SECRET_KEY",
            "DJANGO_DEBUG",
            "DJANGO_ALLOWED_HOSTS",
            "CORS_ALLOWED_ORIGINS",
            "VOICE_SERVICE_PORT",
            "VOICE_SERVICE_URL",
        }
        self.assertEqual(expected_keys, set(self.values.keys()))

    def test_secret_key_placeholder_is_not_a_real_secret(self):
        self.assertEqual(
            self.values["DJANGO_SECRET_KEY"], "change-me-to-a-random-secret-key"
        )

    def test_debug_example_value_is_a_valid_boolean_string(self):
        self.assertIn(self.values["DJANGO_DEBUG"].lower(), ("true", "false"))

    def test_allowed_hosts_example_is_comma_separated_and_includes_localhost(self):
        hosts = [h.strip() for h in self.values["DJANGO_ALLOWED_HOSTS"].split(",")]
        self.assertIn("localhost", hosts)
        self.assertIn("127.0.0.1", hosts)

    def test_cors_allowed_origins_example_is_a_list_of_urls(self):
        origins = [o.strip() for o in self.values["CORS_ALLOWED_ORIGINS"].split(",")]
        self.assertTrue(origins)
        for origin in origins:
            with self.subTest(origin=origin):
                self.assertTrue(
                    origin.startswith("http://") or origin.startswith("https://")
                )

    def test_voice_service_url_matches_settings_py_default(self):
        # Keeps this template in sync with the fallback baked into
        # Neurotrack/settings.py.
        self.assertEqual(
            self.values["VOICE_SERVICE_URL"], "http://127.0.0.1:8001/predict-audio"
        )

    def test_voice_service_port_is_reflected_in_the_url(self):
        self.assertIn(
            f":{self.values['VOICE_SERVICE_PORT']}", self.values["VOICE_SERVICE_URL"]
        )

    def test_warns_against_committing_the_real_env_file(self):
        self.assertIn("NEVER commit the real .env file", self.text)


if __name__ == "__main__":
    unittest.main()