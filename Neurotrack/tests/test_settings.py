"""Tests for the environment-variable-driven configuration added to
Neurotrack/settings.py (DJANGO_SECRET_KEY, DJANGO_DEBUG, DJANGO_ALLOWED_HOSTS,
CORS_ALLOWED_ORIGINS / CORS_ALLOW_ALL_ORIGINS and VOICE_SERVICE_URL).

Because these values are computed once at module import time from
``os.environ``, the tests mutate the environment and ``importlib.reload``
the module to observe how different inputs are parsed, restoring both the
environment and the module's attributes afterwards so other tests are
unaffected.
"""
import importlib
import os
from unittest import mock

from django.test import SimpleTestCase

from Neurotrack import settings as neurotrack_settings

# The subset of environment variables Neurotrack/settings.py reads.
_ENV_KEYS = (
    "DJANGO_SECRET_KEY",
    "DJANGO_DEBUG",
    "DJANGO_ALLOWED_HOSTS",
    "CORS_ALLOWED_ORIGINS",
    "VOICE_SERVICE_URL",
)

# The attributes on the settings module that are derived from _ENV_KEYS.
_DERIVED_ATTRS = (
    "SECRET_KEY",
    "DEBUG",
    "ALLOWED_HOSTS",
    "CORS_ALLOWED_ORIGINS",
    "CORS_ALLOW_ALL_ORIGINS",
    "VOICE_SERVICE_URL",
)


class SettingsEnvironmentVariablesTests(SimpleTestCase):
    def setUp(self):
        self._env_snapshot = {key: os.environ.get(key) for key in _ENV_KEYS}
        self._attr_snapshot = {
            attr: getattr(neurotrack_settings, attr) for attr in _DERIVED_ATTRS
        }
        self.addCleanup(self._restore)

    def _restore(self):
        for key, value in self._env_snapshot.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        for attr, value in self._attr_snapshot.items():
            setattr(neurotrack_settings, attr, value)

    def _reload_with_env(self, **env):
        """Reload Neurotrack.settings with only the given env vars (among
        the ones this module cares about) set, so defaults behave
        predictably regardless of the host's real environment."""
        for key in _ENV_KEYS:
            os.environ.pop(key, None)
        os.environ.update(env)
        importlib.reload(neurotrack_settings)
        return neurotrack_settings

    # -- SECRET_KEY -----------------------------------------------------

    def test_secret_key_falls_back_to_the_bundled_insecure_default(self):
        settings_mod = self._reload_with_env()
        self.assertEqual(
            settings_mod.SECRET_KEY,
            "django-insecure-4tp!uku74)_me%u9exi5c=l@5(+0a88opgt^56qpsg2s^r70*7",
        )

    def test_secret_key_uses_django_secret_key_env_var_when_set(self):
        settings_mod = self._reload_with_env(DJANGO_SECRET_KEY="super-secret-value")
        self.assertEqual(settings_mod.SECRET_KEY, "super-secret-value")

    # -- DEBUG ------------------------------------------------------------

    def test_debug_defaults_to_true_when_unset(self):
        settings_mod = self._reload_with_env()
        self.assertTrue(settings_mod.DEBUG)

    def test_debug_parses_truthy_strings_case_insensitively(self):
        for value in ("1", "true", "True", "TRUE", "yes", "YES"):
            with self.subTest(value=value):
                settings_mod = self._reload_with_env(DJANGO_DEBUG=value)
                self.assertTrue(settings_mod.DEBUG)

    def test_debug_parses_falsy_or_unrecognised_strings_as_false(self):
        for value in ("0", "false", "False", "no", "NO", "anything-else", ""):
            with self.subTest(value=value):
                settings_mod = self._reload_with_env(DJANGO_DEBUG=value)
                self.assertFalse(settings_mod.DEBUG)

    # -- ALLOWED_HOSTS ----------------------------------------------------

    def test_allowed_hosts_defaults_to_localhost_and_loopback(self):
        settings_mod = self._reload_with_env()
        self.assertEqual(settings_mod.ALLOWED_HOSTS, ["localhost", "127.0.0.1"])

    def test_allowed_hosts_parses_comma_separated_list_and_strips_whitespace(self):
        settings_mod = self._reload_with_env(
            DJANGO_ALLOWED_HOSTS=" example.com , api.example.com ,,"
        )
        self.assertEqual(
            settings_mod.ALLOWED_HOSTS, ["example.com", "api.example.com"]
        )

    def test_allowed_hosts_empty_string_results_in_an_empty_list(self):
        settings_mod = self._reload_with_env(DJANGO_ALLOWED_HOSTS="")
        self.assertEqual(settings_mod.ALLOWED_HOSTS, [])

    # -- CORS_ALLOWED_ORIGINS / CORS_ALLOW_ALL_ORIGINS ---------------------

    def test_cors_allowed_origins_defaults_to_localhost_frontends(self):
        settings_mod = self._reload_with_env()
        self.assertEqual(
            settings_mod.CORS_ALLOWED_ORIGINS,
            ["http://localhost:3000", "http://127.0.0.1:3000"],
        )

    def test_cors_allowed_origins_parses_comma_separated_list(self):
        settings_mod = self._reload_with_env(
            CORS_ALLOWED_ORIGINS=" https://a.example.com ,https://b.example.com"
        )
        self.assertEqual(
            settings_mod.CORS_ALLOWED_ORIGINS,
            ["https://a.example.com", "https://b.example.com"],
        )

    def test_cors_allow_all_origins_mirrors_debug_true(self):
        settings_mod = self._reload_with_env(DJANGO_DEBUG="true")
        self.assertTrue(settings_mod.CORS_ALLOW_ALL_ORIGINS)

    def test_cors_allow_all_origins_mirrors_debug_false(self):
        settings_mod = self._reload_with_env(DJANGO_DEBUG="false")
        self.assertFalse(settings_mod.CORS_ALLOW_ALL_ORIGINS)

    # -- VOICE_SERVICE_URL --------------------------------------------------

    def test_voice_service_url_defaults_to_localhost(self):
        settings_mod = self._reload_with_env()
        self.assertEqual(
            settings_mod.VOICE_SERVICE_URL, "http://127.0.0.1:8001/predict-audio"
        )

    def test_voice_service_url_uses_env_var_when_set(self):
        settings_mod = self._reload_with_env(
            VOICE_SERVICE_URL="http://voice:8001/predict-audio"
        )
        self.assertEqual(
            settings_mod.VOICE_SERVICE_URL, "http://voice:8001/predict-audio"
        )

    # -- load_dotenv() side effect -----------------------------------------

    def test_load_dotenv_is_called_on_import(self):
        with mock.patch("dotenv.load_dotenv") as mock_load_dotenv:
            importlib.reload(neurotrack_settings)
        mock_load_dotenv.assert_called_once()


if __name__ == "__main__":
    import unittest

    unittest.main()