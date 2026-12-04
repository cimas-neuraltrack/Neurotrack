"""Tests for the `requirements.txt` file added in this PR."""
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def parse_requirement_names(path):
    """Strip version pins/extras (e.g. `Django==6.0.7`, `uvicorn[standard]`)
    down to bare package names for membership checks."""
    names = []
    for raw_line in path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        name = re.split(r"[\[=<>!~;]", line, maxsplit=1)[0].strip()
        names.append(name)
    return names


class RequirementsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = REPO_ROOT / "requirements.txt"
        cls.raw_lines = [
            line.strip()
            for line in cls.path.read_text().splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        cls.names = parse_requirement_names(cls.path)

    def test_file_exists(self):
        self.assertTrue(self.path.is_file())

    def test_declares_django_web_api_dependencies(self):
        for package in (
            "Django",
            "djangorestframework",
            "django-cors-headers",
            "python-dotenv",
            "requests",
            "gunicorn",
        ):
            with self.subTest(package=package):
                self.assertIn(package, self.names)

    def test_declares_voice_microservice_dependencies(self):
        for package in (
            "fastapi",
            "numpy",
            "pandas",
            "scikit-learn",
            "joblib",
            "librosa",
            "soundfile",
        ):
            with self.subTest(package=package):
                self.assertIn(package, self.names)

    def test_uvicorn_is_installed_with_standard_extras(self):
        self.assertIn("uvicorn[standard]", self.raw_lines)

    def test_django_version_is_pinned(self):
        self.assertIn("Django==6.0.7", self.raw_lines)

    def test_django_version_matches_the_version_referenced_in_settings_docstring(self):
        settings_text = (REPO_ROOT / "Neurotrack" / "settings.py").read_text()
        match = re.search(r"using Django (\d+\.\d+\.\d+)", settings_text)
        self.assertIsNotNone(match)
        self.assertIn(f"Django=={match.group(1)}", self.raw_lines)

    def test_no_duplicate_requirements(self):
        self.assertEqual(len(self.names), len(set(self.names)))


if __name__ == "__main__":
    unittest.main()