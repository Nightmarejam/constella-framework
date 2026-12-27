"""Tests for scripts/public_sweep.py. Every value here is made up."""
import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import public_sweep as ps  # noqa: E402

FAKE = "a1B2" * 12


def kinds(text, terms=None):
    return {name for _, name, _ in ps.scan_text(text, terms)}


class Patterns(unittest.TestCase):
    def test_finds_each_stop_kind(self):
        cases = {
            "Anthropic key": "sk-ant-api03-" + FAKE,
            "OpenAI-style key": "sk-proj-" + FAKE,
            "Google key": "AIza" + FAKE[:35],
            "GitHub token": "ghp_" + FAKE[:36],
            "Groq key": "gsk_" + FAKE,
            "Hugging Face token": "hf_" + FAKE[:34],
            "Tailscale key": "tskey-auth-" + FAKE,
            "AWS key": "AKIA" + "A1B2C3D4E5F6G7H8",
            "Slack token": "xoxb-" + FAKE,
            "signed web token": "eyJ" + FAKE + ".eyJ" + FAKE,
            "private key block": "-----BEGIN OPENSSH " + "PRIVATE KEY-----",
            "password or key value": 'api_key = "' + FAKE + '"',
            "Social Security number shape": "219-09-9999",
            "card number": "4111 1111 1111 1111",
        }
        for name, text in cases.items():
            with self.subTest(name):
                self.assertIn(name, kinds(f"before {text} after"))

    def test_finds_each_look_kind(self):
        cases = {
            "email address": "someone@somewhere.net",
            "phone number": "(541) 555-0123",
            "street address": "1200 SW Maple Street",
            "GPS point": "44.63650, -123.10590",
            "private network address": "100.99.1.2",
            "home folder name": r"C:\Users\pat",
            "exported chat log": "origin: chat_export",
        }
        for name, text in cases.items():
            with self.subTest(name):
                self.assertEqual({name}, kinds(text))

    def test_quiet_on_ordinary_text(self):
        for text in (
            "Token: gho_" + "*" * 36,
            "api_key = your-api-key-goes-right-here",
            "password = load_password_from_keyring",
            "Voting token: Auctor",
            "## 1755161303.055172",
            "*ID:* `57fdb5c85ab07fce1234567890123456`",
            "42326244+name@users.noreply.github.com",
            "git@github.com:owner/repo.git",
            "icon@2x.png",
            "/home/runner/work",
            "risk-adjusted-thresholds-for-review",
            "Released 2026-12-27",
            "version 1.100.70.1.2",
        ):
            with self.subTest(text):
                self.assertEqual(set(), kinds(text))

    def test_reports_line_and_never_the_value(self):
        finds = ps.scan_text("one\ntwo\nsk-ant-api03-" + FAKE)
        self.assertEqual([("STOP", "Anthropic key", 3)], finds)

    def test_env_file_and_binary(self):
        self.assertEqual([("STOP", "committed .env file", 1)], ps.scan_file("app/.env", b"A=1"))
        self.assertEqual([], ps.scan_file(".env.example", b"A=1"))
        self.assertIsNone(ps.scan_file("a.png", b"\x89PNG\0"))
        self.assertIsNone(ps.scan_file("a.pdf", b"%PDF-1.4 text"))


class Runs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.git("init", "-q")

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.repo), "-c", "user.name=t", "-c", "user.email=t@example.com",
                        "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)

    def commit(self, name, text):
        (self.repo / name).write_text(text, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-qm", "x")

    def run_sweep(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = ps.main(["--repo", str(self.repo), *args])
        return code, out.getvalue()

    def test_removed_key_is_still_found_in_history(self):
        self.commit("a.md", "sk-ant-api03-" + FAKE)
        code, out = self.run_sweep()
        self.assertEqual(1, code)
        self.assertNotIn(FAKE, out)
        self.commit("a.md", "clean")
        self.assertEqual(0, self.run_sweep()[0])
        code, out = self.run_sweep("--history")
        self.assertEqual(1, code)
        self.assertNotIn(FAKE, out)

    def test_look_finds_fail_only_when_strict(self):
        self.commit("a.md", "someone@somewhere.net")
        self.assertEqual(0, self.run_sweep()[0])
        self.assertEqual(1, self.run_sweep("--strict")[0])

    def test_private_terms_are_found_but_not_printed(self):
        self.commit("a.md", "We met in Smallville. Smallvilles is another word.")
        terms = self.root / "terms.txt"
        terms.write_text("# towns\nsmallville\n", encoding="utf-8")
        code, out = self.run_sweep("--terms", str(terms))
        self.assertEqual(0, code)
        self.assertIn("a.md:1  private term\n", out)
        self.assertNotIn("mallville", out)

    def test_a_sweep_that_read_nothing_is_a_failure(self):
        self.assertEqual(2, self.run_sweep()[0])
        self.commit("a.md", "x")
        self.assertEqual(2, self.run_sweep("--terms", str(self.root / "missing.txt"))[0])


if __name__ == "__main__":
    unittest.main()
