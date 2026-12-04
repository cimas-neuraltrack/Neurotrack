"""Structural tests for docker-compose.yml.

PyYAML is not a project dependency (see requirements.txt), so rather than
add a new dependency just for tests, this suite validates the compose file
with light-weight text/regex based assertions on each service block.
"""
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


class DockerComposeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = REPO_ROOT / "docker-compose.yml"
        cls.content = cls.path.read_text()

    def _service_block(self, service_name):
        """Return the raw text of a single top-level service definition,
        i.e. everything indented under `  <service_name>:` up to (but not
        including) the next top-level line."""
        pattern = rf"(?ms)^  {re.escape(service_name)}:\n(.*?)(?=^  \S|\Z)"
        match = re.search(pattern, self.content)
        self.assertIsNotNone(
            match, f"Could not locate a '{service_name}:' service block"
        )
        return match.group(1)

    def test_file_exists(self):
        self.assertTrue(self.path.is_file())

    def test_defines_web_and_voice_services(self):
        self.assertRegex(self.content, r"(?m)^  web:")
        self.assertRegex(self.content, r"(?m)^  voice:")

    def test_web_service_builds_from_default_dockerfile(self):
        web_block = self._service_block("web")
        self.assertIn("context: .", web_block)
        self.assertIn("dockerfile: Dockerfile", web_block)
        self.assertNotIn("Dockerfile.voice", web_block)

    def test_voice_service_builds_from_voice_dockerfile(self):
        voice_block = self._service_block("voice")
        self.assertIn("dockerfile: Dockerfile.voice", voice_block)

    def test_web_service_exposes_port_8000(self):
        self.assertIn('"8000:8000"', self._service_block("web"))

    def test_voice_service_exposes_port_8001(self):
        self.assertIn('"8001:8001"', self._service_block("voice"))

    def test_both_services_load_the_env_file(self):
        for name in ("web", "voice"):
            with self.subTest(service=name):
                block = self._service_block(name)
                self.assertIn("env_file:", block)
                self.assertIn("- .env", block)

    def test_web_service_overrides_voice_service_url_to_internal_hostname(self):
        web_block = self._service_block("web")
        self.assertIn(
            "VOICE_SERVICE_URL: http://voice:8001/predict-audio", web_block
        )

    def test_voice_service_does_not_override_voice_service_url(self):
        # The voice container itself listens on 8001 and doesn't need to
        # call out to itself; it should rely on .env / its own defaults.
        voice_block = self._service_block("voice")
        self.assertNotIn("VOICE_SERVICE_URL", voice_block)

    def test_web_service_depends_on_voice(self):
        web_block = self._service_block("web")
        self.assertIn("depends_on:", web_block)
        self.assertIn("- voice", web_block)

    def test_web_service_mounts_sqlite_db_as_a_volume(self):
        web_block = self._service_block("web")
        self.assertIn("./db.sqlite3:/app/db.sqlite3", web_block)

    def test_container_names_are_unique_and_prefixed(self):
        names = re.findall(r"container_name:\s*(\S+)", self.content)
        self.assertEqual(names, ["neurotrack-web", "neurotrack-voice"])
        self.assertEqual(len(names), len(set(names)))

    def test_service_ports_do_not_collide(self):
        host_ports = re.findall(r'"(\d+):\d+"', self.content)
        self.assertEqual(len(host_ports), len(set(host_ports)))


if __name__ == "__main__":
    unittest.main()