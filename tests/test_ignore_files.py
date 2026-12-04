"""Tests for the `.gitignore` and `.dockerignore` files added in this PR."""
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def read_patterns(path):
    return [
        line.strip()
        for line in path.read_text().splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]


class GitignoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = REPO_ROOT / ".gitignore"
        cls.patterns = read_patterns(cls.path)

    def test_file_exists(self):
        self.assertTrue(self.path.is_file())

    def test_ignores_python_bytecode_and_virtualenvs(self):
        for pattern in ("__pycache__/", "*.py[cod]", ".venv/", "venv/", "env/"):
            with self.subTest(pattern=pattern):
                self.assertIn(pattern, self.patterns)

    def test_ignores_sqlite_database_files(self):
        self.assertIn("db.sqlite3", self.patterns)
        self.assertIn("db.sqlite3-journal", self.patterns)

    def test_ignores_env_files_but_keeps_env_example(self):
        self.assertIn(".env", self.patterns)
        self.assertIn(".env.*", self.patterns)
        self.assertIn("!.env.example", self.patterns)

    def test_env_example_negation_appears_after_the_broader_wildcard_rule(self):
        # gitignore rule order matters: a negation only takes effect if it
        # comes after the pattern it is meant to un-ignore.
        wildcard_idx = self.patterns.index(".env.*")
        negation_idx = self.patterns.index("!.env.example")
        self.assertLess(wildcard_idx, negation_idx)

    def test_ignores_editor_and_os_artifacts(self):
        for pattern in (".idea/", ".vscode/", ".DS_Store"):
            with self.subTest(pattern=pattern):
                self.assertIn(pattern, self.patterns)


class DockerignoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = REPO_ROOT / ".dockerignore"
        cls.patterns = read_patterns(cls.path)
        cls.text = cls.path.read_text()

    def test_file_exists(self):
        self.assertTrue(self.path.is_file())

    def test_ignores_secrets_and_local_state(self):
        for pattern in (".env", ".git", ".gitignore", ".idea", ".vscode", ".DS_Store"):
            with self.subTest(pattern=pattern):
                self.assertIn(pattern, self.patterns)

    def test_ignores_python_cache_artifacts(self):
        for pattern in ("__pycache__", "*.pyc", "*.pyo"):
            with self.subTest(pattern=pattern):
                self.assertIn(pattern, self.patterns)

    def test_ignores_sqlite_runtime_database(self):
        self.assertIn("db.sqlite3", self.patterns)

    def test_does_not_ignore_joblib_model_files(self):
        # The voice service loads *.joblib files at startup; they must be
        # copied into the image, so they must never be excluded here.
        self.assertNotIn("*.joblib", self.patterns)
        self.assertNotIn("joblib", self.patterns)
        self.assertIn("do NOT ignore *.joblib", self.text)


if __name__ == "__main__":
    unittest.main()