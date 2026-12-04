"""Tests for the voice-biomarker service URL wiring added to
Neurotrack/views.py.

Previously ``FASTAPI_VOICE_URL`` was a hardcoded string; it is now sourced
from ``django.conf.settings.VOICE_SERVICE_URL`` (see Neurotrack/settings.py),
which in turn is driven by the ``VOICE_SERVICE_URL`` environment variable.
These tests confirm that wiring, and that the view actually sends requests
to the configured URL rather than a hardcoded one.
"""
import importlib
from unittest import mock

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, override_settings

from Neurotrack import views


class FastapiVoiceUrlConfigurationTests(SimpleTestCase):
    def test_fastapi_voice_url_matches_the_configured_setting(self):
        self.assertEqual(views.FASTAPI_VOICE_URL, settings.VOICE_SERVICE_URL)

    def test_fastapi_voice_url_is_not_the_old_hardcoded_value(self):
        # Regression guard: this used to be hardcoded to a URL that pointed
        # at the *Django* port (8000) rather than the voice microservice.
        self.assertNotEqual(
            views.FASTAPI_VOICE_URL, "http://127.0.0.1:8000/predict-audio"
        )

    @override_settings(VOICE_SERVICE_URL="http://voice:8001/predict-audio")
    def test_fastapi_voice_url_reflects_an_overridden_setting_on_reload(self):
        importlib.reload(views)
        self.addCleanup(importlib.reload, views)
        self.assertEqual(
            views.FASTAPI_VOICE_URL, "http://voice:8001/predict-audio"
        )


class UploadVoiceSampleUsesConfiguredUrlTests(SimpleTestCase):
    def _post_audio(self):
        audio = SimpleUploadedFile(
            "sample.wav", b"RIFF....WAVEfmt ", content_type="audio/wav"
        )
        return self.client.post("/api/voice/analyze/", {"audio": audio})

    @mock.patch("Neurotrack.views.requests.post")
    def test_posts_the_uploaded_audio_to_the_configured_fastapi_voice_url(
        self, mock_post
    ):
        mock_response = mock.Mock(status_code=200)
        mock_response.json.return_value = {
            "prediction": 0,
            "confidence": 0.91,
            "probabilities": {"healthy": 0.91, "at_risk": 0.09},
        }
        mock_post.return_value = mock_response

        response = self._post_audio()

        self.assertEqual(response.status_code, 200)
        mock_post.assert_called_once()
        called_args, called_kwargs = mock_post.call_args
        called_url = called_args[0] if called_args else called_kwargs.get("url")
        self.assertEqual(called_url, views.FASTAPI_VOICE_URL)

    @mock.patch("Neurotrack.views.requests.post")
    def test_unreachable_voice_service_error_message_includes_configured_url(
        self, mock_post
    ):
        import requests

        mock_post.side_effect = requests.exceptions.ConnectionError("refused")

        response = self._post_audio()

        self.assertEqual(response.status_code, 503)
        self.assertIn(views.FASTAPI_VOICE_URL, response.json()["error"])

    @override_settings(VOICE_SERVICE_URL="http://voice:8001/predict-audio")
    @mock.patch("Neurotrack.views.requests.post")
    def test_uses_the_docker_compose_style_hostname_when_configured(
        self, mock_post
    ):
        importlib.reload(views)
        self.addCleanup(importlib.reload, views)

        mock_response = mock.Mock(status_code=200)
        mock_response.json.return_value = {
            "prediction": 0,
            "confidence": 0.5,
            "probabilities": {"healthy": 0.5, "at_risk": 0.5},
        }
        mock_post.return_value = mock_response

        audio = SimpleUploadedFile(
            "sample.wav", b"RIFF....WAVEfmt ", content_type="audio/wav"
        )
        self.client.post("/api/voice/analyze/", {"audio": audio})

        called_args, called_kwargs = mock_post.call_args
        called_url = called_args[0] if called_args else called_kwargs.get("url")
        self.assertEqual(called_url, "http://voice:8001/predict-audio")


if __name__ == "__main__":
    import unittest

    unittest.main()