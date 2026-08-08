"""Tests for Neurotrack/voice_service/__init__.py.

This file only exists to mark ``voice_service`` as a proper Python package
so that ``uvicorn voice_service.main:app`` (see Dockerfile.voice) can import
it cleanly. It intentionally contains no executable code, only comments.
"""
import importlib

from django.test import SimpleTestCase

import Neurotrack.voice_service as voice_service_package


class VoiceServicePackageTests(SimpleTestCase):
    def test_voice_service_is_importable_as_a_package(self):
        # Packages (directories with __init__.py) expose __path__;
        # plain modules do not.
        self.assertTrue(hasattr(voice_service_package, "__path__"))

    def test_voice_service_package_name_matches_uvicorn_import_target(self):
        # Dockerfile.voice runs `uvicorn voice_service.main:app` with the
        # working directory set to /app/Neurotrack, so the importable
        # package name (relative to that cwd) is "voice_service".
        self.assertEqual(
            voice_service_package.__name__.rsplit(".", 1)[-1], "voice_service"
        )

    def test_reloading_the_package_marker_is_side_effect_free(self):
        # The module should contain nothing but comments: reloading it
        # must not raise and must not define any public names.
        reloaded = importlib.reload(voice_service_package)
        public_names = [name for name in dir(reloaded) if not name.startswith("__")]
        self.assertEqual(public_names, [])


if __name__ == "__main__":
    import unittest

    unittest.main()