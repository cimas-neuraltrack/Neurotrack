"""Structural tests for the Docker build files added in this PR.

These are not full Docker builds (no daemon available in unit test
environments); instead they assert that the Dockerfile / Dockerfile.voice
text contains the expected, correctly-ordered instructions so that
regressions (wrong base image, wrong port, broken layer caching order,
wrong start command, etc.) are caught without needing to actually build
an image.
"""
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


class DockerfileWebTests(unittest.TestCase):
    """Tests for the Django web API `Dockerfile`."""

    @classmethod
    def setUpClass(cls):
        cls.path = REPO_ROOT / "Dockerfile"
        cls.content = cls.path.read_text()
        cls.lines = [line.strip() for line in cls.content.splitlines()]

    def test_dockerfile_exists(self):
        self.assertTrue(self.path.is_file())

    def test_uses_python_312_slim_base_image(self):
        self.assertIn("FROM python:3.12-slim", self.lines)

    def test_sets_recommended_python_env_vars(self):
        self.assertIn("PYTHONDONTWRITEBYTECODE=1", self.content)
        self.assertIn("PYTHONUNBUFFERED=1", self.content)

    def test_sets_workdir_app(self):
        self.assertIn("WORKDIR /app", self.lines)

    def test_installs_requirements_before_copying_full_source(self):
        # Dependencies should be installed from requirements.txt alone
        # (copied first) so Docker can cache that layer independently of
        # source code changes; the full `COPY . .` must come afterwards.
        req_copy_idx = self.content.index("COPY requirements.txt .")
        pip_install_idx = self.content.index(
            "pip install --no-cache-dir -r requirements.txt"
        )
        full_copy_idx = self.content.index("COPY . .")
        self.assertLess(req_copy_idx, pip_install_idx)
        self.assertLess(pip_install_idx, full_copy_idx)

    def test_exposes_port_8000(self):
        self.assertIn("EXPOSE 8000", self.lines)

    def test_cmd_runs_migrations_then_starts_gunicorn(self):
        self.assertIn(
            'CMD ["sh", "-c", "python manage.py migrate && '
            'gunicorn Neurotrack.wsgi:application --bind 0.0.0.0:8000 --workers 2"]',
            self.content,
        )

    def test_cmd_binds_to_all_interfaces_on_exposed_port(self):
        expose_port = re.search(r"EXPOSE (\d+)", self.content).group(1)
        bind_match = re.search(r"--bind\s+0\.0\.0\.0:(\d+)", self.content)
        self.assertIsNotNone(bind_match)
        self.assertEqual(bind_match.group(1), expose_port)

    def test_cmd_targets_wsgi_application(self):
        self.assertIn("Neurotrack.wsgi:application", self.content)


class DockerfileVoiceTests(unittest.TestCase):
    """Tests for the FastAPI voice biomarker microservice `Dockerfile.voice`."""

    @classmethod
    def setUpClass(cls):
        cls.path = REPO_ROOT / "Dockerfile.voice"
        cls.content = cls.path.read_text()
        cls.lines = [line.strip() for line in cls.content.splitlines()]

    def test_dockerfile_exists(self):
        self.assertTrue(self.path.is_file())

    def test_uses_python_312_slim_base_image(self):
        self.assertIn("FROM python:3.12-slim", self.lines)

    def test_installs_requirements_before_copying_full_source(self):
        req_copy_idx = self.content.index("COPY requirements.txt .")
        pip_install_idx = self.content.index(
            "pip install --no-cache-dir -r requirements.txt"
        )
        full_copy_idx = self.content.index("COPY . .")
        self.assertLess(req_copy_idx, pip_install_idx)
        self.assertLess(pip_install_idx, full_copy_idx)

    def test_changes_workdir_to_neurotrack_package_after_source_copy(self):
        # uvicorn is invoked with "voice_service.main:app" which is only
        # importable once the working directory is /app/Neurotrack.
        copy_idx = self.content.index("COPY . .")
        workdir_idx = self.content.index("WORKDIR /app/Neurotrack")
        self.assertGreater(workdir_idx, copy_idx)

    def test_exposes_port_8001(self):
        self.assertIn("EXPOSE 8001", self.lines)

    def test_cmd_starts_uvicorn_with_voice_service_app(self):
        self.assertIn(
            'CMD ["uvicorn", "voice_service.main:app", "--host", "0.0.0.0", "--port", "8001"]',
            self.content,
        )

    def test_cmd_port_matches_exposed_port(self):
        expose_port = re.search(r"EXPOSE (\d+)", self.content).group(1)
        cmd_port = re.search(r'"--port",\s*"(\d+)"', self.content).group(1)
        self.assertEqual(expose_port, cmd_port)

    def test_both_dockerfiles_install_from_the_same_requirements_file(self):
        web_content = (REPO_ROOT / "Dockerfile").read_text()
        self.assertIn("COPY requirements.txt .", web_content)
        self.assertIn("COPY requirements.txt .", self.content)


if __name__ == "__main__":
    unittest.main()